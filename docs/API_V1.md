# API v1

Alamat dasar: `<alamat panel>/api/v1`, misalnya `http://127.0.0.1:8090/api/v1` (lewat SSH tunnel) atau domain HTTPS milikmu sendiri. Tidak ada domain yang ditanam di kode. API hidup bersama admin panel, jadi butuh password panel (`arve panel-password`).

API lama `/api/...` tetap jalan untuk panel yang sekarang.

## Autentikasi

```
POST /auth/login     {"password": "...", "code": "123456", "device": "HP Android"}  →  {"token": "arve_...", "token_type": "Bearer", "expires_ts": ...}
POST /auth/refresh   (Bearer)  →  token baru, token lama dicabut
POST /auth/logout    (Bearer)  →  token dicabut
GET  /auth/tokens               daftar token aktif (tanpa isinya)
DELETE /auth/tokens/{id}        cabut token
DELETE /auth/tokens             cabut semua token dan sesi browser lain  →  {"revoked": 3}
GET  /auth/security             {"two_factor", "password_short", "public"}
GET  /me
```

Kirim token di header `Authorization: Bearer arve_...`. Token berlaku 30 hari; database hanya menyimpan hash-nya. Gagal login 8 kali dari satu IP dikunci 15 menit (sama dengan panel). Semua token dicabut saat password panel atau kode autentikator diganti.

`code` hanya perlu bila kode autentikator aktif (`arve 2fa on`). Tanpa kode, jawabannya 401 dengan `"need_code": true`. Klien yang belum punya kolom kode bisa mengirim password yang langsung diikuti 6 angka kodenya.

Cookie panel juga diterima. Untuk permintaan selain GET dengan cookie, header `X-Arve: 1` wajib (cegah CSRF).

## Rute

