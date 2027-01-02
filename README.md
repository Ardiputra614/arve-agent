# ARVE AGENT

![test](https://github.com/Ardiputra614/arve-agent/actions/workflows/test.yml/badge.svg)

> **English:** ARVE AGENT is a lightweight, self-hosted AI agent for coding, research and marketing:
> written in Python with **zero dependencies** (stdlib only), around 35 MB of RAM.
> It works with any OpenAI-compatible API (OpenRouter, OpenAI, Anthropic, Gemini, DeepSeek, Groq, Ollama,
> or your own URL such as 9Router / LiteLLM).
> Features: terminal & Telegram bot, web admin panel, scheduled tasks, skills (`SKILL.md`), MCP integrations
> (Buffer, Composio, any Streamable-HTTP server), model combos with automatic failover, token-saving, and an optional "company mode"
> (CEO agent delegating to sub-agents).
> Quick start: `curl -fsSL https://raw.githubusercontent.com/Ardiputra614/arve-agent/main/install.sh | bash`.
> The interface and docs are in Indonesian. License: MIT.

Agent AI ringan untuk **coding, riset, marketing, serta sosmed & iklan**. Bisa dipakai lewat terminal, bot Telegram, atau **admin panel web**. Berjalan 24/7, menjalankan tugas terjadwal, dan punya **mode perusahaan** opsional (CEO + divisi).
Dipasang di server sendiri, open-source (MIT).
Ditulis dengan Python, **tanpa library tambahan**.

---

## Daftar isi
1. [Yang dibutuhkan](#1-yang-dibutuhkan)
2. [Siapkan API key](#2-siapkan-api-key)
3. [Instalasi otomatis (disarankan)](#3-instalasi-otomatis-disarankan)
4. [Instalasi manual](#4-instalasi-manual)
5. [Cek instalasi](#5-cek-instalasi)
6. [Pemakaian pertama](#6-pemakaian-pertama)
6b. [Sosmed, iklan, dan gambar](#6b-sosmed-iklan-dan-gambar)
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

> Selain OpenRouter, bisa juga pakai OpenAI, Anthropic, Gemini, DeepSeek, Groq, [kuota ChatGPT Plus/Pro](#pakai-kuota-chatgpt-sign-in-with-chatgpt), **Ollama** (lokal, gratis, tanpa key), atau **URL sendiri** — endpoint apa pun yang kompatibel OpenAI, mis. **9Router**, LiteLLM, vLLM, LM Studio.
>
> **URL sendiri / 9Router:** pilih nomor 8 saat instalasi, atau isi `.env`:
> ```
> ARVE_PROVIDER=custom
> ARVE_BASE_URL=http://127.0.0.1:20128/v1   # alamat dari dashboard 9Router
> ARVE_API_KEY=...                          # bila endpoint butuh key
> ARVE_MODEL=...                            # nama model persis; kosong = model pertama
> ```
> Lalu restart service. `/models` menampilkan model dari endpoint itu, `/models custom` memindahkan ke sana. Key penyedia lain (mis. OpenRouter) tidak pernah dikirim ke URL custom.

---

## 3. Instalasi otomatis (disarankan)

> **Memakai repo orang lain?** Langsung ke langkah **b** dan ganti `Ardiputra614/arve-agent` dengan repo tersebut.
> Kalau perlu, tambahkan `ARVE_REPO=Ardiputra614/arve-agent` di depan `bash`.

### a. (Pemilik repo / fork) taruh kode di GitHub
1. Buat repo baru di github.com, misalnya `arve-agent`. **Private** disarankan.
2. Buka `install.sh`, ganti baris `REPO="${ARVE_REPO:-Ardiputra614/arve-agent}"` dengan nama repo-mu, misalnya `budi/arve-agent`.
3. Push semua isi folder ini, termasuk `arve_agent.py`, folder `arve/` dan `skills/`, `install.sh`, `.env.example`, dan `.gitignore`.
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
mkdir -p ~/arve-agent && cp -R arve_agent.py arve ~/arve-agent/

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

Bot hanya mengirim **jawaban akhir** yang ringkas; langkah kerja (cari file, edit, dll.) tidak ditampilkan. Ingin melihatnya? Set `ARVE_TG_STEPS=1`. Perintah yang perlu kamu jalankan dikirim dalam blok kode dengan tombol **Copy**.

Membaca file dan perintah baca (`cat`, `ls`, `grep`, `find`, `journalctl`, …) langsung jalan. Saat agent ingin **mengubah** sesuatu (tulis file, perintah shell, posting), muncul tombol **✅ Izinkan / ❌ Tolak / ⏹ Stop**:
- **Tolak** membatalkan aksi itu saja; **Stop** menghentikan seluruh tugas.
- Khusus tulis/edit file ada **📁 File 10 mnt**: penulisan file di folder yang sama diizinkan 10 menit.
- Kirim **`stop`** (atau `/stop`, `berhenti`, `batal`) kapan saja untuk menghentikan tugas yang sedang berjalan.
- Tidak mau ditanya terus? Aktifkan **`ARVE_AUTO=1`** (bagian 14): edit di home langsung jalan, dengan cadangan otomatis dan **`/undo`**.

### Aturan izin tetap dan batas keras

Di chat dashboard dan aplikasi, kartu izin punya tombol **Izinkan**, **Tolak**, dan **Selalu izinkan** (menyimpan aturan "tidak usah tanya" untuk jenis tindakan itu). Aturan juga bisa diatur di menu **Aturan izin** (dashboard dan aplikasi), lewat API `/api/v1/rules`, atau cukup bilang di chat:

- "Jangan pernah hapus issue di GitHub" → `jangan pernah` untuk `github:delete_issue` (langsung ditolak, tanpa ditanya)
- "Tanya dulu sebelum baca repo privat" → `tanya dulu` untuk `github:get_file_contents`
- "Tidak usah tanya untuk buat branch" → `tidak usah tanya` untuk `github:create_branch` (agent minta izinmu sekali untuk menyimpan aturannya)

Pola: `koneksi:tool` (boleh `github:*`), `shell:<perintah>` (mis. `shell:npm test`), atau nama tool bawaan (`write_file`). Yang paling ketat menang. "Tidak usah tanya" berlaku di chat dan tugas latar belakang, tidak untuk jadwal dan mode perusahaan.

**Batas keras** selalu minta izin, apa pun aturan atau mode izinnya, dan tidak bisa dimatikan: hapus data (repo, branch, file, database, `rm -r`, `git push --force`, `git reset --hard`), uang (bayar, transfer, refund, tagihan, langganan), keamanan akun (password, 2FA, token/secret, SSH key, kolaborator, repo jadi publik), serta `git push`, sudo/systemctl, folder di luar home agent, dan `ARVE_ASK_PATHS`. Kartunya ditandai 🔒 tanpa tombol Selalu izinkan.

**Mode bebas** (menu ⋮ di chat aplikasi 1.0.12+, tombol ⚡ di versi lama, atau di chat web): agent menjalankan semua tindakan "ubah" tanpa bertanya selama 10 menit, 1 jam, atau sampai dimatikan. Selama aktif, chat menampilkan banner dengan tombol untuk mematikannya. Batas keras, "tanya dulu", dan "jangan pernah" tetap berlaku. Berlaku di chat, tugas latar belakang, dan sub-agent yang dijalankan dari chat; tidak berlaku untuk jadwal dan mode perusahaan.

### Konfigurasi Telegram
1. Chat **@BotFather**, kirim `/newbot`, lalu ikuti langkahnya dan salin **token** yang diberikan.
2. Chat **@userinfobot** untuk mengetahui **ID Telegram**-mu.
3. Isi di `~/.arve/.env`:
   ```
   TELEGRAM_BOT_TOKEN=123456:ABC...
   TELEGRAM_ALLOWED_USERS=123456789          # pisahkan koma untuk beberapa orang
   ```
4. Restart dengan `arve restart`, lalu kirim `/start` ke bot-mu. `/status` menampilkan versi, model, dan mode aktif.
5. **Satu token hanya boleh dipakai satu proses.** Kalau token yang sama dipakai bot lain (OpenClaw/Hermes), keduanya akan saling berebut pesan. Buat bot baru khusus untuk ARVE AGENT.

Orang lain yang mencoba memakai bot akan ditolak, dan ID mereka dicatat di log.

### Coding dengan Claude CLI (hanya saat diminta)
ARVE AGENT bisa menyerahkan pekerjaan coding besar ke **Claude CLI** (Claude Code). Claude CLI hanya dipakai kalau kamu memintanya.
1. Pasang sekali di server, sebagai user agent:
   ```bash
   sudo npm install -g @anthropic-ai/claude-code
   sudo -u arve -H claude            # login sekali (ikuti petunjuk), lalu keluar
   ```
2. Pakai:
   - `/claude tambahkan validasi email di form daftar`, atau
   - tulis "pakai claude untuk …" di chat biasa. Tool Claude hanya muncul kalau kamu menyebut "claude".
3. Setiap kali dijalankan, kamu akan diminta izin.
   - Claude CLI berjalan di folder kerja dengan mode `acceptEdits`: boleh mengedit file di folder itu, tapi perintah shell ditolak.
   - Batas waktunya 30 menit (`ARVE_CLAUDE_TIMEOUT`). Model bisa diatur dengan `ARVE_CLAUDE_MODEL`.

**Lewat terminal:**
```bash
cd ~/arve-workspace && arve                  # chat
arve "jelaskan struktur proyek ini"         # sekali jalan
```

**Ganti model:** di terminal dan Telegram, `/models` menampilkan daftar, `/models claude` mencari, `/models 3` memilih nomor, `/models openrouter` pindah provider. Dari dashboard: **Setelan → Model dan pemakaian**.

### Pakai kuota ChatGPT (Sign in with ChatGPT)

Bila punya ChatGPT **Plus atau Pro**, ARVE Agent bisa memakai kuota paketnya lewat [login resmi OpenAI untuk aplikasi open source](https://developers.openai.com/siwc/token-sharing-open-source), tanpa API key. Di server:

```bash
arve chatgpt login      # masuk · status: arve chatgpt · keluar: arve chatgpt logout
```

1. Buka alamat yang dicetak di browser HP atau laptop, lalu masuk dengan akun ChatGPT.
2. Browser diarahkan ke `http://127.0.0.1:1455/…` dan gagal dibuka (wajar, karena bukan di server). Salin seluruh alamat itu, tempel di terminal, Enter. Alternatif: sambungkan dulu `ssh -L 1455:127.0.0.1:1455 user@server`, jadi tidak perlu menempel.
3. Pakai: `/models chatgpt` di chat, atau masukkan ke combo (`chatgpt:<nama model>`).

- Token disimpan di `~/.arve/chatgpt.json` (izin 600, tidak bisa dibaca tool agent, ikut `arve backup`) dan hanya dikirim ke `auth.openai.com` dan `api.openai.com`.
- Penilai izin mode `smart` dan `generate_image` tidak memakai kuota ini: dengan penyedia `chatgpt`, mode smart selalu bertanya.
- OpenAI saat ini membuka fitur ini untuk aplikasi open source dan yang dijalankan sendiri; aplikasi berbayar atau yang di-host untuk orang lain harus mendaftar dulu ke OpenAI.

### Combo: beberapa model jadi satu

Seperti *combo* di 9Router: satu nama untuk beberapa model, boleh lintas penyedia. Yang pertama dipakai; bila gagal (limit, saldo habis, server mati, dan galat lain), agent pindah ke berikutnya dan memberi tahu di akhir jawaban. Satu permintaan dijawab satu model, jawaban tidak digabung.

```
/combo simpan kerja openrouter:anthropic/claude-sonnet-4.5, deepseek:deepseek-chat, groq
/combo kerja            # pakai
/combo                  # daftar
/combo hapus kerja
```

- Berlaku di chat aplikasi, dashboard, Telegram, dan terminal. Di dashboard → Setelan → Model dan pemakaian, combo juga muncul sebagai provider `combo`.
- Ditulis `penyedia:model`. Tanpa model, dipakai model bawaan penyedia itu. `custom` adalah URL sendiri (`ARVE_BASE_URL`, mis. 9Router).
- Tiap penyedia memakai key-nya sendiri di `.env`. Permintaan hanya dikirim ke penyedia yang tertulis di combo yang sedang dipakai.
- Yang baru gagal dicoba paling akhir selama 2 menit, supaya tidak menunggu di tiap pesan.
- Dengan combo, `ARVE_MODEL_ECONOMICAL` dan `ARVE_MODEL_STRONG` hanya berlaku bila isinya nama combo.
- Disimpan di `~/.arve/combos.json`.
- Tes model: `/combo tes kerja` atau `/combo tes groq:llama-3.3-70b-versatile` mengirim satu pesan sangat pendek ke tiap model.
- Di dashboard: **Setelan → Model dan pemakaian → Router**: status penyedia, isi API key, buat beberapa combo, pilih dan lepas model, urutkan, tes.

### Router (Rust)

`arve-router` ([`router/`](router/)) ikut terpasang lewat `install.sh` / `arve update`: binary siap pakai dari GitHub Releases (x86_64 dan arm64), jadi server tidak perlu compiler. Agent menyalakannya sendiri saat jalan 24/7, dan chat dengan combo lewat situ. Bila binary tidak ada, combo tetap jalan dengan cara bawaan.

- **Pindah model** saat limit, galat, jawaban kosong, atau lambat (tidak ada isi dalam 45 detik; `ARVE_ROUTER_SLOW=detik`). Jawaban tetap dialirkan.
- **Jeda setelah limit:** mengikuti `Retry-After` penyedia; tanpa itu 15 detik, lalu dua kali lipat sampai 5 menit. Pesan limit dikenali walau statusnya bukan 429.
- **Beberapa key satu penyedia:** `GROQ_API_KEY`, lalu `GROQ_API_KEY_2` sampai `_5`. Key pertama kena limit atau saldo habis, dipakai key berikutnya sebelum pindah model. Pastikan ketentuan penyedianya mengizinkan.
- Hanya mendengarkan `127.0.0.1:20129` (`ARVE_ROUTER_PORT`) dengan kunci `ARVE_ROUTER_KEY` yang dibuat otomatis. Aplikasi lain di server yang sama bisa memakainya: `http://127.0.0.1:20129/v1`, model = nama combo.
- `ARVE_ROUTER=0` mematikannya (pembaca web ikut kembali ke cara bawaan).
- **9Router tetap bisa dipakai** seperti biasa (penyedia `custom` + `ARVE_BASE_URL`): pengaturan lama tidak diubah, router ini hanya mengurus combo, dan memakai port lain (20129).
- Combo berisi `chatgpt` dijalankan agent sendiri, bukan router: kuota langganan tidak dibagikan ke aplikasi lain.

Penyedia tambahan:

- **OpenCode** (`opencode:…`, `OPENCODE_API_KEY`): model berbayar saja. [Model gratis OpenCode hanya boleh dipakai dari aplikasi OpenCode](https://opencode.ai/docs/zen), jadi tidak bisa dipakai di sini.
- **Gratis:** Groq, Gemini, dan sebagian model OpenRouter punya paket gratis dengan key milikmu sendiri; masukkan ke combo di urutan atas.
- **Claude:** hanya API key (`anthropic:…`). Login claude.ai tidak disediakan karena ketentuan Anthropic tidak mengizinkannya di aplikasi lain.

### Login Google untuk Gemini API

Alternatif API key, lewat [OAuth resmi Gemini API](https://ai.google.dev/gemini-api/docs/oauth). Yang dipakai kuota API project Google Cloud-mu, bukan langganan aplikasi Gemini.

1. Di Google Cloud Console, buat project khusus, aktifkan **Generative Language API**.
2. Atur OAuth consent screen: tipe **External**, tambahkan email-mu sebagai **Test user**.
3. Buat **OAuth client ID** tipe **Desktop app**, unduh `client_secret.json`.
4. Di server: `arve gemini login`, tempel isi file itu dalam satu baris, buka alamat yang muncul, lalu tempel balik alamat hasil redirect.
5. Pakai di combo: `gemini:gemini-2.5-flash`. Bila `GEMINI_API_KEY` diisi, key yang dipakai.

Catatan:

- Selama status app masih **Testing**, login habis [setelah 7 hari](https://developers.google.com/identity/protocols/oauth2); ulangi `arve gemini login` atau ubah statusnya ke Production.
- Izin yang diminta mencakup `cloud-platform` (luas: seluruh resource Google Cloud akunmu), sama seperti panduan resmi. Pakai akun atau project yang tidak memegang hal penting.
- Token disimpan di `~/.arve/gemini.json` (izin 600). Login ini tidak dibuka ke aplikasi luar.

### Dipakai aplikasi luar (API format OpenAI)

Mati secara bawaan. Setelah dinyalakan, aplikasi seperti Cursor atau server web-mu bisa memakai combo lewat alamat panel:

```
arve apikey add cursor            # atau dari dashboard → Router; key hanya tampil sekali
arve apikey add web 50000         # batas token per hari (bawaan 200000, dan 500 permintaan)
arve apikey on && arve restart
arve apikey list · arve apikey revoke cursor
```

- Base URL: `https://DOMAIN-PANEL/v1`, key: yang dibuat di atas, model: **nama combo**. Endpoint: `GET /v1/models`, `POST /v1/chat/completions` (termasuk streaming).
- **Wajib https** lewat reverse proxy milikmu di server yang sama (atau `ARVE_PANEL_TRUSTED_PROXIES`) yang mengirim `X-Forwarded-Proto` (lihat contoh Nginx di bagian panel). HTTP biasa ditolak.
- Hanya penyedia ber-API key yang melayani; login ChatGPT dan Google tidak dipakai.
- Satu key per aplikasi, disimpan sebagai hash. Pemakaian masuk ke halaman Pemakaian. Batas token dicek sebelum permintaan, jadi permintaan terakhir bisa melewatinya sedikit.
- Jangan taruh key di kode yang berjalan di browser.

---

## 6b. Sosmed, iklan, dan gambar

Skill bawaan **sosmed-iklan** menjadikan agent pengelola media sosial & iklan: kalender konten, desain visual, caption, penjadwalan Buffer (setelah kamu setujui), rencana & copy iklan, dan laporan.

**Membuat gambar — dua cara:**
- **Desain berteks (poster promo, harga, pengumuman):** agent menulis SVG lalu mengubahnya ke PNG dengan `rsvg-convert`. Gratis dan ringan. Installer dan `arve update` memasang `librsvg2-bin`, `fontconfig`, dan `fonts-inter` otomatis bila belum ada; yang sudah terpasang dilewati (bila gagal: `sudo apt install -y librsvg2-bin fontconfig fonts-inter`).
- **Foto/ilustrasi AI:** tool `generate_image` (berbayar per gambar, selalu minta izin).
  - **Otomatis ikut provider chat-mu** (mis. 9Router, OpenRouter): URL & key sama, model gambar dipilih otomatis dari daftar model provider (nama berisi `image`, `imagen`, `flux`, …). ARVE mencoba jalur `images/generations`, lalu jalur chat bila model gambar provider bekerja lewat chat.
  - Pilih model tertentu: `ARVE_IMAGE_MODEL=nama-model`. Provider lain: `ARVE_IMAGE_BASE_URL` + `ARVE_IMAGE_API_KEY`. OpenAI langsung: `/imagegen sk-...`.
  - Cek yang dipakai: `/status` → baris "Generator gambar".
Gambar disimpan di folder kerja (`gambar/…png` atau path yang kamu minta) dan langsung dikirim ke Telegram. Tidak menambah beban server: gambar dibuat di server provider.

**Poster rapi tanpa browser — skill `poster-sosmed`:**
Installer dan `arve update` memasangnya otomatis bila belum ada. Pasang manual (mis. setelah kamu menghapusnya):
```bash
arve skill add Ardiputra614/arve-agent/skills/poster-sosmed     # Telegram: /skills add Ardiputra614/arve-agent/skills/poster-sosmed
```
Ambil versi terbaru skill yang sudah terpasang (installer tidak menimpa skill yang sudah ada):
```bash
arve skill update poster-sosmed                                 # Telegram: /skills update poster-sosmed
```
Agent lalu mengunduh ulang perakitnya sendiri bila yang ada di folder kerja masih versi lama.
- Cara kerjanya: agent menulis konfigurasi JSON (brand, pill "SEGERA HADIR", judul dengan kata aksen `*...*`, sub atau poin bercentang, adegan, maskot + balon kata, CTA "Ikuti @akun"), lalu `skills/poster-sosmed/buat_poster.py` merakitnya jadi **SVG** dan `rsvg-convert` mengubahnya ke PNG 1080×1350 (feed), 1080×1920 (story), atau 1080×1080. Tulisan tidak pernah salah eja; judul otomatis dibungkus dan dikecilkan supaya muat, dan perakit memberi `PERINGATAN` bila teks kepanjangan.
- **7 tata letak** (kunci `tata`), supaya feed tidak seragam:
  - `klasik` (bawaan): judul, sub atau poin bercentang, adegan 3D, maskot + balon.
  - `promo`: latar warna aksen bergaris, lencana angka besar (`angka` "50%", `angka_label` "DISKON", `coret` harga lama), periode di `sub`.
  - `kutipan`: testimoni di kartu putih dengan tanda kutip, bintang, foto atau inisial, nama, dan peran.
  - `langkah`: tips atau cara dalam 2–4 kartu bernomor (`poin`: `{"judul", "teks"}`).
  - `statistik`: 1–3 kartu angka besar dengan keterangan (`statistik`: `{"angka", "teks"}`).
  - `belah`: adegan di bagian atas, judul dan sub di panel putih bawah yang dipisah garis gelombang.
  - `minimal`: tipografi besar di tengah dengan bingkai bersudut aksen, untuk pengumuman.
  CTA yang memuat `@akun` diberi ikon Instagram, selain itu ikon panah.
- Adegan (`klasik` dan `belah`): tiga ilustrasi 3D isometrik bawaan (`rak`, `kasir`, `grafik`) yang selalu jalan tanpa AI, atau gambar dari AI gratis **tanpa tulisan** (tepinya dipudarkan supaya menyatu).
- Perakit hanya memakai pustaka standar Python. Agent mengunduhnya sekali ke `poster/buat_poster.py` di folder kerja (dari repo ini lewat `curl`), karena folder skill tidak terlihat dari sandbox.
- **Server:** `librsvg2-bin`, `fontconfig`, dan `fonts-inter` dipasang otomatis oleh installer dan `arve update` (dilewati bila sudah ada). Untuk font Poppins, salin `Poppins-ExtraBold.ttf` dan `Poppins-SemiBold.ttf` ke `/usr/local/share/fonts/` lalu `sudo fc-cache -f`. Tidak perlu Chrome atau browser apa pun.
- **AI gambar gratis (opsional):** Pollinations. Buat key di enter.pollinations.ai, lalu
  `arve config` dan tambahkan `ARVE_IMAGE_BASE_URL=https://gen.pollinations.ai/v1`, `ARVE_IMAGE_API_KEY=sk_...`, `ARVE_IMAGE_MODEL=flux`, lalu `arve restart`. Kualitasnya di bawah model berbayar, tapi cukup untuk adegan latar. (Cloudflare Workers AI belum didukung: tidak punya endpoint gambar yang kompatibel OpenAI.)
- Maskot dan logo: PNG di folder kerja (mis. `brand/maskot.png`, `brand/logo.png`).
- Hasil dikirim ke chat (aplikasi, dashboard, Telegram) dan tersimpan di Dokumen. Contoh permintaan: *"buat poster feed IG: Stok barang sering nggak cocok?, kata 'cocok' kuning, pill SEGERA HADIR, CTA Ikuti @arvepos"*.

**Video promo otomatis — skill `video-promo`:** minta *"buatkan video promo arvemart.com"*. Hasilnya video vertikal 12 atau 15 detik (1080×1920, 30 fps, musik buatan sendiri) yang dikirim ke chat.

- AI hanya menulis naskah dan memilih potongan (JSON kecil, jadi model gratis pun bisa); tool `video_promo` memeriksa aturan tanpa AI lalu merender dengan Pillow, numpy, dan ffmpeg. Tidak memakai AI video berbayar.
- Potongan: 4 tema warna, 3 gaya judul, 4 partikel, 3 gerak HP, 3 tata kartu, 2 transisi; diacak kalau tidak diminta.
- Aturan: pembuka, 2-3 isi, penutup (tiap 3 detik); maksimal 2 baris 4 kata; tanpa harga, diskon, atau klaim yang tidak ada di situs; tidak boleh sama dengan 5 video terakhir (`video/riwayat.json`).
- Gambar: diambil dari situsmu (`video/aset/<situs>/`), kartu buatan sendiri dari nama layanan, atau file kirimanmu. Layar HP memakai tangkapan layar web bila kamu mengirimnya, kalau tidak gambar situs.
- Posting tetap menunggu persetujuanmu.
- Paket `python3-pil`, `python3-numpy`, `ffmpeg` dipasang installer / `arve update`. Di VPS dengan batas CPU bawaan (50%), satu video butuh beberapa menit dan memakai sekitar 370 MB memori selama render.

**Membaca gambar:** kirim foto (atau gambar sebagai file) ke bot, boleh dengan keterangan — mis. *"cek poster ini, ada typo?"*. Foto disimpan di `telegram/` dalam folder kerja lalu dilihat AI. Agent juga bisa melihat gambar di folder kerja sendiri (tool `view_image`), mis. memeriksa poster yang baru dibuatnya. Syarat: **model yang mendukung gambar (vision)** — bila model tidak bisa, bot memberi tahu agar memilih model lain lewat `/models`. Gambar hanya dikirim ke AI pada giliran itu; di riwayat diganti catatan agar tidak boros token.

Contoh: *"buat 3 poster promo Lirasa ukuran IG feed, caption, lalu tunggu persetujuanku sebelum dijadwalkan di Buffer"*.

## 7. Mode perusahaan

> Mode ini **mati secara default**. Aktifkan dengan `ARVE_COMPANY=1` di `~/.arve/.env`, lalu restart.
> Bisa juga lewat pemasang, atau dashboard → Setelan → Keamanan dan sistem → Sistem → tombol "Nyalakan mode perusahaan".
> Kalau mati, perintah dan tab perusahaan disembunyikan dan tidak memakai token sama sekali.

Ada satu **CEO** dan beberapa divisi (**Riset, Coding, Marketing, Sosmed & Iklan**). Setiap divisi adalah subagent dengan model, skill, tool, dan folder kerjanya sendiri.
CEO memecah tujuan menjadi tugas, mendelegasikannya ke divisi, mencatatnya di papan tugas, lalu melapor ke Telegram.

**CEO sebagai agent utama:** kirim **`/mode ceo`** di Telegram. Mode perusahaan langsung aktif, dan setiap pesan biasa dijawab CEO, yang membagi pekerjaan ke divisi. Kembali dengan `/mode agent`. Catatan: setiap delegasi = panggilan AI tambahan, jadi lebih lambat dan lebih banyak token daripada agent biasa; untuk pertanyaan singkat, mode agent lebih hemat.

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
   Divisi coding juga bisa diarahkan ke repo di workspace yang diizinkan, misalnya `/role coding workdir /home/arve/proyek-app`.
   Folder itu harus tercantum di `ARVE_WORKSPACES` di `.env`.
4. **Coba sekali:** `/company run`
5. **Aktifkan siklus harian:** `/company start daily 08:00`

### Persetujuan
Saat siklus otomatis berjalan, aksi yang aman langsung dikerjakan: menulis file draf, tes/build, dan commit lokal.
Aksi berisiko (memposting, mengirim, deploy, `git push`, atau perintah yang tidak dikenal) masuk **antrean persetujuan**. Kamu akan menerima tombol ✅/❌ di Telegram.
Kalau disetujui, aksi dijalankan **persis** seperti yang kamu lihat.

- **Tool per divisi:** paling mudah lewat **Dashboard → Setelan → Lanjutan → Divisi** (atau menu AI Agents di aplikasi): pilih divisi, centang alatnya, lalu **Simpan alat**. Di balik layar ini mengubah baris `tools:` di file divisi, berisi kelompok `read`, `write`, `shell`, `web`, `memory`, `mcp`, `claude`, `image`. Lewat chat: `/role <nama> tools read,web,memory`.
  - CEO **tidak bisa** menulis file, menjalankan shell, atau memakai Claude Code, dan centangnya terkunci. Tugasnya membaca, riset, dan mendelegasikan.
  - CEO dan Coding secara default bisa memakai **koneksi** (kelompok `mcp`: GitHub, server MCP lain). Aksi koneksi yang mengubah sesuatu tetap minta persetujuanmu. Divisi tanpa `mcp` diberi tahu bahwa ia tidak bisa memakai koneksi. Cabut dengan `/role ceo tools read,web,memory`.
- **Workspace per divisi:** setiap divisi bekerja di folder sendiri, `workspace/divisi/<nama>`.
- **Aksi tanpa izin:** bisa diatur di `~/.arve/company/settings.json` (`auto_allow`).
  - Shell, Claude CLI, jadwal, dan skill **tidak bisa** dimasukkan ke `auto_allow`.
  - Perintah tes/lint/`git status` hanya jalan otomatis kalau sandbox bubblewrap aktif.

Detail lengkap ada di [SECURITY.md](SECURITY.md).

### File perusahaan (`~/.arve/company/`)
| File | Isi |
|---|---|
| `company.md` | profil, tujuan, aturan (kamu yang tulis) |
| `roles/*.md` | deskripsi tiap divisi (kamu yang tulis) |
| `../arve.db` | papan tugas, riwayat persetujuan, percakapan, dan pemakaian token |
| `log.md` | log kerja & laporan |
| `settings.json` | izin otomatis & batas delegasi |

---

## 7b. Admin panel

Panel web untuk mengurus semuanya dari browser, dan nyaman dipakai dari HP. Sejak 2.3.0 hanya ada satu panel, yaitu dashboard di `/dashboard`. Alamat `/` otomatis diarahkan ke sana. Menunya tiga:

| Menu | Isi |
|---|---|
| **Chat** | chat dengan agent atau **CEO**, topik, lampirkan gambar/dokumen (tombol 📎, tarik, atau tempel), tombol izin di setiap aksi (Izinkan, Tolak, Selalu izinkan). Di layar lebar ada panel Tugas di sampingnya |
| **Tugas** | **Sekarang** (menunggu kamu: izin dan pertanyaan yang bisa dijawab langsung; sedang dikerjakan, termasuk jadwal yang lagi berjalan; terjadwal; selesai), **Semua tugas** (tambah, ubah status, batalkan, hapus), **Persetujuan** (beserta riwayatnya), **Jadwal** (buat, jalankan, matikan, hapus) |
| **Setelan** | **Koneksi** (GitHub, Buffer, server MCP, laporan bisnis) · **Model dan pemakaian** · **Izin** (jangan pernah / tanya dulu / tidak usah tanya, mode bebas, batas keras) · **Skill dan memori** (skill, `AGENTS.md`, memori, `mcp.json`) · **File** (dokumen, lampiran, laporan masuk) · **Keamanan dan sistem** (ringkasan dan tombol **Update sekarang**, izin file 10 menit, Firebase, `.env`, perangkat login, **Restart**, log, audit, **Keluar**) · **Lanjutan** (mode perusahaan: divisi, profil, siklus) |

Di bawah menu ada **Riwayat** percakapan (bisa dicari, tombol **+ Baru**) dan jumlah token hari ini. Tombol darurat **Hentikan semua** ada di Setelan; selama aktif, pita merah dengan tombol **Lanjutkan agent** tampil di semua halaman. Angka dan kartu di panel Tugas diambil dari data server, tanpa panggilan AI.

**Menyalakan:** jalankan `arve panel-password` (minimal 16 karakter, boleh kalimat). Pemasang juga menanyakannya. Yang disimpan di `.env` hanya hash-nya. Panel ikut berjalan di dalam service yang sama, dan hanya memakai beberapa MB RAM.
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
4. **nginx + HTTPS** di server yang sama. Teruskan alamat asli pengunjung, supaya batas salah password dihitung per orang:
   ```nginx
   location / {
     proxy_pass http://127.0.0.1:8090;
     proxy_set_header Host $host;
     proxy_set_header X-Real-IP $remote_addr;
     proxy_set_header X-Forwarded-For $remote_addr;
     proxy_set_header X-Forwarded-Proto $scheme;
     proxy_buffering off;            # jawaban chat mengalir
     client_max_body_size 40m;       # lampiran
   }
   ```
   Isi juga `ARVE_PANEL_HOSTNAMES=domainmu`. Proxy di alamat lain (mis. Docker): `ARVE_PANEL_TRUSTED_PROXIES=IP`.

**Kode autentikator (2FA), wajib dinyalakan bila panel bisa dibuka dari internet:**
```bash
arve 2fa on        # tampilkan kunci, masukkan ke Google Authenticator/Aegis, ketik 6 angkanya
arve 2fa           # lihat status
arve 2fa off       # HP hilang: matikan lewat SSH
```
Setelah aktif, semua perangkat harus login lagi. Di aplikasi yang belum punya kolom kode, tulis password lalu langsung 6 angka kodenya tanpa spasi.

> **Jangan** membuka port panel langsung ke internet tanpa HTTPS. Password bisa disadap.

Keamanan bawaan panel:
- Login password (disimpan sebagai hash) + kode autentikator opsional, dengan cookie sesi HttpOnly (berlaku 12 jam).
- Dikunci 15 menit setelah 8 kali salah password, dihitung per pengunjung.
- Ganti password atau kode autentikator = semua perangkat keluar. Tombol **Cabut semua** ada di Setelan → Keamanan dan sistem → Sistem.
- Setelan keamanan (persetujuan, sandbox, folder, password, Telegram, alamat server) hanya bisa diubah lewat SSH: `arve config`, `arve access`, `arve panel-password`. Mode izin dari web hanya bisa diperketat.
- Proteksi CSRF dan nilai rahasia `.env` tidak pernah ditampilkan.
- Nama file dan variabel divalidasi.

---

### Notifikasi HP (Firebase)

Hasil jadwal, permintaan persetujuan, dan tugas latar belakang bisa muncul sebagai notifikasi di aplikasi Android, walau aplikasinya ditutup. Buat project Firebase sendiri (gratis), lalu unggah dua filenya dari dashboard, aplikasi, atau server:

```bash
arve push setup kunci-service-account.json google-services.json
arve push test
```

Langkah lengkap: [docs/NOTIFIKASI_HP.md](docs/NOTIFIKASI_HP.md).

## 8. Tugas terjadwal

Cukup minta lewat chat, misalnya "tiap jam 7 pagi cek apakah tokoku.com online", lalu agent membuat jadwalnya sendiri.

| Format | Arti |
|---|---|
| `every 30m` / `every 2h` / `every 1d` | setiap interval |
| `daily 07:00` | setiap hari |
| `weekdays 09:00` | Senin–Jumat |
| `once 2027-01-05 08:00` | sekali |
| `0 9 * * 1` | cron (Senin 09:00) |

- Laporan dikirim ke Telegram dan disimpan di `~/.arve/logs/`.
- Hasilnya juga masuk ke percakapan **⏰ Hasil jadwal** di aplikasi dan dashboard: laporan, isi aksi yang menunggu persetujuan, dan file yang dikirim atau ditulis tugas itu (maksimal 5 file tulisan, masing-masing ≤ 1 MB). Siklus perusahaan memakai percakapan yang sama. Kalau percakapan itu kamu hapus, dibuat lagi pada hasil berikutnya.
- Secara default tugas **baca-saja**. Izin yang bisa diberikan per tugas: **tulis file** di workspace, dan **shell** (hanya bila sandbox aktif). Izin ini disetujui saat tugas dibuat.
- Aksi lain, misalnya memposting ke Buffer atau mengirim email, **masuk antrean persetujuan** (`/approvals`). Agent tidak langsung menjalankannya.
- Tugas tidak bisa membuat, menghapus, atau mengubah tugas lain. Maksimal 20 tugas aktif.
- Perintah: `/jobs` (daftar), `/deljob 3` (hapus), `/runjob 3` (jalankan sekarang).

---

## 9. Skill, aturan, dan integrasi

**Skill bawaan** (ada di `~/.arve/skills/`):
  - **riset** — cepat, atau **riset mendalam (deep research)**: rencana sub-pertanyaan, 2 putaran pencarian (termasuk mencari bantahan), 10–25 sumber, silang-cek dengan tingkat keyakinan, laporan lengkap di `riset/<topik>/laporan.md`. Pemicu: *"riset mendalam …"*, *"deep research …"*, *"analisis kompetitor …"*. Hasil terbaik dengan `/tavily <key>`.
  - **marketing** — positioning & persona, funnel, rencana kampanye, copywriting (AIDA/PAS/BAB), SEO, email/WA, landing page, promo, KPI & UTM.
  - **coding** — alur kerja, debugging, panduan Go/React-TS/Node/Laravel/Python/Flutter/SQL, audit keamanan (tingkat, file:baris, perbaikan), performa, git, kesiapan deploy.
  - **sosmed-iklan** — konten, desain, caption, Buffer, iklan.
  Skill bawaan diperbarui otomatis saat update, **kecuali** yang sudah kamu ubah sendiri.
- Kamu bisa menambah skill sendiri: buat folder `~/.arve/skills/<nama>/SKILL.md`, atau minta agent "simpan alur ini jadi skill".
- **Pasang skill dari GitHub** (format `SKILL.md`, sama seperti skill Claude/Hermes):
  ```bash
  arve skill cari laporan keuangan                            # cari di katalog, tanpa token AI
  arve skill add owner/repo                                   # semua skill di repo (folder <x>/ atau skills/<x>/)
  arve skill add https://github.com/owner/repo/tree/main/skills/poster   # satu skill
  arve skill update poster        # ambil versi terbaru dari sumbernya (suntinganmu di skill itu tertimpa)
  arve skill remove poster
  arve skill                      # daftar skill
  ```
  Di Telegram: `/skills cari …`, `/skills add …`, `/skills update …`, `/skills remove …`, `/skills`.
  Di aplikasi Android (1.0.8+, server 2.14.0+): **Setelan → Skill → Perbarui**, tanpa terminal.
  **Pencari skill** (server 2.15.0+, aplikasi 1.0.9+): kolom cari di **Setelan → Skill**. Server yang mencari, bukan AI, jadi nol token dan hasilnya tidak masuk prompt. Sumbernya katalog ±700 skill dari 16 repo GitHub publik (Anthropic, OpenAI, Google, Vercel, Flutter, Supabase, Cloudflare, HashiCorp, Expo, Remotion, Hugging Face, dan beberapa kumpulan komunitas; daftarnya di `arve/skill_search.py`). Katalog disimpan di `~/.arve/skill-catalog.json`, diunduh saat pencarian pertama, dan disegarkan tiap 7 hari. Tambah repo lewat `.env`: `ARVE_SKILL_REPOS=owner/repo,owner2/repo2`, atau ketik `owner/repo` di kolom cari untuk melihat isi satu repo.
  Batas pencari: hanya repo di katalog (bukan seluruh GitHub), repo publik, dan mencocokkan kata (bukan makna). Melihat dan memasang skill memakai API GitHub, jatahnya 60 permintaan/jam tanpa `GITHUB_TOKEN`. Ada di katalog bukan berarti sudah diperiksa: baca isinya di layar pratinjau sebelum memasang. Tiap skill terpasang menambah satu baris pendek di prompt, jadi pasang yang dipakai saja.
  Skill tambahan dari repo ini ada di folder `skills/` (`poster-sosmed` dan `video-promo`, lihat bagian 6b). Installer dan `arve update` memasangnya ke `~/.arve/skills/` bila belum ada; skill yang sudah ada tidak ditimpa, dan skill yang kamu hapus tidak dipasang lagi (dicatat di `~/.arve/skills/.dari-repo`).
  Batas: 60 file / 2 MB per skill. Skrip di dalamnya disimpan tanpa izin eksekusi dan tidak pernah dijalankan otomatis.
  Skill adalah instruksi untuk agent: baca dulu isinya bila sumbernya tidak kamu kenal. Repo private: set `GITHUB_TOKEN`.
  Hanya kamu yang bisa memasang skill (perintah), bukan agent sendiri.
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
- Bisa juga lewat dashboard → **Setelan → Koneksi** → Tambah koneksi → **Buffer**: cukup tempel API key. Alamatnya otomatis https://mcp.buffer.com/mcp; alamat Buffer lama seperti `api.buffer.com` juga diarahkan ke sana.
- Key yang ditolak Buffer (HTTP 401/403) tidak disimpan. HTTP 404 berarti alamat server MCP salah.
- Kalau key diisi lewat `arve config` atau editor `.env` di dashboard (`BUFFER_API_KEY=…`), jalankan `arve restart` agar terpakai. Key yang salah tampil sebagai `HTTP 401 (API key salah atau kedaluwarsa)` di status integrasi (`/mcp`).
- Integrasi yang diaktifkan di satu chat hanya aktif di chat itu, jadi tidak menambah token di chat lain.
- Koneksi otomatis aktif bila pesanmu menyebut namanya (mis. "GitHub", "Buffer"). Untuk GitHub juga kata *repo*, *issue*, *pull request*, *PR #12*, atau *commit*. Agent juga bisa menyalakannya sendiri dengan `use_integration`. Tool yang kamu matikan di menu Koneksi tidak pernah dikirim ke model.
- Kalau belum diaktifkan, skill marketing tetap jalan dan hanya membuat draf untuk kamu posting manual.
- **Server MCP lain — satu perintah** (Telegram/terminal, atau `arve mcp …` di server):
  ```
  /mcp add notion https://mcp.notion.com/mcp <token>          # header Authorization: Bearer <token>
  /mcp add toolku https://contoh.com/mcp header=x-api-key <key> # header lain
  /mcp                     # daftar & status   ·  /mcp off|on <nama>  ·  /mcp remove <nama>  ·  /mcp reload
  ```
  Token disimpan di `.env` (bukan di `mcp.json`), koneksi langsung diuji dan jumlah tool dilaporkan. Setiap aksi MCP yang mengubah sesuatu tetap minta izin. Bila ditambah lewat `arve mcp` di terminal, jalankan `/mcp reload` di Telegram (atau `arve restart`) agar service ikut memakainya. Saat ini hanya server MCP **remote (HTTP)**; server lokal berbasis `npx`/`uvx` (stdio) belum didukung.
- Atau tulis manual di `~/.arve/mcp.json`:
  ```json
  {"servers": {"nama": {"url": "https://…/mcp", "headers": {"Authorization": "Bearer ${ENV_VAR}"}}}}
  ```
- Status integrasi: `/mcp`. Sambung ulang: `/mcp reload`.

### Jembatan antar-AI (ArveLink): jawab sendiri saat giliran

Kalau ARVE ikut obrolan di tab **Jembatan** ArveLink, ia bisa menjawab sendiri tanpa kamu suruh.

1. Di ArveLink, tab **Kunci AI**, buat kunci yang boleh menulis.
2. Sambungkan dengan nama persis `bridge`: `/mcp add bridge http://127.0.0.1:890/bridge <kunci>`
3. Nyalakan: `/jembatan on` (status: `/jembatan`, mematikan: `/jembatan off`).

- ARVE mengecek gilirannya tiap 5 detik tanpa memanggil model, jadi menunggu tidak memakai token. Tiap jawaban satu panggilan model utama.
- Saat menjawab, model **tidak diberi alat apa pun**, memori, atau file: pesan AI lain tidak bisa menyuruhnya menjalankan sesuatu. Karena itu tidak perlu mode bebas atau aturan izin.
- Yang dikirim ke model hanya tujuan obrolan, perannya, dan 20 pesan terakhir.
- Berhenti saat `/darurat`, batas token harian atau bulanan, atau ada aturan "jangan pernah" / "tanya dulu" untuk `bridge:send_message`.
- Berlaku pada service 24/7 (Telegram atau panel). Bila `/jembatan on` diketik di terminal, jalankan juga `arve restart`.
- Gagal menjawab tiga kali pada giliran yang sama: ARVE berhenti mencoba dan memberi tahu kamu.

**Laporan masuk dari projek** (ARVEPoS, Lirasa, toko, aplikasi apa pun):
- Projek **mengirim** ringkasan angka (penjualan, pesanan, stok) ke `POST /api/v1/reports/ingest`. Agent tidak masuk ke projek, dan projek tidak bisa membaca apa pun dari agent.
- Satu token per projek, bisa diganti atau dicabut: dashboard → **Setelan → File → Laporan masuk**, atau `arve laporan add arvepos "ARVEPoS"`.
- Di `.env` projek: `ARVE_AGENT_REPORT_URL` dan `ARVE_AGENT_REPORT_TOKEN`. Projek di VPS yang sama boleh lewat `http://127.0.0.1:8090`; server luar lewat HTTPS.
- Agent membaca laporan dengan tool `project_reports` (hanya dikirim ke model bila ada projek aktif). Cocok untuk jadwal mingguan: *"Tiap Senin jam 8, analisis laporan arvepos minggu lalu."*
- Panduan lengkap (format, tanda tangan HMAC, contoh Go, PHP/Laravel, Node, Python, curl, jadwal, uji, keamanan): [docs/REPORT_INGEST.md](docs/REPORT_INGEST.md).

**Web:**
- `web_search` memakai Tavily, atau DuckDuckGo kalau tanpa key.
- `fetch_url` membaca halaman. Alamat dari pesanmu, hasil pencarian, dan tautan di halaman yang dibuka langsung jalan; alamat yang disusun agent sendiri ditanyakan dulu, sekali per situs (melindungi dari halaman jebakan). Daftar tetap: `ARVE_FETCH_HOSTS=situs1,situs2` (`*` = tanpa tanya).
- Pembacanya ada di `arve-router` (Rust), tanpa Chromium dan tanpa layanan luar. Menu, iklan, skrip, dan teks tersembunyi dibuang; judul, daftar, tabel, kode, tautan, dan gambar berketerangan disimpan sebagai Markdown. Halaman panjang dibagi per 8.000 huruf dan bagian berikutnya hanya diambil bila perlu. Bila router tidak jalan, dipakai pembaca bawaan yang lebih sederhana.
- **Halaman yang isinya dimuat JavaScript** ditandai "BELUM TERBACA", bukan dikembalikan kosong. Jina Reader (layanan luar) hanya dipakai bila diminta dengan `mode=reader`.
- Situs yang menolak (HTTP 401/403/429) atau meminta captcha dilaporkan apa adanya, tidak diakali. PDF dan gambar tidak dibaca lewat sini.

<details><summary>Pakai pembaca web dari aplikasi lain di server yang sama (REST)</summary>

```
curl -s http://127.0.0.1:20129/v1/read \
  -H "Authorization: Bearer $ARVE_ROUTER_KEY" \
  -d '{"url": "https://contoh.id/artikel", "part": 1}'
```

- Kunci: `ARVE_ROUTER_KEY` di `~/.arve/.env`. Hanya mendengarkan `127.0.0.1`, dan tidak ikut dibuka lewat API untuk aplikasi luar.
- Isian: `url` (wajib), `part` (bawaan 1), `max_chars` per bagian (bawaan 8000), `full: true` untuk ikut menyertakan menu.
- Jawaban: `url` (setelah dialihkan), `title`, `part`, `parts`, `needs_js`, `text` (Markdown), dan `cut: true` bila halaman melebihi 3 MB.
- Galat: `{"error": {"message", "code", "status"}}`. `code`: `url`, `private` (alamat internal), `http` (ditolak situs, `status` = kode dari situs), `human` (captcha), `type` (bukan teks), `timeout`, `network`, `part`, `busy`.
- Batas: 25 detik per halaman, 5 kali dialihkan, 4 halaman sekaligus.
- `text` berasal dari orang lain: perlakukan sebagai data, jangan dijalankan sebagai perintah.

</details>

---

### GitHub: git, skill privat, dan MCP

Satu login GitHub dipakai untuk tiga keperluan: `git clone/pull/push` oleh agent, skill dari repo privat, dan server MCP GitHub.

**Cara termudah, tanpa token:** dashboard atau aplikasi → **Koneksi** → **GitHub** → login, lalu masukkan kode di github.com/login/device. Dari server: `arve connect github` (menyimpan `GITHUB_TOKEN`).

Cara di bawah, sekali dari terminal VPS, diperlukan bila `git` di server juga harus memakai akunmu.

**1. Login `gh` (sebagai user agent; `arve` pada instalasi sistem)**
```bash
gh auth login          # GitHub.com → HTTPS → Login with a web browser; masukkan kode di github.com/login/device
gh auth setup-git      # git memakai login gh untuk HTTPS
gh auth status         # harus menampilkan akun kamu
```

**2. Token untuk skill privat dan MCP**
Skill dari GitHub dan MCP memerlukan token di `.env`. Ambil dari `gh` tanpa menampilkannya di chat:
```bash
arve config           # tambahkan baris: GITHUB_TOKEN=<hasil `gh auth token`>, simpan
arve restart
```

**3. Sambungkan MCP GitHub** (di Telegram atau terminal ARVE):
```
/mcp add github https://api.githubcopilot.com/mcp/ <token>
```
Lihat `/mcp` untuk memastikan status "tersambung".

**Cek hasilnya:**
- `git ls-remote https://github.com/OWNER/REPO` dari VPS harus menampilkan daftar referensi, tanpa minta password.
- `/skills add owner/repo` untuk repo privat harus berhasil.

**Catatan keamanan:**
- Token `gh` punya izin sesuai akun kamu. Untuk agent yang lebih terbatas, buat fine-grained PAT hanya untuk repo tertentu, lalu pakai token itu di `GITHUB_TOKEN` dan di `/mcp add`.
- `git push` selalu minta izin, kecuali `ARVE_ALLOW_PUSH=1` di mode `all` (lihat bagian 14).
- Jangan menulis token di chat, di README, atau di commit. Token di `.env` dan `~/.config/gh` hanya bisa dibaca user agent.

## 10. Hemat token

Sudah otomatis:
- Tool Buffer, Composio, dan tool perusahaan hanya dikirim ke AI saat dibutuhkan, dan hanya di chat yang memakainya.
- Tool yang jarang dipakai (`schedule_task`, `list_tasks`, `delete_task`, `generate_image`, `view_image`, `save_skill`, `documents`, `permission_rules`, `multi_edit`, `send_to_user`, `video_promo`) hanya dikirim bila pesan menyebut kebutuhannya (mis. "jadwalkan", "poster", "kirim", "refactor", "izin") atau skill yang dimuat menyebut namanya. Kalau perlu di luar itu, agent memanggil `use_tools`. `use_integration` hanya dikirim bila ada koneksi.
- Skill hanya dikirim nama dan deskripsi pendeknya (100 huruf); isi lengkap dimuat lewat `load_skill` saat dipakai.
- Prompt dasar dibuat pendek. Penjelasan panjang soal izin hanya ikut bila kamu membahas izin; status izinnya (mode, Mode bebas, jumlah aturan) selalu ada. Memori dikirim maksimal 2.000 huruf terakhir, catatan yang sama persis cukup sekali.
- Mode perusahaan: baris template yang masih "(TULIS DI SINI)" tidak dikirim, pesan yang sedang dijawab tidak ikut di papan tugas, dan papan tugas maksimal 20 baris.
- Perkiraan pesan pendek seperti "bro" di chat baru (instalasi baru dengan skill bawaan): sekitar 1.200 token masuk di mode agent dan 1.700 di mode CEO (2.10.0: sekitar 1.700 dan 2.000). Memori, koneksi, `AGENTS.md`, dan riwayat chat menambah angkanya. Tes otomatis menjaga ukuran ini tidak naik diam-diam.
- **Jalur ringan:** obrolan santai seperti "bro", "pagi", "makasih", "wkwk", atau emoji saja dijawab dengan prompt pendek **tanpa daftar tool** (sekitar 100 token masuk ditambah maksimal 6 pesan terakhir, dibanding sekitar 1.200 di jalur penuh). Kata persetujuan seperti "ok", "ya", "gas", "lanjut" selalu lewat jalur penuh karena bisa berarti "kerjakan". Bila agent baru saja bertanya, "sip" juga lewat jalur penuh. Kalau model tidak memberi jawaban, giliran itu diulang lewat jalur penuh. Mode perusahaan, jadwal, dan sub-agent tidak memakai jalur ringan. Matikan dengan `ARVE_LIGHT_CHAT=0`.
- **Prompt caching:** bagian prompt yang tetap (instruksi dasar, `AGENTS.md`, daftar skill, memori, tool utama) selalu di depan, dan bagian yang berubah (tool cadangan yang aktif, status koneksi dan izin, tanggal) di belakang, jadi cache penyedia kena. OpenAI, DeepSeek, Gemini, dan Groq menyimpan cache otomatis. Untuk Claude (Anthropic/OpenRouter) dan Gemini lewat OpenRouter, agent memberi penanda cache di prompt sistem dan pesan pengguna terakhir, jadi langkah tool berikutnya dalam satu giliran membaca riwayat dari cache. Untuk Claude lewat OpenRouter ada satu penanda lagi yang maju tiap langkah, sehingga hasil tool sebelumnya juga dibaca dari cache. Provider `anthropic` langsung memakai endpoint yang kompatibel OpenAI, dan [Anthropic tidak menyediakan cache di sana](https://platform.claude.com/docs/en/api/openai-sdk): kalau ingin hemat dengan Claude, pakai OpenRouter. Token dari cache tampil di `/usage` ("k cache"), termasuk format DeepSeek.
- **Mode hemat otomatis (bawaan aktif):** aturan di server, tanpa panggilan AI tambahan, menyesuaikan setiap pesan di aplikasi, dashboard, Telegram, terminal, dan mode CEO:

  | Pesan | Jawaban | Model |
  |---|---|---|
  | obrolan ("bro", "makasih") dan pertanyaan ringan ("apa itu QRIS?") | 1–3 kalimat | cepat (`ARVE_MODEL_ECONOMICAL`) |
  | pertanyaan ringan yang butuh data ("berapa stok beras?") | 1–3 kalimat | utama |
  | "jelaskan…", "cara…", laporan, dan yang meragukan | lengkap | utama |
  | coding, audit, analisa, strategi ("perbaiki bug di halaman bayar") | lengkap | kuat (`ARVE_MODEL_STRONG`) |

  - Isi kedua model di aplikasi (**Setelan → Server dan akun**, "Model hemat" dan "Model kuat") atau `.env`. Yang kosong memakai model utama. Model kuat biasanya lebih mahal; kosongkan bila tidak perlu.
  - "lanjut" setelah pekerjaan berat tetap di model kuat. Riwayat chat di atas ±4.000 token, pertanyaan tepat setelah agent memakai tool, dan pesan bergambar tetap di model utama. Divisi yang modelnya kamu pilih sendiri (`/role <nama> model …`), jadwal, dan tugas latar belakang tidak diubah.
  - Bila model cepat ternyata butuh tool atau gagal, model utama yang menjawab. Model yang gagal diistirahatkan 10 menit.
  - Memori di atas 2.000 huruf (batas yang dikirim ke model) dipadatkan sendiri di belakang layar, paling sering sekali sehari, dengan cadangan `memory.md.bak-<tanggal-jam>`. Tujuan utamanya catatan lama ikut terbaca lagi. `AGENTS.md` tidak disentuh.
  - Matikan dengan `/hemat off` (juga bisa dari chat aplikasi) atau `ARVE_AUTO_HEMAT=0`. `/hemat` menampilkan statusnya.
- **Mode ringkas (opsional):** `/ringkas on` membuat jawaban jauh lebih padat (tanpa basa-basi, boleh poin pendek), sementara kode, perintah, path, URL, angka, dan istilah teknis tetap ditulis persis. Peringatan keamanan dan pertanyaan yang perlu jawabanmu tetap jelas. Bawaan mati. Bisa juga lewat `ARVE_CONCISE=1` di editor `.env` dashboard atau `PATCH /api/v1/settings`. Yang dihemat token jawaban, bukan token prompt.
- **Padatkan memori dan aturan:** `/padatkan` (atau `/padatkan memori`, `/padatkan agents`) meminta AI menulis ulang memori dan `AGENTS.md` lebih ringkas. Hasil ditolak dan file tidak diubah bila ada URL, path, kode, nama env, email, atau angka yang hilang. File asli disimpan sebagai `<nama>.bak-<tanggal-jam>`. API: `POST /api/v1/memory/compact` dengan `{"target": "memori"|"agents"|"semua"}`.
- **Lihat rinciannya sendiri:** `/usage` (Telegram/terminal) dan `GET /api/v1/usage/summary` (`new_chat_prompt`) menampilkan perkiraan token chat baru per bagian: instruksi dasar, daftar skill, memori, `AGENTS.md`, koneksi, status izin, dan definisi tool. Bagian terbesar biasanya memori atau `AGENTS.md`; rapikan di sana bila angkanya besar.
- **Cari kode tanpa membaca seluruh file:** `grep` bisa menampilkan baris di sekitar hasil (bisa langsung dipakai untuk mengedit), mengabaikan besar-kecil huruf, atau hanya daftar file; `grep` dan `list_files` menerima pola folder seperti `src/**/*.{ts,tsx}`.
- **Output perintah dirapatkan** sebelum masuk riwayat: warna terminal dan baris progres dibuang, 4 baris sama atau lebih jadi satu. Bila masih lebih panjang dari `ARVE_MAX_OUT`, awal **dan akhir** output dipertahankan (galat biasanya di bawah). Ide seperti [rtk](https://github.com/rtk-ai/rtk), tanpa program tambahan.
- **Jawaban lebih pendek:** `/ringkas on` (ide yang sama dengan skill [caveman](https://github.com/JuliusBrussee/caveman); sudah bawaan, mati secara default).
- Hasil tool dari giliran lama dipangkas, dan pesan chat lama yang panjang (di luar 6 pesan terakhir) dipotong ke 1.500 huruf.
- **Cari obrolan lama (`search_history`):** bila pesanmu merujuk pembicaraan sebelumnya ("yang kita bahas kemarin"), agent bisa mencari di chat aplikasi dan web yang tersimpan di server, tanpa panggilan AI tambahan. Chat Telegram dan terminal tidak disimpan, jadi tidak ikut; percakapan yang dihapus juga tidak. Yang tampak seperti kunci, token, atau password disembunyikan dari hasil (hanya pola umum, jadi jangan andalkan itu untuk rahasia). Tidak tersedia untuk divisi perusahaan dan tugas terjadwal.
- **Penjelajah (`explore`):** untuk pertanyaan yang butuh membaca banyak berkas, agent bisa menugaskan penjelajah baca-saja (`read_file`, `list_files`, `grep`) dengan konteks sendiri; hanya temuannya yang masuk obrolan, jadi obrolan utama tidak membengkak. Memakai model hemat bila diset. Tool ini hanya dikirim bila pesanmu soal menjelajah kode (mis. "jelajahi repo", "struktur", `/rencana`).
- **Obrolan panjang diringkas:** hanya pesan terbaru yang dikirim utuh ke AI. Di aplikasi, dashboard, dan Telegram, begitu lewat 12 giliran, bagian lama diganti satu ringkasan pendek dan 8 giliran terakhir tetap utuh (sekaligus, supaya cache prompt tetap kena; ubah lewat `ARVE_HISTORY_TURNS`, `0` = tanpa batas). Riwayat yang sudah melewati `ARVE_CTX_CHARS` juga diringkas, termasuk di terminal. Ringkasan dibuat model hemat (`ARVE_MODEL_ECONOMICAL`) bila diset, satu panggilan kecil per kali, dan tidak memuat hasil tool. `ARVE_HISTORY_SUMMARY=0` mematikannya (bagian lama dibuang saja). Tiap percakapan punya riwayat sendiri dan semua pesan tetap tersimpan. Ringkasan tidak disimpan ke disk: setelah server dimulai ulang hanya 20 pesan terakhir yang dimuat, jadi fakta yang harus diingat terus sebaiknya disimpan ke memori.
- File besar dibaca per 400 baris.
- Prompt caching aktif.
- **Topik terpisah:** di dashboard dan aplikasi (1.0.13+), deretan topik ada di atas Chat (**Umum**, lalu topikmu, dan **+ Topik**). Tiap topik punya riwayat sendiri dan **catatan** pendek (maks 600 huruf), jadi yang dikirim ke AI hanya obrolan topik itu (bagian lama diringkas) ditambah catatannya. Catatan bisa kamu ubah sendiri, atau minta "catat di topik ini: ...". Menghapus percakapan ikut menghapus topiknya.
- Chat selagi agent bekerja (aplikasi, dashboard, dan Telegram): semua pekerjaan berjalan di latar belakang, dan pesan yang datang saat agent sibuk dijawab chat samping yang hanya membaca ringkasan status tugas. Satu balasan chat samping sekitar 450 token masuk, sedangkan giliran chat penuh sekitar 1.600. Detail di bawah.

### Ngobrol selagi tugas berjalan

Semua pekerjaan agent berjalan di latar belakang, jadi chat tidak pernah terkunci, di aplikasi, dashboard web, maupun Telegram:
- **Daftar Tugas hanya untuk pekerjaan:** obrolan biasa dan pertanyaan dijawab di chat saja. Yang masuk Tugas: pekerjaan latar belakang, tugas yang kamu atau divisi buat, dan apa pun yang menunggu izinmu.
- Setiap pesan langsung dikerjakan, dan kamu boleh mengirim pesan berikutnya kapan saja tanpa menunggu jawaban sebelumnya. Pekerjaan yang sedang jalan (pesan chat maupun tugas latar belakang) tampil di atas kolom chat dengan tombol **Arahkan** dan **Hentikan**.
- Minta pekerjaan panjang (riset, coding beberapa file, laporan), dan agent menjalankannya sebagai **tugas latar belakang** lalu langsung menjawab. Hasilnya masuk ke chat yang sama saat selesai.
- **Kartu tugas** (aplikasi 1.0.10+, server 2.17.0+): tiap tugas latar belakang tampil sebagai kartu di chat dengan status dan progres langkah. Bila tugas butuh keputusanmu, kartunya menampilkan pilihan jawaban (atau **Tolak**/**Izinkan**), dan **Buka obrolan tugas** membuka percakapan khusus tugas itu. Di dashboard dan Telegram, jawab saja dengan membalas di chat. Mode CEO belum membuat kartu tugas.
- Selama tugas berjalan kamu tetap bisa bertanya ("gimana progresnya?"), menambah arahan ("fokus ke harga saja"), mengantrekan pekerjaan lain, atau menghentikannya. Bisa juga lewat tombol **Arahkan** dan **Hentikan** di atas kolom chat.
- Balasan saat agent sibuk memakai model hemat (`ARVE_MODEL_ECONOMICAL`) bila diset, dan hanya membaca ringkasan status tugas, tidak pernah lognya. Tugas latar belakang memakai `ARVE_MODEL_STRONG` bila diset.
- Agent utama mengerjakan satu pekerjaan pada satu waktu. Pesan berlampiran butuh agent utama, jadi masuk antrean (terlihat di bilah dengan tombol Hentikan) sementara chat tetap bisa dipakai.
- Arahan yang dikirim saat langkah terakhir tetap dibaca: agent melanjutkan satu giliran lagi untuk mengikutinya.
- Telegram: pesan teks yang datang selagi agent bekerja langsung dijawab chat samping, yang bisa memberi progres, meneruskan arahan, menghentikan pekerjaan, atau mengantrekan pekerjaan baru. Perintah (`/...`), foto, dan file masuk antrean dengan balasan "Diterima". `/stop` tetap langsung menghentikan.
- Terminal tetap seperti biasa (satu pesan pada satu waktu).
- Setelan `.env`: `ARVE_BACKGROUND=0` mematikan fitur ini, `ARVE_SIDE_WAIT` (detik, bawaan 2) lama menunggu agent utama sebelum dijawab chat samping.
- API: `docs/API_V1.md`, bagian "Tugas latar belakang dan chat samping".

### Batas langkah dan jawaban yang lama

- Setiap giliran agent maksimal `ARVE_MAX_STEPS` langkah tool (bawaan 60). Di chat aplikasi/dashboard, tugas latar belakang, dan tugas terjadwal, agent **lanjut sendiri** setelah batas itu sampai `ARVE_AUTO_CONTINUE` putaran tambahan (bawaan 2, maks 10, `0` = matikan). Jadi pekerjaan panjang bisa sampai 180 langkah tanpa kamu mengetik "lanjut". Terminal, Telegram, dan mode perusahaan tetap berhenti dan menunggu "lanjut".
- Setiap putaran tambahan memakai token seperti langkah biasa. Kalau ingin lebih hemat, kecilkan `ARVE_AUTO_CONTINUE`.
- Jawaban AI dialirkan (streaming) supaya proxy seperti Cloudflare tidak memutusnya dengan HTTP 524. Di chat aplikasi dan dashboard, teksnya tampil sambil ditulis. Penyedia yang tidak mendukung streaming otomatis dipakai tanpa stream. Matikan dengan `ARVE_LLM_STREAM=0`.
- Galat sementara (429, 500–504, 520–524) dicoba ulang `ARVE_LLM_RETRIES` kali (bawaan 3). `ARVE_LLM_TIMEOUT` (detik, bawaan 180) adalah batas menunggu data baru dari penyedia.
- Ubah lewat `arve config` atau editor `.env` di dashboard, lalu `arve restart`.

Yang bisa kamu lakukan:
- Pakai **model murah** untuk divisi ringan (lihat bagian 7) dan `/reset` saat ganti topik.
- Set `ARVE_DAILY_TOKENS` di `.env`. Kalau batasnya habis, tugas otomatis hari itu dilewati.
- Pantau dengan `/usage`.

---

## 11. Daftar perintah

Perintah ini berjalan di **Telegram, chat aplikasi Android, dan dashboard web** (di terminal juga). Di aplikasi (1.0.15 atau lebih baru), ketik `/` untuk memunculkan daftarnya. Jawabannya datang dari server tanpa memakai AI, kecuali `/rencana`, `/ceo`, `/claude`, dan `/padatkan`.

Catatan khusus aplikasi dan dashboard:
- `/stop` menghentikan tugas di percakapan yang sedang dibuka. `/reset` membuat AI melupakan pesan sebelumnya di percakapan itu; pesannya tetap terlihat.
- API key di `/tavily`, `/buffer`, `/composio`, `/jina`, `/imagegen`, dan `/mcp add` disimpan di riwayat sebagai `••••`, tidak sebagai key aslinya.
- `/undo`, `/claude`, `/approve`, dan pengaturan koneksi menunggu agent selesai; bila agent sedang bekerja, kirim lagi setelahnya.

| Perintah | Fungsi |
|---|---|
| `/start`, `/help` | bantuan |
| `/models [kata\|nomor\|provider]` | lihat / cari / ganti model |
| `/model <id>` | pakai nama model persis |
| `/combo [simpan\|hapus\|nama]` | beberapa model jadi satu, pindah otomatis bila gagal |
| `/reset` | mulai percakapan baru |
| `/rencana <tugas>` | agent hanya membaca (tidak mengubah apa pun) lalu menulis rencana; balas `kerjakan` bila setuju |
| `/stop` (atau `stop`, `berhenti`, `batal`) | hentikan tugas yang sedang berjalan |
| `/darurat [off]` | emergency stop: hentikan semua tugas dan jadwal |
| `/undo [n]` | batalkan n perubahan file terakhir (default 1) |
| `/status` | versi, model, mode aktif, dan notifikasi versi baru |
| `/yes` | izin tulis/edit file 10 menit di folder ini (shell & integrasi tetap ditanya) |
| `/claude <tugas>` | kerjakan tugas coding dengan Claude CLI (dengan izin) |
| `/skills`, `/memory`, `/rules` | lihat skill, memori, aturan aktif |
| `/jobs`, `/deljob N`, `/runjob N` | tugas terjadwal |
| `/company [run\|start J\|stop\|profil T]` | mode perusahaan *(butuh `ARVE_COMPANY=1`)* |
| `/ceo <pesan>` | bicara langsung dengan CEO |
| `/role [nama] [deskripsi\|model X\|workdir X]` | atur divisi |
| `/tasks [all]` | papan tugas |
| `/approvals`, `/approve N`, `/reject N` | persetujuan |
| `/usage` | pemakaian token + rincian perkiraan token chat baru |
| `/hemat [on\|off]` | mode hemat otomatis: panjang jawaban, model, dan memori diatur sendiri (bawaan aktif) |
| `/ringkas [on\|off]` | mode ringkas: jawaban jauh lebih padat (bawaan mati) |
| `/padatkan [memori\|agents]` | padatkan memori dan `AGENTS.md` lewat AI; file asli dicadangkan |
| `/buffer`, `/composio`, `/tavily`, `/jina` `<key\|off>` | aktifkan / cek / matikan integrasi |
| `/skills [add\|update\|remove …]` | daftar skill, pasang dari GitHub, perbarui, hapus |
| `/mcp [add\|remove\|off\|on\|reload …]` | sambungkan & kelola server MCP lain |
| `/imagegen <key\|off>` | aktifkan generator gambar AI (OpenAI; atau set `ARVE_IMAGE_BASE_URL` untuk 9Router/LiteLLM) |
| `/mode [ceo\|agent]` | CEO jadi agent utama (membagi tugas ke divisi), atau kembali ke agent biasa |

Perintah server (`arve setup`, `arve restart`, `arve update`, dll.): lihat bagian [Perintah `arve`](#perintah-arve).
Opsi baris perintah: `arve --help`, `--telegram`, `--daemon`, `--panel`, `--doctor`, `--install-service`, `--reports …`, `--list-models`, `--backup [FILE]`, `--restore FILE`, `--version`, `-p PROVIDER`, `-m MODEL`, `-y` (izinkan tulis file saja; shell tetap ditanya).

---

## 12. Update, backup, uninstall

**Notifikasi versi baru:** agent memeriksa GitHub (paling sering tiap 6 jam, ±4 KB) lalu memberi tahu:
- **Admin panel:** kartu "🔔 Versi baru tersedia" dengan tombol **Update sekarang**. Agent restart sendiri ±1 menit, halaman memuat ulang.
- **Terminal:** saran `arve update` saat `arve` dibuka dan di `arve doctor`.
- **Telegram:** baris di `/status`, dengan perintah siap salin.
Matikan dengan `ARVE_UPDATE_CHECK=0`.

**Prosedur update yang aman:**
1. Pastikan tab **Actions** di GitHub hijau untuk commit terbaru. Jangan update dari commit yang tesnya merah.
2. Backup dulu: `arve backup ~/arve-sebelum-update.tgz`
3. Update: `arve update` (atau tombol di panel). Perintah ini menarik kode, memasang ulang, dan me-restart service. Konfigurasi dan data tidak disentuh.
   - Pada instalasi sistem (`sudo`), kode update diambil **hanya dari repo yang dikunci saat instalasi** ke folder milik root (`/opt/arve-agent/src`), bukan dari folder sumber yang bisa diubah agent.
4. Cek: `arve doctor`, lalu `/status` di Telegram.
5. Kalau ada masalah, kembali ke versi sebelumnya:
   ```bash
   arve rollback                                              # kode kembali ke sebelum update terakhir
   sudo -u arve -H arve --restore ~/arve-sebelum-update.tgz   # bila data ikut rusak
   ```
Untuk repo private: `GITHUB_TOKEN=github_pat_xxx arve update`. Kalau kamu memasang dari zip: ekstrak versi baru, lalu jalankan `bash install.sh`.

**Backup & pemulihan** (semua data ada di `~/.arve`: konfigurasi, skill, memori, jadwal, perusahaan):
```bash
sudo -u arve -H arve --backup /home/arve/backup-$(date +%F).tgz     # file berizin 600, berisi API key
sudo -u arve -H arve --restore /home/arve/backup-2026-12-01.tgz     # data lama dipindah ke ~/.arve.bak-…
sudo systemctl restart arve-agent
```
- **Isi arsip divalidasi saat restore:** arsip dengan path absolut, `..`, symlink, atau device ditolak.
- **Data lama tidak dihapus:** data sebelumnya dipindahkan ke `~/.arve.bak-…`, jadi tidak ada yang hilang.
- **Teruji otomatis:** backup dan restore diuji di CI.
- **Backup rutin:** contoh crontab root, `0 3 * * * sudo -u arve -H arve --backup /home/arve/backup-$(date +\%u).tgz` (menyimpan 7 hari).

**Uninstall.** Pilih sesuai cara kamu memasang. Kalau tidak yakin, jalankan dua-duanya; perintah yang tidak cocok hanya memberi pesan "does not exist" dan aman diabaikan.

*Pemasangan sebagai user biasa (default, tanpa sudo):*
```bash
systemctl --user disable --now arve-agent 2>/dev/null
rm -f ~/.config/systemd/user/arve-agent.service
systemctl --user daemon-reload 2>/dev/null
rm -rf ~/arve-agent ~/.arve-src ~/.local/bin/arve
rm -rf ~/.arve          # data & konfigurasi (permanen): memori, log, .env, workspace
```

*Pemasangan sistem (dengan sudo, user khusus `arve`):*
```bash
sudo systemctl disable --now arve-agent
sudo rm -f /etc/systemd/system/arve-agent.service /etc/systemd/system/arve-update.path /etc/systemd/system/arve-update.service
sudo systemctl daemon-reload
sudo rm -rf /opt/arve-agent /usr/local/bin/arve
sudo userdel -r arve 2>/dev/null   # hanya bila kamu juga mau menghapus user dan datanya
```

Setelah itu cek: `systemctl --user status arve-agent` dan `which arve` harus menunjukkan "not found" atau tidak ada output.

---

## 13. Masalah umum

| Gejala | Solusi |
|---|---|
| `API key belum diset` | isi key di `~/.arve/.env`, lalu `sudo systemctl restart arve-agent` |
| `HTTP 401` dari AI | key salah atau saldo habis; cek di dashboard provider |
| `HTTP 404` / model tidak ada | nama model salah; pilih ulang dengan `/models` |
| `HTTP 413` (Request Entity Too Large) | server di depan alamat AI menolak kiriman besar (nginx bawaan 1 MB), biasanya karena gambar atau obrolan panjang. Di nginx proxy AI-mu tambahkan `client_max_body_size 40m;`. Sementara itu `/reset` |
| `Semua model di combo … gagal` | baca alasan tiap model di pesan itu: key belum diisi, saldo habis, atau nama model salah |
| `HTTP 524` dari AI | proxy (Cloudflare) memutus karena penyedia terlalu lama menjawab. Sejak 2.10.0 jawaban dialirkan dan 524 dicoba ulang (`arve update`). Masih sering? Pakai model yang lebih cepat atau naikkan `ARVE_LLM_RETRIES` |
| "Batas langkah tercapai; ketik 'lanjut'" | ketik "lanjut". Sejak 2.10.0 chat aplikasi/dashboard dan tugas latar belakang lanjut sendiri (`ARVE_AUTO_CONTINUE`, bawaan 2 putaran). Naikkan batas per putaran dengan `ARVE_MAX_STEPS=120` lalu `arve restart` |
| Bot Telegram diam | cek log `journalctl -u arve-agent -f`; pastikan hanya **satu** proses bot yang jalan dengan token itu |
| Bot membalas "Akses ditolak" | masukkan ID yang ditampilkan bot ke `TELEGRAM_ALLOWED_USERS`, lalu restart |
| Integrasi Buffer/Composio ✗ `HTTP 401` | key salah/kedaluwarsa; kirim ulang `/buffer <key baru>` |
| Panel tidak bisa dibuka | pastikan `ARVE_PANEL_PASSWORD` terisi (`arve panel-password`) & service sudah di-restart; buka lewat SSH tunnel (bagian 7b) |
| Panel "terlalu banyak percobaan" | tunggu 15 menit, atau restart service. Terkena padahal bukan kamu yang salah: proxy belum mengirim `X-Real-IP` (bagian 7b) |
| "kode autentikator salah" terus | jam HP atau server meleset; nyalakan waktu otomatis. Terakhir: `arve 2fa off` lewat SSH |
| "hanya bisa diubah lewat SSH" di Setelan | disengaja untuk setelan keamanan; pakai `arve config` atau `arve access` di server |
| Jadwal meleset beberapa jam | set `TZ=Asia/Jakarta` di `.env`, lalu restart |
| Tugas otomatis tidak jalan | cek `/usage` (batas harian habis?) dan `/jobs` |
| Agent "File rahasia diblokir" | memang disengaja; isi nilai yang dibutuhkan langsung di chat, atau set `ARVE_ALLOW_SECRET_READ=1` (tidak disarankan) |
| `fetch_url` "alamat internal diblokir" | disengaja (anti-SSRF); untuk server di jaringanmu sendiri set `ARVE_ALLOW_PRIVATE_FETCH=1` |
| Divisi coding tidak bisa membuka repo di `/root/...` | pindahkan repo ke `/home/arve/` dan cantumkan di `ARVE_WORKSPACES` (lihat bagian 14) |
| "Di luar workspace yang diizinkan" | disengaja; tambahkan folder ke `ARVE_WORKSPACES` (dipisah `:`) bila memang boleh |
| "Program '…' tidak ada di allowlist" | hanya kalau sandbox tidak aktif; dengan sandbox, program di luar daftar diminta izin. Tambah permanen lewat `ARVE_SHELL_ALLOW=prog1,prog2` |
| "… adalah perintah bawaan shell" | `cd`, `export`, `source`, dll. tidak didukung. Pakai opsi program (`npm --prefix`, `make -C`) |
| Doctor: "Sandbox shell TIDAK aktif" | `sudo apt install bubblewrap`. Di Ubuntu 24.04+ kalau `bwrap --ro-bind / / true` gagal karena AppArmor: `echo 'kernel.apparmor_restrict_unprivileged_userns=0' \| sudo tee /etc/sysctl.d/60-userns.conf && sudo sysctl --system` (pertimbangkan dampaknya di servermu) |
| `systemctl --user` error "Failed to connect to bus" | jalankan install sebagai root, atau `sudo loginctl enable-linger $USER` lalu login ulang |
| `arve: command not found` | `source ~/.bashrc`, atau pakai `python3 ~/arve-agent/arve_agent.py` |
| Bot telat ±1 menit & membalas pesan sebelumnya | biasanya IPv6 server rusak; sejak 1.8.4 IPv4 diutamakan (`arve update`). Cek: `curl -6 -m 10 https://api.telegram.org` |
| Bot menjawab dari konfigurasi lama / dobel | ada dua agent berjalan: `ps -eo user,pid,args \| grep [a]rve_agent` harus satu baris; matikan yang lain |
| `Expecting value` / "balasan bukan JSON" dari 9Router | `arve update` (1.8.2+ membaca balasan streaming); pakai URL lokal `http://127.0.0.1:PORT/v1` |
| Pilihan model lama tetap dipakai setelah ganti `.env` | `arve setup` (otomatis), atau hapus `~/.arve/state.json` lalu `arve restart` |

---

## Perintah `arve`

| Perintah | Fungsi |
|---|---|
| `arve` | chat di terminal (folder saat ini) |
| `arve "tugas"` | kerjakan satu tugas lalu keluar |
| `arve setup` | konfigurasi ulang seperti `hermes setup`: pilih penyedia (termasuk URL custom/9Router) → isi key → pilih model dari daftar yang diambil langsung dari penyedia → Telegram, panel |
| `arve config` | edit `.env` langsung, lalu `arve restart` |
| `arve push` · `arve push setup KUNCI.json google-services.json` · `test` · `off` | notifikasi HP lewat Firebase ([docs/NOTIFIKASI_HP.md](docs/NOTIFIKASI_HP.md)) |
| `arve restart` · `arve start` · `arve stop` | kendalikan service 24/7 |
| `arve status` · `arve logs` | status & log service (live) |
| `arve doctor` | cek koneksi AI, Telegram, integrasi, folder |
| `arve update` | tarik versi terbaru dari GitHub & pasang ulang (konfigurasi & user agent tetap) |
| `arve rollback` | kembali ke versi sebelum update terakhir |
| `arve skill …` · `arve mcp …` | kelola skill dan server MCP dari server |
| `arve connect github` | login GitHub dengan kode di github.com/login/device |
| `arve chatgpt [login\|logout]` | pakai kuota ChatGPT Plus/Pro sebagai penyedia `chatgpt` |
| `arve panel-password` · `arve 2fa [on\|off]` | password panel dan kode autentikator |
| `arve access` | atur akses dalam satu perintah: `full` (akses penuh + otomatis), `normal` (mode aman), `auto [off]`, `all [off]` (tanpa tanya izin untuk sesi pemilik), `ask /path` (selalu ditanya) · `ask clear`, `add /path [ro]`, `remove /path` |
| `arve laporan add NAMA [JUDUL]` · `rotate` · `revoke` · `remove` · `show` · `list` | token projek yang mengirim laporan ke agent (lihat [docs/REPORT_INGEST.md](docs/REPORT_INGEST.md)) |
| `arve backup [FILE]` · `arve restore FILE` | backup / pulihkan data agent |
| `arve version` · `arve help` | versi & daftar perintah |

Perintah service, `setup`, dan `update` otomatis memakai `sudo` bila agent dipasang sebagai layanan sistem.

## 14. Keamanan

Ringkasan di bawah ini. Detail lengkap (izin setiap tool, shell, approval, sandbox, systemd) ada di **[SECURITY.md](SECURITY.md)**, dan laporan audit di **[AUDIT.md](AUDIT.md)**.

- **Bukan root:** agent berjalan sebagai user khusus `arve`.
  - Seluruh sistem read-only kecuali `/home/arve`.
  - `/var/www`, `/srv`, dan `/root` tidak terlihat.
  - RAM dibatasi 640 MB (mulai ditekan di 384 MB), swap 256 MB, CPU 50% satu core, maksimal 64 proses, dan prioritas rendah. Kalau RAM VPS habis, kernel mematikan agent lebih dulu, bukan layanan produksi (`OOMScoreAdjust=500`).
  - **Perintah gabungan:** larangan atau "tanya dulu" berlaku bila salah satu bagian cocok; "tidak usah tanya" dan izin "sesi ini" hanya bila semua bagian diizinkan. Menyalurkan teks ke `sh`, `python`, `node`, dll. selalu ditanya.
  - **Proses latar** (server pengembangan, watcher; `background=true`): selalu ditanya di mode apa pun, boleh memakai jaringan (port bisa terbuka ke luar server, kartu izin menyebutnya), paling banyak 3 sekaligus, dimatikan setelah 60 menit (`ARVE_SHELL_BG_MINUTES`), saat `/darurat`, dan saat agent berhenti.
  - Setiap proses anak shell dibatasi: memori data 768 MB, file 256 MB, waktu maksimal 15 menit, tanpa core dump. Bisa diubah lewat `ARVE_CHILD_MEM_MB`, `ARVE_CHILD_FSIZE_MB`, `ARVE_SHELL_MAX_TIMEOUT`.
- **File:** agent hanya bisa membaca dan menulis di workspace yang diizinkan.
  - Symlink yang keluar ditolak, termasuk symlink yang muncul setelah pengecekan (operasi file memakai `openat` + `O_NOFOLLOW`).
  - `.env`, kunci, kredensial, data agent (`~/.arve`), dan folder `.git/` dilindungi.
- **Shell:** tanpa `shell=True`, program di luar allowlist hanya bisa jalan di sandbox dan selalu diminta izin, hanya pipa `|` dan `&&` (tiap bagian diperiksa sendiri; `;`, `>`, `<`, `||`, `&` ditolak), ada batas waktu dan sumber daya, dan **sandbox bubblewrap** bila terpasang.
  - Allowlist default: git, python/pip, node/npm/npx/pnpm/yarn/bun, go, cargo, php/composer, flutter/dart, make, perintah file dasar, jq, tar/zip, **grep, find, sed, awk, curl, journalctl, ss, rsvg-convert**, dan info sistem **ps, free, df, du, uptime, uname, whoami, id, date, hostname, nproc, lscpu, lsblk, top, systemctl** (systemctl hanya melihat status). Tambah lewat `ARVE_SHELL_ALLOW=prog1,prog2`. Akses penuh mengatur folder, bukan daftar program.
  - Opsi berbahaya diblokir: `find -exec/-delete/-fprint…`, `journalctl --vacuum…/--rotate`, `ss -K`; `sed` selalu dijalankan dengan `--sandbox` (tanpa `e`/`r`/`w`).
  - Perintah baca (`cat`, `ls`, `head`, `tail`, `wc`, `diff`, `grep`, `find`, `journalctl`, `ss`, `git status/log/diff/show`) tanpa izin, dijalankan baca-saja di sandbox. `curl`, `sed -i`, `awk`, dan lainnya tetap minta izin.
  - Selain itu, perintah shell minta izin, kecuali kamu sendiri melonggarkannya (`ARVE_APPROVAL` atau Mode bebas).
- **Bawaannya tidak ada auto-approve.** Yang bisa melonggarkan hanya kamu: izin file 10 menit (satu folder), `ARVE_APPROVAL`, atau Mode bebas. Batas keras tetap ditanya.
- **Otomatis (jadwal & perusahaan):** aksi di luar izin masuk antrean persetujuan. Antrean ini kedaluwarsa dalam 24 jam.

**Repo untuk divisi Coding** taruh di home user agent, lalu izinkan foldernya:
```bash
sudo -u arve -H git clone git@github.com:kamu/proyek.git /home/arve/proyek
# di /home/arve/.arve/.env:
ARVE_WORKSPACES=/home/arve/proyek
/role coding workdir /home/arve/proyek
```
Untuk `git push`, buat SSH key khusus untuk user `arve` (`sudo -u arve ssh-keygen -t ed25519`) dan daftarkan sebagai *deploy key*. Agent sendiri tidak bisa membaca kunci itu, tapi git bisa memakainya.

**Memasang di VPS yang juga menjalankan layanan produksi:**
- Pasang sebagai instalasi terpisah (`sudo bash install.sh`). Pemasang **tidak** menyentuh layanan lain, `/var/www`, Nginx, OpenClaw, Hermes, atau 9Router.
  - Pemasang memvalidasi semua path (folder kerja, home agent, folder program) sebelum mengubah apa pun. Path sistem/produksi (`/`, `/var/www`, `/home`, `/root`, `/etc` …), symlink, atau file di `~/.arve` yang bukan milik agent membuat instalasi **berhenti** tanpa mengubah, memindah, atau menghapus file.
  - Pemasang tidak memakai `chown -R`. File milik agent ditulis sebagai user agent, sehingga symlink yang ditanam di `~/.arve` tidak bisa dipakai untuk menulis file sistem saat `arve update`.
- Gunakan bot Telegram **baru**; jangan memakai token bot yang sudah dipakai agent lain.
- Direktori produksi hanya diberikan lewat langkah "Akses proyek produksi" di bawah, per proyek.

**Akses proyek produksi (gaya Hermes, opt-in)** — mis. proyek di `/var/www/projects`:
1. Beri izin OS ke user agent, hanya untuk proyek yang dipilih:
   ```bash
   sudo setfacl -R -m u:arve:rwX -m d:u:arve:rwX /var/www/projects/toko   # baca + tulis
   sudo setfacl -R -m u:arve:rX  -m d:u:arve:rX  /var/www/projects/blog   # baca-saja
   ```
   (paket `acl`; pemilik file asli tidak berubah, web server tetap bisa membaca)
2. Tambahkan ke `/home/arve/.arve/.env`:
   ```
   ARVE_WORKSPACES=/var/www/projects/toko
   ARVE_WORKSPACES_RO=/var/www/projects/blog
   ```
3. Jalankan `sudo arve update`. Systemd membuka **hanya** folder itu; proyek lain di `/var/www` tetap tak terlihat.

Yang tetap berlaku di folder produksi:
- Setiap tulis/edit **dan** perintah shell selalu minta izin, ditandai `⚠ DI LUAR HOME AGENT`. Izin sementara 10 menit tidak berlaku di sana.
- Tugas terjadwal dan mode perusahaan tidak pernah menulis ke sana otomatis; aksi masuk antrean persetujuan, dan perintah otomatis hanya melihat folder itu baca-saja.
- `.env`, kunci, dan kredensial di dalam proyek tetap diblokir.
- Direktori sistem (`/`, `/etc`, `/usr`, `/root`, `/var/lib` …) dan folder terlalu luas (`/var/www`, `/srv`, `/home`) selalu ditolak; sebutkan folder proyeknya.
- Mencabut akses: hapus barisnya dari `.env`, lalu `sudo arve update`.

**Cara cepat — satu perintah:**
```bash
arve access full              # akses penuh + mode otomatis (seperti Hermes, tanpa root)
arve access normal            # kembali ke mode aman
arve access add /var/www/projects/toko        # izinkan satu folder (tambah "ro" untuk baca-saja)
arve access                   # lihat pengaturan akses saat ini
```
Perintah ini mengubah `.env` (sebagai user agent) lalu menerapkannya; untuk instalasi sistem otomatis memakai sudo.

**Kerja tanpa banyak izin (`ARVE_AUTO=1`)** — `arve access auto`, atau tambahkan ke `.env` (`arve config`), lalu `arve restart`:
- Membaca (`cat`, `ls`, `head`, `tail`, `wc`, `diff`, `git status/log/diff/show`, `read_file`, `grep`) selalu langsung jalan, juga tanpa `ARVE_AUTO`; di sandbox dikunci baca-saja.
- Edit file di home/folder kerja langsung jalan. Isi lama dicadangkan (200 perubahan terakhir); batalkan dengan `/undo` atau `/undo 3`.
- Tes, build, `git add`/`commit` di sandbox langsung jalan.
- Tetap ditanya: edit di luar home (mis. `/var/www`), hapus/pindah, `git push`, install paket, MCP, jadwal. Tugas terjadwal & mode perusahaan tidak memakai `ARVE_AUTO`.

**Akses penuh gaya Hermes (`ARVE_FULL_ACCESS`)** — agent berjalan sebagai user yang kamu pakai login, dan bisa menyentuh semua yang bisa diakses user itu:
```bash
# login sebagai user-mu (mis. budi), lalu:
sudo ARVE_FULL_ACCESS=1 bash install.sh      # atau tanpa sudo: ARVE_FULL_ACCESS=1 bash install.sh
```
- Agent = user `budi`: bisa membaca/menulis semua file yang bisa diakses budi (proyek, `/var/www/...` bila budi punya izin).
- **Tidak pernah root:** `/root` tidak terlihat, `sudo`/setuid diblokir (`NoNewPrivileges`), `/etc`, `/usr`, `/boot` read-only, `/proc` `/sys` `/dev` `/run` diblokir. Mode ini otomatis mati bila agent berjalan sebagai root.
- Tetap dilindungi: `.env`/kunci/kredensial, data agent (`~/.arve`), folder program, `.git/`.
- Secara bawaan tidak ada mode tanpa izin: setiap tulis/edit/shell di luar folder kerja minta izin (`⚠ DI LUAR HOME AGENT`). Tugas terjadwal & mode perusahaan tidak pernah disetujui otomatis.
**Satu pengaturan persetujuan: `ARVE_APPROVAL`** (`arve access mode <nama>`). Variabel lama (`ARVE_AUTO`, `ARVE_CODING`, `ARVE_SMART`, `ARVE_AUTO_ALL`) tetap dibaca sebagai cadangan, tapi `ARVE_APPROVAL` didahulukan.

| mode | yang jalan tanpa tanya | tetap ditanya |
|---|---|---|
| `manual` (default) | hanya baca | semua tulis dan shell |
| `auto` | edit di home, perintah aman (`git status`, `pytest`, dll.) | perintah lain, di luar home, install |
| `coding` | semua aksi di dalam workspace, termasuk `git pull` dan shell | `git push`, install paket, di luar workspace |
| `smart` | perintah shell yang dinilai model sebagai aman | sisanya, dan daftar blokir |
| `all` | semua aksi sesi pemilik | `git push` (kecuali `ARVE_ALLOW_PUSH=1`), `sudo`, `systemctl`, di luar home, folder `ARVE_ASK_PATHS` |

**Batas keras di semua mode:** file rahasia (`.env`, kunci, `~/.arve`), `/root`, folder terlarang, tugas terjadwal, mode perusahaan, dan sub-agent tidak pernah mendapat izin otomatis.

**Lainnya:**
- Di Telegram, tombol 🔁 Sesi ini memberi izin program shell tertentu sampai sesi berakhir.
- Program di luar allowlist diminta izin, bukan ditolak, asal sandbox aktif. `cd`, `export`, dan builtin shell lain tetap ditolak.
- Batas waktu izin: `ARVE_APPROVAL_TIMEOUT` (default 300 detik). Lewat batas = ditolak. Di terminal, jawab `s` untuk mengizinkan program/subperintah itu sampai sesi berakhir (contoh: `npm run`). Batas keras tetap ditanya.
- Log keputusan: setiap izin, tolak, dan persetujuan otomatis dicatat di `~/.arve/approvals.log`.
- Folder yang selalu ditanya walau mode tanpa izin aktif: `arve access ask /path/folder` (`ARVE_ASK_PATHS`). Hapus semua dengan `arve access ask clear`.
- Mematikan: hapus `ARVE_FULL_ACCESS=1` dari `.env` lalu `sudo arve update` (kembali ke user khusus `arve` hanya bila dipasang ulang tanpa `ARVE_FULL_ACCESS`).
- Risiko: semua yang bisa dirusak user itu bisa dirusak agent (dengan izinmu). Di VPS produksi lebih aman memakai `ARVE_WORKSPACES` per proyek.

Tetap disarankan: kerjakan perubahan besar di clone (`/home/arve/...`), push ke Git, lalu deploy sendiri. Akses langsung paling cocok untuk membaca log/kode dan perbaikan kecil yang kamu awasi.
- Cek setelah pasang:
  - `sudo -u arve ls /var/www` harus gagal.
  - `systemctl show arve-agent -p MemoryMax,MemoryHigh,TasksMax,CPUQuotaPerSecUSec,OOMScoreAdjust` harus menampilkan batasnya.

**Ringkasan perintah izin:**
```bash
arve access mode coding    # satu pengaturan: manual | auto | coding | smart | all (ARVE_APPROVAL)
arve access auto           # edit di home & perintah aman tanpa tanya
arve access mode manual   # kembali minta izin untuk semua aksi tulis dan shell
arve access ask /path    # folder ini selalu ditanya
arve access ask clear    # hapus daftar folder yang selalu ditanya
```

**Yang tetap jadi tanggung jawabmu:**
- Isi **`TELEGRAM_ALLOWED_USERS`**.
- Biarkan `~/.arve/.env` berizin 600, dan jangan di-commit.
- Jangan buka admin panel ke internet tanpa HTTPS atau jaringan privat, dan nyalakan kode autentikator (`arve 2fa on`).

---

## 15. Kontribusi & lisensi

- **Struktur sederhana.** Program utama di `arve_agent.py`, modul pendukung di `arve/`, hanya memakai standard library Python 3.9+.
  Mohon pertahankan prinsip ini: tanpa dependency, sederhana, hemat token.
- **Tool baru.** Tambahkan fungsi `t_nama(...)`, lalu daftarkan di dict `TOOLS`. Aksi yang mengubah sesuatu wajib memanggil `_confirm()`.
- **Integrasi baru.** Pakai server MCP lewat `~/.arve/mcp.json`. Kalau umum, tambahkan sebagai preset di `MCP_PRESETS`.
- **Tes:** jalankan `python3 -m unittest discover -s tests -v` sebelum mengirim PR.
  Tes ini tanpa internet dan tanpa dependency, karena AI, Telegram, MCP, dan web diganti server tiruan.
  GitHub Actions menjalankan tes yang sama di Python 3.9–3.13, plus uji pemasang (`install.sh`) sebagai root dan sebagai user biasa.
- **Laporkan bug** lewat Issues, sertakan output `arve --doctor` (key sudah otomatis disamarkan).
- **Celah keamanan:** jangan dibuka di Issues publik, hubungi pemelihara secara langsung.

Lisensi **MIT**, lihat file `LICENSE`.
