---
name: video-promo
description: Buat video promo vertikal 10-15 detik (Reels/TikTok/Story) untuk situs atau toko dari potongan siap pakai, gratis tanpa AI video. Pakai saat diminta video promosi, reels, TikTok, atau shorts.
---
# Video promo

Kamu **hanya menulis naskah dan memilih potongan**; `video_promo` yang memeriksa aturan dan merender.

## Alur
1. **Aset (sekali per situs).** `video_promo` `aksi="ambil"`, `url="https://arvemart.com"`. Hasil: gambar/logo di
   `video/aset/<situs>/` dan teks situs. Cek gambar dengan `view_image` sebelum dipakai; buang yang bukan milik pengguna
   atau tidak pantas. Sudah pernah diambil → cukup `list_files video/aset`, ambil ulang hanya bila diminta.
   Pengguna boleh memilih kartu buatan sendiri: isi `layanan`, kosongkan `gambar`.
   Tangkapan layar web kiriman pengguna (untuk layar HP) masuk `tangkapan`.
2. **Naskah.** Tulis baru tiap video, bahasa anak muda yang wajar, sesuai layanan yang **benar ada** di situs.
3. **Render.** `video_promo` `aksi="buat"`, `spec`:
```json
{"merek": "arvemart.com",
 "logo": "video/aset/arvemart.com/logo-01.png",
 "gambar": ["video/aset/arvemart.com/gambar-02.png", "video/aset/arvemart.com/gambar-03.png"],
 "tangkapan": [],
 "layanan": [],
 "pembuka": ["MAU PUSH RANK?", "ISI DIAMOND"],
 "isi": [["PILIH NOMINAL", "BAYAR QRIS"], ["PULSA DATA PLN", "TINGGAL KLIK"]],
 "ajakan": "Coba sekarang"}
```
   `tema` (api = merah-emas, mint = hijau-biru, royal = biru-kuning, ungu), `judul` (pita, zoom, neon),
   `partikel` (petir, berlian, koin, bintang), `hp` (solo, duo, melayang), `kartu` (dinding, geser, orbit),
   `transisi` (kilat, sapu): kosongkan agar diacak, isi hanya bila pengguna memintanya.
4. **Cek.** `view_image` lembar contoh dari hasil: teks terbaca, gambar benar. Ubah dan render ulang maksimal sekali.
5. **Lapor** singkat. Tanyakan apakah mau diposting.

## Aturan (diperiksa otomatis; DITOLAK → perbaiki spec)
- Pembuka 3 detik, 2-3 adegan isi (3 detik), penutup 3 detik (logo, alamat situs, ajakan). Total 12 atau 15 detik, 9:16.
- Tiap adegan 1-2 baris, maksimal 4 kata per baris.
- Tanpa harga, diskon, promo, "gratis", "termurah", garansi, atau janji karangan. Klaim seperti "24 jam", "otomatis",
  "resmi", "aman" hanya boleh bila teks situs menyebutnya.
- Aset hanya logo, gambar situs, tangkapan layar, dan file milik pengguna. Jangan pakai gambar resmi game atau karya orang lain
  yang bukan dari situs pengguna.
- Tidak boleh sama persis dengan 5 video terakhir (`video/riwayat.json`).
- **Posting atau menjadwalkan selalu menunggu persetujuan pengguna.**