| Metode | Rute | Keterangan |
|---|---|---|
| GET | `/health` | tanpa login: `{"status": "ok"}` |
| GET | `/system` | memori proses, thread, ukuran database, disk, beban CPU |
| GET | `/dashboard/summary` | versi, model, jumlah tugas per status, persetujuan menunggu, pemakaian, notifikasi terbaru |
| GET | `/tasks?status=&owner=&limit=` | daftar tugas, terbaru dulu. Giliran chat biasa tidak ikut (juga tidak dihitung di ringkasan), kecuali yang sedang menunggu izin; `owner=chat` untuk melihat catatannya |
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
| GET/PATCH | `/agents/{id}` | GET memuat `text` dan `tool_groups` (`id`, `label`, `description`, `enabled`, `locked`). PATCH `{"text"}` isi file peran (teks yang diawali `---` mengganti seluruh file) dan/atau `{"tools": ["read", "web"]}` kelompok alat; kelompok tak dikenal, daftar kosong, atau kelompok terkunci (CEO: write/shell/claude) → 400 |
| GET/POST | `/workflows` | tugas terjadwal; POST `{"schedule", "prompt", "allow_actions", "allow_shell"}`. Tiap item punya `running_since` (waktu mulai bila sedang dikerjakan, selain itu `null`) |
| GET/PATCH | `/workflows/{id}` | PATCH `{"enabled", "model"}` (model: nama atau `hemat`/`kuat`/`utama`) |
| POST | `/workflows/{id}/run` | jalankan sekarang |
| GET | `/skills` | skill terpasang: `{name, description, source, updatable}` |
| GET | `/skills/{nama}` | isi SKILL.md: `{name, text, editable, source}`. `editable` false untuk skill milik proyek |
| PATCH | `/skills/{nama}` | `{"text"}` menyimpan isi SKILL.md skill yang sudah ada (maks 100.000 karakter). Hasil `{ok, name}`; 403 skill proyek, 404 tidak ada |
| GET | `/commands` | perintah "/" yang bisa diketik di chat: `{items: [{command, args, description}]}`. Kirim perintahnya lewat `POST /chat` seperti pesan biasa |
| GET | `/skills/search?q=…&limit=30` | cari skill tanpa AI. `items` = `[{name, description, source, files, installed}]`, `catalog` = `{skills, repos, updated_at, building, error}` (`building`: katalog pertama masih diunduh, hasil bisa bertambah). `q` berupa `owner/repo` atau link GitHub → semua skill di repo itu (`catalog` null). 424 GitHub gagal |
| GET | `/skills/preview?source=…` | isi skill sebelum dipasang: `{name, description, source, web_url, text, files: [{path, size, script}], warnings, digest, installed}` |
| POST | `/skills/install` | `{"source", "digest"}` dari pratinjau. 400 tanpa digest, 409 isi berubah sejak pratinjau atau nama sudah ada, 424 GitHub gagal |
| POST | `/skills/{nama}/update` | ambil versi terbaru dari sumber skill itu sendiri (tanpa isi body, alamat tidak bisa dikirim). Suntingan lokal di skill itu tertimpa. 404 tidak terpasang, 409 tanpa sumber GitHub, 424 GitHub/unduhan gagal |
| GET | `/usage/summary` | hari ini, bulan ini, batas, per model, dan `new_chat_prompt` (perkiraan token chat baru: `tokens_estimate`, `parts` = `[{label, tokens}]`) |
| GET | `/usage/history?days=30` | per hari |
| DELETE | `/usage` | kosongkan riwayat pemakaian token |
| GET | `/emergency` | `{active, state}` |
| POST | `/emergency` | `{"active": true\|false, "reason": "..."}`: hentikan atau lanjutkan semua kerja agent |
| GET/PATCH | `/settings` | PATCH hanya `ARVE_DAILY_TOKENS`, `ARVE_MONTHLY_TOKENS`, `ARVE_APPROVAL` (hanya memperketat; melonggarkan → 403, lewat SSH `arve access mode …`), `ARVE_APPROVAL_TTL_HOURS`, `ARVE_CONCISE` (`0`/`1`, mode ringkas), `ARVE_HISTORY_TURNS` (batas giliran riwayat obrolan yang dikirim ke AI, bawaan 12, `0` = tanpa batas), `ARVE_LIGHT_CHAT` (`0`/`1`, jalur ringan), `ARVE_AUTO_HEMAT` (`0`/`1`, mode hemat otomatis), `ARVE_MODEL_ECONOMICAL` dan `ARVE_MODEL_STRONG` (nama model, kosong = model utama) |
| POST | `/memory/compact` | `{"target": "memori"\|"agents"\|"semua"}` → padatkan memori/`AGENTS.md` lewat AI. Hasil `{"items": [{label, result}]}`. File asli dicadangkan (`*.bak-<tanggal-jam>`); hasil yang membuang URL/path/kode/angka ditolak dan file tidak diubah. Dicatat di audit (`memory.compact`) |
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
| POST | `/files` | unggah lampiran: `{"name", "mime", "data": base64, "conversation_id"?}` → info file + `summary` (isi yang dibaca agent). Maks `ARVE_UPLOAD_MAX_MB` (bawaan 25) |
| GET | `/files?saved=1&conversation_id=` | daftar file; `saved=1` = halaman Dokumen |
| GET | `/files/{id}` · `/files/{id}/content` | info + ringkasan isi · unduh isi aslinya |
| PATCH | `/files/{id}` | `{"saved": true}` simpan ke Dokumen (permanen) · `false` kembali jadi lampiran biasa |
| DELETE | `/files/{id}` | hapus file |
| GET | `/reports/{source}/{report}?start=&end=&outlet=` | laporan ARVEPoS/ARVEMART (baca-saja), lihat `BUSINESS_REPORTS.md` |
| POST | `/reports/ingest` | **untuk projek**, bukan aplikasi: kirim laporan dengan token projek (`arvr_...`). Jawaban `202 {"ok","id","replaced","signed"}`. Lihat `REPORT_INGEST.md` |
| GET | `/report-sources` | projek pengirim laporan + `ingest_url` |
| POST | `/report-sources` | `{"name", "title"}` → `201` dengan `token` (hanya sekali ini) |
| GET | `/report-sources/{nama}` | detail projek + 50 laporan terakhir |
| POST | `/report-sources/{nama}/rotate` | token baru; token lama langsung tidak berlaku |
| DELETE | `/report-sources/{nama}` | cabut token (laporan tetap) · `?purge=1` hapus projek beserta laporannya |
| GET | `/report-inbox?source=&kind=&start=&end=&limit=` | daftar laporan diterima (tanpa isi) |
| GET | `/report-inbox/{id}` | satu laporan lengkap (`report.data`) |

Status tugas: `pending`, `planning`, `running`, `review`, `completed`, `approval_required`, `failed`, `cancelled`.

Galat selalu berbentuk `{"error": "..."}` dengan kode HTTP 400/401/403/404/409/429/500.

