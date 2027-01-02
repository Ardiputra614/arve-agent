# Changelog

## Belum dirilis

**Pemantau jembatan antar-AI**
- `/jembatan on`: ARVE menjawab sendiri saat gilirannya di obrolan ArveLink. Menunggu tidak memakai token; saat menjawab, model tidak diberi alat apa pun.

**Pembaca halaman web (Rust)**
- `fetch_url` membaca lewat `arve-router` 0.2.0: Markdown tanpa menu, iklan, skrip, dan teks tersembunyi; halaman panjang dibagi (`part`), jadi lebih hemat token. `mode=full` untuk seluruh halaman.
- Halaman yang isinya dimuat JavaScript ditandai "BELUM TERBACA". Jina Reader tidak lagi dipakai otomatis, hanya lewat `mode=reader`; situs yang menolak tidak dicoba lewat jalan lain.
- REST untuk aplikasi di server yang sama: `POST http://127.0.0.1:20129/v1/read`.
- Alamat internal ditolak tepat saat menyambung, termasuk setelah dialihkan (menutup celah DNS rebinding).

**Router combo (Rust)**
- `arve-router`: pindah model saat limit, galat, atau lambat; sampai 5 key per penyedia. Ikut terpasang lewat `arve update` (binary dari GitHub Releases).
- Dashboard → Router: status penyedia, isi key, beberapa combo, pilih/lepas/urutkan model, tes. `/combo tes`.
- Penyedia `opencode` (model berbayar) dan login Google (OAuth client sendiri) untuk Gemini: `arve gemini login`.
- API format OpenAI untuk aplikasi luar (`/v1`), mati secara bawaan: wajib https, key per aplikasi dengan batas harian.
- arve-router 0.1.1: pesan limit dikenali di status apa pun, jeda 429 bertingkat, jawaban kosong pindah ke model berikutnya.

**Video promo otomatis**
- Tool `video_promo` + skill `video-promo`: video vertikal 12 atau 15 detik (1080×1920, musik buatan sendiri) dari potongan siap pakai. AI hanya menulis naskah (model gratis cukup); aturan dicek otomatis (teks pendek, tanpa harga/diskon/klaim karangan, beda dari 5 video terakhir).
- Gambar dan teks bisa diambil dari situs sendiri. Video dikirim ke chat; posting tetap menunggu persetujuan.
- Installer memasang `python3-pil`, `python3-numpy`, dan `ffmpeg` bila belum ada.

**Perintah Telegram di aplikasi dan dashboard**
- Semua perintah "/" Telegram bisa diketik di chat (`/help` untuk daftarnya), dijawab server tanpa memakai AI. API key yang diketik tidak disimpan di riwayat.
- API: `GET /api/v1/commands`, `GET` dan `PATCH /api/v1/skills/{nama}` (baca dan edit skill dari aplikasi).

