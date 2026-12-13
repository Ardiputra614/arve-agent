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
| GET | `/system` | memori proses, thread, ukuran database, disk, beban CPU |
| GET | `/dashboard/summary` | versi, model, jumlah tugas per status, persetujuan menunggu, pemakaian, notifikasi terbaru |
| GET | `/tasks?status=&owner=&limit=` | daftar tugas, terbaru dulu |
| POST | `/tasks` | `{"title", "owner", "detail"}` → tugas `pending` |
| GET | `/tasks/{id}` | tugas + riwayat (`events`) + pemakaian token |
| GET | `/tasks/{id}/events?after=` | riwayat sejak id tertentu (untuk polling) |
| POST | `/tasks/{id}/cancel` | `{"reason"}` |
| PATCH | `/tasks/{id}` | `{"status", "note"}` (pemilik boleh memaksa status) |
| DELETE | `/tasks/{id}` | hapus tugas yang sudah selesai/gagal/dibatalkan (409 bila masih berjalan) |
| DELETE | `/tasks` | hapus semua tugas yang sudah selesai/gagal/dibatalkan |
| GET | `/approvals?status=pending` | antrean persetujuan |
| GET | `/approvals/{id}` | |
| POST | `/approvals/{id}/decision` | `{"decision": "approve" \| "reject"}` |
| DELETE | `/approvals/{id}` · `/approvals` | hapus satu / semua riwayat persetujuan (yang menunggu tidak ikut) |
| GET | `/agents` | divisi perusahaan (mode perusahaan) |
| GET/PATCH | `/agents/{id}` | `{"text"}` isi file peran |
| GET/POST | `/workflows` | tugas terjadwal; POST `{"schedule", "prompt", "allow_actions", "allow_shell"}` |
| GET/PATCH | `/workflows/{id}` | PATCH `{"enabled", "model"}` (model: nama atau `hemat`/`kuat`/`utama`) |
| POST | `/workflows/{id}/run` | jalankan sekarang |
| GET | `/usage/summary` | hari ini, bulan ini, batas, per model |
| GET | `/usage/history?days=30` | per hari |
| DELETE | `/usage` | kosongkan riwayat pemakaian token |
| GET | `/emergency` | `{active, state}` |
| POST | `/emergency` | `{"active": true\|false, "reason": "..."}`: hentikan atau lanjutkan semua kerja agent |
| GET/PATCH | `/settings` | PATCH hanya `ARVE_DAILY_TOKENS`, `ARVE_MONTHLY_TOKENS`, `ARVE_APPROVAL`, `ARVE_APPROVAL_TTL_HOURS` |
| GET | `/audit?limit=&before=` | log audit, terbaru dulu |
| DELETE | `/audit` | kosongkan log audit; tersisa satu catatan `audit.cleared` beserta waktunya |
| GET | `/integrations` | sumber laporan bisnis yang sudah disambungkan saja |
| GET | `/connections` | semua koneksi (MCP dan laporan bisnis); mulai kosong |
| GET | `/connections/templates` | pilihan koneksi yang bisa ditambah (GitHub, server MCP lain, ARVEPoS, ARVEMART) |
| POST | `/connections` | MCP: `{"type":"mcp","name","url","token","header"}` · laporan: `{"type":"report","source":"arvepos","url","token"}` |
| GET/PATCH/DELETE | `/connections/{id}` | detail (dengan daftar tool) · `{"enabled": false}` mematikan · hapus beserta token-nya |
| GET/PATCH | `/connections/{id}/tools` | daftar tool · `{"tool": "...", "enabled": false}` mematikan satu tool |
| POST | `/connections/{id}/test` | sambung ulang dan kembalikan statusnya |
| POST | `/github/login` | mulai login GitHub (kode perangkat): `{login_id, user_code, verification_uri, interval}` |
| POST | `/github/login/poll` | `{"login_id"}`; panggil tiap `interval` detik sampai `status` = `authorized` (410 = kedaluwarsa/dibatalkan) |
| GET | `/reports/{source}/{report}?start=&end=&outlet=` | laporan ARVEPoS/ARVEMART (baca-saja), lihat `BUSINESS_REPORTS.md` |