Lampiran: unggah dulu lewat `POST /files`, lalu kirim `POST /chat` dengan `"files": [id, ...]` (maks 10; teks boleh kosong). Agent membaca isinya: gambar lewat model vision, teks/CSV/kode, PDF, Word/Excel/PowerPoint, dan APK (paket, versi, SDK, izin). File dari agent (mis. hasil gambar) datang sebagai event `file` dan ada di `meta.files` pesan. Lampiran yang tidak disimpan ke Dokumen dihapus otomatis setelah `ARVE_FILES_KEEP_DAYS` hari (bawaan 30); menghapus percakapan juga menghapus lampirannya, kecuali yang sudah disimpan. Isi file ada di `~/.arve/files`, jadi ikut `arve --backup`.

Izin yang diminta di chat juga masuk antrean persetujuan dengan `tool` = `chat.confirm` dan `task_id` terisi, jadi bisa dijawab dari `/approvals/{id}/decision` maupun `/chat/{task}/confirm`. Bila chat-nya sudah tidak menunggu (misalnya server dimulai ulang), statusnya menjadi `expired`.

Setiap permintaan yang mengubah sesuatu dicatat di log audit (nama field saja, bukan isinya).

## Chat dan streaming

```
POST /chat                     {"text": "...", "conversation_id": 12, "mode": "agent"|"ceo"}
                               → 202 {"task_id", "conversation_id", "stream": "/api/v1/chat/stream/{task_id}"}
GET  /chat/stream/{task_id}    Server-Sent Events sampai tugas selesai (header Last-Event-ID atau ?after= untuk menyambung)
GET  /chat/events/{task_id}?after=N    event yang sama dalam JSON (polling)
POST /chat/{task_id}/confirm   {"id": "<id dari approval.required>", "ok": "y"|"n"|"a"|"r"}
                               y izinkan sekali · n tolak · a izinkan + tulis file 10 menit (bila file_grant) ·
                               r izinkan + simpan aturan "tidak usah tanya" untuk rule_pattern (bila ada; selain itu sama dengan y)
GET  /conversations            daftar percakapan
POST /conversations            {"title", "mode"}
GET  /conversations/{id}           detail + active_task_id (tugas yang masih berjalan, untuk menyambung ulang stream)
GET  /conversations/{id}/messages?after=
DELETE /conversations/{id}       hapus satu percakapan
DELETE /conversations           hapus semua percakapan
GET    /topics                  topik: {conversation_id, name, note, updated_ts}, urut dibuat
POST   /topics                  {"name", "note"?, "conversation_id"?} → percakapan agent bernama (baru, atau yang sudah ada)
PATCH  /topics/{id}             {"name"?, "note"?} (nama maks 40 huruf, catatan maks 600)
DELETE /topics/{id}             lepas label topik; percakapannya tetap ada
```

Hasil tugas terjadwal dan siklus perusahaan masuk sebagai pesan `assistant` di percakapan berjudul **⏰ Hasil jadwal** (dibuat otomatis, dan dibuat lagi bila dihapus). `meta.files` berisi file yang dikirim atau ditulis tugas itu.

Setiap pesan punya catatan giliran (`owner` = `chat`) untuk streaming, batal, dan pemakaian token; `task_id` menunjuk ke situ. Tanpa `conversation_id`, percakapan baru dibuat. Saat emergency stop aktif, `POST /chat` menjawab 423.

Event SSE (`event:` + `data:` JSON, selalu berisi `task_id` dan `ts`):

| Event | Data |
|---|---|
| `task.status` | `status` |
| `assistant.delta` | `text` (teks jawaban terbaru: ganti isi balon, jangan disambung), `partial` = `true` selagi model masih menulis |
| `tool.result` | `tool`, `role`, `args`, `result` (baris pertama) |
| `agent.started` / `agent.completed` | `agent`, `report` (mode CEO) |
| `approval.required` | `id`, `what`, `rule_pattern` (pola untuk tombol Selalu izinkan, `null` bila batas keras), `hard_limit` (kategori batas keras atau `null`), `reason`, `file_grant`; jawab lewat `/chat/{task_id}/confirm` |
| `task.completed` | `text`, `conversation_id` |
| `task.failed` | `error`, `cancelled` |

Bila koneksi putus atau agent dimulai ulang, ambil status lewat `GET /tasks/{id}` dan pesan lewat `/conversations/{id}/messages`.

## Tugas latar belakang dan chat samping

Pekerjaan panjang berjalan sebagai tugas latar belakang (`owner` = `background`), satu per satu. Chat tetap bisa dipakai:

