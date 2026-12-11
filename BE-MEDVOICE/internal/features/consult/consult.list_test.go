package consult

import (
	"context"
	"slices"
	"testing"
	"time"

	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"medvoice-server/internal/pkg/simrs"
	"medvoice-server/internal/pkg/simrs/simrstest"
)

// listRepo meniru kueri ListSessions di SQL: status, created_at >= From, created_at < To, urut terbaru dulu.
type listRepo struct {
	fakeRepo
	rows    []SessionSummary
	filters []SessionFilter
}

func (f *listRepo) ListSessions(_ context.Context, _ uuid.UUID, fl SessionFilter) ([]SessionSummary, error) {
	f.filters = append(f.filters, fl)
	out := []SessionSummary{}
	for _, r := range f.rows {
		if (fl.Status == "" || r.Status == fl.Status) && (fl.From == nil || !r.CreatedAt.Before(*fl.From)) && (fl.To == nil || r.CreatedAt.Before(*fl.To)) {
			out = append(out, r)
		}
	}
	slices.SortFunc(out, func(a, b SessionSummary) int { return b.CreatedAt.Compare(a.CreatedAt) })
	return out, nil
}

func listSvc(repo *listRepo, loc *time.Location) Service {
	return NewService(Deps{Repo: repo, AI: fakeAI{}, Adapters: simrs.NewRegistry(simrstest.NewMock()), Users: fakeUsers{}, Tokens: fakeTokens{},
		Settings: Settings{AudioDir: "./.local/test-audio", MaxAudioBytes: 1 << 20, RetentionDays: 30, Location: loc}})
}

func jakarta(t *testing.T) *time.Location {
	t.Helper()
	loc, err := time.LoadLocation("Asia/Jakarta")
	require.NoError(t, err)
	return loc
}

// sesi fiktif; no. rawat dipakai sebagai penanda di assertion.
func sessionAt(noRawat, status string, at time.Time) SessionSummary {
	return SessionSummary{ID: uuid.New(), NoRawat: noRawat, Status: status, CreatedAt: at, StartedAt: at}
}

func noRawats(out SessionListResponse) []string {
	ids := []string{}
	for _, it := range out.Items {
		ids = append(ids, it.NoRawat)
	}
	return ids
}

func TestListSessionsDateFilter(t *testing.T) {
	loc := jakarta(t)
	at := func(day, hour, minute int) time.Time { return time.Date(2026, 12, day, hour, minute, 0, 0, loc) }
	repo := &listRepo{fakeRepo: fakeRepo{sessions: map[uuid.UUID]Session{}}, rows: []SessionSummary{
		sessionAt("A-0909", StatusReview, at(9, 9, 0)),
		sessionAt("B-1023", StatusSubmitted, at(10, 23, 59)), // batas atas: 23:59 hari "sampai" tetap ikut
		sessionAt("C-1100", StatusReview, at(11, 0, 0)),      // tepat 00:00 hari berikutnya: tidak ikut
		sessionAt("D-1208", StatusSubmitted, at(12, 8, 30)),
	}}
	svc := listSvc(repo, loc)
	ctx := context.Background()
	p := doctor()

	out, err := svc.ListSessions(ctx, p, ListSessionsQuery{From: "2026-12-10", To: "2026-12-10"})
	require.NoError(t, err)
	assert.Equal(t, []string{"B-1023"}, noRawats(out), "satu hari penuh di zona RS, 23:59 ikut, 00:00 berikutnya tidak")
	assert.Equal(t, 1, out.Total)
	last := repo.filters[len(repo.filters)-1]
	assert.Equal(t, at(10, 0, 0), *last.From, "batas bawah 00:00 hari dari, zona RS")
	assert.Equal(t, at(11, 0, 0), *last.To, "batas atas eksklusif 00:00 hari setelah sampai")

	out, err = svc.ListSessions(ctx, p, ListSessionsQuery{From: "2026-12-11"})
	require.NoError(t, err)
	assert.Equal(t, []string{"D-1208", "C-1100"}, noRawats(out), "hanya dari: tanpa batas atas, terbaru dulu")
	assert.Nil(t, repo.filters[len(repo.filters)-1].To)

	out, err = svc.ListSessions(ctx, p, ListSessionsQuery{To: "2026-12-10"})
	require.NoError(t, err)
	assert.Equal(t, []string{"B-1023", "A-0909"}, noRawats(out), "hanya sampai")
	assert.Nil(t, repo.filters[len(repo.filters)-1].From)

	out, err = svc.ListSessions(ctx, p, ListSessionsQuery{From: "2026-12-09", To: "2026-12-12", Status: StatusSubmitted})
	require.NoError(t, err)
	assert.Equal(t, []string{"D-1208", "B-1023"}, noRawats(out), "digabung dengan status")

	out, err = svc.ListSessions(ctx, p, ListSessionsQuery{From: "2026-12-09", To: "2026-12-12", Q: "c-11"})
	require.NoError(t, err)
	assert.Equal(t, []string{"C-1100"}, noRawats(out), "digabung dengan pencarian")
	assert.Equal(t, 1, out.Total, "total mengikuti hasil terfilter")

	out, err = svc.ListSessions(ctx, p, ListSessionsQuery{From: "2026-12-09", To: "2026-12-12", Limit: 2, Offset: 2})
	require.NoError(t, err)
	assert.Equal(t, []string{"B-1023", "A-0909"}, noRawats(out), "halaman kedua")
	assert.Equal(t, 4, out.Total)
}

