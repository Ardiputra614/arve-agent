# Changelog

## 1.4.0 — Security hardening (audit)

Perbaikan atas temuan di [AUDIT.md](AUDIT.md). Detail kebijakan keamanan ada di [SECURITY.md](SECURITY.md).

### Keamanan
- **[Critical C1] Data kendali agent dilindungi.** `~/.arve` (jadwal, izin otomatis, divisi, memori) dan folder program tidak bisa dibaca atau ditulis lewat tool, sehingga approval tidak bisa dilewati dengan mengubah konfigurasi sendiri.
- **[Critical C2 / High H2] Shell dibangun ulang.** Shell kini berjalan tanpa `shell=True`, dengan:
  - allowlist program, penolakan operator shell, dan validasi argumen path;
  - pemblokiran opsi git berbahaya (`-c`, `--output`, `--upload-pack` …);
  - batas waktu, CPU, ukuran file, dan output;
  - sandbox **bubblewrap**: hanya folder kerja yang bisa ditulis, `/home`, `/root`, `/var/www`, dan `/srv` tidak terlihat, dan jaringan dimatikan kecuali untuk instal paket dan git.
- **[High H1] Satu validator path (`check_path`)** untuk baca, tulis, edit, cari, daftar, dan argumen shell:
  - hanya workspace yang diizinkan (`ARVE_WORKSPACES`);
  - symlink yang keluar ditolak;
  - direktori sistem/produksi dan file rahasia diblokir;
  - `.git/` tidak bisa ditulis.
- **[High H3] Auto-approve global dihapus** (`/yes`, ♾, `-y`, toggle panel). Penggantinya izin sementara **khusus tulis file, satu folder, 10 menit**. Shell, MCP, jadwal, skill, dan Claude CLI selalu ditanya per aksi.
- **[High H4] Izin per tugas terjadwal** (`write`, `shell`):
  - aksi lain masuk antrean persetujuan;
  - tugas tidak bisa membuat/menghapus tugas atau menyimpan skill;
  - maksimal 20 tugas aktif;
  - log mencatat izin, tool, antrean, dan hasil.
- **[High H5] `readOnlyHint` MCP tidak dipercaya mentah.** Tool baru dianggap read-only bila tercantum di daftar pemilik/preset, atau bertanda read-only **dan** bernama pola baca.
- **[High H6] Unit systemd diperketat:** `ProtectSystem=strict`, `ReadWritePaths` hanya home agent, `InaccessiblePaths=/var/www /srv /root`, `MemoryMax=1G`, `CPUQuota=100%`, `TasksMax=128`, `Nice=10`, dan `IOSchedulingClass=idle`.
- **[Medium] Perbaikan lain:**
  - antrean persetujuan kedaluwarsa dalam 24 jam;
  - `delete_task` wajib izin;
  - memori dibatasi dan ditandai sebagai data;
  - panel memeriksa header `Host` (anti DNS rebinding) dan memakai cookie `Secure` di HTTPS;
  - `workdir` divisi dan `cwd` tugas divalidasi;
  - tool dan workspace per divisi, dengan CEO tanpa akses tulis/shell;
  - deskripsi MCP ditandai tidak tepercaya;
  - pesan izin menampilkan folder, sandbox, dan jaringan.
- **[Low] Perbaikan kecil:**
  - semua `GIT_CONFIG_*` dibuang bersamaan;
  - nilai frontmatter divisi satu baris;
  - batas jumlah tugas.

### Fitur
- **`/claude <tugas>`:** menyerahkan pekerjaan coding ke **Claude CLI** (mode `acceptEdits`, di folder kerja, selalu dengan izin). Tool-nya hanya muncul bila pengguna menyebut "claude".
- **`arve --backup [FILE]` dan `arve --restore FILE`:**
  - arsip berizin 600;
  - isi arsip divalidasi (menolak path absolut, `..`, symlink, device);
  - data lama dipindah ke `~/.arve.bak-…`, tidak dihapus.
- **Pemasang:** memasang `bubblewrap` otomatis.
- **`arve --doctor`:** menampilkan status sandbox, Claude CLI, dan workspace yang diizinkan.

### Bug yang ditemukan saat pengujian
- **JavaScript panel rusak** akibat salah tulis di patch (tombol izin). Panel tidak bisa dibuka sama sekali. Ditemukan lewat uji browser, diperbaiki, dan sekarang dicegah oleh tes sintaks JavaScript (`TestPanelJS`).

