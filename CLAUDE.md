# Panduan monorepo MedVoice

- Satu repo, tiga bagian: `FE-MEDVOICE/` (Vue 3 + Vite), `BE-MEDVOICE/` (Go), `ai-backend/` (Python). Nama folder dipakai
  langsung oleh tes kontrak (`ai-backend/tests/test_contract.py`), e2e, dan skrip demo: jangan diganti.
- Aturan tiap bagian ada di `BE-MEDVOICE/CLAUDE.md` dan `ai-backend/CLAUDE.md`; aturan itu tetap mengikat.
- Menjalankan semuanya di Windows: `.\dev.ps1` (matikan dengan `.\stop.ps1`). Data runtime ada di `%LOCALAPPDATA%\medvoice-dev`.
- CI ada di `.github/workflows/{fe,be,ai}.yml` dengan filter path. Workflow di subfolder tidak dibaca GitHub.
- Perubahan kontrak BE ↔ ai-backend dikerjakan dalam satu perubahan yang menyentuh kedua sisi beserta komponen Vue terkait.
- Jangan commit atau push tanpa diminta.
