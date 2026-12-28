# Keamanan ARVE AGENT

Dokumen ini menjelaskan batas keamanan yang **dijamin oleh kode** dan diuji otomatis (`tests/test_security.py`). Laporan temuan lengkap ada di [AUDIT.md](AUDIT.md).

> Celah keamanan jangan dilaporkan lewat Issues publik. Hubungi pemelihara repo secara langsung.

## 1. Prinsip
1. **Least privilege.** Agent berjalan sebagai user Linux khusus (`arve`), bukan root, dan hanya bisa menulis di home-nya sendiri (`ProtectSystem=strict`).
2. **Satu gerbang file.** Semua tool file dan semua argumen shell yang berupa path melewati `check_path()`.
3. **Tidak ada auto-approve global.** Setiap aksi berisiko disetujui satu per satu.
4. **Teks dari luar adalah data, bukan perintah.** Ini berlaku untuk web, deskripsi tool MCP, petunjuk server MCP, dan memori.
5. **Produksi didahulukan.** Agent diberi batas RAM/CPU dan prioritas rendah, dan direktori produksi tidak terlihat olehnya.

**API untuk aplikasi luar** (`/v1`, mati secara bawaan): https lewat reverse proxy sendiri, key acak per aplikasi (hanya hash yang disimpan), batas harian, hanya nama combo, dan hanya penyedia ber-API key (login ChatGPT dan Google tidak dipakai). `arve-router` hanya mendengarkan `127.0.0.1` dan butuh `ARVE_ROUTER_KEY`.

## 2. Akses file (`check_path`)
| Aturan | Keterangan |
|---|---|
| Workspace | Folder kerja utama, ditambah `ARVE_WORKSPACES` (baca+tulis) dan `ARVE_WORKSPACES_RO` (baca-saja), dipisah `:` |
| Folder tambahan di luar home | Opt-in per folder. Ditolak: direktori sistem (`/etc`, `/usr`, `/root`, `/run`, `/var/lib` …) dan folder terlalu luas (`/`, `/var/www`, `/srv`, `/home`, `/opt`). Tulis/edit/shell di sana **selalu** ditanya manusia (izin 10 menit, jadwal, dan mode perusahaan tidak berlaku); perintah otomatis melihatnya baca-saja di sandbox. Systemd hanya mem-bind folder itu (`TemporaryFileSystem` + `BindPaths`); unit ditulis root, jadi path divalidasi ketat (kanonik, ada, tanpa symlink/spasi) |
| Symlink | Di-resolve dulu; symlink yang keluar dari workspace ditolak. `list_files` dan `grep` melewatinya diam-diam |
| Selalu diblokir | `~/.arve` (data & izin agent), folder program, `/etc`, `/root`, `/usr`, `/var/lib`, `/boot`, `/proc`, `/sys`, `/dev`, `/bin`, `/lib`, `/snap`, `/run`. `/var/www`, `/srv`, `/opt` diblokir kecuali sub-folder yang didaftarkan eksplisit |
| Akses penuh (`ARVE_FULL_ACCESS=1`, opt-in) | Seluruh sistem file dengan izin OS user agent. Selalu diblokir: `/root`, `/proc`, `/sys`, `/dev`, `/boot`, `/run`, data agent, folder program, file rahasia; menulis ke `/etc`, `/usr`, `/var/lib` dll. Mati otomatis bila agent berjalan sebagai root. Unit: `ProtectSystem=full`, `InaccessiblePaths=/root`, `NoNewPrivileges` (tanpa sudo). Aksi di luar folder kerja selalu ditanya manusia |
| File rahasia | `.env*` (kecuali `.env.example`), `*.pem`, `*.key`, `id_rsa*`, `authorized_keys`, `.netrc`, `.git-credentials`, `.npmrc`, `.pypirc`, `~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.docker`, `~/.kube`, `~/.claude` |
| `.git/` | Boleh dibaca, **tidak boleh ditulis** (hook git = kode) |

