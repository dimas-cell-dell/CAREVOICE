# MedVoice

Sistem dokumentasi klinis berbasis suara: dokter dan pasien bicara, sistem membuat transkrip, mengekstrak butir klinis
berbukti, lalu menyusun draf SOAP yang ditinjau dokter sebelum dikirim ke SIMRS.

Repo ini menyatukan tiga bagian:

| Folder | Isi | Stack | Port dev |
|---|---|---|---|
| [`FE-MEDVOICE/`](FE-MEDVOICE/README.md) | UI: rekam, antrean, tinjau hasil, setujui dan kirim | Vue 3 + Vite | 5173 (`/ui/`) |
| [`BE-MEDVOICE/`](BE-MEDVOICE/README.md) | Auth, RS/pengguna, sesi, review SOAP, integrasi SIMRS, webhook, audit | Go (Gin, pgx) + PostgreSQL | 8090 |
| [`ai-backend/`](ai-backend/README.md) | STT, ekstraksi LLM, validator, SOAP berbukti, terminologi | Python (FastAPI) | 8000 |

```
browser ──► FE (Vite, /ui) ──/v1──► BE-MEDVOICE (Go) ──► ai-backend (Python) ──► Whisper + Ollama
                                         │
                                         └──► PostgreSQL
```

## Menjalankan semuanya (Windows, tanpa Docker)

Sekali saja, pasang alatnya:

```powershell
winget install GoLang.Go astral-sh.uv
# Node.js 22 juga dibutuhkan (winget install OpenJS.NodeJS.LTS)
# PostgreSQL 16 tidak wajib dipasang: bila belum ada, dev.ps1 mengunduh binari portabelnya sendiri.
```

Lalu dari folder ini:

```powershell
.\dev.ps1          # nyalakan PostgreSQL + ai-backend + BE + FE, lalu buka browser
.\dev.ps1 -Seed    # sama, plus isi ulang data contoh (fiktif)
.\stop.ps1         # matikan semua
```

- `dev.ps1` membuat database lokal sendiri (bukan layanan Windows PostgreSQL), rahasia acak, venv Python, dan log di
  `%LOCALAPPDATA%\medvoice-dev`, di luar repo.
- ai-backend berjalan dengan `AI_PROVIDER=fake`, jadi alurnya hidup ujung-ke-ujung tanpa GPU. Untuk STT/LLM sungguhan
  (Whisper large-v3 + Ollama, butuh GPU) lihat [`ai-backend/README.md`](ai-backend/README.md) dan
  `ai-backend/scripts/demo-up-native.ps1` / `ai-backend/compose.demo.yaml`.
- Bila port 5173 terpakai, FE otomatis pindah ke port bebas berikutnya; alamatnya dicetak di akhir.
- Login memakai username. Akun contoh (fiktif) dibuat seed pada run pertama, misalnya `budi` (dokter), `rina` (perawat),
  dan `superadmin`; kata sandi semua akun contoh `12345`. Daftar lengkap ada di `BE-MEDVOICE/cmd/seed/main.go`.
- Kata sandi pengguna minimal 5 karakter (`MinLen` di `BE-MEDVOICE/internal/pkg/password/password.go`).

Menjalankan satu bagian saja tetap bisa dengan cara lama di README masing-masing folder.

## CI

Workflow ada di [`.github/workflows/`](.github/workflows/), satu per bagian, dan hanya jalan bila folder terkait berubah:

- `fe.yml`: `npm ci`, test, build, image nginx.
- `be.yml`: gofmt, vet, test `-race` terhadap PostgreSQL, swagger tidak basi, build, image.
- `ai.yml`: `make lint typecheck test eval-gate`. Ikut jalan bila berkas kontrak di BE/FE yang dibaca
  `ai-backend/tests/test_contract.py` berubah.

## Aturan lintas bagian

- Kontrak HTTP/WebSocket BE ↔ ai-backend ada di `BE-MEDVOICE/internal/pkg/aiclient/aiclient.go`. Perubahan enum atau bidang
  diperiksa terhadap migrasi Go dan komponen Vue (dijaga oleh `ai-backend/tests/test_contract.py`).
- Go menangani tenant, otorisasi, konsultasi, audit; Python menangani STT, ekstraksi, validator, SOAP, terminologi.
- Log, audit, dan galat hanya memuat metadata operasional; tidak ada audio, transkrip, SOAP, kredensial, atau data pasien.
- Panduan rinci: [`BE-MEDVOICE/CLAUDE.md`](BE-MEDVOICE/CLAUDE.md), [`ai-backend/CLAUDE.md`](ai-backend/CLAUDE.md).