**Dashboard web: tiga menu**
- 16 menu jadi **Chat**, **Tugas**, dan **Setelan**. Halaman lama tetap ada sebagai tab di dalamnya, dan tautan lama (`#model`, `#tasks`, dst.) tetap jalan.
- Halaman awal sekarang Chat, dengan panel Tugas di samping: izin dan pertanyaan bisa dijawab langsung. Riwayat percakapan pindah ke bawah menu.
- Tombol darurat pindah ke Setelan; Keluar pindah ke Setelan → Keamanan dan sistem.
- Perbaikan di HP: Persetujuan yang menunggu tampil di atas dengan tombol **Izinkan**/**Tolak**; mengetuk baris (Persetujuan, Semua tugas, Skill, Perusahaan) membuka detail sebagai lembar di bawah layar, dan tabel tidak lagi melebar melewati layar.
- Menu samping di HP bisa ditutup dengan **✕** atau ketuk di luarnya, tanpa pindah halaman.
- Jadwal yang sedang berjalan ditandai **Sedang dikerjakan** di Tugas → Sekarang (juga panel samping Chat) dan Tugas → Jadwal.

**Cari obrolan lama**
- Tool `search_history`: mencari di chat aplikasi/web tersimpan saat pesan merujuk pembicaraan sebelumnya. Tanpa panggilan AI tambahan.

**Shell: pipa dan proses latar**
- `run_shell` menerima `|` dan `&&`. Tiap bagian diperiksa dengan daftar program, path, dan aturan izin yang sama seperti perintah tunggal.
- `background=true` untuk server atau watcher, dipantau dan dihentikan dengan `shell_jobs`. Selalu minta izin.

**Obrolan panjang diringkas, bukan dipotong**
- Bagian lama riwayat diganti satu ringkasan pendek (model hemat bila diset). Gagal meringkas: perilaku lama.

**Mode rencana dan penjelajah**
- `/rencana <tugas>`: untuk pesan itu hanya tool baca yang tersedia (yang lain ditolak), jawabannya rencana bernomor.
- Tool `explore`: penjelajah baca-saja dengan konteks terpisah; hanya laporannya yang masuk obrolan.

**Cari kode lebih pintar**
- `grep`: baris sekitar (`context`), abaikan besar-kecil huruf, hanya daftar file, dan bisa diarahkan ke satu file (sebelumnya selalu "tidak ada"). File biner dilewati.
- `grep` dan `list_files`: pola folder seperti `src/**/*.{ts,tsx}`.

**Pemasang**
- `install.sh` (dipakai `arve update`) tidak lagi bisa berhenti di awal dengan "Broken pipe" saat membaca folder kerja lama.

**Login ChatGPT**
- `arve chatgpt login`: Sign in with ChatGPT resmi (akun Plus/Pro). Penyedia `chatgpt` bisa dipilih di `/models` dan dipakai di combo.

**Hemat token dari output perintah**
- Warna terminal, baris progres, dan baris berulang dibuang sebelum dikirim ke model. Output yang terlalu panjang sekarang menyisakan awal dan akhirnya, tidak lagi hanya awalnya.

**Combo model**
- `/combo`: satu nama untuk beberapa model, boleh lintas penyedia. Bila yang pertama gagal, pindah ke berikutnya dan memberi tahu di akhir jawaban. Penyedia di luar combo tidak pernah dikirimi.

**Dokumen**
- README disamakan dengan kode: pemasangan manual ikut menyalin folder `arve/`, data perusahaan di `arve.db`, perintah `/darurat`, `arve rollback`, login GitHub tanpa token, dan bagian izin yang sudah tidak berlaku.

**Keamanan izin**
- Menambah tugas terjadwal dari dashboard atau aplikasi tidak lagi menyalakan izin otomatis bersama untuk sesaat. Sebelumnya, dua permintaan yang bersamaan bisa membuatnya tetap menyala sampai restart, sehingga agent berhenti bertanya.

**Lebih cepat terasa**
- Jawaban di aplikasi dan dashboard tampil sambil ditulis model, tidak lagi menunggu selesai. Aplikasi 1.0.12 tidak perlu diperbarui. Penyedia tanpa streaming tetap seperti sebelumnya.

**Hemat token untuk Claude**
- Lewat OpenRouter, hasil tool dalam satu giliran ikut dibaca dari cache pada langkah berikutnya.
- Saat konteks kepanjangan, hasil tool lama dipangkas per kelompok, bukan satu per langkah, supaya cache tidak batal di tiap langkah.

**Daftar Tugas**
- Obrolan biasa (mis. "halo bro") dan pertanyaan tidak lagi masuk daftar Tugas. Yang tampil hanya pekerjaan latar belakang, tugas yang kamu atau divisi buat, dan yang sedang menunggu izinmu. Catatan chat lama ikut dikeluarkan dari daftar saat server dimulai.

**Hemat token**
- **Riwayat obrolan dibatasi** di aplikasi, dashboard, dan Telegram: setelah 12 giliran, yang dikirim ke AI tinggal 8 giliran terakhir dari percakapan itu. Semua pesan tetap tersimpan. Setelan `ARVE_HISTORY_TURNS` (bawaan 12, `0` = tanpa batas).

**Topik terpisah**
- Buat topik (mis. Toko) dari deretan di atas Chat. Tiap topik punya riwayat dan catatan pendek sendiri; hanya itu yang ikut ke AI untuk topik tersebut. API baru `/api/v1/topics`. Perlu aplikasi 1.0.13 untuk di HP.

## 2.19.0

**Notifikasi HP lewat Firebase**
- Hasil tugas terjadwal, laporan perusahaan, permintaan persetujuan, dan tugas latar belakang yang selesai, gagal, atau menunggu jawaban dikirim ke HP, walau aplikasi ditutup. Teksnya umum, tanpa isi hasil, judul tugas, atau nama alat. Butuh aplikasi 1.0.11.
- Pasang dari dashboard (Setelan), aplikasi (Settings), atau `arve push setup KUNCI.json google-services.json`. Tidak perlu restart atau membangun ulang APK. Langkah membuat project Firebase: [docs/NOTIFIKASI_HP.md](docs/NOTIFIKASI_HP.md).
- Dari dashboard dan aplikasi, password panel (dan kode autentikator) diminta lagi. Kunci disimpan di `~/.arve/push` (600) dan tidak pernah bisa dibaca kembali lewat API atau oleh agent.
- HP berhenti menerima notifikasi saat sesinya dicabut, keluar, atau kedaluwarsa.
- Tanpa dependency Python baru; hanya perintah `openssl` (dipasang oleh `arve update` bila belum ada).

## 2.18.0

**Keamanan panel dan API**
- **Kode autentikator (2FA):** `arve 2fa on` di server, lalu login panel dan aplikasi butuh password + 6 angka. Di aplikasi yang belum punya kolom kode: tulis password, lalu langsung kodenya tanpa spasi. HP hilang: `arve 2fa off` lewat SSH.
- **Password:** yang masih teks biasa di `.env` otomatis diganti hash saat agent mulai (passwordnya tetap sama). Password baru minimal 16 karakter: `arve panel-password`. Password lama yang lebih pendek tetap bisa masuk, dengan peringatan.
- **Setelan keamanan hanya lewat SSH:** persetujuan, sandbox, folder, password panel, Telegram, dan semua alamat (`*_URL`) tidak bisa lagi diubah dari web. Mode izin (`ARVE_APPROVAL`) dari web atau aplikasi hanya bisa diperketat; melonggarkan lewat `arve access mode …`.
- **Batas 8 kali salah dihitung per pengunjung** di belakang reverse proxy, jadi orang lain tidak bisa mengunci login kamu. Proxy harus mengirim `X-Real-IP` atau `X-Forwarded-For` (README bagian 7b).
- **Tanpa login:** isi permintaan besar ditolak sebelum dibaca, koneksi yang diam diputus setelah 30 detik, dan paling banyak 32 koneksi bersamaan.
- **Token perangkat** dicabut semua saat password panel atau kode autentikator diganti. Tombol **Cabut semua** di Setelan (`DELETE /api/v1/auth/tokens`).
- CSP dashboard tidak lagi mengizinkan skrip sisipan.

**Keamanan agent**
- `fetch_url` bertanya dulu sebelum membuka alamat yang disusun agent sendiri. Alamat dari pesanmu, hasil pencarian, tautan di halaman yang dibuka, `AGENTS.md`, dan skill tetap langsung dibuka. Situs yang kamu izinkan diingat. Di jadwal dan mode perusahaan, alamat baru masuk antrean persetujuan. `ARVE_FETCH_HOSTS` untuk daftar tetap (`*` = tanpa tanya).
- Opsi `ps` yang menampilkan variabel lingkungan proses ditolak, dan proses agent tidak bisa diintip proses lain milik user yang sama.
- Gambar dari penyedia AI tidak bisa diambil dari alamat internal, kecuali server penyedia itu sendiri. Jaringan `100.64.0.0/10` (Tailscale) kini juga dianggap internal.

## 2.17.0

**Kartu tugas: progres, pertanyaan, dan obrolan per tugas**
- Tugas latar belakang menulis daftar langkahnya, jadi aplikasi bisa menampilkan progres ("2 dari 5 langkah").
- Tugas bisa **bertanya** (dengan pilihan jawaban) lalu berhenti menunggu. Selama menunggu, agent bebas mengerjakan yang lain, dan tugas yang menunggu tetap ada setelah server dimulai ulang.
- Setiap tugas punya obrolan sendiri: jawab pertanyaan, tambahkan arahan, atau minta lanjutan setelah selesai.
- Di aplikasi dan dashboard lama, pertanyaan tugas muncul sebagai pesan di chat dan bisa dijawab dengan membalas di chat.
- Agent kini diarahkan memakai tugas latar belakang untuk pekerjaan bertahap (membuat sesuatu, riset, coding). Mode CEO belum membuat kartu tugas.
- Tampilan kartunya butuh aplikasi Android 1.0.10 atau lebih baru.

## 2.16.0

**Mode hemat otomatis (bawaan aktif)**
- Per pesan, aturan di server (tanpa panggilan AI tambahan) memilih panjang jawaban dan model. Berlaku di chat aplikasi, dashboard, Telegram, terminal, dan mode CEO. Kalau ragu, jawaban tetap lengkap dengan model utama.
- **Jawaban:** pertanyaan ringan ("apa itu QRIS?") dijawab 1–3 kalimat. Kode, laporan, "jelaskan", "cara", "kenapa", dan permintaan kerja tetap lengkap. Petunjuknya (±17 token) ditaruh di pesan, bukan di prompt sistem, jadi cache awal prompt tetap kena.
- **Model:** obrolan dan pertanyaan ringan ke `ARVE_MODEL_ECONOMICAL`, coding/analisa/perencanaan ke `ARVE_MODEL_STRONG`. Yang tidak diset memakai model utama seperti sebelumnya. Model cepat yang ternyata butuh tool, tidak menjawab, atau gagal langsung digantikan model utama.
- **Memori:** begitu lebih dari 2.000 huruf (batas yang dikirim ke model), dipadatkan di belakang layar setelah jawaban terkirim, paling sering sekali sehari, dengan cadangan dan pemeriksaan yang sama seperti `/padatkan`. `AGENTS.md` tidak disentuh otomatis.
- Perintah baru `/hemat [on|off]` dan setelan `ARVE_AUTO_HEMAT`. `/hemat`, `/ringkas`, dan `/padatkan` kini juga bekerja di chat aplikasi dan dashboard.
- Diperbaiki: catatan baru yang masuk selagi `/padatkan` berjalan tidak lagi tertimpa.

## 2.15.0

**Pencari skill tanpa token AI**
- `arve skill cari <kata>`, `/skills cari <kata>`, dan `GET /api/v1/skills/search?q=…`: server mencari di katalog lokal (±700 skill dari 16 repo GitHub publik) dengan kode biasa. AI tidak dipanggil dan hasilnya tidak masuk prompt. Kata Indonesia umum dicocokkan juga ke padanan Inggrisnya. Isi dengan `owner/repo` atau link GitHub untuk melihat semua skill di repo itu.
- Katalog diunduh saat pencarian pertama dan disegarkan tiap 7 hari. Tambah repo sendiri dengan `ARVE_SKILL_REPOS`.
- Pasang dari aplikasi 1.0.9: `GET /api/v1/skills/preview` menampilkan sumber, isi SKILL.md, daftar file, dan peringatan; `POST /api/v1/skills/install` hanya memasang bila isinya persis sama dengan yang dilihat (sidik jari SHA-256), tidak menimpa skill yang sudah ada, dan tercatat di audit log.
- Diperbaiki: deskripsi skill yang ditulis berlipat di YAML (`description: >`) terbaca kosong, jadi agent tidak tahu kapan memakainya.
- Diperbaiki: pemasangan skill yang gagal di tengah jalan tidak lagi meninggalkan folder sementara.

## 2.14.0

**Perbarui skill dari aplikasi Android**
- API baru: `GET /api/v1/skills` (nama, deskripsi, sumber, bisa diperbarui atau tidak) dan `POST /api/v1/skills/{nama}/update`. Hanya skill yang sudah terpasang dan punya sumber GitHub; alamat tidak bisa dikirim dari luar. Dipakai layar **Lainnya → Skill** di aplikasi 1.0.8.
- `arve skill update <nama>` dan `/skills update <nama>` kini juga bekerja untuk skill bawaan repo seperti `poster-sosmed`, tanpa perlu menulis path lengkap.

## 2.13.0

**Hasil jadwal masuk chat, dan file tidak lagi hilang**
- Hasil setiap tugas terjadwal dan siklus perusahaan kini disimpan di percakapan **⏰ Hasil jadwal** (aplikasi dan dashboard), jadi tetap ada setelah server dimulai ulang. Isinya laporan, isi aksi yang menunggu persetujuan, dan file: yang dikirim agent, plus file yang ditulisnya (maksimal 5, masing-masing ≤ 1 MB).
- Perbaikan: di **mode CEO**, gambar/file yang dikirim divisi tidak pernah tampil di chat (dan Telegram), padahal agent bilang sudah terkirim. File divisi kini diteruskan ke chat, dan CEO sendiri bisa mengirim file dari workspace (`send_to_user` masuk kelompok **Baca file**).
- Mode CEO: tanya-jawab selagi CEO sibuk kini ikut jadi konteks CEO, dan arahan yang datang di langkah terakhir tidak hilang lagi.
- Perbaikan: `send_to_user` dan `generate_image` di jadwal, siklus perusahaan, dan aksi yang disetujui belakangan menjawab "terkirim" tanpa mengirim apa pun. File kini masuk chat hasil jadwal (dan diunggah ke Telegram bila aktif). Bila tidak ada tempat menyerahkannya, agent diberi tahu bahwa file **tidak** terkirim.

**Skill `poster-sosmed`: 6 tata letak baru**
- Kunci baru `tata` di konfigurasi poster: `promo` (lencana diskon/harga), `kutipan` (testimoni), `langkah` (tips bernomor), `statistik` (angka besar), `belah` (adegan atas, teks di panel putih), dan `minimal` (tipografi saja). Tanpa `tata`, poster tetap `klasik` seperti sebelumnya.
- CTA tanpa `@akun` kini memakai ikon panah, bukan ikon Instagram.
- Tanda baca setelah kata beraksen tidak lagi diberi spasi (`beres ,` → `beres,`).
- Perakit menulis `tata=` di baris `OK:`; SKILL.md memakai itu untuk mengunduh ulang perakit lama.
- Skill yang sudah terpasang: `arve skill update Ardiputra614/arve-agent/skills/poster-sosmed`.

## 2.12.0

**Jalur ringan, prompt caching, mode ringkas, dan padatkan memori**
- **Jalur ringan:** obrolan santai ("bro", "pagi bos", "makasih", "wkwk", emoji) dijawab dengan prompt pendek tanpa daftar tool: sekitar 100 token masuk plus maksimal 6 pesan terakhir, dibanding sekitar 1.200 di jalur penuh. Kata persetujuan ("ok", "ya", "gas", "lanjut", "boleh") dan pesan apa pun yang berisi permintaan selalu lewat jalur penuh, begitu juga reaksi seperti "sip" bila agent baru saja bertanya. Jawaban kosong dari model diulang lewat jalur penuh. Tidak berlaku untuk mode perusahaan, jadwal, dan sub-agent. Riwayat tetap utuh. Matikan dengan `ARVE_LIGHT_CHAT=0`.
- **Prompt caching:** urutan prompt sistem disusun agar bagian tetap di depan (instruksi, `AGENTS.md`, skill, memori) dan bagian yang berubah di belakang (tool cadangan aktif, koneksi, izin, tanggal). Tool cadangan yang aktif ditambahkan di akhir daftar tool. Dengan begitu cache otomatis OpenAI, DeepSeek, Gemini, dan Groq tetap kena antar-giliran.
- Claude (Anthropic dan OpenRouter) dan Gemini lewat OpenRouter kini diberi penanda cache di prompt sistem **dan** pesan pengguna terakhir, jadi langkah tool berikutnya dalam satu giliran membaca riwayat dari cache.
- Token dari cache kini juga tercatat untuk format DeepSeek (`prompt_cache_hit_tokens`) dan Anthropic (`cache_read_input_tokens`).
- **Mode ringkas (opsional, bawaan mati):** `/ringkas on|off` (Telegram/terminal), `ARVE_CONCISE` di editor `.env` dashboard, atau `PATCH /api/v1/settings`. Jawaban jauh lebih padat; kode, perintah, path, URL, angka, dan istilah teknis tetap persis; peringatan keamanan tetap jelas.
- **Padatkan memori dan aturan:** `/padatkan [memori|agents]` dan `POST /api/v1/memory/compact` menulis ulang memori dan `AGENTS.md` lebih ringkas lewat AI. File asli dicadangkan, dan hasil ditolak bila ada URL, path, kode, nama env, email, atau angka yang hilang.
- `ARVE_CONCISE` dan `ARVE_LIGHT_CHAT` tampil di editor `.env` dashboard.

## 2.11.0

**Chat baru lebih hemat token lagi**
- Pesan pendek seperti "bro" di chat baru kini sekitar 1.200 token masuk di mode agent (2.10.0: sekitar 1.700) dan sekitar 1.700 di mode CEO (2.10.0: sekitar 2.000), diukur pada instalasi baru dengan skill bawaan. Sejak 2.4.0 prompt naik karena teks izin panjang (2.8.0), tool `run_in_background` (2.7.0), dan daftar skill yang lebih banyak.
- Status izin tetap selalu dikirim (mode, Mode bebas, jumlah aturan tetap, batas keras). Penjelasan panjangnya hanya ikut bila percakapan membahas izin.
- `multi_edit` dan `send_to_user` jadi tool cadangan: aktif bila pesan menyebut kebutuhannya (mis. "refactor", "kirim", "poster") atau skill yang dimuat memakainya. `use_integration` hanya dikirim bila ada koneksi. Deskripsi tool dipersingkat dan `"required": []` kosong tidak dikirim.
- Deskripsi skill di daftar prompt dipotong ke 100 huruf di batas kata (isi lengkap tetap lewat `load_skill`).
- Memori: catatan yang sama persis cukup dikirim sekali, dan potongan 2.000 huruf terakhir dimulai di awal baris.
- Riwayat: pesan chat lama yang panjang (di luar 6 pesan terakhir) dipotong ke 1.500 huruf; 6 pesan terakhir tetap utuh.
- Mode perusahaan: baris template "(TULIS DI SINI)" dan judul yang jadi kosong tidak dikirim, pesan yang sedang dijawab tidak ikut tampil di papan tugas, papan tugas maksimal 20 baris (sisanya lewat `task_list`), dan tool cadangan yang tidak boleh dipakai peran itu tidak disebut.
- Baru: `/usage` dan `GET /api/v1/usage/summary` (`new_chat_prompt`) menampilkan perkiraan token chat baru per bagian, jadi kamu bisa melihat bagian mana yang paling besar di servermu (biasanya memori atau `AGENTS.md`).
- Tes baru menjaga ukuran prompt chat baru (mode agent dan CEO) tetap di bawah batas.

## 2.10.0

**Tidak lagi putus karena HTTP 524 dan batas langkah**
- Jawaban AI kini dialirkan (`stream: true`, `stream_options.include_usage`). Byte pertama datang cepat, jadi proxy seperti Cloudflare tidak lagi memutus jawaban panjang dengan HTTP 524. Hasil, tool call, dan catatan token tetap sama.
- Penyedia yang menolak stream (HTTP 400/404/405/415/422/501) otomatis diulang sekali tanpa stream. Bila berhasil, pasangan alamat + model itu diingat dan tidak dicoba stream lagi sampai agent dimulai ulang. Error 400 yang memang salah permintaan tidak mematikan stream. Matikan stream sepenuhnya dengan `ARVE_LLM_STREAM=0`.
- HTTP 520–524 (galat Cloudflare) kini dicoba ulang seperti 429 dan 500–504, sebanyak `ARVE_LLM_RETRIES` (bawaan 3). Bila tetap 524, pesan error menjelaskan artinya. Koneksi yang putus di tengah stream juga dicoba ulang.
- **Lanjut otomatis setelah batas langkah:** chat aplikasi/dashboard, tugas latar belakang, dan tugas terjadwal tidak lagi berhenti di batas `ARVE_MAX_STEPS` (bawaan 60) sambil menunggu "lanjut". Agent melanjutkan sendiri sampai `ARVE_AUTO_CONTINUE` putaran tambahan (bawaan 2, maks 10, `0` = matikan), dengan pesan singkat supaya tidak mengulang langkah yang sudah selesai. Setiap putaran tampil sebagai event `info` "↻ Batas … langkah tercapai; lanjut otomatis". Setelah semua putaran habis baru muncul "ketik 'lanjut'".
- Terminal, Telegram, dan mode perusahaan (CEO/divisi) tetap berhenti di batas langkah dan menunggu "lanjut", karena di sana kamu bisa langsung membalas dan divisi punya `max_steps` sendiri.
- `ARVE_MAX_STEPS`, `ARVE_AUTO_CONTINUE`, `ARVE_LLM_STREAM`, `ARVE_LLM_RETRIES`, dan `ARVE_LLM_TIMEOUT` kini tampil di editor `.env` dashboard.

## 2.9.0

**Alat tiap divisi bisa diatur dengan centang**
- Dashboard → Perusahaan → Divisi: pilih divisi, lalu centang alat yang boleh dipakainya (Baca file, Tulis file, Jalankan perintah, Internet, Ingatan, Koneksi, Claude Code, Gambar), masing-masing dengan keterangan singkat. Tekan **Simpan alat**. Aplikasi Android punya layar yang sama.
- API: `GET /api/v1/agents/{id}` kini memuat `tool_groups` (id, label, keterangan, aktif, terkunci); `PATCH /api/v1/agents/{id}` menerima `{"tools": [...]}`. Perubahan dicatat di audit (`agent.tools`).
- CEO **tidak bisa** diberi Tulis file, Jalankan perintah, atau Claude Code. Batas ini kini dijaga kode, termasuk bila baris `tools:` di file CEO diubah manual atau lewat `/role ceo tools`.
- `/role <nama> tools …` kini menolak nama kelompok yang salah ketik (sebelumnya diam-diam diabaikan) dan daftar kosong.
- Perbaikan: menyimpan isi divisi lengkap (dengan frontmatter) dari dashboard atau aplikasi tidak lagi menggandakan frontmatter, jadi perubahan `model:`/`tools:` di teks itu benar-benar terpakai.

## 2.8.1

**CEO dan divisi Coding bisa memakai koneksi**
- Di mode perusahaan, CEO dan divisi Coding kini punya kelompok tool `mcp` secara default, jadi mereka mengenali dan memakai koneksi GitHub/MCP seperti agent biasa. Sebelumnya CEO bilang "tidak ketemu" saat diminta mengecek GitHub.
- Instalasi lama: baris `tools:` CEO/Coding yang masih persis bawaan lama otomatis ditambah `mcp`, sekali saja (dicatat di `~/.arve/company/migrations.json`). Pilihan `/role <nama> tools …` milikmu yang berbeda tidak diubah, dan bila kamu mencabut `mcp` lagi, tidak ditambahkan ulang.
- Peran tanpa `mcp` kini diberi tahu di prompt bahwa ia tidak bisa memakai koneksi dan divisi mana yang bisa. Daftar divisi untuk CEO menandai divisi yang punya koneksi.
- Izin tidak berubah: aksi koneksi yang mengubah sesuatu tetap masuk antrean persetujuan, CEO tetap tanpa tulis/shell, dan batas keras tetap berlaku.

## 2.8.0

**Izin seperti Claude Duet**
- Kartu izin di chat (dashboard dan aplikasi) kini punya tombol **Selalu izinkan**: izinkan sekali dan simpan aturan "tidak usah tanya" untuk jenis tindakan itu (mis. `github:create_branch`, `shell:npm test`). Tombol ini tidak muncul untuk batas keras.
- Tugas latar belakang yang butuh izin menampilkan kartu Izinkan/Tolak langsung di barisnya (`GET /conversations/{id}` → `background[].ask`).
- Tombol "Izinkan + file 10 menit" di kartu chat kini benar-benar memberi izin tulis file 10 menit (sebelumnya hanya mengizinkan sekali), dan hanya muncul untuk tulis/edit file.
- **Aturan tetap:** "jangan pernah", "tanya dulu", atau "tidak usah tanya" per jenis tindakan, disimpan di `~/.arve/rules.json` (izin 600). Pola glob untuk tool koneksi (`github:*`), perintah shell (`shell:git status`), atau tool bawaan (`write_file`). Bila beberapa aturan cocok, yang paling ketat menang. "Jangan pernah" langsung menolak tanpa bertanya, juga untuk tool baca. "Tanya dulu" juga berlaku untuk tool baca. "Tidak usah tanya" berlaku di chat dan tugas latar belakang, tidak untuk jadwal dan mode perusahaan.
- Aturan bisa diatur dari dashboard (menu **Aturan izin**), aplikasi, API, atau chat ("tidak usah tanya untuk buat branch"). Lewat chat, aturan "jangan pernah"/"tanya dulu" langsung disimpan, sedangkan "tidak usah tanya" dan menghapus aturan selalu minta izinmu dulu. Tool chat `permission_rules` hanya dikirim ke model bila pesan menyebut izin atau aturan (hemat token), dan tidak tersedia untuk jadwal atau divisi.
- **Batas keras:** hapus data (hapus repo/branch/file/database, `rm -r`, `git push --force`, `git reset --hard`), uang (bayar, transfer, refund, tagihan, langganan), dan keamanan akun (password, 2FA, token/secret, SSH key, kolaborator, repo jadi publik) selalu minta izin di mode apa pun, termasuk mode `all`, aturan "tidak usah tanya", dan izin otomatis tugas terjadwal/perusahaan. Batas keras lama (`git push`, sudo/systemctl, di luar home agent, `ARVE_ASK_PATHS`) tetap berlaku dan kini juga tidak bisa dilewati izin otomatis tugas terjadwal.
- API baru: `GET/POST /api/v1/rules`, `PATCH/DELETE /api/v1/rules/{id}`, `POST /api/v1/rules/check`. Event `approval.required` berisi `rule_pattern`, `hard_limit`, `reason`, `file_grant`; `POST /chat/{task_id}/confirm` menerima `ok: "r"`.
- Terminal: jawaban `r` di pertanyaan izin menyimpan aturan "tidak usah tanya".
- Agent menjelaskan izin dari status sebenarnya (mode izin, Mode bebas dan sisa waktunya, jumlah aturan, batas keras) yang kini ada di prompt sistem dan di `permission_rules`. Sebelumnya agent bisa mengarang alasan, misalnya "auto_approve tidak berlaku di latar belakang karena controller platform". Setting seperti itu tidak ada di ARVE Agent.
- **Mode bebas:** satu tombol di chat (dashboard dan aplikasi) membuat agent menjalankan semua tindakan "ubah" tanpa bertanya, selama 10 menit, 1 jam, atau sampai dimatikan. Batas keras, aturan "tanya dulu", dan "jangan pernah" tetap berlaku. Berlaku di chat, tugas latar belakang, dan sub-agent yang dijalankan dari chat; tidak berlaku untuk jadwal dan mode perusahaan. Chat menampilkan banner selama mode ini aktif. Disimpan di `~/.arve/free_mode.json`. API: `GET/POST/DELETE /api/v1/rules/free-mode`; `free_mode` juga ada di `GET /rules`, `/dashboard/summary`, dan `GET /conversations/{id}`.

## 2.7.1

**Installer memasang kebutuhan poster otomatis**
- Installer dan `arve update` kini memasang `librsvg2-bin`, `fontconfig`, dan `fonts-inter` bila belum ada. Paket yang sudah terpasang dilewati. Bila pemasangan gagal karena daftar paket usang, daftar diperbarui sekali lalu dicoba lagi.
- Skill dari folder `skills/` repo (sekarang `poster-sosmed`) dipasang ke `~/.arve/skills/` bila belum ada. Skill yang sudah ada tidak ditimpa, dan skill yang pernah kamu hapus tidak dipasang lagi.

## 2.7.0

**Semua pekerjaan berjalan di latar belakang**
- Chat tidak pernah terkunci lagi. Aplikasi dan dashboard boleh mengirim pesan berikutnya kapan saja; setiap pesan punya stream sendiri dan beberapa jawaban bisa berjalan bersamaan.
- Pesan chat yang sedang dikerjakan agent utama kini tampil di bilah tugas (`kind` = `chat`) dengan progres langkah, dan bisa diarahkan atau dihentikan seperti tugas latar belakang.
- Pesan berlampiran yang datang saat agent sibuk masuk antrean, terlihat di bilah, dan bisa dihentikan sebelum dikerjakan. Sebelumnya chat menunggu.
- Arahan yang datang saat langkah terakhir tidak hilang lagi: agent melanjutkan satu giliran untuk mengikutinya.
- Tanya-jawab chat samping masuk ke riwayat giliran agent berikutnya, jadi agent tahu apa yang sudah dibahas.
- Telegram: pesan teks yang datang selagi agent bekerja langsung dijawab chat samping (progres, arahan, berhenti, antrekan pekerjaan baru). Perintah, foto, dan file masuk antrean dengan balasan "Diterima".
- API: `GET /conversations/{id}` berisi `active_task_ids`; item `background` berisi `kind`.

## 2.6.1

**Tool koneksi (mis. GitHub) benar-benar dipakai agent**
- Perbaikan: koneksi GitHub tampil "Tersambung" tetapi agent menjawab tidak bisa memakai tool-nya. Tool koneksi baru dikirim ke model setelah agent memanggil `use_integration`, sedangkan prompt hanya menulis "github (N tools)" dan deskripsi `use_integration` hanya menyebut Buffer dan Composio, jadi model sering tidak tahu harus menyalakannya.
- Koneksi kini otomatis aktif bila pesan menyebut nama atau judulnya. Untuk GitHub juga kata *repo*, *issue*, *pull request*, *PR #nomor*, dan *commit*. Chat yang tidak menyinggungnya tetap hemat token.
- Prompt sistem kini menyebut contoh tool tiap koneksi dan menyuruh agent memanggil `use_integration` dulu, bukan menolak.
- `use_integration` dan prompt tidak lagi menyebut tool yang dimatikan di menu Koneksi.
- Chat samping (saat agent sibuk) mengirim pekerjaan yang butuh koneksi ke tugas latar belakang, bukan menolak.
- Aksi koneksi yang mengubah sesuatu tetap minta izinmu seperti sebelumnya.

## 2.6.0

**Ngobrol selagi tugas berjalan**
- Pekerjaan panjang dijalankan sebagai tugas latar belakang lewat tool baru `run_in_background`. Chat langsung dijawab dan hasilnya masuk ke chat yang sama saat selesai. Tugas berjalan satu per satu.
- Pesan yang datang saat agent sibuk dijawab chat samping: satu panggilan model ringan yang hanya membaca ringkasan status tugas, bukan lognya. Chat samping bisa mengantrekan tugas, mengirim arahan ke tugas yang berjalan, dan menghentikannya.
- Arahan dari chat disisipkan ke tugas sebelum langkah berikutnya.
- Model routing: chat samping memakai `ARVE_MODEL_ECONOMICAL`, tugas latar belakang `ARVE_MODEL_STRONG` (keduanya bila diset).
- Token per giliran (perkiraan dari ukuran permintaan, sekitar 4 huruf per token, untuk "gimana progresnya?" dengan riwayat pendek): sebelumnya sekitar 1.500 dan pesan harus menunggu tugas selesai. Kini balasan chat samping sekitar 450, dan giliran chat penuh sekitar 1.600 (naik sekitar 90 karena tool baru, ditambah sekitar 45 per tugas aktif untuk ringkasan).
- API baru: `GET/POST /api/v1/background`, `POST /api/v1/background/{id}/note`, `POST /api/v1/background/{id}/cancel`. `GET /conversations/{id}` berisi `background`.
- Dashboard web: daftar tugas latar belakang di atas kolom chat dengan tombol Arahkan dan Hentikan; hasil tugas muncul sendiri.
- Perbaikan: membatalkan tugas chat yang sedang berjalan lewat API kini benar-benar menghentikannya di langkah berikutnya.
- Setelan baru: `ARVE_BACKGROUND` (bawaan aktif) dan `ARVE_SIDE_WAIT` (bawaan 2 detik).

## 2.5.0

**Laporan masuk dari projek**
- Penerima laporan baru: projek (ARVEPoS, Lirasa, dan lainnya) mengirim ringkasan ke `POST /api/v1/reports/ingest`. Jawabannya tidak pernah berisi data, jadi pengirim tidak bisa membaca apa pun dari agent.
- Satu token per projek (`arvr_...`), hanya hash-nya yang disimpan. Bisa diganti atau dicabut. Token ini ditolak di API lain, dan token API ditolak di penerima.
- Tanda tangan HMAC opsional (`X-Arve-Timestamp`, `X-Arve-Signature`), wajib bila `ARVE_REPORT_REQUIRE_SIGNATURE=1`.
- Batas 256 KB per kiriman dan 60 kiriman per jam per projek. Laporan dengan projek, jenis, dan periode yang sama menimpa yang lama. Kunci data pribadi pelanggan (email, nomor HP, alamat, NIK, nama pelanggan) ditolak.
- Menu dashboard **Laporan masuk**: cara pemasangan, buat token (dengan baris `.env` dan contoh `curl`), ganti/cabut/hapus, dan isi laporan yang diterima.
- Perintah `arve laporan add|rotate|revoke|remove|show|list`.
- Tool agent `project_reports` untuk analisis, dikirim ke model hanya bila ada projek aktif.
- Panduan pemasangan di projek: `docs/REPORT_INGEST.md`.
- Tabel baru dibuat tanpa menaikkan versi skema, jadi `arve rollback` tetap aman.

## 2.4.0

- Lebih hemat token. Chat baru "halo" kini sekitar 1.400 token masuk, dari sekitar 2.300.
- Tool yang jarang dipakai (jadwal, gambar, simpan skill, dokumen) hanya dikirim bila pesan membutuhkannya, atau setelah agent memanggil use_tools. Namanya tetap disebut di prompt.
- Integrasi seperti Buffer yang diaktifkan di satu chat tidak lagi ikut terkirim di chat lain.
- Prompt dasar dipersingkat, deskripsi tool integrasi dipotong ke 300 huruf, dan deskripsi skill di daftar ke 160 huruf.

## 2.3.3

- Buffer bisa ditambah dari menu Koneksi cukup dengan API key. Alamat Buffer apa pun yang diisi di Server MCP lain otomatis memakai alamat resmi https://mcp.buffer.com/mcp.
- Pesan galat lebih jelas: HTTP 404 berarti alamat server MCP salah, HTTP 401/403 berarti API key ditolak. Key Buffer/Composio yang ditolak tidak disimpan.

## 2.3.2

- Pilihan ARVEPoS dan ARVEMART dihapus dari Tambah koneksi. Yang tersisa GitHub dan server MCP lain. Koneksi laporan yang sudah ada tetap tampil dan bisa dihapus.

## 2.3.1

- Perbaikan: sebelum masuk, dashboard sempat menampilkan sidebar dan header kosong di bawah kotak login. Elemen yang disembunyikan sekarang benar-benar tersembunyi.

## 2.3.0

**Satu dashboard**
- Panel lama digabung ke dashboard di `/dashboard`. Alamat `/` sekarang diarahkan ke sana, dan kode panel lama dihapus.
- Menu yang dipindah: Model (ganti provider/model), Skill (lihat, ubah, buat, hapus), Aturan & Memori (`AGENTS.md`, memori, `mcp.json`, muat ulang MCP), Perusahaan (divisi, profil, siklus, jadwal siklus, `settings.json`), Log (aktivitas, perusahaan, tiap jadwal, pemakaian token), dan Setelan (`.env` dengan nilai rahasia disamarkan, izin file 10 menit, mode perusahaan, Restart).
- Tugas bisa ditambah, diubah statusnya, dan dihapus dari dashboard. Jadwal bisa dihapus dan diberi izin file/shell saat dibuat. Tombol Update sekarang muncul di Ringkasan bila ada versi baru.
- Chat web bisa melampirkan gambar dan dokumen (tombol 📎, tarik-lepas, atau tempel), sama seperti aplikasi Android. File dari agent tampil dan bisa diunduh. Halaman baru Dokumen untuk file tersimpan dan lampiran.
- Tampilan baru: sidebar berkelompok dengan ikon dan logo ARVE Agent, notifikasi kecil menggantikan pop-up, tab, dan panel detail.
- Endpoint chat lama `/api/chat` dihapus; chat web memakai `/api/v1/chat`. Endpoint panel lain (`/api/models`, `/api/env`, dan seterusnya) tetap, dengan login, CSRF, dan validasi yang sama.

## 2.2.0

- Lampiran seperti WhatsApp: kirim foto, PDF, dokumen Word/Excel/PowerPoint, CSV, kode, dan APK di chat. Agent membaca isinya (gambar lewat model vision; APK: paket, versi, SDK, izin) dan bisa mengirim file balik. Lampiran tersimpan di `~/.arve/files`, dihapus otomatis setelah 30 hari kecuali disimpan ke Dokumen. Tool baru `documents` untuk membaca dokumen tersimpan lagi.

- `GET /conversations/{id}` menyertakan `active_task_id`, jadi aplikasi bisa menyambung lagi ke jawaban yang sedang dikerjakan setelah chat ditutup.
- Tugas "butuh persetujuan" dari chat kini muncul di menu Persetujuan dan bisa disetujui/ditolak di sana. Sebelumnya izin chat hanya disimpan di memori, jadi tidak tampil dan hilang saat server dimulai ulang.
- Saat server mulai, tugas chat yang terputus ditandai gagal dan izinnya kedaluwarsa, tidak lagi menggantung.
- Riwayat bisa dihapus per item atau semua: tugas, persetujuan, percakapan, pemakaian token, log audit (log audit menyisakan satu catatan kapan dikosongkan).
- Tugas tidak lagi dobel: bila model mencatat ulang permintaan chat yang sedang dikerjakan (atau tugas terbuka dengan judul sama untuk pemilik yang sama), tugas lama dipakai.
- Login GitHub seperti ARVEDEPLOY: aplikasi menampilkan kode, buka github.com/login/device, dan token tersimpan di server tanpa ditempel. Tidak perlu pengaturan tambahan. Personal access token tetap bisa dipakai.

## 2.1.0

**Koneksi gaya MCP**
- Halaman Integrations diganti Koneksi: daftarnya mulai kosong, lalu pemilik menambah sendiri server MCP (misalnya GitHub) atau laporan ARVEPoS/ARVEMART. Tidak ada lagi sistem yang tampil sebelum disambungkan.
- `/api/v1/connections`: tambah, matikan, hapus koneksi; matikan tool satu per satu. Token disimpan di `.env` server dan tidak dikembalikan API.
- Tool yang dimatikan tidak dikirim ke model. Tool yang mengubah sesuatu tetap minta izin.
- Perintah `/mcp` dan `arve mcp` tetap sama.
- `arve rollback` dan pemasangan ulang tidak lagi gagal menyalakan layanan bila dijalankan beberapa kali berturut-turut (batas start systemd direset dulu).

## 2.0.0

Rilis besar mengikuti `ARVE_AGENT_SPEC.md` (cakupan pribadi). Fitur lama tetap jalan. Setelah update di server, database dinaikkan otomatis ke skema v5 dan salinan lama disimpan sebagai `arve.db.sebelum-vN`. Bila ada masalah, `arve rollback`.

Aplikasi Android ada di repo `arve-agent-app` (APK dibangun otomatis di GitHub Actions).

**Pengerasan (Fase 6)**
- Persetujuan kini terikat hash isi aksinya. Bila argumen berubah setelah diminta, aksi ditolak otomatis, dicatat, dan pemilik diberi tahu.
- `arve hash-password`: password panel bisa disimpan sebagai hash PBKDF2 di `.env`.
- Kunci login (8 kali gagal) kini dicatat di audit dan dikirim ke pemilik sebagai kejadian keamanan.
- `arve rollback`: kembali ke versi sebelum update terakhir. Salinan database dibuat otomatis sebelum skema dinaikkan.
- `GET /api/v1/system` dan kartu Server di dashboard: memori, disk, ukuran database, beban CPU.
- Hasil tinjauan keamanan dan ukuran kinerja ada di `AUDIT.md`.

**Dashboard web baru (Fase 3 spesifikasi)**
- Buka `<alamat panel>/dashboard` (login dengan password panel yang sama). Panel lama di `/` tetap ada.
- Menu: Overview, Chat (dengan streaming dan tombol izin), Tasks, Agents, Automations, Approvals, Usage, Integrations, Audit logs, Settings.
- Tombol Emergency stop di setiap halaman, dan banner merah selama aktif.
- Tabel punya pencarian, filter, halaman, dan keadaan kosong. Tampilan menyesuaikan layar HP.
- Satu halaman HTML tanpa langkah build (spesifikasi menyebut React; dipilih tanpa Node agar server tetap cukup Python saja). Semua data lewat `/api/v1`.

**Chat lewat API dan streaming (Fase 4)**
- `POST /api/v1/chat`: setiap pesan disimpan, dibuatkan tugas, lalu dikerjakan agent (atau CEO). Pemakaian token tercatat per tugas.
- `GET /api/v1/chat/stream/{task_id}` (Server-Sent Events): status tugas, jawaban, hasil tool, divisi mulai/selesai, permintaan izin, selesai/gagal. Bisa menyambung lagi setelah koneksi putus.
- Percakapan dan pesan disimpan di database (`/api/v1/conversations`). Riwayat lengkap dipakai selama agent hidup; setelah restart, 20 pesan terakhir dimuat ulang.
- Tugas chat bisa dibatalkan lewat `POST /api/v1/tasks/{id}/cancel`.

**Routing model (Fase 4)**
- `ARVE_MODEL_ECONOMICAL` (model hemat) dan `ARVE_MODEL_STRONG` (model kuat), keduanya opsional. Kosong = model utama, jadi tanpa setelan perilaku tidak berubah.
- Penilai mode `smart` (klasifikasi) memakai model hemat; CEO mode perusahaan (perencanaan) memakai model kuat bila divisinya tidak punya model sendiri.
- Model divisi dan tugas terjadwal bisa diisi nama model atau tingkat `hemat` / `kuat` / `utama`. Tugas terjadwal: `PATCH /api/v1/workflows/{id}` dengan `{"model": "hemat"}`.
- `GET /api/v1/settings` kini menyertakan `routing` (model per jenis pekerjaan).

**Emergency stop dan batas token bulanan (Fase 4)**
- `/darurat [alasan]` di Telegram dan terminal (atau tombol di dashboard / `POST /api/v1/emergency`): semua panggilan model, tool, tugas terjadwal, siklus perusahaan, dan persetujuan langsung berhenti. Status tersimpan di database, jadi tetap aktif setelah restart. `/darurat off` untuk melanjutkan.
- `ARVE_MONTHLY_TOKENS`: batas token per bulan, di samping batas harian. Bila terlampaui, tugas terjadwal dan siklus perusahaan ditunda (chat biasa tetap bisa).
- Setiap nyala/mati emergency stop masuk log audit.

**Laporan bisnis ARVEPoS dan ARVEMART (Fase 5, sisi agent)**
- Tool baca-saja `business_report`: penjualan, produk, outlet, pendapatan, dan stok ARVEPoS; penjualan, transaksi, produk, dan pendapatan ARVEMART.
- Disambungkan lewat `.env` (`ARVEPOS_REPORT_URL`/`_TOKEN`, `ARVEMART_REPORT_URL`/`_TOKEN`). URL kosong = mati, dan tool tidak dikirim ke model.
- Hanya GET, wajib https (kecuali localhost), redirect tidak diikuti, jawaban maksimal 512 KB.
- `GET /api/v1/integrations` dan `GET /api/v1/reports/{source}/{report}`.
- Kontrak endpoint yang perlu dibuat di kedua sistem: `docs/BUSINESS_REPORTS.md`.

**Penyimpanan SQLite (Fase 1)**
- Papan tugas, antrean persetujuan, dan pemakaian token kini disimpan di `~/.arve/arve.db` (SQLite stdlib, mode WAL, izin 600).
- Saat pertama jalan, `company/board.json`, `company/approvals.json`, dan `usage.json` dipindah sekali ke database. File aslinya tidak dihapus, hanya diberi akhiran `.dipindah`.
- Pemakaian token dicatat per panggilan (provider, model), disimpan 400 hari (`ARVE_USAGE_KEEP_DAYS`).
- Keputusan persetujuan diklaim secara atomik, jadi dua klik bersamaan (dari panel, Telegram, atau terminal) tidak bisa menjalankan aksi dua kali.
- `arve --backup` menyertakan salinan database yang konsisten walau agent sedang berjalan.
- Program kini terdiri dari `arve_agent.py` dan folder `arve/`. `install.sh` dan `arve update` menyalin keduanya.

**Struktur file (Fase 1)**
- Teks statis dipindah ke folder `arve/`: halaman admin panel (`panel_html.py`), skill bawaan (`skills_text.py`), dan templat perusahaan (`company_text.py`). Isinya tidak berubah. `arve_agent.py` turun dari sekitar 5.600 ke 5.100 baris.
- Logika agent sengaja tetap di `arve_agent.py`: banyak bagian berbagi status global (folder kerja, mode izin, UI aktif), jadi memecahnya sekarang berisiko merusak fitur yang sudah jalan.

**API v1 (Fase 1)**
- Rute baru `/api/v1/...` untuk aplikasi Flutter dan dashboard baru, berdampingan dengan `/api/...` lama. Daftar lengkap di `docs/API_V1.md`.
- Login dengan token Bearer (`POST /api/v1/auth/login`), berlaku 30 hari, bisa di-refresh dan dicabut. Database hanya menyimpan hash token.
- Tugas, riwayat tugas, persetujuan, divisi, tugas terjadwal, pemakaian token (hari ini, bulan ini, per model), setelan terbatas, dan log audit.
- `GET /api/v1/health` tanpa login untuk pemantauan.

**Siklus status tugas dan log audit (Fase 1)**
- Status tugas mengikuti spesifikasi: `pending`, `planning`, `running`, `review`, `completed`, `approval_required`, `failed`, `cancelled`. Nama lama (`todo`, `doing`, `done`, `blocked`) tetap diterima dan data lama diubah otomatis.
- Perpindahan status diperiksa. Agent tidak bisa melompat, misalnya dari `pending` langsung ke `completed`. Pemilik di panel tetap bisa memaksa.
- Setiap tugas punya riwayat (`task_events`): dibuat, ganti status, catatan, beserta pelakunya. Waktu mulai dan selesai dicatat.
- Log audit (`audit_logs`): login panel (berhasil dan gagal), setiap perubahan dari panel, dan keputusan persetujuan. Hanya nama field dan targetnya yang dicatat, bukan isi `.env` atau isi file.

**Persetujuan & keamanan**
- Satu pengaturan persetujuan `ARVE_APPROVAL` dengan lima mode: `manual` (default), `auto`, `coding`, `smart`, `all`. Ganti lewat `arve access mode <nama>`. Variabel lama (`ARVE_AUTO`, `ARVE_CODING`, `ARVE_SMART`, `ARVE_AUTO_ALL`) tetap dibaca sebagai cadangan.
- Batas keras di semua mode: `git push` (kecuali `ARVE_ALLOW_PUSH=1` di mode `all`), `sudo`, `systemctl`, pola blokir, aksi di luar home, dan folder `ARVE_ASK_PATHS`. Tugas terjadwal, mode perusahaan, dan sub-agent tidak pernah mendapat izin otomatis.
- Mode `coding`: semua aksi di dalam workspace jalan tanpa tanya, termasuk `git pull` dan shell. Instalasi paket tetap ditanya.
- Mode `smart`: perintah shell dinilai model kecil. Daftar blokir tetap tidak bisa diloloskan penilai, dan penilai yang gagal atau ragu berarti minta izin.
- `ARVE_FULL_ACCESS=1` hanya memperluas folder yang boleh dijangkau. Peringatan `⚠ DI LUAR HOME AGENT` kini hanya muncul untuk perintah yang benar-benar menyentuh path di luar home.
- Izin "sesi ini": jawab `s` di terminal atau tekan 🔁 Sesi ini di Telegram untuk program shell tertentu (misalnya `npm run`).
- Batas waktu jawaban izin: `ARVE_APPROVAL_TIMEOUT` (default 300 detik). Lewat batas = ditolak.
- Setiap keputusan izin dicatat di `~/.arve/approvals.log`.
- Program di luar allowlist diminta izin (hanya dengan sandbox aktif). Shell builtin seperti `cd` dan `export` tetap ditolak.
- `ARVE_ALLOW_PUSH=1` membuka `git push` hanya di mode `all`.

**GitHub**
- `arve connect github` memakai device login. Tidak ada client secret yang disimpan.

**Terminal & Telegram**
- Spinner di terminal menampilkan status saat agent bekerja.
- `/stop` langsung memutus perintah shell dan panggilan model.
- Telegram menerima dokumen dan zip (dengan batas ukuran dan daftar ekstensi yang diblokir).

**Installer & dokumentasi**
- `arve access mode`, `arve access smart`, `arve access coding`, `arve access all`, dan `arve access ask` ditambahkan.
- README bagian keamanan dan uninstall diperbarui.
- Rancangan pengaturan persetujuan ada di `docs/design-approval-modes.md`.

**Tes**
- Matriks tes untuk setiap mode × skenario, dan tes untuk batas keras, izin sesi, batas waktu, serta program di luar allowlist.

## 1.16.0 — Sambungkan MCP baru dengan satu perintah

- `/mcp add <nama> <url> [token]` (juga `header=<Nama-Header> <token>`), `/mcp remove`, `/mcp off|on`, `/mcp reload`, `/mcp` — di Telegram, terminal, dan `arve mcp …`. Token disimpan di `.env` sebagai `MCP_<NAMA>_TOKEN` (mcp.json hanya berisi `${…}`, izin 600), koneksi diuji langsung, URL harus https (http hanya untuk localhost), nama bawaan (buffer/composio) dilindungi, menghapus server ikut menghapus tokennya.
- Tes: 2 tes baru (server MCP tiruan).

## 1.15.1 — Tavily diperbaiki & diuji

- Permintaan Tavily sesuai dokumentasi: hanya `Authorization: Bearer`, tanpa `api_key` di body; `published_date` ikut ditampilkan.
- `/tavily <key>` menguji key dengan satu pencarian sebelum disimpan; key salah ditolak dengan pesan jelas.
- Bila Tavily gagal (key salah, kuota habis, jaringan), pencarian otomatis memakai DuckDuckGo dengan catatan penyebabnya.
- `arve doctor` benar-benar menguji Tavily.
- Tes: `TestTavily` (3 tes, server Tavily tiruan).

## 1.15.0 — Skill riset (deep research), marketing, coding lengkap; divisi terisi

- **riset:** mode cepat & **mendalam** — lingkup & asumsi, rencana sub-pertanyaan (`riset/<topik>/rencana.md`), pencarian 2 putaran (ID+EN, operator `site:`/`filetype:`, mencari bukti yang membantah), 10–25 sumber dengan catatan, silang-cek ≥2 sumber + tingkat keyakinan, kerangka analisis (pasar/kompetitor/teknologi/tren), laporan terstruktur bersumber.
- **marketing:** fondasi (positioning, persona, pilar pesan), funnel & KPI, template kampanye, copywriting (AIDA/PAS/BAB/FAB/4U), konten & SEO, email/WhatsApp, landing page, harga & promo, UTM & eksperimen, eksekusi Buffer/Composio dengan persetujuan.
- **coding:** debugging, panduan Go/React-TS/Node/PHP-Laravel/Python/Flutter/SQL, checklist audit keamanan (injeksi, IDOR, rahasia, SSRF, dependensi, konfigurasi server), performa, git, produksi & checklist deploy.
- Divisi CEO, Riset, Coding, Marketing terisi default (tanpa "TULIS DI SINI"); profil perusahaan tetap diisi pemilik.
- Skill & divisi bawaan versi lama yang **belum diubah** diperbarui otomatis; yang sudah diubah pengguna tidak disentuh.
- Batas langkah per giliran 40 → 60 (`ARVE_MAX_STEPS`); divisi Riset 80.
- Tes: `TestDefaultSkillsUpgrade` (3 tes).

## 1.14.0 — Gambar AI otomatis ikut provider chat, rsvg-convert terpasang otomatis

- `generate_image` tanpa `ARVE_IMAGE_*` memakai URL & key provider chat yang aktif (mis. 9Router) dan memilih model gambar otomatis dari daftar modelnya (`gpt-image`, `imagen`, `image`, `flux`, …). Pengaturan `ARVE_IMAGE_*` tetap diutamakan.
- Bila `images/generations` tidak tersedia, otomatis lewat `chat/completions` (`modalities: [image, text]`), membaca gambar dari `message.images`, bagian konten `image_url`, data URL, atau tautan markdown.
- Installer memasang `librsvg2-bin` (rsvg-convert, ±1 MB) untuk desain SVG → PNG, seperti bubblewrap.
- `/status` menampilkan model & host generator gambar.
- Tes: 3 tes baru.

## 1.13.0 — Membaca gambar & pasang skill dari GitHub

- **Membaca gambar (vision):** foto/gambar yang dikirim ke bot Telegram (dengan atau tanpa keterangan) disimpan di `telegram/` dalam folder kerja dan dilampirkan ke AI. Tool baru **`view_image`** untuk melihat gambar di folder kerja (mis. memeriksa poster buatan agent); tersedia untuk semua divisi. Gambar hanya dikirim pada giliran itu, lalu diganti catatan teks di riwayat (hemat token). Model tanpa dukungan gambar → pesan jelas untuk memilih model lain. Batas 8 MB per gambar.
- **Skill dari GitHub:** `arve skill add owner/repo | link folder`, `update`, `remove`, daftar; juga `/skills add …` di Telegram dan terminal. Mendukung satu skill (folder dengan `SKILL.md`) atau banyak (`<x>/SKILL.md`, `skills/<x>/SKILL.md`). Batas 60 file / 2 MB, tanpa izin eksekusi, nama dinormalkan, sumber dicatat untuk `update`, `GITHUB_TOKEN` untuk repo private. Hanya lewat perintah pengguna (bukan tool agent).
- Tes: `TestVisionAndSkills` (4 tes).

## 1.12.0 — Gambar AI, pengelola sosmed & iklan, CEO sebagai agent utama

- Tool **`generate_image`**: API gambar kompatibel OpenAI (OpenAI `gpt-image-1` default; 9Router/LiteLLM lewat `ARVE_IMAGE_BASE_URL`/`ARVE_IMAGE_API_KEY`/`ARVE_IMAGE_MODEL`). Berbayar → selalu minta izin (tidak ikut `ARVE_AUTO`). Disimpan aman (atomik, di workspace) dan dikirim ke pengguna. Aktifkan dengan `/imagegen <key>`.
- Tool **`send_to_user`**: kirim gambar/file dari folder kerja ke Telegram (foto atau dokumen, multipart tanpa library).
- Skill bawaan **sosmed-iklan**: profil brand, kalender konten, desain SVG→PNG atau gambar AI, ukuran per platform, caption, persetujuan sebelum posting, Buffer, rencana/copy/laporan iklan; iklan sungguhan & anggaran selalu lewat persetujuan.
- Mode perusahaan: divisi baru **Sosmed & Iklan** (terisi siap pakai); divisi Marketing mendapat tool gambar.
- **`/mode ceo`**: CEO menjadi agent utama di Telegram (setiap pesan ke CEO, yang mendelegasikan ke divisi); `/mode agent` untuk kembali. `/status` menampilkan agent utama dan status generator gambar.
- Identitas agent: coding, riset, marketing, serta pengelola sosmed & iklan.
- Tes: `TestImageAndSosmed` (7 tes).

## 1.11.2 — Perintah info sistem tanpa didaftarkan

- Default allowlist + tanpa izin (baca saja): `ps`, `free`, `df`, `du`, `uptime`, `uname`, `whoami`, `id`, `date`, `hostname`, `nproc`, `lscpu`, `lsblk`, `top` (otomatis `-b -n 1`), `systemctl` (hanya `status`, `is-active`, `is-enabled`, `is-failed`, `list-units`, `list-timers`, `list-unit-files`, `show`, `cat`; start/stop/restart ditolak).
- `ps`, `top`, `systemctl` di sandbox melihat proses host (tanpa namespace PID baru), tetap baca-saja dan tanpa jaringan.
- Catatan: akses penuh mengatur **folder** yang bisa disentuh; daftar **program** shell diatur terpisah (`ARVE_SHELL_ALLOW`).

## 1.11.1 — `arve access`: atur akses dalam satu perintah

- `arve access full` (akses penuh + mode otomatis), `arve access normal` (mode aman), `arve access auto [off]`, `arve access add /path [ro]`, `arve access remove /path`, dan `arve access` untuk melihat pengaturan. `.env` diubah oleh user agent (atomik, izin 600), lalu diterapkan (pasang ulang tanpa mengambil versi baru; sudo otomatis untuk instalasi sistem).
- CI menguji normal → full → add/remove dengan systemd sungguhan.

## 1.11.0 — Telegram ringkas, perintah default, notifikasi update

- **Allowlist default** ditambah: `grep`, `find`, `sed`, `awk`, `curl`, `journalctl`, `ss`, `rsvg-convert` (`go` sudah ada). Opsi berbahaya diblokir (`find -exec/-delete/-fprint*`, `journalctl --vacuum*/--rotate/…`, `ss -K`), `sed` dipaksa `--sandbox`. `grep/find/journalctl/ss` termasuk perintah baca (tanpa izin, baca-saja di sandbox); `curl` selalu memakai jaringan dan tetap minta izin.
- **Telegram ringkas:** langkah kerja tidak ditampilkan (hanya jawaban akhir; `ARVE_TG_STEPS=1` untuk menampilkan). Instruksi gaya: jawaban pendek, tanpa menceritakan langkah.
- **Blok perintah siap salin:** blok kode dikirim dengan bahasa (`language-bash`), Telegram menampilkan tombol **Copy**. AI diminta menulis perintah dalam blok ```bash.
- **Notifikasi versi baru:** cek GitHub (tersimpan 6 jam). Panel: kartu + tombol **Update sekarang**. Terminal: saran `arve update` saat membuka `arve` dan di `arve doctor`. Telegram: `/status` (baru). `ARVE_UPDATE_CHECK=0` untuk mematikan.
- **Update dari panel aman:** instalasi sistem memasang `arve-update.path/.service` (root). Kode update diambil hanya dari repo yang dikunci saat instalasi (`/opt/arve-agent/.origin`) ke folder milik root (`/opt/arve-agent/src`), bukan dari folder sumber yang bisa diubah agent; `sudo arve update` juga memakai jalur ini (sekaligus menghindari error "dubious ownership" git).
- Perbaikan: pemasangan lewat `curl … | bash` tidak lagi berhenti dengan "Set dulu repo-mu".
- README diperbarui (Telegram, `/stop`, `/undo`, `/status`, `ARVE_AUTO`, update, masalah umum baru).

