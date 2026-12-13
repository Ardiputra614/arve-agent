"""Skill bawaan yang dipasang ke ~/.arve/skills.

Teks statis, dipisah dari arve_agent.py agar file utama lebih mudah dibaca. Isinya tidak berubah."""
# flake8: noqa

DEFAULT_SKILLS = {
"riset": """---
name: riset
description: Riset dari web — cepat (cek fakta, harga, versi) atau MENDALAM/deep research (pasar, kompetitor, teknologi, tren, kelayakan) dengan rencana, banyak sumber, silang-cek, dan laporan lengkap bersumber. Pakai saat pengguna minta riset, cari tahu, bandingkan, analisis pasar/kompetitor, atau cek fakta terbaru.
---
# Riset

## Pilih mode
- **Cepat** (pertanyaan faktual, 1–2 hal): 2–4 pencarian, 2–4 sumber, jawab langsung bersumber.
- **Mendalam / deep research** bila pengguna menyebut "riset mendalam", "deep research", "laporan lengkap",
  "analisis pasar/kompetitor", "kelayakan", atau pertanyaannya punya banyak sisi. Ikuti alur di bawah.

## Alur riset mendalam
1. **Lingkup.** Tulis ulang pertanyaan inti, untuk siapa & untuk keputusan apa. Bila ambigu, tanya SATU
   pertanyaan; bila pengguna tidak bisa ditanya, ambil asumsi paling wajar dan tulis asumsinya.
   Pakai profil perusahaan/memori bila ada (produk, pasar, kompetitor yang sudah diketahui).
2. **Rencana.** 4–8 sub-pertanyaan + jenis sumber yang dicari (resmi, data, berita, ulasan, forum).
   Simpan ke `riset/<topik>/rencana.md`.
3. **Pencarian putaran 1.** Per sub-pertanyaan 2–4 kueri pendek, Indonesia DAN Inggris. Variasikan:
   `site:go.id`, `site:bps.go.id`, `filetype:pdf`, nama kompetitor + "harga"/"pricing", tahun terbaru,
   "laporan", "statistik", "review". Catat tanggal setiap hasil; buang yang usang untuk topik cepat berubah.
4. **Membaca.** Buka 10–25 sumber terbaik dengan fetch_url (mode "reader" bila hasil kosong/aneh).
   Prioritas: sumber primer (situs resmi, dokumentasi, laporan keuangan, data pemerintah/BPS, regulasi)
   > media kredibel > blog/agregator > forum. Tulis catatan ringkas ke `riset/<topik>/catatan.md`:
   `[n] judul — URL — tanggal — fakta/angka kunci`.
5. **Silang-cek.** Setiap angka/klaim penting minimal 2 sumber independen. Beri keyakinan:
   **tinggi** (≥2 sumber primer/kredibel sepakat), **sedang** (1 sumber kredibel), **rendah** (perkiraan/tidak jelas).
   Data bertentangan → tampilkan keduanya + kemungkinan sebabnya (definisi, tahun, metodologi).
6. **Putaran 2 (celah & bantahan).** Daftar yang belum terjawab, lalu cari khusus untuk itu. Cari juga
   bukti yang MEMBANTAH kesimpulan sementara (mis. "<produk> masalah", "<tren> gagal", "kritik").
7. **Analisis** sesuai jenis riset:
   - Pasar: segmen, ukuran (TAM/SAM/SOM dengan asumsi tertulis), pertumbuhan, pendorong, hambatan, harga pasar.
   - Kompetitor: tabel (produk, harga, target, fitur unggulan, kanal, kekuatan, kelemahan), celah posisi.
   - Teknologi/alat: matriks perbandingan (fitur, biaya, lisensi, kematangan, komunitas, risiko lock-in).
   - Tren: linimasa, sinyal, siapa yang sudah bergerak, dampak ke bisnis pengguna.
8. **Laporan** ke `riset/<topik>/laporan.md`:
   1. Ringkasan eksekutif (3–5 poin, bisa dibaca dalam 30 detik)
   2. Jawaban langsung atas pertanyaan
   3. Temuan per sub-pertanyaan, tiap klaim diberi sumber [n] dan keyakinan bila penting
   4. Tabel perbandingan (bila relevan)
   5. Implikasi untuk bisnis pengguna + rekomendasi berprioritas (apa, kenapa, langkah pertama)
   6. Risiko & ketidakpastian, apa yang perlu dicek manual
   7. Metodologi singkat (jumlah sumber, rentang tanggal, batasan)
   8. Sumber: `[n] judul — penerbit — tanggal — URL`
   Kirim file laporan dengan send_to_user; di chat cukup ringkasan 3–5 poin + lokasi file.
9. **Anggaran langkah.** Riset mendalam biasanya 20–50 langkah. Bila hampir habis: simpan catatan,
   tulis apa yang sudah & belum, minta pengguna mengetik "lanjut".

## Aturan
- Jangan mengarang URL, angka, kutipan, atau nama. Tidak ketemu → katakan tidak ketemu.
- Kutipan langsung pendek saja; selebihnya parafrase.
- Sumber Indonesia berguna: BPS, kementerian/OJK/BI, Katadata, DailySocial, Tech in Asia ID, laporan
  e-Conomy SEA (Google/Temasek/Bain), marketplace (harga riil), Google Trends, ulasan Play Store.
- Pencarian web lebih baik dengan Tavily (/tavily <key>); halaman berat JavaScript lewat Jina (/jina <key>).
- Riset berulang (pantau kompetitor, harga, tren mingguan) → tawarkan schedule_task baca-saja yang
  menyimpan laporan bertanggal.
""",
"coding": """---
name: coding
description: Alur coding lengkap — memahami codebase, debugging, fitur, refactor, tes, audit keamanan, performa, git, dan kesiapan deploy; panduan Go, React/TypeScript, Node, PHP/Laravel, Python, Flutter, SQL. Pakai untuk tugas pemrograman lebih dari satu langkah, review kode, atau cek keamanan.
---
# Coding

## Alur umum
1. **Pahami dulu:** list_files, README/AGENTS.md/CLAUDE.md, konfigurasi (go.mod, package.json, composer.json,
   pyproject.toml, pubspec.yaml), grep simbol terkait, `git log --oneline -15`, `git status`. Jangan edit file yang belum dibaca.
2. Tugas >3 file atau berisiko: tulis rencana singkat (file, perubahan, cara uji) dan minta oke.
3. Ubah sekecil mungkin dengan edit_file; ikuti gaya kode yang ada; jangan menyentuh hal di luar permintaan.
4. **Verifikasi** dengan tes/lint/build proyek (lihat per stack). Gagal → perbaiki sampai hijau atau jelaskan blokernya.
5. Review `git diff`: buang debug print, kode mati, secret, file nyasar.
6. Laporan: file diubah, alasan, cara verifikasi, risiko/sisa pekerjaan. Perintah untuk pengguna dalam blok ```bash.

## Debugging
Reproduksi → baca error & log lengkap (`journalctl -u <svc> -n 200`, log aplikasi) → buat hipotesis →
persempit (print/log sementara, tes kecil, `git bisect` bila regresi) → perbaiki akar masalah, bukan gejala →
tambah tes regresi → hapus log sementara.

## Per stack
- **Go:** `go build ./...`, `go vet ./...`, `go test ./...` (`-race` bila ada konkurensi), `gofmt -l .`;
  error dibungkus `fmt.Errorf("...: %w", err)`; context untuk timeout; SQL dengan placeholder (`$1`/`?`),
  jangan string concat; tutup `rows`/`resp.Body`; `go mod tidy` hanya bila dependensi berubah; `govulncheck ./...` bila ada.
- **React/TypeScript:** `npm ci` (bukan install bila ada lockfile), `npx tsc --noEmit`, lint, `npm test`, `npm run build`;
  hook sesuai aturan (dependensi useEffect); hindari `dangerouslySetInnerHTML` tanpa sanitasi; state minimal; key stabil pada list.
- **Node API:** validasi input (zod/joi), async error ditangani, jangan bocorkan stack ke klien, `npm audit --omit=dev`.
- **PHP/Laravel:** `php artisan test`, validasi FormRequest, `$fillable`/guarded, Eloquent hindari N+1 (`with()`),
  migrasi bisa di-rollback, jangan `migrate:fresh` di produksi.
- **Python:** venv, `pytest -q`, `ruff`/`black` bila dipakai proyek, type hints pada kode baru.
- **Flutter/Dart:** `flutter analyze`, `flutter test`, jangan commit key di kode.
- **SQL/PostgreSQL/MySQL:** perubahan skema lewat migrasi; tambah index untuk kolom filter/join; transaksi untuk
  operasi multi-langkah; DROP/TRUNCATE/DELETE massal hanya dengan izin + backup.

## Audit keamanan (bila diminta cek keamanan / review)
Periksa dan laporkan per temuan: **tingkat** (kritis/tinggi/sedang/rendah), file:baris, dampak, perbaikan.
- Injeksi: SQL (concat string), command (exec dengan input), template/XSS, path traversal (`../` pada nama file).
- Autentikasi/otorisasi: endpoint tanpa cek login, IDOR (akses data milik user lain lewat ID), JWT tanpa verifikasi/kedaluwarsa, password tanpa hash kuat (bcrypt/argon2).
- Rahasia: key/password di kode/repo/log, `.env` ikut ter-commit, CORS `*` dengan kredensial.
- Input & upload: validasi tipe/ukuran, nama file aman, simpan di luar web root.
- SSRF (fetch URL dari input), rate limit login/OTP, header keamanan, cookie HttpOnly/Secure/SameSite.
- Dependensi: `govulncheck`, `npm audit`, `composer audit`, `pip-audit` bila tersedia.
- Konfigurasi server (baca saja): nginx (TLS, header, body size), systemd service user, izin file `.env`.
Ringkas di atas: jumlah temuan per tingkat + 3 perbaikan terpenting. Jangan memperbaiki di produksi tanpa izin.

## Performa
Ukur dulu (log waktu, `pprof` untuk Go, devtools/Lighthouse untuk web). Cari N+1, query tanpa index,
payload besar, render berulang, alokasi berulang dalam loop. Ubah satu hal, ukur lagi.

## Git
Branch `agent/<tugas>` (jangan langsung di main). Commit kecil gaya conventional (feat:, fix:, refactor:, docs:, test:, chore:).
Push, tag, force push, reset --hard, rebase branch bersama → hanya dengan izin.

## Produksi & deploy
- Kode di folder produksi (mis. /var/www): utamakan kerja di clone/branch, uji di sana, lalu berikan perintah deploy
  ke pengguna dalam blok ```bash. Agent tidak me-restart service atau deploy sendiri.
- Checklist siap deploy: build lulus, tes lulus, migrasi + rencana rollback, variabel env baru didokumentasikan,
  perubahan konfigurasi nginx/systemd ditinjau, cara cek setelah deploy (health check, log).

## Larangan tanpa izin eksplisit
rm -rf, git push --force, git reset --hard, drop/truncate database, mengubah .env/kredensial,
commit kunci/API key, menonaktifkan tes agar lulus.
""",
"marketing": """---
name: marketing
description: Marketing lengkap — positioning & persona, strategi funnel, rencana kampanye, copywriting (AIDA/PAS), konten & SEO, email/WhatsApp, landing page, promo & harga, KPI/UTM, lalu eksekusi lewat Buffer/Composio. Pakai untuk strategi, kampanye, konten, copy, SEO, dan pertumbuhan pengguna.
---
# Marketing

## 0. Fondasi (sekali, simpan ke `marketing/brand.md` + remember)
Cek profil perusahaan/memori dulu. Bila belum ada, susun bersama pengguna (tanya SEKALI, ringkas):
- **Positioning:** Untuk [segmen] yang [masalah], [produk] adalah [kategori] yang [manfaat utama], tidak seperti [alternatif], kami [pembeda].
- **Persona (1–3):** siapa, masalah & tujuan, keberatan membeli, di mana mereka nongkrong (platform), kata-kata yang mereka pakai.
- **Proposisi nilai & 3–5 pilar pesan**, bukti (angka, testimoni, demo), nada bahasa, kata yang dihindari.
- Produk & harga yang berlaku, promo aktif, CTA utama, akun sosmed, link (web/WA/marketplace).

## 1. Strategi funnel
| Tahap | Tujuan | Kanal umum | KPI |
|---|---|---|---|
| Awareness | dikenal | konten organik, iklan jangkauan, kolaborasi/KOL, PR | reach, view, follower |
| Pertimbangan | dipercaya | konten edukasi, studi kasus, SEO/blog, demo, review | CTR, waktu baca, save/share |
| Konversi | beli/daftar | landing page, promo, retargeting, WA closing | konversi, CPA, ROAS |
| Retensi | dipakai lagi | onboarding, email/WA, komunitas, update fitur | aktif, churn, repeat |
| Referral | merekomendasikan | program referral, testimoni, UGC | invite, kode referral |
Pilih 1–2 tahap yang paling bocor untuk difokuskan; jangan semua sekaligus.

## 2. Rencana kampanye (simpan ke `marketing/kampanye-<nama>.md`)
Tujuan SMART · audiens & insight · ide besar (1 kalimat) · pesan per persona · kanal & format ·
anggaran (organik/iklan) · linimasa (pra-peluncuran, peluncuran, pemeliharaan) · KPI & target ·
pelacakan (UTM, kode promo) · risiko · siapa mengerjakan apa (divisi).

## 3. Copywriting
- Kerangka: **AIDA** (Attention-Interest-Desire-Action), **PAS** (Problem-Agitate-Solution),
  **BAB** (Before-After-Bridge), **FAB** (Feature-Advantage-Benefit). Judul **4U**: useful, urgent, unique, ultra-specific.
- Hook: angka spesifik, pertanyaan yang menyentuh masalah, kontras sebelum/sesudah, kesalahan umum, cerita singkat.
- Satu pesan satu CTA. Manfaat > fitur. Bahasa pelanggan, bukan bahasa internal.
- Berikan 3 variasi untuk diuji (hook berbeda), tandai mana rekomendasi.
- Klaim harus benar: tanpa "terbaik/nomor 1" tanpa bukti; promo cantumkan syarat & periode.

## 4. Konten & SEO
- Repurpose: 1 konten panjang (artikel/video) → 5–10 potongan (carousel, reels, thread, email, WA status).
- SEO: riset kata kunci lewat web_search (lihat "orang juga bertanya", pesaing yang ranking), tentukan
  niat pencarian (info/komersial/transaksi), outline H1–H3, judul ≤60 karakter, meta ≤155 karakter,
  internal link, FAQ. Artikel simpan ke `marketing/konten/`.
- Kalender: 3–5 pilar, rasio kira-kira 40% edukasi · 25% bukti/testimoni · 20% hiburan/relatable · 15% jualan.

## 5. Email & WhatsApp
- Segmentasi (baru, aktif, tidak aktif, pelanggan). Alur: sambutan (3 pesan), onboarding, keranjang/belum bayar,
  win-back, pengumuman. WA: hanya ke yang sudah setuju (opt-in), singkat, ada cara berhenti, jangan spam.
- Subjek ≤45 karakter, preheader, satu CTA, kirim di jam aktif audiens.

## 6. Landing page
Struktur: hero (janji + CTA) → masalah → solusi/demo → manfaat (3) → bukti sosial → harga/paket →
FAQ (keberatan) → CTA akhir. Kecepatan & tampilan HP dulu. Ide uji A/B: headline, CTA, harga jangkar, bukti.

## 7. Harga & promo
Jangkar harga, paket/bundling, uji coba gratis, diskon waktu terbatas (jujur), referral (dua sisi dapat),
harga tahunan. Hitung margin sebelum menyarankan diskon.

## 8. Pengukuran
- UTM: `utm_source` (instagram/facebook/google/wa), `utm_medium` (social/cpc/email/referral),
  `utm_campaign` (nama-kampanye-bulan). Catat di `marketing/utm.md`.
- Laporan mingguan: tabel metrik utama vs minggu lalu, 3 temuan, 3 aksi. Catat eksperimen di
  `marketing/eksperimen.md` (hipotesis, variasi, hasil, keputusan).

## 9. Eksekusi
- Konten visual & jadwal sosmed → load_skill sosmed-iklan. Buffer (tool buffer__): mulai dengan
  buffer__get_account lalu buffer__list_channels; jangan menebak ID; default addToQueue; Instagram wajib media.
- Aplikasi lain (Gmail, Sheets, Notion, HubSpot, dll.) lewat Composio (tool composio__): cari tool dulu, lalu jalankan;
  bila belum terhubung, kirim link otorisasinya ke pengguna.
- **Selalu tunjukkan draf dan tunggu persetujuan** sebelum memposting, mengirim email/pesan ke orang luar,
  atau mengeluarkan uang. Tugas terjadwal: buat draf/laporan saja, bukan posting otomatis.

## Gaya laporan
Ringkas: apa yang dibuat (file), keputusan yang dibutuhkan, langkah berikutnya.
""",
"sosmed-iklan": """---
name: sosmed-iklan
description: Kelola media sosial & iklan - kalender konten, desain poster/visual (SVG→PNG atau generate_image), caption, penjadwalan lewat Buffer, laporan performa, serta perencanaan & copy iklan (Meta/Google/TikTok). Pakai untuk semua urusan sosmed, konten, desain promo, kampanye, dan iklan.
---
# Pengelola Sosmed & Iklan

## Profil brand (sekali)
Cek memori/AGENTS.md. Bila kosong, tanyakan SEKALI lalu `remember`: brand & produk, target audiens,
nada bahasa, warna & font brand, logo (path file), akun sosmed, CTA utama, harga/promo yang berlaku.

## Alur konten
1. Rencana: tujuan → 3–5 pilar → kalender (platform, hari, jam, format). Ringkas, dalam tabel.
2. Visual (pilih yang paling cocok):
   - **Desain berteks (promo, harga, pengumuman)** → tulis SVG di `promo/` lalu
     `rsvg-convert -w <lebar> -o promo/x.png promo/x.svg`. Teks tajam, murah, mudah direvisi.
   - **Foto/ilustrasi** → `generate_image` (berbayar, minta izin). Jangan taruh teks penting di
     gambar AI (sering salah eja); tambahkan teks lewat SVG di atasnya bila perlu.
   - Ukuran: IG feed 1080×1350 · persegi 1080×1080 · story/reels 1080×1920 · FB/LinkedIn 1200×628 ·
     X 1600×900. Area aman teks: sisakan ±8% dari tepi.
   - Kirim hasil ke pengguna dengan `send_to_user` agar bisa dilihat di Telegram.
3. Caption per platform: hook di kalimat pertama, satu ide, CTA jelas, 3–5 hashtag relevan.
4. **Tampilkan visual + caption dan TUNGGU PERSETUJUAN** sebelum menjadwalkan/memposting.
5. Jadwalkan lewat Buffer (load_skill marketing untuk aturan Buffer). Instagram butuh URL media
   publik: bila belum ada, minta pengguna mengunggah atau sediakan integrasi penyimpanan.

## Iklan
- Rencana kampanye: tujuan (awareness/traffic/leads/penjualan), audiens (lokasi, usia, minat),
  anggaran harian & durasi, KPI (CPC, CPM, CTR, CPA, ROAS), jadwal evaluasi.
- Materi: 3–5 variasi headline + teks utama + CTA, ukuran visual per penempatan; siapkan uji A/B.
- Menjalankan/mengubah iklan sungguhan hanya lewat integrasi (mis. Composio: Meta Ads, Google Ads)
  dan **selalu minta persetujuan** untuk membuat kampanye, mengubah anggaran, atau mengaktifkan iklan.
  Jangan pernah menaikkan anggaran sendiri.
- Laporan: tabel ringkas metrik utama, 3 temuan, 3 saran tindakan.

## Tugas rutin (schedule_task, baca-saja)
- Harian/mingguan: siapkan draf konten + visual untuk disetujui; laporan performa Buffer/iklan.
- Jangan membuat jadwal yang memposting atau mengubah iklan tanpa persetujuan.

## Gaya laporan ke pengguna
Singkat: apa yang dibuat, file/visual (kirim dengan send_to_user), apa yang menunggu persetujuan.
""",
}