- Di chat, agent memakai tool `run_in_background` untuk pekerjaan panjang, lalu menjawab singkat. Hasil akhirnya masuk ke percakapan sebagai pesan baru dengan `meta.background = true`.
- Pesan yang datang saat agent utama sibuk (lebih dari `ARVE_SIDE_WAIT` detik, bawaan 2) dijawab **chat samping**: satu panggilan model ringan (`ARVE_MODEL_ECONOMICAL` bila diset) yang hanya melihat ringkasan status tugas, bukan log lengkapnya. Chat samping bisa mengantrekan tugas baru, mengirim arahan ke tugas yang berjalan, dan menghentikannya bila diminta. Pesan berlampiran tetap menunggu agent utama. Event dan pesannya sama seperti chat biasa (`task.completed` berisi `side: true`).
- Semua pekerjaan bersifat latar belakang: klien tidak perlu menunggu jawaban sebelum mengirim pesan berikutnya. Setiap `POST /chat` punya stream sendiri, dan beberapa stream boleh dibuka bersamaan.
- Pesan chat yang sedang dikerjakan agent utama juga tampil di daftar `background` (`kind` = `chat`) dan bisa diarahkan atau dihentikan lewat endpoint di bawah. Arahan yang datang saat langkah terakhir tetap dibaca (agent melanjutkan satu giliran lagi).
- Pesan berlampiran yang datang saat agent sibuk masuk antrean: tampil dengan `kind` = `chat`, `running` = false, stream-nya mengirim event `info` berisi "Antre…", dan bisa dihentikan sebelum dikerjakan.
- Tugas latar belakang memakai `ARVE_MODEL_STRONG` bila diset, selain itu model utama.
- Batas langkah: pesan chat dan tugas latar belakang melanjutkan sendiri setelah `ARVE_MAX_STEPS` langkah, sampai `ARVE_AUTO_CONTINUE` putaran tambahan (bawaan 2). Setiap putaran mengirim event `info` berisi "↻ Batas … langkah tercapai; lanjut otomatis (putaran n/m)". Teks "ketik 'lanjut'" baru muncul di jawaban setelah semua putaran habis.
- `ARVE_BACKGROUND=0` mematikan semuanya (perilaku lama: pesan menunggu giliran).
- Server dimulai ulang: tugas yang belum selesai ditandai gagal, kecuali tugas yang menunggu jawabanmu.

### Kartu tugas (2.17.0+)

- `GET /conversations/{id}` memuat `tasks`: kartu semua tugas latar belakang percakapan itu. `GET /background` memuat `waiting` (jumlah tugas yang menunggu jawaban atau izin).
- Isi kartu: `id`, `title`, `state` (`running`, `queued`, `waiting`, `approval`, `done`, `failed`, `cancelled`), `steps` (`[{text, state: done|now|todo}]`), `steps_done`, `steps_total`, `current`, `question` (`{text, options}`), `ask` (permintaan izin, dijawab lewat `POST /chat/{id}/confirm`), dan `summary`.
- `GET /background/{id}?after=` → kartu + `detail` (instruksi) + `messages` (obrolan tugas: `id`, `role`, `content`, `meta.files`, `ts`).
- `POST /background/{id}/message` `{"text"}`: jawaban bila tugas menunggu (status `review`), arahan bila berjalan, atau lanjutan bila sudah berakhir.
- Di percakapan utama, pesan pertanyaan bertanda `meta.ask_task` dan pesan hasil bertanda `meta.task_result`, supaya aplikasi bisa menampilkannya sebagai kartu.

```
GET  /background?conversation_id=12   pekerjaan yang belum selesai (pesan chat yang berjalan dulu, lalu tugas latar belakang,
                                       lalu pesan berlampiran yang antre)
                                       → {"items": [{"id", "title", "status", "conversation_id", "kind", "running", "steps",
                                                     "last_tool", "started_ts", "queue_position", "ask"}], "running", "enabled"}
                                       ask: null, atau permintaan izin yang menunggu (isi sama dengan event approval.required)
POST /background                      {"conversation_id": 12, "title": "...", "instruction": "..."}
                                       → 202 {"task_id", "conversation_id", "stream"} (instruksi juga disimpan sebagai pesan pengguna)
POST /background/{id}/note            {"text": "fokus ke harga"} → arahan dibaca agent sebelum langkah berikutnya
POST /background/{id}/cancel          hentikan (yang berjalan berhenti di langkah berikutnya, yang antre tidak dimulai)
```

`GET /conversations/{id}` juga berisi `background` (daftar yang sama untuk percakapan itu), `active_task_ids` (semua pesan chat yang belum selesai, untuk menyambung ulang stream-nya), dan `active_task_id` (yang terakhir; dipertahankan untuk klien lama). Aplikasi cukup memanggil `GET /conversations/{id}` tiap beberapa detik selama `background` tidak kosong, lalu mengambil pesan baru lewat `/messages?after=`.