## 1.10.0 — Pesan rapi di Telegram & terminal

- Jawaban AI ditampilkan dengan format: judul, **tebal**, *miring*, `kode`, blok kode, daftar, kutipan, tautan (Telegram: HTML; terminal: warna). HTML dari AI selalu di-escape; bila Telegram menolak format, pesan dikirim sebagai teks biasa. Pesan panjang dipecah per paragraf.
- Langkah kerja agent ringkas dan mudah dibaca: `📄 baca …/store/postgres.go ✓`, `⚙️ jalankan go test ./... ✗ exit=1`, `🔍 cari "nginx" di …/lirasa ✓` (sebelumnya JSON mentah).

## 1.9.1 — /stop benar-benar menghentikan tugas

- Saat agent bekerja, pesan Telegram dicek di setiap langkah: `/stop`, `stop`, `berhenti`, `hentikan`, `batal` langsung menghentikan tugas (sebelumnya pesan baru dibaca setelah tugas selesai).
- Tombol izin kini punya **⏹ Stop** selain Izinkan/Tolak; menolak satu aksi tidak lagi berarti agent lanjut mencoba cara lain bila kamu menekan Stop.
- Percakapan tetap valid setelah dihentikan (tool call yang belum dijawab dilengkapi).

## 1.9.0 — Lebih sedikit izin: baca bebas, ARVE_AUTO, /undo

