# Laporan Audit Keamanan — ARVE AGENT

- **Versi yang diaudit:** 1.3.1 (commit `2ae4f27`)
- **Versi hasil perbaikan:** 1.4.0, ditambah 1.4.1 (review lanjutan: installer & race)
- **Metode:**
  - Pemeriksaan kode baris demi baris pada `arve_agent.py`, `install.sh`, dan unit systemd.
  - Pemeriksaan statis (nama tak terdefinisi, kecocokan skema tool).
  - Proof-of-concept (PoC) untuk setiap temuan berat.
  - Tes regresi otomatis.
- **Bukan:** penetration test eksternal atau audit pihak ketiga.

## Ringkasan

| Severity | Jumlah | Status di 1.4.0 |
|---|---|---|
| Critical | 2 | diperbaiki |
| High | 6 | diperbaiki |
| Medium | 7 | diperbaiki |
| Low | 4 | 3 diperbaiki, 1 diterima (didokumentasikan) |

---

## Critical

### C1. Agent bisa mengubah "pusat kendalinya" sendiri → semua approval bisa dilewati
Kalau folder kerja berisi `~/.arve` (misalnya agent dijalankan dari home), tool tulis bisa mengubah data kendali agent:
- `jobs.json`, sehingga bisa membuat tugas terjadwal dengan izin aksi.
- `company/settings.json`, sehingga bisa menambah `run_shell` ke `auto_allow`.
- `AGENTS.md`, `memory.md`, dan file divisi.

Pada instalasi user biasa, agent juga bisa menimpa program `arve_agent.py` miliknya sendiri. Di mode perusahaan, `write_file` termasuk `auto_allow`, jadi hal ini bisa terjadi **tanpa persetujuan**.

- **PoC:** `_path(".arve/jobs.json", write=True)` diterima ketika folder kerja = home.
- **Perbaikan:** satu validator path untuk semua operasi. Data agent (`~/.arve`) dan folder program selalu diblokir untuk baca maupun tulis lewat tool. Folder `.git/` juga diblokir untuk ditulis, karena hook git bisa berisi kode.

### C2. Perintah "aman" bisa menulis di luar workspace
Daftar `safe_shell` (dijalankan tanpa izin di mode perusahaan) mencocokkan awalan teks.

- **PoC:** `git diff --output=../arve-agent/arve_agent.py` lolos pengecekan dan menulis file di luar workspace. Ini sudah dicoba manual: file `poc.txt` tertulis di luar folder kerja.
- **Varian lain:**
  - `git -c core.sshCommand=…` dan alias git `!cmd` bisa menjalankan perintah apa pun.
  - Hook di `.git/hooks` yang ditulis agent ikut tereksekusi saat `git commit`.
  - `pytest` menjalankan `conftest.py` tulisan agent.
- **Perbaikan:**
  - Shell tanpa `shell=True`. Perintah dipecah menjadi argumen, ada allowlist program, dan operator shell (`; | & > <` serta substitusi) ditolak.
  - Semua argumen yang berupa path divalidasi. `git -c`, `--upload-pack`, dan sejenisnya diblokir.
  - Ada batas waktu, ukuran output, CPU, dan ukuran file.
  - **Shell tanpa izin hanya diizinkan bila sandbox bubblewrap aktif.** Di dalam sandbox, hanya folder kerja yang bisa ditulis, dan `/home`, `/root`, `/var/www`, serta `/srv` tidak terlihat. Tanpa sandbox, **setiap** perintah shell wajib disetujui.

## High

### H1. Baca file tidak dibatasi ke workspace
Sebelumnya, pembatasan baca hanya berupa daftar nama file rahasia. File lain di server tetap bisa dibaca, termasuk konfigurasi proyek produksi.

- **PoC:** `read_file("/…/var/www/projects/arvepos/config.php")` berhasil.
- **Perbaikan:**
  - Baca dan tulis memakai validator yang sama: harus di dalam workspace yang diizinkan, yaitu folder kerja plus `ARVE_WORKSPACES`.
  - Symlink di-resolve dulu, sehingga symlink yang mengarah keluar ditolak.
  - `/etc`, `/root`, `/var/www`, `/srv`, `/var/lib`, `/usr`, `/boot`, `/proc`, `/sys`, dan `/opt` selalu ditolak.