### Pengujian (dijalankan, bukan diasumsikan)
| Pengujian | Hasil |
|---|---|
| Test suite (63 tes: 22 fungsional + 41 keamanan), Python 3.13 | ✅ lolos (1 dilewati: sandbox, karena bubblewrap tidak ada di mesin uji lokal) |
| Test suite yang sama, Python 3.9–3.12 (GitHub Actions + lokal) | ✅ lolos |
| Uji keamanan: path traversal, symlink, file rahasia, data agent, `.git` | ✅ |
| Uji injeksi perintah, allowlist, opsi git, argumen path, env bersih, timeout, batas output | ✅ |
| Uji approval tidak bisa dilewati (izin sementara, kedaluwarsa, antrean persis & sekali pakai) | ✅ |
| Uji scheduler (baca-saja, izin `write`, larangan membuat tugas, batas 20) | ✅ |
| Uji mode perusahaan end-to-end (CEO tanpa tulis/shell, tool & workspace per divisi, `auto_allow` tidak bisa memberi shell) | ✅ |
| Uji MCP read-only tidak bisa dipalsukan | ✅ |
| Uji admin panel: 11 endpoint GET & 18 POST tanpa login → 401, tanpa header CSRF → 403, DNS rebinding → 421, cookie `Secure`, rahasia tidak bocor | ✅ |
| Uji backup/restore (round-trip, izin file, 5 jenis arsip berbahaya ditolak) | ✅ |
| Uji Claude CLI (dengan izin, di workspace, tanpa API key lain, tersembunyi kecuali diminta) | ✅ (CLI tiruan) |
| Uji browser panel (semua halaman, alur izin, buat jadwal) | ✅ tanpa error JavaScript |
| Sandbox bubblewrap (isolasi tulis & home) | ✅ lolos di GitHub Actions, Ubuntu (job `sandbox`, wajib jalan, tidak boleh dilewati) |
| Pemasang + systemd + backup/restore di Ubuntu sungguhan | ✅ lolos di GitHub Actions: user `arve`, `.env` 600, service aktif sebagai `arve`, `ProtectSystem=strict`, `MemoryMax`, sandbox aktif, backup & restore |

### Konsumsi sumber daya (diukur)
Mode Telegram, admin panel, dan penjadwal menyala bersamaan, di Python 3.13:

| Kondisi | CPU | RAM |
|---|---|---|
| Menganggur 30 detik | 0,03% | 35,5 MB |
| Setelah memproses 1 pesan + 1 tool | — | 35,5 MB (puncak 35,5 MB) |

Jumlah thread: 2. Program: 1 file, sekitar 180 KB. Model AI berjalan di sisi provider.

### Penilaian kesiapan produksi
**Status: siap untuk uji coba (staging) di VPS, belum dinyatakan siap produksi.**

Kriteria pada dokumen audit yang **sudah terpenuhi dan teruji** di level kode:
- tidak bisa membaca/menulis di luar workspace;
- pembatasan shell tidak bisa dilewati lewat jalur yang diuji;
- tidak ada auto-approve global;
- endpoint privat terlindungi;
- scheduler tidak bisa beraksi tanpa izin;
- izin MCP jelas;
- konsumsi sumber daya terukur.

Yang **masih harus dibuktikan** sebelum dinyatakan siap produksi:
1. ~~CI hijau~~ ✅ **sudah**: semua 7 job lolos (commit `55898db`).
2. **Di VPS target (dengan persetujuan pemilik):**
   - `arve --doctor` semua ✓, termasuk "Sandbox shell: aktif";
   - `sudo -u arve ls /var/www` gagal;
   - `systemctl show arve-agent -p MemoryMax` menampilkan batasnya;
   - layanan ARVEPoS, Lirasa, 9Router, dan WA Gateway tetap normal.
3. **Uji dengan layanan sungguhan:** AI provider, bot Telegram baru, Buffer/Composio bila dipakai, dan Claude CLI yang sudah login.
4. **Backup & restore dicoba sekali** di VPS target.

## 1.3.1
- Ketahanan: error provider berstatus 200, normalisasi tool call, satu update Telegram tidak mematikan bot, terminal tidak tertutup saat error, batas pesan Telegram.

## 1.3.0
- User khusus `arve`, perlindungan file rahasia, env shell bersih, anti-SSRF, test suite & GitHub Actions.