- Perintah baca (`cat`, `ls`, `head`, `tail`, `wc`, `diff`, `git status/log/diff/show` bila sandbox aktif) tidak lagi minta izin — setara `read_file`. Di sandbox dijalankan baca-saja (tidak ada folder yang bisa ditulis). `tail -f` tetap ditanya.
- `ARVE_AUTO=1` (opt-in): edit file di home/folder kerja dan perintah aman (tes, build, `git add/commit`) di sandbox langsung jalan, untuk sesi dengan pemilik (terminal, Telegram, panel). Tetap ditanya: luar home (produksi), perintah berisiko, MCP, jadwal. Tugas terjadwal & mode perusahaan tidak terpengaruh.
- Cadangan otomatis sebelum setiap edit file (200 terakhir, di `~/.arve/undo`) dan perintah `/undo [n]` di Telegram & terminal.
- Deskripsi `run_shell` memberi tahu AI: satu perintah tanpa operator; untuk membaca pakai `read_file/grep/list_files`.
- Tes: `TestAutoMode` (6 tes).

## 1.8.4 — Telegram cepat di server dengan IPv6 rusak

- Koneksi keluar mengutamakan IPv4 (IPv6 tetap sebagai cadangan; `ARVE_IPV6_FIRST=1` untuk urutan asli). Di VPS yang IPv6-nya terdaftar tapi tidak tersambung, setiap panggilan Telegram sebelumnya menunggu ±70 detik → bot tertinggal dan membalas pesan sebelumnya.
- Batas tunggu Telegram: kirim pesan 20 detik (dulu 70); peringatan di log bila panggilan Telegram lambat (>5 detik).
- `/models <nomor>` setelah restart tidak lagi menjawab "Nomor tidak ada": daftar diambil ulang otomatis.