func TestListSessionsDateValidation(t *testing.T) {
	repo := &listRepo{fakeRepo: fakeRepo{sessions: map[uuid.UUID]Session{}}}
	svc := listSvc(repo, jakarta(t))
	ctx := context.Background()
	p := doctor()

	for _, bad := range []ListSessionsQuery{{From: "10-12-2026"}, {To: "2026-13-01"}, {From: "2026-12-1x"}, {To: "kemarin"}} {
		_, err := svc.ListSessions(ctx, p, bad)
		assert.ErrorIs(t, err, ErrInvalidDate, "format salah ditolak, bukan dianggap tanpa filter: %+v", bad)
	}
	_, err := svc.ListSessions(ctx, p, ListSessionsQuery{From: "2026-12-11", To: "2026-12-10"})
	assert.ErrorIs(t, err, ErrInvalidDateRange)
	_, err = svc.ListSessions(ctx, p, ListSessionsQuery{From: "2025-12-11", To: "2026-12-11"})
	assert.NoError(t, err, "366 hari inklusif masih boleh")
	_, err = svc.ListSessions(ctx, p, ListSessionsQuery{From: "2025-12-10", To: "2026-12-11"})
	assert.ErrorIs(t, err, ErrDateRangeTooLong, "367 hari ditolak")
	assert.Len(t, repo.filters, 1, "permintaan tidak valid tidak pernah sampai ke database")
}

func TestListSessionsDateUsesHospitalZone(t *testing.T) {
	// 2026-12-10 18:30 UTC = 2026-12-11 01:30 WIB: tanggalnya berbeda menurut zona RS.
	instant := time.Date(2026, 12, 10, 18, 30, 0, 0, time.UTC)
	rows := []SessionSummary{sessionAt("Z-0001", StatusReview, instant)}
	ctx := context.Background()
	p := doctor()

	wib := &listRepo{fakeRepo: fakeRepo{sessions: map[uuid.UUID]Session{}}, rows: rows}
	wibSvc := listSvc(wib, jakarta(t))
	wibSvc.(*service).now = func() time.Time { return instant }
	out, err := wibSvc.ListSessions(ctx, p, ListSessionsQuery{From: "2026-12-11", To: "2026-12-11"})
	require.NoError(t, err)
	assert.Equal(t, 1, out.Total, "di Asia/Jakarta sesi ini milik 11 Des")
	assert.Equal(t, "2026-12-11", out.Today, "hari ini menurut zona RS, untuk pintasan tanggal di UI")

	utc := &listRepo{fakeRepo: fakeRepo{sessions: map[uuid.UUID]Session{}}, rows: rows}
	utcSvc := listSvc(utc, time.UTC)
	utcSvc.(*service).now = func() time.Time { return instant }
	out, err = utcSvc.ListSessions(ctx, p, ListSessionsQuery{From: "2026-12-11", To: "2026-12-11"})
	require.NoError(t, err)
	assert.Equal(t, 0, out.Total, "di UTC sesi yang sama milik 10 Des")
	assert.Equal(t, "2026-12-10", out.Today)
}

func TestListSessionsLimitAndPaging(t *testing.T) {
	loc := jakarta(t)
	rows := []SessionSummary{}
	for i := range 1200 {
		rows = append(rows, sessionAt(uuid.NewString(), StatusReview, time.Date(2026, 1, 1, 0, 0, 0, 0, loc).Add(time.Duration(i)*time.Hour)))
	}
	repo := &listRepo{fakeRepo: fakeRepo{sessions: map[uuid.UUID]Session{}}, rows: rows}
	svc := listSvc(repo, loc)
	ctx := context.Background()

	out, err := svc.ListSessions(ctx, doctor(), ListSessionsQuery{})
	require.NoError(t, err)
	assert.Len(t, out.Items, SessionListDefaultLimit)
	assert.Equal(t, 1200, out.Total)

	out, err = svc.ListSessions(ctx, doctor(), ListSessionsQuery{Limit: 5000})
	require.NoError(t, err)
	assert.Len(t, out.Items, SessionListMaxLimit, "ekspor dibatasi SessionListMaxLimit baris")

	// Jalur tanpa q (halaman dari SQL) dan jalur dengan q yang cocok semua baris harus memberi hasil identik.
	a, err := svc.ListSessions(ctx, doctor(), ListSessionsQuery{Limit: 8, Offset: 16})
	require.NoError(t, err)
	b, err := svc.ListSessions(ctx, doctor(), ListSessionsQuery{Q: "-", Limit: 8, Offset: 16})
	require.NoError(t, err)
	assert.Equal(t, a.Total, b.Total)
	assert.Equal(t, noRawats(a), noRawats(b))
}