## 3. Izin setiap tool
| Tool | Kelompok | Interaktif (Telegram/terminal/panel) | Tugas terjadwal | Mode perusahaan (otomatis) |
|---|---|---|---|---|
| `read_file`, `list_files`, `grep` | read | tanpa izin (tetap lewat `check_path`) | ✓ | ✓ |
| `write_file`, `edit_file`, `multi_edit` | write | **izin per aksi**; bisa "📁 File 10 mnt" | hanya jika tugas punya izin `write` | ✓ di workspace divisi (bila di `auto_allow`) |
| `run_shell` | shell | **izin per aksi, selalu** (izin 10 menit tidak berlaku) | hanya jika izin `shell` **dan** sandbox aktif | hanya perintah daftar aman **di dalam sandbox**; lainnya → antrean |
| `claude_code` | claude | **izin per aksi, selalu**; tool hanya muncul bila pengguna menyebut "claude" atau memakai `/claude` | tidak tersedia | divisi dengan `tools: claude`, lewat antrean persetujuan |
| `web_search` | web | tanpa izin | ✓ | ✓ |
| `fetch_url` | web | tanpa izin untuk alamat yang sudah dikenal (pesan pemilik, hasil pencarian, tautan di halaman yang dibuka, `AGENTS.md`, skill global) dan situs yang pernah diizinkan; **alamat susunan agent ditanya**. Alamat internal diblokir | alamat baru → antrean | alamat baru → antrean |
| `remember` | memory | tanpa izin (maks. 300 karakter, 60 catatan, ditandai sebagai data) | ✓ | ✓ |
| `schedule_task` | — | **izin per aksi** (izin tugas ditampilkan) | tidak tersedia | tidak tersedia untuk divisi; CEO tidak punya |
| `delete_task` | — | **izin per aksi** | tidak tersedia | tidak tersedia |
| `save_skill` | — | **izin per aksi** | tidak tersedia | tidak tersedia |
| `use_integration`, `server__tool` (MCP) | mcp | tool baca: tanpa izin; tool lain: **izin per aksi** | tool lain → antrean | tool lain → antrean |
| `delegate` | — | hanya CEO | — | hanya CEO |

**Kapan tool MCP dianggap "baca"?** Bila tercantum di `readonly_tools` milikmu (di `mcp.json`) atau di daftar bawaan Buffer/Composio, **atau** bila server menandainya `readOnlyHint` **dan** namanya berpola baca (`get_`, `list_`, `search` …). Penanda dari server tidak dipercaya kalau berdiri sendiri.

## 4. Shell
- **Tanpa `shell=True`.** Perintah dipecah dengan `shlex` menjadi argumen.
- **Operator shell ditolak:** `; | & < >`, backtick, `$(…)`, `${…}`, dan baris baru.
- **Allowlist program:** git, python/python3/pytest/pip, node/npm/npx/pnpm/yarn/bun, go, cargo, php/composer, flutter/dart, make, ls/cat/head/tail/wc/diff/sort/uniq, mkdir/touch/cp/mv/rm, ruff/mypy/black/eslint/tsc/prettier, jq, tar/zip/unzip. Tambah lewat `ARVE_SHELL_ALLOW=prog1,prog2`. Path program (`/bin/x`, `./x`) ditolak.
- **`ps` yang menampilkan environment proses ditolak** (`ps eww`, `-o environ`, dan bentuk lain yang jatuh ke gaya BSD). Proses agent juga ditandai tidak bisa diintip (`PR_SET_DUMPABLE=0`), jadi `/proc/<pid>/environ`-nya tidak terbaca user yang sama.
- **Opsi git berbahaya ditolak:** `-c`, `--config-env`, `--exec-path`, `--upload-pack`, `--receive-pack`, `--output`, `--git-dir`, `--work-tree`, `--ext-diff`, `--textconv`, dan sejenisnya.
- **Argumen path** (absolut, `~`, `..`, atau file yang ada) divalidasi dengan `check_path`.
- **Batas:** timeout (maks. 30 menit, process group dibunuh), `RLIMIT_CPU`, `RLIMIT_FSIZE` 512 MB, tanpa core dump, output maks. 200 KB.
- **Lingkungan:** semua variabel berisi KEY, TOKEN, SECRET, PASSWORD, COOKIE, SESSION, serta `ARVE_*`, `TELEGRAM_*`, dan `GIT_CONFIG_*` dibuang.
- **Sandbox bubblewrap** (aktif otomatis bila `bwrap` terpasang; matikan dengan `ARVE_SANDBOX=off`):
  - Seluruh sistem read-only, dan hanya folder kerja yang bisa ditulis.
  - `/home`, `/root`, `/var/www`, `/srv`, `/mnt`, dan `/media` diganti folder kosong.
  - PID, IPC, dan UTS terpisah.
  - **Jaringan dimatikan**, kecuali untuk perintah yang memang butuh: `git clone/fetch/pull/push`, `npm/pnpm/yarn/bun install`, `pip install`, `composer install/require`, `go get/mod`, `cargo fetch/build`, dan `flutter pub`.