## 1.8.3 — Pesan Telegram lama tidak dijalankan ulang

- Pesan yang dikirim saat bot mati/restart (disimpan Telegram hingga 24 jam) tidak lagi dijalankan otomatis setelah bot menyala — mis. `/models 15` lama yang memilih model salah. Bot memberi tahu pesan mana yang dilewati. Batas usia: `ARVE_TG_MAX_AGE` (default 120 detik).

## 1.8.2 — Kompatibel dengan router yang streaming (9Router dll.)

- Permintaan ke AI kini menyertakan `stream: false`; bila router tetap membalas streaming (`data: …`), balasan dirakit (teks dan tool call).
- Balasan kosong / HTML / bukan JSON: pesan jelas berisi cuplikan balasan dan Content-Type, tanpa coba ulang (sebelumnya "Tidak bisa konek …: Expecting value").
- Daftar model: balasan bukan JSON tidak lagi membuat program berhenti.

## 1.8.1 — Cepat gagal, tidak tampak macet

- Penyedia AI salah alamat / mati (koneksi ditolak, nama host salah): langsung diberi tahu dengan saran `arve setup`, tanpa coba ulang (sebelumnya 5 percobaan, jeda ±15 detik per pesan).
- Coba ulang untuk error sementara (429/5xx/timeout) dibatasi 3× (`ARVE_LLM_RETRIES`), batas tunggu 180 detik (`ARVE_LLM_TIMEOUT`); setiap coba ulang dikabarkan di Telegram/terminal ("⏳ … mencoba lagi").
- `arve doctor` cepat: satu percobaan, batas 30 detik, menampilkan penyedia/URL/model dan progres. Sambung ke MCP maksimal 20 detik; daftar model 15 detik.
- `arve setup` (dan konfigurasi lewat variabel lingkungan) menghapus pilihan model lama dari `/models`, sehingga penyedia baru (mis. 9Router) langsung dipakai.