## Notifikasi HP (2.19.0+)

```
GET    /push/config    {"enabled", "project_id", "app": {"api_key","app_id","sender_id","project_id"} | null, "devices", "openssl"}
POST   /push/devices   (Bearer)  {"token": "<token FCM>", "name": "Android"}  →  {"ok": true}
POST   /push/test      kirim notifikasi uji  →  {"sent", "failed", "error"}  (409 bila tidak terkirim)
POST   /push/setup     {"password", "code", "service_account": "<isi file>", "google_services": "<isi file>"}
DELETE /push/setup     {"password", "code"}
```

`/push/setup` meminta password panel (dan kode autentikator) lagi walau sudah login; salah password dijawab 403, bukan 401, supaya sesi tidak dianggap berakhir. Kunci service account hanya bisa ditulis. `app` berisi setelan aplikasi Android dari `google-services.json` (bukan rahasia). Perangkat terikat ke token login-nya: dicabut atau kedaluwarsa berarti tidak dikirimi lagi.

## Aturan izin tetap

Aturan "jangan pernah" (`never`), "tanya dulu" (`ask`), atau "tidak usah tanya" (`allow`) per jenis tindakan. Pola glob dicocokkan dengan kunci tindakan:

- tool koneksi/MCP: `koneksi:tool`, mis. `github:create_branch`, `github:*`
- perintah shell: `shell:<perintah>`, mis. `shell:npm test` (tanpa `*` juga cocok dengan argumen di belakangnya)
- tool bawaan: nama tool, mis. `write_file`

Bila beberapa aturan cocok, yang paling ketat menang (never > ask > allow). Pola yang sama menggantikan aturan lama. Pola terlalu luas (`*`, `shell:*`) ditolak. Batas keras (hapus data, uang, keamanan akun, plus `git push`, sudo, di luar home agent, `ARVE_ASK_PATHS`) selalu ditanya walau ada aturan `allow`; `never` tetap memblokirnya.

```
GET    /rules                 → {"items": [{"id", "action", "pattern", "note", "source", "created"}], "hard_limits", "labels", "free_mode"}
POST   /rules                 {"action": "never"|"ask"|"allow", "pattern": "github:create_branch", "note": ""}
                              → 201 aturan (+ "warning" bila pola allow termasuk batas keras)
PATCH  /rules/{id}            {"action", "note"}
DELETE /rules/{id}
POST   /rules/check           {"key": "github:delete_repository", "args": "{...}"} → {"decision", "rule", "hard_limit"}
```

**Mode bebas:** semua tindakan "ubah" dijalankan tanpa bertanya sampai waktunya habis atau dimatikan. Batas keras, `ask`, dan `never` tetap berlaku. Berlaku di chat, tugas latar belakang, dan sub-agent yang dijalankan dari chat; tidak berlaku untuk jadwal dan mode perusahaan. Status juga ada di `GET /rules`, `GET /dashboard/summary`, dan `GET /conversations/{id}` sebagai `free_mode`.

```
GET    /rules/free-mode       → {"on": true|false, "until": unix|null, "since": unix}
POST   /rules/free-mode       {"minutes": 10|60|null}   (null = sampai dimatikan, 1–1440 menit)
DELETE /rules/free-mode       → {"on": false}
```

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

## Router combo

Dipakai halaman Router di dashboard dan aplikasi. Server lama menjawab 404 `rute tidak ada`.

| Rute | Isi |
|---|---|
| `GET /api/v1/router` | `providers` (nama, `ready`, `keys`, `login`, `login_command`, `env`, `web_key`), `combos`, `active`, `router`, `external` |
| `GET /api/v1/router/models?provider=groq` | `models`, `error` |
| `POST /api/v1/router/combo` | `{"action":"save","name":"kerja","members":["groq:llama","deepseek"]}` · `use` · `delete` |
| `POST /api/v1/router/test` | `{"model":"groq:llama"}` → `ok`, `info` (satu pesan sangat pendek ke penyedia itu) |
| `POST /api/v1/router/key` | `{"key":"GROQ_API_KEY_2","value":"…"}`: hanya key penyedia; langsung berlaku |
| `POST /api/v1/router/apikey` | `{"action":"add","name":"cursor","daily_tokens":200000}` → `key` (sekali saja) · `revoke` |

API key penyedia tidak pernah dikembalikan.
