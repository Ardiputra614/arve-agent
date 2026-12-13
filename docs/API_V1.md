# API v1

Alamat dasar: `<alamat panel>/api/v1`, misalnya `http://127.0.0.1:8090/api/v1` (lewat SSH tunnel) atau domain HTTPS milikmu sendiri. Tidak ada domain yang ditanam di kode. API hidup bersama admin panel, jadi butuh `ARVE_PANEL_PASSWORD` (minimal 8 karakter).

API lama `/api/...` tetap jalan untuk panel yang sekarang.

## Autentikasi

```
POST /auth/login     {"password": "...", "device": "HP Android"}  →  {"token": "arve_...", "token_type": "Bearer", "expires_ts": ...}
POST /auth/refresh   (Bearer)  →  token baru, token lama dicabut
POST /auth/logout    (Bearer)  →  token dicabut
GET  /auth/tokens               daftar token aktif (tanpa isinya)
DELETE /auth/tokens/{id}        cabut token
GET  /me
```

Kirim token di header `Authorization: Bearer arve_...`. Token berlaku 30 hari; database hanya menyimpan hash-nya. Gagal login 8 kali dari satu IP dikunci 15 menit (sama dengan panel).

Cookie panel juga diterima. Untuk permintaan selain GET dengan cookie, header `X-Arve: 1` wajib (cegah CSRF).

## Rute

| Metode | Rute | Keterangan |
|---|---|---|
| GET | `/health` | tanpa login: `{"status": "ok"}` |
| GET | `/dashboard/summary` | versi, model, jumlah tugas per status, persetujuan menunggu, pemakaian, notifikasi terbaru |
| GET | `/tasks?status=&owner=&limit=` | daftar tugas, terbaru dulu |
| POST | `/tasks` | `{"title", "owner", "detail"}` → tugas `pending` |
| GET | `/tasks/{id}` | tugas + riwayat (`events`) + pemakaian token |
| GET | `/tasks/{id}/events?after=` | riwayat sejak id tertentu (untuk polling) |
| POST | `/tasks/{id}/cancel` | `{"reason"}` |
| PATCH | `/tasks/{id}` | `{"status", "note"}` (pemilik boleh memaksa status) |
| GET | `/approvals?status=pending` | antrean persetujuan |
| GET | `/approvals/{id}` | |
| POST | `/approvals/{id}/decision` | `{"decision": "approve" \| "reject"}` |
| GET | `/agents` | divisi perusahaan (mode perusahaan) |
| GET/PATCH | `/agents/{id}` | `{"text"}` isi file peran |
| GET/POST | `/workflows` | tugas terjadwal; POST `{"schedule", "prompt", "allow_actions", "allow_shell"}` |
| GET/PATCH | `/workflows/{id}` | PATCH `{"enabled"}` |
| POST | `/workflows/{id}/run` | jalankan sekarang |
| GET | `/usage/summary` | hari ini, bulan ini, batas, per model |
| GET | `/usage/history?days=30` | per hari |
| GET | `/emergency` | `{active, state}` |
| POST | `/emergency` | `{"active": true\|false, "reason": "..."}`: hentikan atau lanjutkan semua kerja agent |
| GET/PATCH | `/settings` | PATCH hanya `ARVE_DAILY_TOKENS`, `ARVE_MONTHLY_TOKENS`, `ARVE_APPROVAL`, `ARVE_APPROVAL_TTL_HOURS` |
| GET | `/audit?limit=&before=` | log audit, terbaru dulu |
| GET | `/integrations` | sumber laporan bisnis dan statusnya |
| GET | `/reports/{source}/{report}?start=&end=&outlet=` | laporan ARVEPoS/ARVEMART (baca-saja), lihat `BUSINESS_REPORTS.md` |

Status tugas: `pending`, `planning`, `running`, `review`, `completed`, `approval_required`, `failed`, `cancelled`.

Galat selalu berbentuk `{"error": "..."}` dengan kode HTTP 400/401/403/404/409/429/500.

Setiap permintaan yang mengubah sesuatu dicatat di log audit (nama field saja, bukan isinya).