## 5. Approval
- **Isi permintaan:** aksi, argumen, folder kerja, status sandbox, jaringan, dan timeout.
- **Masa berlaku jawaban:** Telegram 10 menit dan panel 15 menit. Tanpa jawaban berarti ditolak.
- **"📁 File 10 mnt", `/yes`, dan `-y`:** hanya berlaku untuk `write_file`, `edit_file`, dan `multi_edit`, hanya di folder kerja yang sama, dan hanya 10 menit (`-y`: selama proses berjalan).
- **Antrean persetujuan** (mode otomatis):
  - Berisi argumen persis yang akan dijalankan.
  - Kedaluwarsa setelah 24 jam (`ARVE_APPROVAL_TTL_HOURS`).
  - Hanya bisa diputuskan sekali.
  - Dijalankan di folder yang tervalidasi ulang.

- **Aturan tetap** (`~/.arve/rules.json`, izin 600): `never` menolak tanpa bertanya (juga tool baca), `ask` selalu bertanya (juga tool baca), `allow` melewati pertanyaan hanya di sesi pemilik dan tugas latar belakang, tidak untuk jadwal, perusahaan, atau sub-agent. Yang paling ketat menang. Agent hanya bisa menambah `never`/`ask` sendiri; `allow` dan menghapus aturan selalu ditanya (batas keras), dan tool aturan tidak tersedia untuk jadwal dan divisi.
- **Batas keras** (`arve/rules.py`): hapus data, uang, dan keamanan akun (dicocokkan dari nama tool, perintah shell, dan argumen koneksi seperti `visibility: public`) selalu ditanya, termasuk di mode `all`, dengan aturan `allow`, dan dengan izin otomatis tugas terjadwal/perusahaan. Tidak ada setelan untuk mematikannya.
- **Mode bebas** (`~/.arve/free_mode.json`, izin 600): selama aktif (10 menit, 1 jam, atau sampai dimatikan), tindakan "ubah" dijalankan tanpa bertanya dan dicatat di audit log sebagai "mode bebas". Batas keras, aturan `ask`, dan `never` tetap berlaku. Berlaku di chat, tugas latar belakang, dan sub-agent yang dijalankan dari chat; tidak berlaku untuk jadwal dan mode perusahaan.

## 6. Tugas terjadwal
- **Izin default:** baca-saja. Izin per tugas yang tersedia: `write` dan `shell` (shell butuh sandbox). Pemberian izin ditampilkan dan harus disetujui saat tugas dibuat.
- **Di luar izin:** aksi masuk antrean persetujuan. Tugas tidak bisa membuat/menghapus tugas, menyimpan skill, mendelegasikan, atau memakai Claude CLI.
- **Batas dan log:** maksimal 20 tugas aktif dan dijalankan satu per satu. Log `~/.arve/logs/job-N.log` mencatat waktu, izin, tool yang dipakai, antrean, dan hasil/error.

