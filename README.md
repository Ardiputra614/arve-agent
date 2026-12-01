# ARVE AGENT

![test](https://github.com/Ardiputra614/arve-agent/actions/workflows/test.yml/badge.svg)

> **English:** ARVE AGENT is a lightweight, self-hosted AI agent for coding, research and marketing:
> a single Python file with **zero dependencies** (stdlib only), around 30 MB of RAM.
> It works with any OpenAI-compatible API (OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, Groq, Ollama).
> Features: terminal & Telegram bot, web admin panel, scheduled tasks, skills (`SKILL.md`), MCP integrations
> (Buffer, Composio, any Streamable-HTTP server), token-saving, and an optional "company mode"
> (CEO agent delegating to sub-agents).
> Quick start: `curl -fsSL https://raw.githubusercontent.com/Ardiputra614/arve-agent/main/install.sh | bash`.
> The interface and docs are in Indonesian. License: MIT.

Agent AI ringan untuk **coding, riset, dan marketing**. Bisa dipakai lewat terminal, bot Telegram, atau **admin panel web**. Berjalan 24/7, menjalankan tugas terjadwal, dan punya **mode perusahaan** opsional (CEO + divisi).
Dipasang di server sendiri, open-source (MIT).
Cukup satu file Python, **tanpa library tambahan**.

---

## Daftar isi
1. [Yang dibutuhkan](#1-yang-dibutuhkan)
2. [Siapkan API key](#2-siapkan-api-key)
3. [Instalasi otomatis (disarankan)](#3-instalasi-otomatis-disarankan)
4. [Instalasi manual](#4-instalasi-manual)
5. [Cek instalasi](#5-cek-instalasi)
6. [Pemakaian pertama](#6-pemakaian-pertama)
7. [Mode perusahaan](#7-mode-perusahaan)
7b. [Admin panel](#7b-admin-panel)
8. [Tugas terjadwal](#8-tugas-terjadwal)
9. [Skill, aturan, dan integrasi](#9-skill-aturan-dan-integrasi)
10. [Hemat token](#10-hemat-token)
11. [Daftar perintah](#11-daftar-perintah)
12. [Update, backup, uninstall](#12-update-backup-uninstall)
13. [Masalah umum](#13-masalah-umum)
14. [Keamanan](#14-keamanan)
15. [Kontribusi & lisensi](#15-kontribusi--lisensi)

---

## 1. Yang dibutuhkan

| | Minimal | Catatan |
|---|---|---|
| Server | VPS Linux 1 vCPU / 512 MB RAM | Ubuntu 22.04/24.04 atau Debian 12 disarankan. Laptop Linux/Mac juga bisa |
| Python | 3.9 atau lebih baru | Sudah ada di Ubuntu/Debian modern |
| git | opsional | Dibutuhkan divisi Coding |
| Akun AI | minimal satu API key | OpenRouter paling praktis |

ARVE AGENT tidak menjalankan model AI di server, jadi VPS kecil sudah cukup.
Model AI-nya dipanggil lewat API. Pengecualiannya kalau kamu memakai Ollama lokal.

---

## 2. Siapkan API key

Saat instalasi hanya **AI** yang wajib. Telegram dan password panel ditanyakan, tapi boleh dilewati.
Integrasi (Buffer, Composio, Tavily, Jina) **tidak ditanyakan**. Aktifkan kapan saja lewat perintah `/buffer <key>`, `/composio <key>`, `/tavily <key>`, atau `/jina <key>`.

| Untuk | Ambil di | Nama variabel |
|---|---|---|
| **AI** (wajib) | openrouter.ai → Keys → Create key, lalu isi saldo | `OPENROUTER_API_KEY` |
| Bot Telegram | Chat **@BotFather** → `/newbot` → salin token | `TELEGRAM_BOT_TOKEN` |
| ID Telegram-mu | Chat **@userinfobot** → salin angka "Id" | `TELEGRAM_ALLOWED_USERS` |
| Buffer *(nanti)* | publish.buffer.com/settings/api → Generate API Key | perintah `/buffer <key>` |
| Composio *(nanti)* | dashboard Composio → Install / MCP → salin key `ck_…` | perintah `/composio <key>` |
| Pencarian web *(nanti)* | tavily.com (tanpa key pakai DuckDuckGo) | perintah `/tavily <key>` |
| Baca halaman JS *(nanti)* | jina.ai/reader (tanpa key ±20/menit) | perintah `/jina <key>` |

> Selain OpenRouter, bisa juga pakai OpenAI, Anthropic, Gemini, DeepSeek, Groq, atau **Ollama** (lokal, gratis, tanpa key).

---

## 3. Instalasi otomatis (disarankan)

> **Memakai repo orang lain?** Langsung ke langkah **b** dan ganti `Ardiputra614/arve-agent` dengan repo tersebut.
> Kalau perlu, tambahkan `ARVE_REPO=Ardiputra614/arve-agent` di depan `bash`.

### a. (Pemilik repo / fork) taruh kode di GitHub
1. Buat repo baru di github.com, misalnya `arve-agent`. **Private** disarankan.
2. Buka `install.sh`, ganti baris `REPO="${ARVE_REPO:-Ardiputra614/arve-agent}"` dengan nama repo-mu, misalnya `budi/arve-agent`.
3. Push semua file di folder ini: `arve_agent.py`, `install.sh`, `README.md`, `.env.example`, `.gitignore`.
   File `.gitignore` sudah mencegah `.env` ikut ter-push.

### b. Pasang di server: cukup satu perintah
Masuk ke server (`ssh root@IP_SERVER`), lalu jalankan:

**Repo publik:**
```bash
curl -fsSL https://raw.githubusercontent.com/Ardiputra614/arve-agent/main/install.sh | bash
```

**Repo private:** buat token di GitHub → Settings → Developer settings → Fine-grained tokens, dengan akses *Contents: Read-only* ke repo ini. Lalu jalankan:
```bash
export GITHUB_TOKEN=github_pat_xxx
curl -fsSL -H "Authorization: token $GITHUB_TOKEN" \
  https://raw.githubusercontent.com/Ardiputra614/arve-agent/main/install.sh | bash
unset GITHUB_TOKEN
```
Token hanya dipakai saat mengunduh dan **tidak disimpan** di server.

**Alternatif:** clone dulu, lalu jalankan pemasangnya:
```bash
git clone https://github.com/Ardiputra614/arve-agent.git && bash arve-agent/install.sh
```
Tanpa GitHub juga bisa: unggah zip ke server, lalu `unzip arve-agent.zip && bash arve-agent/install.sh`.

Pemasang akan:
1. Mengecek dan memasang Python 3 serta git kalau belum ada.
2. Memasang program dan membuat perintah `arve`.
   Kalau dijalankan sebagai **root**, program dipasang di `/opt/arve-agent`, dan agent dijalankan sebagai **user khusus `arve`** tanpa hak root.
   Data dan konfigurasinya ada di `/home/arve/.arve`.
3. Menanyakan provider AI, API key, model, Telegram, dan password admin panel. Jawabannya disimpan di `~/.arve/.env` (izin 600).
4. Menjalankan `arve --doctor` untuk mengecek semua koneksi.
5. Memasang **service systemd** supaya agent jalan 24/7, hidup lagi setelah reboot, dan restart sendiri kalau crash.

Selesai. Buka Telegram, chat bot-mu, lalu ketik `/start`.

> **Catatan lokasi:** di panduan ini, `~/.arve` berarti `/home/arve/.arve` kalau kamu memasang sebagai root.
> Contoh: `sudo nano /home/arve/.arve/.env`.

> Pemasang ini aman dijalankan ulang untuk **update**. File `.env`, skill, memori, jadwal, dan data perusahaan tidak akan ditimpa.

---

## 4. Instalasi manual

Cara ini untuk Mac, server tanpa systemd, atau kalau ingin kontrol penuh.

```bash
# 1. program
mkdir -p ~/arve-agent && cp arve_agent.py ~/arve-agent/

# 2. konfigurasi
mkdir -p ~/.arve && cp .env.example ~/.arve/.env && chmod 600 ~/.arve/.env
nano ~/.arve/.env                 # isi minimal OPENROUTER_API_KEY

# 3. folder kerja & tes
mkdir -p ~/arve-workspace && cd ~/arve-workspace
python3 ~/arve-agent/arve_agent.py --doctor
python3 ~/arve-agent/arve_agent.py            # chat di terminal
```

**Jalan 24/7 tanpa systemd** (Mac, Termux, WSL):
```bash
tmux new -s arve 'cd ~/arve-workspace && python3 ~/arve-agent/arve_agent.py --telegram'
# keluar tanpa mematikan: Ctrl+B lalu D · masuk lagi: tmux attach -t arve
```

**Jalan 24/7 dengan systemd** (manual):
```bash
cd ~/arve-workspace
python3 ~/arve-agent/arve_agent.py --install-service
sudo systemctl daemon-reload && sudo systemctl enable --now arve-agent           # kalau root
# atau, kalau user biasa:
systemctl --user daemon-reload && systemctl --user enable --now arve-agent
sudo loginctl enable-linger $USER
```

---

## 5. Cek instalasi

```bash
arve --doctor
```
Contoh hasil:
```
✓ Python 3.12.3
✓ File konfigurasi /root/.arve/.env
✓ AI openrouter/anthropic/claude-sonnet-4.5 tersambung (320 model tersedia)
✓ Model menjawab: OK
✓ Telegram bot @arve_bot
✓ User Telegram diizinkan: 123456789
✓ Integrasi buffer: 25 tools
✓ Integrasi composio: 7 tools
```
Setiap baris ✗ disertai keterangan apa yang perlu dibenahi. Lihat juga [Masalah umum](#13-masalah-umum).

Untuk melihat status service:
```bash
sudo systemctl status arve-agent        # status
sudo journalctl -u arve-agent -f        # log langsung (Ctrl+C untuk keluar)
sudo systemctl restart arve-agent       # restart setelah mengubah .env
```
(Kalau kamu bukan root: pakai `systemctl --user …` dan `journalctl --user -u arve-agent -f`.)

---

## 6. Pemakaian pertama

**Lewat Telegram:** kirim permintaan seperti chat biasa.
- "Buat script Python untuk merapikan file CSV di folder data"
- "Riset 5 aplikasi kasir UMKM terpopuler dan bandingkan fiturnya"
- "Buat 3 draf caption Instagram tentang stok barang"

Setiap kali agent ingin menulis file, menjalankan perintah, atau memposting, muncul tombol **✅ Izinkan / ❌ Tolak / ♾ Selalu**.

**Lewat terminal:**
```bash
cd ~/arve-workspace && arve                  # chat
arve "jelaskan struktur proyek ini"         # sekali jalan
```

**Ganti model:** `/models` menampilkan daftar, `/models claude` mencari, `/models 3` memilih nomor, `/models openrouter` pindah provider.

---

## 7. Mode perusahaan

> Mode ini **mati secara default**. Aktifkan dengan `ARVE_COMPANY=1` di `~/.arve/.env`, lalu restart.
> Bisa juga lewat pemasang, atau admin panel → Konfigurasi → tombol "Mode perusahaan".
> Kalau mati, perintah dan tab perusahaan disembunyikan dan tidak memakai token sama sekali.

Ada satu **CEO** dan beberapa divisi (**Riset, Coding, Marketing**). Setiap divisi adalah subagent dengan model, skill, tool, dan folder kerjanya sendiri.
CEO memecah tujuan menjadi tugas, mendelegasikannya ke divisi, mencatatnya di papan tugas, lalu melapor ke Telegram.

### Langkah awal
1. **Tulis profil perusahaan** (tujuan, produk, aturan umum):
   ```
   /company profil Nama: Toko Kopi Senja. Produk: kopi susu & biji kopi.
   Tujuan bulan ini: … Aturan: …
   ```
2. **Tulis deskripsi tugas tiap divisi.** Isinya menggantikan seluruh deskripsi divisi tersebut, jadi tulis lengkap:
   ```
   /role marketing ## Tanggung jawab
   - Buat 1 draf postingan Instagram per hari …
   ## Batasan
   - Jangan sebut harga …
   ```
   Lakukan hal yang sama untuk `/role coding …`, `/role riset …`, dan `/role ceo …`.
   Mau tambah divisi? Cukup `/role cs <deskripsi>`.
3. **Atur model per divisi** (supaya hemat):
   ```
   /role coding model anthropic/claude-sonnet-4.5
   /role riset model google/gemini-2.5-flash
   /role marketing model deepseek/deepseek-chat
   ```
   Divisi coding juga bisa diarahkan ke repo: `/role coding workdir /root/proyek-app`
4. **Coba sekali:** `/company run`
5. **Aktifkan siklus harian:** `/company start daily 08:00`

### Persetujuan
Saat siklus otomatis berjalan, aksi yang aman langsung dikerjakan: menulis file draf, tes/build, dan commit lokal.
Aksi berisiko (memposting, mengirim, deploy, `git push`, atau perintah yang tidak dikenal) masuk **antrean persetujuan**. Kamu akan menerima tombol ✅/❌ di Telegram.
Kalau disetujui, aksi dijalankan **persis** seperti yang kamu lihat.

Daftar aksi yang boleh tanpa izin bisa diubah di `~/.arve/company/settings.json` (`auto_allow`, `safe_shell`).

### File perusahaan (`~/.arve/company/`)
| File | Isi |
|---|---|
| `company.md` | profil, tujuan, aturan (kamu yang tulis) |
| `roles/*.md` | deskripsi tiap divisi (kamu yang tulis) |
| `board.json` | papan tugas |
| `approvals.json` | riwayat persetujuan |
| `log.md` | log kerja & laporan |
| `settings.json` | izin otomatis & batas delegasi |

---

## 7b. Admin panel

Panel web untuk mengurus semuanya dari browser, dan nyaman dipakai dari HP. Halamannya:

| Halaman | Isi |
|---|---|
| 📊 Dashboard | model aktif, token hari ini, jadwal, tugas, persetujuan, laporan terbaru, status integrasi |
| 💬 Chat | chat dengan agent biasa atau **CEO**, dengan tombol ✅/❌/♾ untuk setiap izin |
| 🏢 Perusahaan | edit profil & deskripsi tiap divisi, tambah/hapus divisi, jalankan siklus, atur jadwal siklus, izin otomatis |
| 📋 Tugas | papan tugas: tambah, ubah status, beri catatan, hapus |
| ⏸ Persetujuan | setujui/tolak aksi berisiko, beserta riwayatnya |
| ⏰ Jadwal | buat, jalankan sekarang, matikan, hapus tugas terjadwal |
| 🧩 Skill | lihat, edit, buat, hapus skill |
| 🧠 Model | cari & ganti model / provider |
| 📜 Aturan & Memori | edit `AGENTS.md` global, memori, `mcp.json` |
| ⚙️ Konfigurasi | edit `.env` (nilai rahasia disamarkan), auto-setuju, tombol **Restart** |
| 🗒 Log | aktivitas, log perusahaan, log tiap jadwal, pemakaian token |

**Menyalakan:** isi `ARVE_PANEL_PASSWORD` (minimal 8 karakter) di `.env`. Pemasang menanyakannya. Panel ikut berjalan di dalam service yang sama, dan hanya memakai beberapa MB RAM.
Tanpa Telegram juga bisa: `arve --panel` menjalankan panel + penjadwal.

**Membuka panel.** Demi keamanan, panel hanya mendengarkan di `127.0.0.1:8090` (dari server itu sendiri). Pilih salah satu cara:

1. **SSH tunnel** (paling mudah dari laptop):
   ```bash
   ssh -L 8090:localhost:8090 root@IP_SERVER
   ```
   Lalu buka `http://localhost:8090`.
   Dari HP: aplikasi **Termius** punya fitur *Port Forwarding* (Local, 8090 → localhost:8090).
2. **Tailscale** (paling enak untuk HP, gratis):
   - Pasang Tailscale di server dan HP: `curl -fsSL https://tailscale.com/install.sh | sh && sudo tailscale up`
   - Set `ARVE_PANEL_HOST=0.0.0.0`
   - Buka `http://NAMA-SERVER:8090` dari HP yang tersambung ke Tailscale.
   - Tutup port 8090 dari internet: `sudo ufw deny 8090`, lalu `sudo ufw allow in on tailscale0`.
3. **Cloudflare Tunnel** kalau ingin domain sendiri dengan HTTPS.

> **Jangan** membuka port panel langsung ke internet tanpa HTTPS. Password bisa disadap.

Keamanan bawaan panel:
- Login password dengan cookie sesi HttpOnly (berlaku 12 jam).
- Dikunci 15 menit setelah 8 kali salah password.
- Proteksi CSRF dan nilai rahasia `.env` tidak pernah ditampilkan.
- Nama file dan variabel divalidasi.

---

## 8. Tugas terjadwal

Cukup minta lewat chat, misalnya "tiap jam 7 pagi cek apakah tokoku.com online", lalu agent membuat jadwalnya sendiri.

| Format | Arti |
|---|---|
| `every 30m` / `every 2h` / `every 1d` | setiap interval |
| `daily 07:00` | setiap hari |
| `weekdays 09:00` | Senin–Jumat |
| `once 2026-12-24 08:00` | sekali |
| `0 9 * * 1` | cron (Senin 09:00) |

- Laporan dikirim ke Telegram dan disimpan di `~/.arve/logs/`.
- Secara default tugas **baca-saja**. Kalau tugas perlu menulis atau menjalankan perintah, bot meminta persetujuanmu saat tugas dibuat.
- Perintah: `/jobs` (daftar), `/deljob 3` (hapus), `/runjob 3` (jalankan sekarang).

---

## 9. Skill, aturan, dan integrasi

**Skill bawaan:** `riset`, `coding`, `marketing` (ada di `~/.arve/skills/`).
- Kamu bisa menambah skill sendiri: buat folder `~/.arve/skills/<nama>/SKILL.md`, atau minta agent "simpan alur ini jadi skill".
- Format skill: frontmatter `name` dan `description`, lalu instruksi.

**Aturan:**
- Global: `~/.arve/AGENTS.md`. Berlaku untuk semua, misalnya gaya bahasa atau larangan.
- Per proyek: `AGENTS.md` di folder proyek. Kalau bertentangan, aturan proyek yang menang.

**Integrasi (MCP)** bersifat opsional, aktifkan kapan saja:
```
/buffer <API key>       /composio <API key>      (cek status: /buffer · matikan: /buffer off)
/tavily <API key>       /jina <API key>
```
- Integrasi langsung tersambung tanpa restart.
- Di Telegram, pesan berisi key **otomatis dihapus** dari chat.
- Bisa juga lewat admin panel → Konfigurasi.
- Kalau belum diaktifkan, skill marketing tetap jalan dan hanya membuat draf untuk kamu posting manual.
- Server MCP lain ditambahkan di `~/.arve/mcp.json`:
  ```json
  {"servers": {"nama": {"url": "https://…/mcp", "headers": {"Authorization": "Bearer ${ENV_VAR}"}}}}
  ```
- Status integrasi: `/mcp`. Sambung ulang: `/mcp reload`.

**Web:**
- `web_search` memakai Tavily, atau DuckDuckGo kalau tanpa key.
- `fetch_url` membaca halaman. Kalau halaman butuh JavaScript atau aksesnya diblokir, otomatis lewat Jina Reader.

---

## 10. Hemat token

Sudah otomatis:
- Tool Buffer, Composio, dan tool perusahaan hanya dikirim ke AI saat dibutuhkan.
- Hasil tool dari giliran lama dipangkas.
- File besar dibaca per 400 baris.
- Prompt caching aktif.

Yang bisa kamu lakukan:
- Pakai **model murah** untuk divisi ringan (lihat bagian 7) dan `/reset` saat ganti topik.
- Set `ARVE_DAILY_TOKENS` di `.env`. Kalau batasnya habis, tugas otomatis hari itu dilewati.
- Pantau dengan `/usage`.

---

## 11. Daftar perintah

| Perintah | Fungsi |
|---|---|
| `/start`, `/help` | bantuan |
| `/models [kata\|nomor\|provider]` | lihat / cari / ganti model |
| `/model <id>` | pakai nama model persis |
| `/reset` | mulai percakapan baru |
| `/yes` | auto-setuju semua aksi (hati-hati) |
| `/skills`, `/memory`, `/rules` | lihat skill, memori, aturan aktif |
| `/jobs`, `/deljob N`, `/runjob N` | tugas terjadwal |
| `/company [run\|start J\|stop\|profil T]` | mode perusahaan *(butuh `ARVE_COMPANY=1`)* |
| `/ceo <pesan>` | bicara langsung dengan CEO |
| `/role [nama] [deskripsi\|model X\|workdir X]` | atur divisi |
| `/tasks [all]` | papan tugas |
| `/approvals`, `/approve N`, `/reject N` | persetujuan |
| `/usage` | pemakaian token |
| `/buffer`, `/composio`, `/tavily`, `/jina` `<key\|off>` | aktifkan / cek / matikan integrasi |
| `/mcp [reload]` | status integrasi |

Opsi baris perintah: `arve --help`, `--telegram`, `--daemon`, `--panel`, `--doctor`, `--install-service`, `--version`, `-p PROVIDER`, `-m MODEL`, `-y`.

---

## 12. Update, backup, uninstall

**Update** (setelah kamu push versi baru ke GitHub):
```bash
arve update
```
Perintah ini menarik kode terbaru, memasangnya ulang, dan me-restart service. Konfigurasi dan data tetap aman, dan tidak ada pertanyaan.
Untuk repo private: `GITHUB_TOKEN=github_pat_xxx arve update`.
Kalau kamu memasang dari zip: ekstrak versi baru, lalu jalankan `bash install.sh`.

**Backup** (semua data ada di `~/.arve`):
```bash
tar czf arve-backup-$(date +%F).tgz -C ~ .arve                  # dipasang sebagai user biasa
sudo tar czf arve-backup-$(date +%F).tgz -C /home/arve .arve    # dipasang sebagai root
```

**Uninstall:**
```bash
sudo systemctl disable --now arve-agent; sudo rm -f /etc/systemd/system/arve-agent.service
sudo rm -rf /opt/arve-agent; sudo userdel -r arve      # kalau dipasang sebagai root (hapus juga data /home/arve)
systemctl --user disable --now arve-agent 2>/dev/null; rm -f ~/.config/systemd/user/arve-agent.service
rm -rf ~/arve-agent /usr/local/bin/arve ~/.local/bin/arve
# hapus data & konfigurasi juga (permanen):  rm -rf ~/.arve
```

---

## 13. Masalah umum

| Gejala | Solusi |
|---|---|
| `API key belum diset` | isi key di `~/.arve/.env`, lalu `sudo systemctl restart arve-agent` |
| `HTTP 401` dari AI | key salah atau saldo habis; cek di dashboard provider |
| `HTTP 404` / model tidak ada | nama model salah; pilih ulang dengan `/models` |
| Bot Telegram diam | cek log `journalctl -u arve-agent -f`; pastikan hanya **satu** proses bot yang jalan dengan token itu |
| Bot membalas "Akses ditolak" | masukkan ID yang ditampilkan bot ke `TELEGRAM_ALLOWED_USERS`, lalu restart |
| Integrasi Buffer/Composio ✗ `HTTP 401` | key salah/kedaluwarsa; kirim ulang `/buffer <key baru>` |
| Panel tidak bisa dibuka | pastikan `ARVE_PANEL_PASSWORD` ≥ 8 karakter & service sudah di-restart; buka lewat SSH tunnel (bagian 7b) |
| Panel "terlalu banyak percobaan" | tunggu 15 menit, atau restart service |
| Jadwal meleset beberapa jam | set `TZ=Asia/Jakarta` di `.env`, lalu restart |
| Tugas otomatis tidak jalan | cek `/usage` (batas harian habis?) dan `/jobs` |
| Agent "File rahasia diblokir" | memang disengaja; isi nilai yang dibutuhkan langsung di chat, atau set `ARVE_ALLOW_SECRET_READ=1` (tidak disarankan) |
| `fetch_url` "alamat internal diblokir" | disengaja (anti-SSRF); untuk server di jaringanmu sendiri set `ARVE_ALLOW_PRIVATE_FETCH=1` |
| Divisi coding tidak bisa membuka repo di `/root/...` | pindahkan repo ke `/home/arve/` (lihat bagian 14) |
| `systemctl --user` error "Failed to connect to bus" | jalankan install sebagai root, atau `sudo loginctl enable-linger $USER` lalu login ulang |
| `arve: command not found` | `source ~/.bashrc`, atau pakai `python3 ~/arve-agent/arve_agent.py` |

---

## 14. Keamanan

**Perlindungan bawaan:**
- **User khusus:** kalau dipasang sebagai root, agent berjalan sebagai user `arve` (bukan root), dengan hardening systemd: `NoNewPrivileges`, `ProtectSystem=full`, dan `PrivateTmp`.
  Perintah `arve` yang dijalankan root otomatis pindah ke user itu. Kalau terpaksa jalan sebagai root: `ARVE_RUN_AS_ROOT=1` saat instalasi (tidak disarankan).
- **File rahasia tidak bisa dibaca agent:** `.env` (kecuali `.env.example`), `*.pem`, `*.key`, `id_rsa`, `~/.ssh`, `~/.aws`, `.netrc`, `.git-credentials`.
- **API key & token tidak diwariskan** ke perintah shell yang dijalankan agent, jadi skrip atau tes tidak bisa membocorkannya.
- **Alamat internal diblokir di `fetch_url`:** localhost, jaringan privat, dan metadata cloud `169.254.169.254`.
- **Daftar perintah aman** (`safe_shell`) di mode perusahaan tidak memuat perintah baca file. Perintah yang menyebut `.env`, `.arve`, `.ssh`, `/etc/`, `~`, atau memakai `; & | $ < >` selalu butuh izin.

**Proyek untuk divisi Coding** taruh di home user agent supaya bisa diakses:
```bash
sudo -u arve git clone git@github.com:kamu/proyek.git /home/arve/proyek
/role coding workdir /home/arve/proyek
```
Untuk `git push`, buat SSH key khusus untuk user `arve`: `sudo -u arve ssh-keygen -t ed25519`, lalu daftarkan sebagai *deploy key* di repo.

**Yang tetap jadi tanggung jawabmu:**
- Isi **`TELEGRAM_ALLOWED_USERS`**. Bot bisa menjalankan perintah di server, jadi jangan biarkan orang lain memakainya.
- File `~/.arve/.env` berisi semua key. Biarkan izinnya 600 dan **jangan** di-commit ke Git.
- Pakai `/yes` (auto-setuju) hanya sementara.
- Agent hanya boleh menulis di folder kerjanya. Perintah shell tetap minta izin, kecuali yang sudah kamu masukkan ke daftar aman.
- Sebaiknya jalankan di VPS khusus, bukan di server produksi yang berisi data penting.

---

## 15. Kontribusi & lisensi

- **Struktur sederhana.** Seluruh program ada di `arve_agent.py` dan hanya memakai standard library Python 3.9+.
  Mohon pertahankan prinsip ini: tanpa dependency, satu file, hemat token.
- **Tool baru.** Tambahkan fungsi `t_nama(...)`, lalu daftarkan di dict `TOOLS`. Aksi yang mengubah sesuatu wajib memanggil `_confirm()`.
- **Integrasi baru.** Pakai server MCP lewat `~/.arve/mcp.json`. Kalau umum, tambahkan sebagai preset di `MCP_PRESETS`.
- **Tes:** jalankan `python3 -m unittest discover -s tests -v` sebelum mengirim PR.
  Tes ini tanpa internet dan tanpa dependency, karena AI, Telegram, MCP, dan web diganti server tiruan.
  GitHub Actions menjalankan tes yang sama di Python 3.9–3.13, plus uji pemasang (`install.sh`) sebagai root dan sebagai user biasa.
- **Laporkan bug** lewat Issues, sertakan output `arve --doctor` (key sudah otomatis disamarkan).
- **Celah keamanan:** jangan dibuka di Issues publik, hubungi pemelihara secara langsung.

Lisensi **MIT**, lihat file `LICENSE`.