## 1.8.0 — Perintah `arve` lengkap

- `arve setup` seperti `hermes setup`: pilih penyedia → isi key/URL → daftar model diambil dari penyedia → cari (mis. "claude") → pilih nomor. Daftar diambil sekali saat setup, tidak menambah beban saat agent berjalan. Opsi baru `--list-models`.
- Baru: `arve setup` (konfigurasi ulang kapan saja), `arve config`, `arve restart|start|stop|status|logs`, `arve doctor`, `arve backup|restore`, `arve version`, `arve help`. Perintah service/setup/update otomatis memakai sudo bila perlu.
- Perbaikan: `arve update` dan `arve setup` mempertahankan user agent yang sama (sebelumnya update pada mode akses penuh akan kembali ke user `arve`).
- `arve config` membuka `.env` sebagai user agent, bukan root.
- CI menguji `help`, `version`, `status`, `restart` (PID baru), dan `setup` (user agent tetap).

## 1.7.0 — Penyedia AI "URL sendiri" (custom), mis. 9Router

- Penyedia baru `custom`: endpoint apa pun yang kompatibel OpenAI (9Router, LiteLLM, vLLM, LM Studio, proxy). Isi `ARVE_BASE_URL`, `ARVE_API_KEY` (opsional), `ARVE_MODEL` (opsional: kosong = model pertama dari endpoint).
- Installer: pilihan nomor 8 "URL sendiri"; tanpa tanya lewat `ARVE_PROVIDER=custom ARVE_BASE_URL=... ARVE_MODEL=... bash install.sh`. URL divalidasi sebelum ada yang diubah.
- `/models custom` dan panel admin bisa memilih penyedia custom; `ARVE_API_KEY` bisa diisi lewat panel.
- Key penyedia lain tidak dikirim ke URL custom.
- Tes: 5 tes baru (`TestCustomProvider`), CI installer menguji konfigurasi tanpa tanya dan penolakan URL tidak valid.

