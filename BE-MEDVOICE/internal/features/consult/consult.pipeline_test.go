package consult

import (
	"context"
	"os"
	"path/filepath"
	"testing"

	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"medvoice-server/internal/pkg/aiclient"
	"medvoice-server/internal/pkg/auditlog"
)

// pipeRepo mencatat apa yang ditulis pipeline; metode lain panic bila terpanggil (embedding nil).
type pipeRepo struct {
	Repository
	jobs         map[string]string
	status       string
	audioDeleted []auditlog.Entry
	transcripts  int
}

func (r *pipeRepo) SetJob(_ context.Context, _ uuid.UUID, kind, status, _ string) error {
	r.jobs[kind] = status
	return nil
}
func (r *pipeRepo) SetStatus(_ context.Context, _ uuid.UUID, status string) error {
	r.status = status
	return nil
}
func (r *pipeRepo) EnqueueWebhook(context.Context, uuid.UUID, uuid.UUID, string) error { return nil }
func (r *pipeRepo) MarkAudioDeleted(_ context.Context, _ uuid.UUID, e auditlog.Entry) error {
	r.audioDeleted = append(r.audioDeleted, e)
	return nil
}
func (r *pipeRepo) SaveTranscript(context.Context, NewTranscript, auditlog.Entry) (uuid.UUID, error) {
	r.transcripts++
	return uuid.New(), nil
}

// downAI: ai-backend tidak terjangkau.
type downAI struct{ AI }

func (downAI) Transcribe(context.Context, string, aiclient.Mode) (aiclient.TranscribeResult, error) {
	return aiclient.TranscribeResult{}, &aiclient.Error{Code: "connect"}
}

// Transkripsi gagal (ai-backend mati): sesi menjadi failed supaya dokter bisa mengisi manual, audio tetap dihapus,
// dan penghapusan itu tercatat walau tidak ada transkrip yang tersimpan.
func TestPipelineSTTFailureDeletesAndRecordsAudio(t *testing.T) {
	dir := t.TempDir()
	sid, cid := uuid.New(), uuid.New()
	audio := filepath.Join(dir, sid.String())
	require.NoError(t, os.MkdirAll(audio, 0o750))
	require.NoError(t, os.WriteFile(filepath.Join(audio, "mixed.webm"), []byte("bukan audio sungguhan"), 0o600))

	repo := &pipeRepo{jobs: map[string]string{}}
	NewPipeline(repo, downAI{}, Settings{AudioDir: dir, RetentionDays: 30}, nil).Run(context.Background(), sid, cid)

	assert.Equal(t, StatusFailed, repo.status)
	for _, k := range JobKinds {
		assert.Equal(t, JobFailed, repo.jobs[k], k)
	}
	_, err := os.Stat(audio)
	assert.True(t, os.IsNotExist(err), "audio dihapus walau transkripsi gagal")
	assert.Zero(t, repo.transcripts)
	require.Len(t, repo.audioDeleted, 1, "penghapusan audio harus tercatat")
	e := repo.audioDeleted[0]
	assert.Equal(t, "audio.deleted", e.Action)
	assert.Equal(t, cid, e.ClientID)
	assert.Equal(t, map[string]any{"files": 1, "reason": "stt_failed"}, e.After, "audit hanya metadata")
}

// Mode KEEP_AUDIO (dev): audio dipindahkan, bukan dihapus, jadi tidak boleh dicatat sebagai terhapus.
func TestPipelineSTTFailureKeepAudio(t *testing.T) {
	dir := t.TempDir()
	sid := uuid.New()
	audio := filepath.Join(dir, sid.String())
	require.NoError(t, os.MkdirAll(audio, 0o750))
	require.NoError(t, os.WriteFile(filepath.Join(audio, "mixed.webm"), []byte("x"), 0o600))

	repo := &pipeRepo{jobs: map[string]string{}}
	NewPipeline(repo, downAI{}, Settings{AudioDir: dir, KeepAudio: true}, nil).Run(context.Background(), sid, uuid.New())

	assert.Equal(t, StatusFailed, repo.status)
	assert.Empty(t, repo.audioDeleted)
	_, err := os.Stat(filepath.Join(dir, "_kept", sid.String(), "mixed.webm"))
	assert.NoError(t, err, "audio disimpan di _kept")
}

func TestOrderSegmentsTwoChannels(t *testing.T) {
	// Fiktif: pasien menyela sebelum pertanyaan dokter selesai, lalu dua segmen dengan waktu sama persis.
	segs := []Segment{
		{StartMs: 0, EndMs: 3000, Speaker: SpeakerDoctor, Text: "Ada alergi obat?"},
		{StartMs: 6000, EndMs: 7000, Speaker: SpeakerDoctor, Text: "Baik."},
		{StartMs: 2500, EndMs: 5000, Speaker: SpeakerPatient, Text: "Ada, dok, gatal-gatal."},
		{StartMs: 6000, EndMs: 6500, Speaker: SpeakerPatient, Text: "Iya."},
		{StartMs: 6000, EndMs: 7000, Speaker: SpeakerPatient, Text: "Sama persis."},
	}
	orderSegments(segs)
	var got []string
	for i, s := range segs {
		assert.Equal(t, i, s.Idx)
		got = append(got, s.Text)
	}
	assert.Equal(t, []string{"Ada alergi obat?", "Ada, dok, gatal-gatal.", "Iya.", "Baik.", "Sama persis."}, got)
}

func TestToAnalysisSummaryStaysInEnum(t *testing.T) {
	cases := []struct{ text, status, wantText, wantStatus string }{
		{"  Pasien datang karena pusing.  ", "ok", "Pasien datang karena pusing.", SummaryOK},
		{"   ", "ok", "", SummaryEmpty},
		{"teks tidak boleh tersimpan", "gagal", "", SummaryFailed},
		{"", "kosong", "", SummaryEmpty},
		{"", "", "", SummaryOff},
		{"teks dari versi AI lain", "status_baru", "", SummaryOff},
	}
	for _, c := range cases {
		a := toAnalysis(aiclient.AnalyzeResult{Summary: c.text, SummaryStatus: c.status}, uuid.New(), uuid.New(), uuid.New())
		assert.Equal(t, c.wantText, a.Summary, c.status)
		assert.Equal(t, c.wantStatus, a.SummaryStatus, c.status)
	}
}

func TestToAnalysisSubjectivePeriods(t *testing.T) {
	a := toAnalysis(aiclient.AnalyzeResult{SOAP: []aiclient.SOAPSentence{
		{Section: "S", Idx: 0, Text: "Riwayat darah tinggi (+).", PeriodLabel: " 5 Tahun Sebelum Masuk Rumah Sakit ", PeriodOrder: 0},
		{Section: "S", Idx: 1, Text: "Pusing (+).", PeriodLabel: "Hari Masuk Rumah Sakit", PeriodOrder: 120},
		{Section: "O", Idx: 0, Text: "Tensi 150/90.", PeriodLabel: "bocor", PeriodOrder: 2},
	}}, uuid.New(), uuid.New(), uuid.New())
	require.Len(t, a.SOAP, 3)
	assert.Equal(t, "5 Tahun Sebelum Masuk Rumah Sakit", a.SOAP[0].PeriodLabel)
	assert.Equal(t, MaxPeriodOrder, a.SOAP[1].PeriodOrder, "urutan di luar batas dipangkas agar lolos CHECK")
	assert.Equal(t, "", a.SOAP[2].PeriodLabel, "periode hanya untuk S")
	assert.Equal(t, 0, a.SOAP[2].PeriodOrder)
}