## 7. Mode perusahaan
- **Default:** mati (`ARVE_COMPANY=0`).
- **Workspace:** setiap divisi bekerja di `workspace/divisi/<nama>`. `workdir:` hanya dipakai bila berada di workspace yang diizinkan.
- **Tool per divisi:** `tools:` berisi kelompok `read`, `write`, `shell`, `web`, `memory`, `mcp`, `claude`, `image`. Bisa diubah dengan centang di dashboard/aplikasi atau `/role <nama> tools …`. Nama kelompok yang tidak dikenal ditolak. Defaultnya:

  | Divisi | Kelompok tool |
  |---|---|
  | CEO | read, web, memory, mcp (+ delegasi, papan tugas). **Tanpa tulis/shell/Claude Code**, dikunci kode (`ROLE_LOCKED_GROUPS`): tidak bisa dicentang, ditolak `/role`, dan diabaikan bila ditulis manual di file |
  | Riset | read, web, write, memory |
  | Marketing | read, web, write, mcp, image, memory |
  | Sosmed & Iklan | read, web, write, mcp, image, shell, memory |
  | Coding | read, write, shell, web, claude, memory, mcp |

  `mcp` = koneksi (GitHub, Buffer, server MCP lain). Aksi koneksi yang mengubah sesuatu tetap masuk antrean persetujuan; batas keras tidak berubah.

- **`auto_allow`:** tidak bisa berisi `run_shell`, `claude_code`, `schedule_task`, `delete_task`, `save_skill`, atau `delegate`. Kalau dicantumkan, akan diabaikan.

## 8. Admin panel
- **Akses:** default hanya `127.0.0.1:8090`. Login wajib. Password baru minimal 16 karakter dan disimpan sebagai hash PBKDF2; password teks biasa di `.env` otomatis diganti hash saat mulai.
- **Kode autentikator** (TOTP, `arve 2fa on`): berlaku untuk panel dan API. Satu kode sekali pakai. 10 kode salah dengan password yang benar mengunci pemeriksaan kode 15 menit dan memberi tahu pemilik.
- **Setelan dari web memakai daftar izin.** Persetujuan, sandbox, folder, password, Telegram, dan alamat (`*_URL`, karena API key ikut terkirim ke sana) hanya lewat SSH. `ARVE_APPROVAL` dari web hanya bisa diperketat.
- **Sesi:** cookie `HttpOnly; SameSite=Strict`, ditambah `Secure` di HTTPS (`ARVE_PANEL_HTTPS=1` atau `X-Forwarded-Proto: https`). Sesi 12 jam, dan logout langsung menghapus sesi. Mengganti password panel atau kode autentikator mencabut semua token perangkat.
- **Proteksi:**
  - CSRF lewat header wajib `X-Arve` pada semua POST.
  - Header `Host` diperiksa untuk mencegah DNS rebinding (`ARVE_PANEL_HOSTNAMES` untuk nama tambahan).
  - Login dikunci 15 menit setelah 8 kali gagal per alamat pengunjung (IPv6 per /64). Di belakang proxy lokal, alamat dibaca dari `X-Real-IP` atau entri terakhir `X-Forwarded-For`; bila keduanya berbeda, alamat proxy yang dipakai.
  - Login diperiksa sebelum isi permintaan dibaca (sebelum login maks. 8 KB), koneksi diam diputus 30 detik, maksimal 32 koneksi bersamaan.
  - Request dibatasi 1 MB, ada header CSP (skrip dikunci dengan hash, tanpa `unsafe-inline`), X-Frame-Options, dan nosniff.
  - Nilai rahasia `.env` tidak pernah dikirim ke browser.