## 1.6.0 — Akses penuh gaya Hermes (opt-in, tanpa root)

- `ARVE_FULL_ACCESS=1`: agent bisa menyentuh semua yang bisa diakses user OS-nya, seperti Hermes. Dipasang dengan `sudo ARVE_FULL_ACCESS=1 bash install.sh`, agent berjalan sebagai user yang menjalankan sudo (bukan user khusus `arve`).
- Tidak pernah root: mode mati bila agent berjalan sebagai root; `/root` tak terlihat; `NoNewPrivileges` memblokir sudo/setuid; `/etc`, `/usr`, `/boot` read-only; `/proc`, `/sys`, `/dev`, `/run` diblokir.
- Tetap dilindungi: file rahasia, data agent, folder program, `.git/`. Tidak ada mode YOLO: aksi di luar folder kerja selalu ditanya manusia; jadwal & mode perusahaan tidak menyetujuinya otomatis; perintah otomatis tetap di sandbox ketat.
- Tes: 8 tes baru (`TestFullAccess`); CI menguji dengan systemd sungguhan: service berjalan sebagai `budi`, bisa menulis folder milik budi, tidak bisa membaca `/root`, menulis `/etc`/`/usr`, atau file milik root; `NoNewPrivs=1`.

## 1.5.0 — Akses proyek di luar home (gaya Hermes, opt-in)