### H2. Shell dijalankan dengan `shell=True` tanpa batas sumber daya
- **Perbaikan:** lihat C2. Ditambah `RLIMIT_CPU`, `RLIMIT_FSIZE`, dan `RLIMIT_CORE`, process group yang dibunuh saat timeout, serta output dibatasi.

### H3. Auto-approve global
`/yes`, tombol "♾ Selalu", flag `-y`, dan toggle "Auto-setuju" di panel mematikan **semua** persetujuan, termasuk shell dan posting MCP, tanpa batas waktu.

- **Perbaikan:**
  - Auto-approve global dihapus.
  - Penggantinya izin sementara: **hanya untuk tool file, hanya di folder kerja yang sama, dan berlaku 10 menit**.
  - Shell, integrasi MCP yang menulis, Claude CLI, jadwal, dan skill selalu minta izin per aksi.

### H4. Tugas terjadwal dengan `allow_actions` menyetujui semuanya
Termasuk posting ke media sosial lewat MCP, membuat tugas baru, dan menyimpan skill.

- **Perbaikan:**
  - Izin per tugas yang granular: `write` (tulis file di workspace) dan `shell` (hanya bila sandbox aktif).
  - Aksi lain, termasuk MCP yang menulis, masuk antrean persetujuan.
  - Tugas tidak bisa membuat, menghapus, atau mengubah tugas lain maupun skill.
  - Maksimal 20 tugas aktif.

### H5. `readOnlyHint` dari server MCP dipercaya mentah
Server MCP pihak luar bisa menandai tool penulis (misalnya `create_post`) sebagai "read-only", sehingga tool itu lolos tanpa izin.

- **Perbaikan:**
  - Tool hanya dianggap read-only kalau server menandainya read-only **dan** namanya berpola baca (`get_`, `list_`, `search` …), atau terdaftar di `readonly_tools` milik pemilik.
  - Deskripsi dan instruksi dari server ditandai sebagai teks tidak tepercaya.

### H6. Service systemd belum melindungi layanan produksi
Dengan `ProtectSystem=full`, agent masih bisa menulis ke semua lokasi yang bisa ditulis user-nya, dan tidak ada batas RAM/CPU, sehingga bisa mengganggu ARVEPoS, Lirasa, 9Router, dan WA Gateway.

- **Perbaikan:**
  - `ProtectSystem=strict` dengan `ReadWritePaths` hanya home user agent.
  - `InaccessiblePaths` untuk `/var/www`, `/srv`, dan `/root`.
  - `MemoryMax` 1G, `CPUQuota` 100%, `TasksMax` 128.
  - Prioritas rendah (`Nice=10`, `IOSchedulingClass=idle`), sehingga produksi selalu didahulukan.

## Medium

| # | Temuan | Perbaikan |
|---|---|---|
| M1 | Antrean persetujuan tidak kedaluwarsa, sehingga aksi lama bisa disetujui berhari-hari kemudian | Kedaluwarsa 24 jam (`ARVE_APPROVAL_TTL_HOURS`) |
| M2 | `delete_task` tanpa izin; `remember` tanpa batas, sehingga memori bisa diracuni prompt injection | `delete_task` wajib izin; catatan memori maks. 300 karakter dan ditandai sebagai data, bukan perintah |
| M3 | Panel belum memeriksa header `Host` (DNS rebinding) dan cookie belum `Secure` di HTTPS | Allowlist Host (`localhost`, `127.0.0.1`, `ARVE_PANEL_HOSTNAMES`); `Secure` otomatis bila HTTPS/`X-Forwarded-Proto: https` |
| M4 | `workdir` divisi dan `cwd` tugas bisa menunjuk ke direktori produksi | Harus berada di workspace yang diizinkan; kalau tidak, dipakai `workspace/divisi/<nama>` |
| M5 | CEO punya semua tool, dan semua divisi berbagi satu workspace | Izin tool per divisi (`tools:`); CEO hanya baca, web, memori, dan delegasi; workspace terpisah per divisi |
| M6 | Deskripsi tool MCP disuntikkan ke prompt tanpa label | Diberi label "tidak tepercaya" |
| M7 | Approval tidak menampilkan folder kerja dan dampaknya | Pesan izin memuat aksi, folder, status sandbox, jaringan, dan tingkat risiko |

## Low