- **Perintah "/" di chat aplikasi dan web** setara dengan menu aplikasi, panel, atau Telegram: tidak ada perintah yang melonggarkan mode persetujuan, mematikan sandbox, menambah folder yang diizinkan, atau mengubah password. API key yang diketik di perintah diganti `••••` sebelum disimpan atau dicatat, dan tidak dikirim ke model. Perintah hanya dikenali dari pesan yang dikirim pemilik lewat `POST /api/v1/chat`, bukan dari teks yang dibuat agent atau jadwal.
- **Jangan** membuka panel ke internet tanpa HTTPS (reverse proxy) atau jaringan privat (Tailscale/SSH tunnel).
- **Penerima laporan** (`POST /api/v1/reports/ingest`): token per projek (`arvr_...`, hash saja) yang hanya bisa mengirim laporan; token ini ditolak di API lain dan token API ditolak di sini. Jawaban tidak berisi data. Tanda tangan HMAC opsional dengan jendela 5 menit. Batas 256 KB dan 60 kiriman/jam/projek. 8 token salah dari satu alamat dikunci 15 menit tanpa menolak token yang sah. Kunci data pribadi pelanggan ditolak. Isi laporan diberikan ke model sebagai data, bukan perintah. Lihat `docs/REPORT_INGEST.md`.

### Notifikasi HP
- Memasang atau melepas Firebase dari web atau aplikasi butuh password panel (dan kode autentikator) lagi, kena batas percobaan yang sama dengan login, dicatat di audit log, dan dikabarkan sebagai kejadian keamanan.
- Kunci service account disimpan di `~/.arve/push` (700/600), tidak pernah dikembalikan API, dan folder itu diblokir untuk tool agent. Alamat Google dikunci di kode; `token_uri` di file yang diunggah diabaikan.
- Teks notifikasi umum karena lewat server Google dan tampil di layar kunci.

## 9. Perlindungan layanan produksi (systemd)
Unit yang dipasang sebagai root memuat pengaturan berikut:
```
User=arve  NoNewPrivileges=yes  PrivateTmp=yes  ProtectSystem=strict  ReadWritePaths=/home/arve
InaccessiblePaths=-/var/www -/srv -/root   ProtectKernel*/ControlGroups=yes  RestrictSUIDSGID=yes
MemoryHigh=384M  MemoryMax=640M  MemorySwapMax=256M  CPUQuota=50%  TasksMax=64  OOMScoreAdjust=500
Nice=10  IOSchedulingClass=idle   UMask=0077
```
Akibatnya, walaupun agent disusupi, ia tidak bisa melihat, menulis, atau menghentikan ARVEPoS, Lirasa, 9Router, WA Gateway, atau proyek di `/var/www`. Ia juga tidak bisa merebut RAM/CPU mereka. Batasnya bisa diubah lewat `ARVE_MEMORY_HIGH`, `ARVE_MEMORY_MAX`, `ARVE_SWAP_MAX`, `ARVE_CPU_QUOTA`, dan `ARVE_TASKS_MAX` sebelum `--install-service`.

Dasar angka default (VPS 2,2 GiB RAM + 4 GiB swap, dipakai bersama layanan produksi), hasil pengukuran:
- agent diam (Telegram + panel + scheduler): ±36 MB RAM, CPU ±0%;
- proses anak: python ±13 MB, node ±34 MB, tes kecil ±28 MB, build node berat ±275 MB;
- Claude CLI berhenti (abort) bila memori datanya dibatasi 512 MB, jadi batas memori per proses **tidak** diterapkan pada Claude CLI; ia tetap dibatasi cgroup service (640 MB) dan batas waktu `ARVE_CLAUDE_TIMEOUT` (900 detik). Pemakaian memori Claude CLI saat bekerja sungguhan belum terukur.

Batas per proses anak shell (`setrlimit`): CPU = batas waktu + 5 detik, data `ARVE_CHILD_MEM_MB` (768 MB), ukuran file `ARVE_CHILD_FSIZE_MB` (256 MB), core dump 0, batas waktu maksimum `ARVE_SHELL_MAX_TIMEOUT` (900 detik).