- `ARVE_WORKSPACES` kini bisa berisi proyek produksi (mis. `/var/www/projects/toko`), dan `ARVE_WORKSPACES_RO` baru untuk akses baca-saja (log, proyek lain). Default tidak berubah: tanpa pengaturan, `/var/www` tetap tak terlihat.
- Systemd membuka hanya folder yang didaftarkan (`TemporaryFileSystem=/var/www:ro` + `BindPaths`/`BindReadOnlyPaths`); proyek lain tetap tersembunyi. Path divalidasi ketat karena unit ditulis root.
- Sandbox bubblewrap mem-bind folder tambahan (sebelumnya folder `ARVE_WORKSPACES` di bawah `/home` tidak terlihat di sandbox).
- Pengaman tetap: direktori sistem & folder terlalu luas ditolak; file rahasia tetap diblokir; tulis/edit/shell di luar home agent selalu minta izin manusia, ditandai `⚠ DI LUAR HOME AGENT`; izin 10 menit, tugas terjadwal, dan mode perusahaan tidak pernah menyetujuinya otomatis; perintah yang disetujui otomatis hanya melihat folder itu baca-saja.
- Tes: 9 tes baru (`TestExtraPaths`), CI installer menguji akses sungguhan lewat systemd (proyek terpilih bisa ditulis, proyek lain, `/var/www/html`, dan `/etc` tidak; akses hilang setelah dicabut).
- Beda dengan Hermes: Hermes (backend lokal) bisa menyentuh semua yang bisa diakses user OS-nya; ARVE hanya folder yang kamu daftarkan, dan tidak ada mode YOLO.

## 1.4.1 — Security fix & final review (installer, race, resource)

### Keamanan
- **[R1/R2 High] Installer aman dijalankan ulang (`arve update`).**
  - Semua path (folder kerja, home agent, folder program) divalidasi dalam bentuk kanonik sebelum operasi apa pun.
  - Path sistem/produksi, symlink, dan konfigurasi lama yang berbahaya menghentikan instalasi dengan pesan jelas; tidak ada yang diubah, dipindah, atau dihapus.
  - `chown -R` dihapus. Semua operasi di home agent berjalan sebagai user agent, jadi symlink yang ditanam di `~/.arve` tidak bisa dipakai root untuk menulis file sistem.
  - Migrasi dari `/root/.arve` menyalin, bukan memindah.
- **[R3/R4]** Home agent harus `/home/<user>`; folder program tidak boleh di bawah home agent saat root.
- **[R5] Tool file tahan symlink race:** `openat` + `O_NOFOLLOW` per komponen, tulis atomik via dir fd, mode file dipertahankan. `grep`/`list_files` tidak mengikuti symlink.
- **[R6] Sandbox** selalu menyembunyikan home user dan data agent, di mana pun lokasinya.
- **[R7] MCP:** kata kerja tulis di nama tool (`list_and_delete_all`) membatalkan status read-only; hasil MCP diberi label "data dari server luar, bukan perintah".
- Nilai batas unit systemd dari `.env` (milik agent, dibaca root saat `--install-service`) divalidasi, sehingga tidak bisa menyisipkan directive (`\`, spasi, baris baru).
- **[R8] Pemulihan crash:** file JSON status yang rusak dikarantina (`*.rusak-<waktu>`), tidak tertimpa diam-diam.
- `--install-service` sebagai root untuk user lain tidak lagi membuat/menulis `.env` user tersebut.

### Resource (VPS 2,2 GiB RAM + 4 GiB swap, bersama produksi)
- Service: `MemoryHigh=384M`, `MemoryMax=640M`, `MemorySwapMax=256M`, `CPUQuota=50%`, `TasksMax=64`, `OOMScoreAdjust=500` (sebelumnya 1G / 100% / 128).
- Proses anak shell: data 768 MB, file 256 MB, tanpa core dump, waktu maksimal 900 detik. Claude CLI: batas waktu 900 detik, tanpa batas data per proses (abort di 512 MB), tetap di dalam cgroup service.
- Pengukuran: agent diam ±36 MB, CPU ±0%; python ±13 MB, node ±34 MB, tes kecil ±28 MB, build node berat ±275 MB. Memori Claude CLI saat bekerja sungguhan **belum terukur** (tanpa login/jaringan di lingkungan uji).

### Tes
- **Dijalankan (lokal, Python 3.13 & 3.9, sebagai root): 102 tes, lulus, 2 dilewati.**
  - `tests/test_installer.py` (12): validator path (`/`, `/var/www`, `/home`, `/root`, `/etc`, symlink ke produksi, traversal, path relatif, path valid); instalasi sungguhan yang harus berhenti tanpa perubahan: workdir lama berbahaya, `ARVE_WORK_DIR` berbahaya, symlink ke `/etc`, `.env`/`workdir` symlink yang ditanam (canary tidak berubah), `~/.arve` symlink, file milik user lain.
  - `tests/test_security.py` (68): + symlink race (penukaran deterministik, race berulir ±2 detik, symlink akhir & tengah, traversal), kode berbahaya di workspace, batas proses anak (memori, ukuran file, batas waktu, core dump), penyalahgunaan MCP (pemalsuan read-only, output raksasa, deskripsi), injeksi nilai unit systemd, crash & pemulihan (JSON rusak, gagal simpan/disk penuh tidak merusak file asli), panel di belakang reverse proxy (hostname, cookie Secure, `X-Forwarded-For` tidak bisa melewati lockout).
- **Hanya di CI (GitHub Actions):** sandbox bubblewrap (kode berbahaya tidak bisa membaca data agent/luar, menulis ke luar, atau mengakses jaringan); installer dengan systemd sungguhan: batas unit (`systemctl show`), namespace service tidak melihat `/var/www` dan tidak bisa menulis `/etc`, `kill -9` → service pulih dengan PID baru, update dengan workdir lama `/var/www`, `ARVE_WORK_DIR=/` dan `.env` symlink ke canary berhenti tanpa mengubah canary, update normal tetap berhasil.
- **Dilewati lokal:** 2 tes sandbox (bubblewrap tidak tersedia di mesin uji; wajib lulus di CI dengan `ARVE_REQUIRE_SANDBOX=1`).
- **Simulasi saja:** disk penuh (dipalsukan lewat `OSError` ENOSPC), symlink race deterministik (penyerang dipalsukan lewat `check_path`), reverse proxy (header `Host`/`X-Forwarded-Proto` dikirim langsung, tanpa Nginx sungguhan).
- **Tidak dilakukan:** uji di VPS sungguhan (dilarang tanpa persetujuan pemilik), tekanan RAM nyata bersama layanan produksi, Nginx/HTTPS sungguhan, Telegram/MCP sungguhan, pemakaian memori Claude CLI saat bekerja.

### Status
Siap untuk **uji staging**. **Belum** dinyatakan siap produksi: CI hijau tidak cukup; perlu uji di VPS staging/produksi dengan persetujuan pemilik.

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