| # | Temuan | Status |
|---|---|---|
| L1 | Pembersih env menghapus `GIT_CONFIG_KEY_*` tapi tidak `GIT_CONFIG_COUNT`, sehingga git rusak di lingkungan tertentu | diperbaiki (semua `GIT_CONFIG_*` dibuang bersamaan) |
| L2 | `/role <nama> <kunci> <nilai>` bisa menyisipkan baris baru ke frontmatter (hanya pemilik) | diperbaiki (baris baru ditolak) |
| L3 | Tidak ada batas jumlah tugas terjadwal | diperbaiki (maks. 20 aktif) |
| L4 | `fetch_url`: celah TOCTOU DNS rebinding antara pengecekan IP dan koneksi | **diterima**, karena risikonya kecil setelah H6 dan sandbox. Didokumentasikan di SECURITY.md. Sudah tertutup bila halaman dibaca lewat `arve-router` 0.2.0 |

## Review lanjutan (1.4.1) — installer & race

| ID | Severity | Temuan | Status |
|---|---|---|---|
| R1 | High | Installer (root) menjalankan `chown -R` pada WORK_DIR/CONF_DIR tanpa validasi. `~/.arve/workdir` berisi `/` atau `/var/www` membuat `arve update` mengubah pemilik seluruh sistem/proyek produksi. | diperbaiki |
| R2 | High | Installer (root) menulis, `chmod`, dan membaca file di `~/.arve` (milik agent) sambil mengikuti symlink (`set_env`, `chmod 600 .env`, `workdir`, salin `.env.example`). Symlink yang ditanam agent → root menulis file sistem → eskalasi hak akses. | diperbaiki: semua operasi sebagai user agent, symlink ditolak |
| R3 | Medium | `ARVE_USER` dengan home di luar `/home` (mis. `/var/www`) menyebabkan `chown -R` di sana. | diperbaiki: home divalidasi |
| R4 | Medium | `ARVE_APP_DIR` di bawah home agent → root menjalankan kode yang bisa ditulis agent. | diperbaiki: ditolak saat root |
| R5 | Medium | Symlink race (TOCTOU) antara `check_path` dan open/write pada tool file. | diperbaiki untuk tool file (openat + O_NOFOLLOW), diuji; shell bergantung pada sandbox |
| R6 | Medium | Sandbox tidak menyembunyikan data agent bila HOME agent di luar `/home`. | diperbaiki: home user & data agent selalu disembunyikan |
| R7 | Low | Tool MCP bernama pola baca tetapi berisi kata kerja tulis (`list_and_delete_all`) dianggap read-only bila server menandainya. | diperbaiki: kata kerja tulis membatalkan status read-only |
| R8 | Low | File JSON status yang rusak (crash saat menulis versi lama) diabaikan lalu bisa tertimpa. | diperbaiki: salinan dikarantina (`*.rusak-<waktu>`) |
| R10 | Medium | Nilai `ARVE_MEMORY_MAX` dll. dari `.env` milik agent ditulis root ke unit systemd tanpa validasi; `\` di akhir nilai menggabungkan baris berikutnya. | diperbaiki: format divalidasi |
| R9 | Low | Batas sumber daya terlalu longgar untuk VPS 2,2 GiB bersama produksi (1G/100%/128). | disetel ulang: 384M/640M/swap 256M/50%/64, OOMScoreAdjust 500; batas per proses anak |

## Di luar cakupan / risiko yang diterima
- **Instalasi `curl | bash`:** mempercayai repo GitHub pemilik. Dokumentasi menyarankan memeriksa script sebelum menjalankannya.
- **Tanpa sandbox:** kalau bubblewrap tidak tersedia, keamanan shell bergantung pada persetujuan manusia per perintah dan pembatasan systemd. `arve --doctor` akan memperingatkan.
- **Prompt injection dari web:** konten web bisa mencoba memengaruhi agent. Mitigasinya adalah semua aksi berisiko melewati approval dan sandbox. Risiko ini tidak bisa dihilangkan sepenuhnya.

## Hasil pengujian & penilaian kesiapan
Lihat `CHANGELOG.md` (1.4.0 dan 1.4.1) untuk hasil tes, tes yang tidak dijalankan, dan pengukuran sumber daya. Status 1.4.1: **siap untuk uji staging**, belum dinyatakan siap produksi sebelum diuji di VPS sungguhan dengan persetujuan pemilik.

---

# Audit terhadap spesifikasi (Fase 0, v1.16.0)

Pemeriksaan kode `main` (v1.16.0) terhadap `ARVE_AGENT_SPEC.md`. Cakupan saat ini pribadi: multi-user, RBAC, PostgreSQL, Firebase, Customer Service dan Fase 7 tidak dikerjakan dulu. Tidak ada perubahan kode di langkah ini.

## Baseline

| Hal | Nilai |
|---|---|
| Versi | 1.16.0 |
| Entry point | `arve_agent.py` (satu file, 5.283 baris, 223 fungsi/kelas tingkat atas), perintah `arve` |
| Dependensi | hanya stdlib Python, didukung 3.9 sampai 3.13 |
| Penyimpanan | file JSON di `~/.arve`: `settings.json`, `mcp.json`, `board.json`, `approvals.json`, `usage.json`, `jobs.json`, `state.json`, `update.json` |
| Tes | 224 tes, lulus (6 dilewati), 89 detik di Python 3.13 |
| `arve --version` | 0,12 detik, RSS maks 38 MB |
| Panel + daemon diam | RSS 39 MB, 2 thread, CPU < 1% setelah 16 detik |
| Instalasi | `install.sh` menyalin satu file `arve_agent.py` ke `$APP_DIR` |

## Yang sudah ada dan yang belum

| Bagian spesifikasi | Kondisi sekarang | Celah |
|---|---|---|
| Chat + tools (file, shell, web, MCP, skills) | ada, dengan sandbox bubblewrap dan persetujuan per aksi | - |
| Telegram, CLI, daemon, jadwal (cron) | ada | - |
| Admin panel | ada, HTML tertanam, API `/api/*` tanpa versi, login password | belum `/api/v1`, belum SSE/streaming |
| Papan tugas | ada: `todo`, `doing`, `review`, `done`, `blocked` | belum siklus `PENDING → PLANNING → RUNNING → REVIEW → COMPLETED` + `APPROVAL_REQUIRED/FAILED/CANCELLED`, belum event per tugas |
| Persetujuan | antrean `pending` dengan argumen persis | belum terikat hash payload, belum kedaluwarsa |
| Perusahaan (CEO + divisi) | ada: profil, peran, jalankan, jadwal | belum dipetakan ke tabel `agents`, belum workflow tersimpan |
| Pemakaian token | batas harian `ARVE_DAILY_TOKENS` | belum per tugas/model, belum batas bulanan, belum tabel `usage_records` |
| Log audit | log teks di `~/.arve/logs` | belum `audit_logs` terstruktur |
| Model routing | satu provider/model aktif | belum routing per jenis tugas, belum adapter `generate/stream/health_check` |
| Emergency stop | belum ada | perlu satu saklar yang menghentikan semua tugas dan jadwal |
| Laporan ARVEPoS | belum ada | koneksi baca-saja (Fase berikutnya) |
| Webhook | belum ada | - |
| Konfigurasi per instance (26.6) | env + `~/.arve`, tidak ada domain tertanam | tetap dijaga saat refaktor |

## Utang teknis

- Satu file 5.283 baris: sulit ditinjau dan diuji per bagian.
- JSON ditulis ulang utuh setiap perubahan. Aman untuk data kecil, tetapi tidak ada query, riwayat, atau transaksi.
- API tanpa versi, sehingga aplikasi Flutter nanti akan bergantung pada bentuk yang bisa berubah.
- Pemakaian token tidak tercatat per tugas, jadi biaya per pekerjaan tidak terlihat.
- Status tugas tidak punya riwayat (siapa mengubah, kapan, kenapa).

## Rencana Fase 1 (fondasi backend)

Prinsip: tanpa rewrite total, tanpa FastAPI, tetap stdlib, fitur lama tetap jalan. Satu PR per langkah yang bisa diuji.

1. **Pecah modul.** Paket `arve/` (mis. `tools.py`, `shell.py`, `web.py`, `mcp.py`, `llm.py`, `agent.py`, `company.py`, `telegram.py`, `panel.py`, `store.py`). `arve_agent.py` tetap jadi entry point tipis yang mengekspor nama lama, supaya tes dan perintah `arve` tidak berubah. `install.sh` ikut menyalin folder paket.
2. **SQLite (`sqlite3` stdlib).** File `~/.arve/arve.db`, mode WAL, tabel: `schema_version`, `conversations`, `messages`, `tasks`, `task_events`, `approvals`, `usage_records`, `audit_logs`, `settings`. Saat pertama jalan, data JSON lama dipindah sekali; file JSON lama disimpan sebagai cadangan, tidak dihapus.
3. **Siklus status tugas.** Status baru sesuai spesifikasi; status lama dipetakan (`todo → PENDING`, `doing → RUNNING`, `review → REVIEW`, `done → COMPLETED`, `blocked → APPROVAL_REQUIRED`/`FAILED`). Setiap perubahan menulis `task_events`.
4. **Pemakaian dan audit.** Setiap panggilan LLM menulis `usage_records` (tugas, model, token masuk/keluar). Aksi penting (persetujuan, perubahan setelan, restart) menulis `audit_logs`. Batas harian lama tetap berlaku, dihitung dari tabel.
5. **`/api/v1`.** Rute baru berdampingan dengan `/api/*` lama (yang tetap jalan sampai panel pindah): `health`, `dashboard`, `tasks` (+ events), `approvals`, `usage`, `settings`, `conversations`. Login dan pembatasan host tetap sama.

Setelah Fase 1: laporan ARVEPoS baca-saja, mesin agent (routing model, batas bulanan, emergency stop, persetujuan terikat hash), dashboard, pengerasan, lalu Flutter.

### Catatan pelaksanaan Fase 1

- Urutan dikerjakan: SQLite dulu (#2), lalu siklus status + log audit (#3), `/api/v1` (#4), baru pemecahan file.
- Pemecahan modul dibatasi pada teks statis (panel, skill bawaan, templat perusahaan) dan lapisan database `arve/db.py`. Fungsi agent memakai status global bersama (`ROOT`, `UI`, `AUTO_YES`, `CURRENT_ROLE`) yang diubah dengan `global` dan ditiru oleh tes, jadi memindahkannya ke modul lain akan memecah perilaku tanpa manfaat langsung. Modul baru (laporan bisnis, routing model, dsb.) ditulis di `arve/` sejak awal.

## Pengerasan (Fase 6, versi pribadi)

Tinjauan keamanan terhadap spesifikasi bagian 17:

| Butir | Keadaan |
|---|---|
| Password | Bisa disimpan sebagai hash PBKDF2-SHA256 (`arve hash-password`); `.env` lama dengan password biasa tetap jalan. Argon2/bcrypt tidak ada di stdlib. |
| Sesi & token | Cookie panel 12 jam; token Bearer 30 hari, hanya hash yang disimpan, bisa dicabut. |
| Login | 8 kali gagal per IP → kunci 15 menit, dicatat di audit dan dikirim ke pemilik sebagai kejadian keamanan. |
| Persetujuan | Terikat hash isi aksi (alat + argumen + folder). Bila isinya berubah setelah diminta, aksi ditolak otomatis dan dicatat. |
| Rahasia | Tidak pernah ditulis ke log audit (hanya nama field); `/api/v1/settings` hanya mengembalikan setelan yang boleh diubah, tanpa key. |
| Emergency stop | Ada (Telegram, terminal, dashboard, API), bertahan setelah restart. |
| CSRF / host | Cookie + header `X-Arve`, pemeriksaan Host (DNS rebinding), CSP ketat di panel dan dashboard. |
| Belum (cakupan pribadi) | RBAC, multi-user, enkripsi rahasia saat disimpan (rahasia ada di `.env` izin 600 milik user agent). |

Operasional:
- `arve rollback` mengembalikan kode ke versi sebelum update terakhir. Sebelum skema database dinaikkan, salinan `arve.db.sebelum-vN` dibuat otomatis, jadi versi lama tetap bisa dibuka.
- Backup dan restore diuji di CI (job `installer`), begitu juga rollback.
- Pemantauan: `GET /api/v1/system` (memori, thread, ukuran database, disk, beban CPU) dan kartu Server di dashboard. `GET /api/v1/health` untuk pemantau luar.

Ukuran kinerja setelah Fase 1–6 (mesin uji, Python 3.13):
- `arve --version`: 0,14 detik (baseline 0,12).
- Panel + API siaga: 44 MB RSS, 2 thread (baseline 39 MB).
- 200 permintaan `/api/v1/dashboard/summary` dengan 10 koneksi paralel: 1,3 detik total, p50 25 ms, p95 117 ms.