Status tugas: `pending`, `planning`, `running`, `review`, `completed`, `approval_required`, `failed`, `cancelled`.

Galat selalu berbentuk `{"error": "..."}` dengan kode HTTP 400/401/403/404/409/429/500.

Izin yang diminta di chat juga masuk antrean persetujuan dengan `tool` = `chat.confirm` dan `task_id` terisi, jadi bisa dijawab dari `/approvals/{id}/decision` maupun `/chat/{task}/confirm`. Bila chat-nya sudah tidak menunggu (misalnya server dimulai ulang), statusnya menjadi `expired`.

Setiap permintaan yang mengubah sesuatu dicatat di log audit (nama field saja, bukan isinya).

## Chat dan streaming

```
POST /chat                     {"text": "...", "conversation_id": 12, "mode": "agent"|"ceo"}
                               → 202 {"task_id", "conversation_id", "stream": "/api/v1/chat/stream/{task_id}"}
GET  /chat/stream/{task_id}    Server-Sent Events sampai tugas selesai (header Last-Event-ID atau ?after= untuk menyambung)
GET  /chat/events/{task_id}?after=N    event yang sama dalam JSON (polling)
POST /chat/{task_id}/confirm   {"id": "<id dari approval.required>", "ok": "y"|"n"|"a"}
GET  /conversations            daftar percakapan
POST /conversations            {"title", "mode"}
GET  /conversations/{id}           detail + active_task_id (tugas yang masih berjalan, untuk menyambung ulang stream)
GET  /conversations/{id}/messages?after=
DELETE /conversations/{id}       hapus satu percakapan
DELETE /conversations           hapus semua percakapan
```

Setiap pesan jadi satu tugas (pemakaian token tercatat pada tugas itu). Tanpa `conversation_id`, percakapan baru dibuat. Saat emergency stop aktif, `POST /chat` menjawab 423.

Event SSE (`event:` + `data:` JSON, selalu berisi `task_id` dan `ts`):

| Event | Data |
|---|---|
| `task.status` | `status` |
| `assistant.delta` | `text` (teks jawaban terbaru) |
| `tool.result` | `tool`, `role`, `args`, `result` (baris pertama) |
| `agent.started` / `agent.completed` | `agent`, `report` (mode CEO) |
| `approval.required` | `id`, `what`; jawab lewat `/chat/{task_id}/confirm` |
| `task.completed` | `text`, `conversation_id` |
| `task.failed` | `error`, `cancelled` |

Bila koneksi putus atau agent dimulai ulang, ambil status lewat `GET /tasks/{id}` dan pesan lewat `/conversations/{id}/messages`.

## Koneksi

Koneksi berjalan di server, bukan di aplikasi. Token disimpan di `.env` server dan tidak pernah dikembalikan oleh API.
Tool MCP yang dimatikan tidak pernah dikirim ke model. Tool yang bisa mengubah sesuatu selalu lewat izin pemilik;
tool yang hanya membaca langsung jalan. Laporan ARVEPoS dan ARVEMART baru muncul setelah ditambahkan.

### Login GitHub (seperti ARVEDEPLOY)

GitHub bisa disambungkan tanpa menempel token: aplikasi menampilkan kode, pemilik membuka github.com/login/device,
memasukkan kode, lalu server menerima token dan menyimpannya di `.env` (`MCP_GITHUB_TOKEN`). Personal access token tetap
bisa dipakai sebagai cadangan. Tidak perlu menyiapkan apa pun: server memakai OAuth App ARVE Agent yang sama dengan
`arve connect github` (ganti dengan `GITHUB_CLIENT_ID` bila punya sendiri, Device Flow harus aktif). Token juga disimpan
sebagai `GITHUB_TOKEN` untuk alat GitHub bawaan. Kode perangkat hanya disimpan di memori server dan
tidak pernah dikirim ke aplikasi.