## 9a. Installer
- Semua path divalidasi dalam bentuk kanonik (`realpath`) **sebelum** operasi filesystem apa pun: folder kerja harus di dalam home agent dan bukan `~/.arve`; home agent terpisah harus `/home/<user>` dan bukan symlink; folder program (saat root) tidak boleh di direktori sistem, `/home`, `/tmp`, atau home agent.
- Konfigurasi lama diperiksa juga (`~/.arve/workdir`). Bila berbahaya, instalasi berhenti dengan pesan yang menyebut sumbernya; tidak ada file yang diubah, dipindah, atau dihapus.
- `~/.arve`, `.env`, dan `workdir` tidak boleh symlink; semua isi `~/.arve` harus milik user agent.
- Tidak ada `chown -R`. Semua operasi di home agent dijalankan **sebagai user agent** (`runuser`), sehingga root tidak pernah mengikuti symlink yang ditanam agent.
- Migrasi data lama dari `/root/.arve` menyalin (bukan memindah) dan hanya bila tujuan belum ada.

## 9b. Operasi file tahan symlink race
`check_path` menetapkan kebijakan; operasi sebenarnya (`read_file`, `write_file`, `edit_file`, `multi_edit`, `grep`) menelusuri path komponen demi komponen dari file descriptor root workspace dengan `O_NOFOLLOW`, lalu menulis atomik (file sementara `O_EXCL` + `rename` via dir fd). Komponen yang diganti symlink setelah validasi membuat operasi gagal, bukan keluar workspace. Diuji dengan penukaran deterministik dan race berulir (±2 detik) — lihat `tests/test_security.py::TestSymlinkRace`. Batasan: perintah **shell** yang diizinkan (mis. `cp`, `tar`) tidak memakai mekanisme ini; isolasinya bergantung pada sandbox bubblewrap dan approval.

## 10. Risiko yang tersisa
- **Proxy yang tidak mengirim alamat pengunjung:** bila reverse proxy lokal tidak menulis `X-Real-IP` maupun `X-Forwarded-For`, pengunjung bisa mengarang header itu untuk menghindari kunci 8 kali. Pakai contoh nginx di README bagian 7b dan nyalakan kode autentikator.
- **Mode bebas** masih bisa dinyalakan dari aplikasi dan dashboard. Batas keras, aturan `ask`, dan `never` tetap berlaku selama itu.
- **Alamat web yang sudah dikenal** tetap dibuka tanpa tanya, jadi halaman jebakan masih bisa menawarkan tautan siap pakai. Ia tidak bisa menyelipkan data ke dalamnya.
- **`arve update`** mempercayai branch `main` di GitHub tanpa memeriksa tanda tangan. Nyalakan 2FA GitHub dan perlindungan branch `main`.
- **Heuristik read-only MCP** tetap heuristik: nama tool yang tidak mengandung kata kerja tulis tetapi sebenarnya menulis tetap bisa lolos bila server menandainya read-only. Untuk server yang tidak dipercaya, kosongkan `readonly_tools` dan semua aksi akan ditanya.
- **Tanpa bubblewrap:** keamanan shell bergantung pada persetujuan manusia dan pembatasan systemd. Pasang `bubblewrap`; `arve --doctor` akan memberi tahu. Di Ubuntu 24.04+, AppArmor bisa memblokir user namespace. Kalau `bwrap --ro-bind / / true` gagal, lihat README bagian "Masalah umum".
- **Program yang diizinkan tetap menjalankan kode:** `python`, `npm`, dan `pytest` menjalankan kode di dalam workspace. Isolasinya bergantung pada sandbox. Tanpa sandbox, setiap perintah ditanya.
- **`fetch_url`:** lewat `arve-router`, IP diperiksa tepat pada alamat yang disambungkan (termasuk setelah dialihkan). Hanya di pembaca bawaan (router mati) masih ada celah waktu antara pengecekan IP dan koneksi (DNS rebinding). Risikonya rendah karena layanan internal tetap butuh kredensial dan service dibatasi systemd.
- **Prompt injection:** konten web atau pesan bisa mencoba mengarahkan agent. Mitigasinya approval dan sandbox; risikonya tidak bisa nol.
- **Instalasi `curl | bash`:** mempercayai isi repo GitHub. Periksa `install.sh` sebelum menjalankannya.
