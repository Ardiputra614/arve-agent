---
name: poster-sosmed
description: Rakit poster/konten gambar sosmed sebagai SVG lalu ubah ke PNG dengan rsvg-convert, tanpa browser (feed IG 1080x1350, story 1080x1920, persegi). 7 tata letak (klasik, promo, kutipan, langkah, statistik, belah, minimal), adegan 3D bawaan atau dari AI gratis tanpa tulisan; teks dirakit otomatis. Pakai saat diminta membuat poster, konten visual, atau gambar untuk Instagram/sosmed.
---
# Poster sosmed (SVG + rsvg-convert)

Prinsip: **AI hanya membuat adegan tanpa tulisan.** Semua teks (brand, pill, judul, poin, balon, CTA) dirakit
oleh `buat_poster.py` sebagai SVG: ejaan benar, judul otomatis dibungkus dan dikecilkan supaya muat, gaya sama tiap kali.

## Ukuran
`feed` 1080x1350 (utama) · `persegi` 1080x1080 · `story` 1080x1920 (area UI Instagram atas/bawah otomatis dikosongkan).

## Alur
1. **Brief.** Ambil dari memori/profil brand: nama, logo, warna (latar gelap + 1 aksen), akun sosmed, maskot
   (PNG transparan di folder kerja, mis. `brand/maskot.png`). Judul maks ±8 kata; 1–2 kata penting diberi aksen.
   Kalau brand belum ada di memori, tanya SEKALI lalu `remember`.
2. **Siapkan perakit (sekali saja).** Bila `poster/buat_poster.py` belum ada di folder kerja, jalankan berurutan:
   `mkdir -p poster` lalu
   `curl -fsSL -o poster/buat_poster.py https://raw.githubusercontent.com/Ardiputra614/arve-agent/main/skills/poster-sosmed/buat_poster.py`
   Unduh ulang (perintah `curl` yang sama) kalau pengguna minta versi terbaru, atau kalau baris `OK:` di langkah 5
   tidak menyebut `tata=` (perakit lama, belum punya template).
3. **Pilih tata letak (`tata`)** sesuai isi, dan variasikan antar-posting supaya feed tidak seragam:
   | tata | dipakai untuk | kunci wajib/khusus |
   |---|---|---|
   | `klasik` (bawaan) | fitur, masalah → solusi, teaser | `judul`; `sub` atau `poin`, `adegan`, `maskot`, `balon` |
   | `promo` | diskon, harga, flash sale (latar warna aksen) | `judul`, `angka` ("50%", "Rp49rb"), `angka_label` ("DISKON"), `coret` (harga lama), `sub` (periode) |
   | `kutipan` | testimoni pelanggan (latar terang, kartu) | `kutipan`, `nama`, `peran`, `bintang` (0–5), `foto` opsional, `judul` opsional |
   | `langkah` | tips, cara, tutorial 2–4 langkah bernomor | `judul`, `poin`: `[{"judul": "...", "teks": "..."}]` (teks opsional) |
   | `statistik` | angka/fakta/hasil (kartu angka besar) | `judul`, `statistik`: `[{"angka": "3x", "teks": "..."}]` maks 3 |
   | `belah` | fitur baru, produk (adegan atas, teks di panel putih bawah) | `judul`, `sub`, `adegan`, `maskot` opsional |
   | `minimal` | pengumuman, kutipan motivasi, jam buka/libur (tipografi saja) | `judul` (pendek, ≤7 kata), `sub` |
   Semua tata memakai `brand`/`logo`, `pill`, `cta`, `warna`, `ukuran`. CTA berisi `@akun` → ikon Instagram, selain itu ikon panah.
   Di latar terang (`kutipan`, panel bawah `belah`) dan `promo`, kata `*aksen*` otomatis memakai `bg2` supaya terbaca.
   Adegan (langkah 3b) hanya dipakai `klasik` dan `belah`.
3b. **Pilih adegan** (khusus `klasik`/`belah`).
   - Bawaan (tanpa AI, selalu jalan): `"rak"` (rak stok + tablet), `"kasir"` (meja kasir, layar POS, struk, tas belanja),
     `"grafik"` (grafik naik + koin). Pilih yang paling dekat dengan tema.
   - AI gratis (lebih variatif): `generate_image` prompt Inggris, size `1024x1024`, path `poster/<slug>/adegan.png`.
     Pola: `isometric 3D illustration of <objek konkret dari tema>, soft clay render, rounded shapes, soft studio
     lighting, plain dark navy blue background, centered, NO text, no letters, no numbers, no logo, no watermark`.
     Latar gelap polos supaya menyatu dengan poster (tepinya dipudarkan otomatis). Gagal/tidak aktif → pakai adegan bawaan.
4. **Tulis konfigurasi.** `write_file poster/<slug>/poster.json`, contoh:
```json
{"ukuran": "feed",
 "brand": "ARVEPoS",
 "pill": "Segera hadir",
 "judul": "Stok barang sering nggak *cocok?*",
 "sub": "Cek stok otomatis tiap ada transaksi.",
 "adegan": "rak",
 "maskot": "brand/maskot.png",
 "balon": "Tenang, ARVEPoS yang hitung!",
 "cta": "Ikuti @arvepos",
 "warna": {"bg1": "#0a1a45", "bg2": "#1747b5", "aksen": "#ffd23f", "aksen2": "#5ec8ff"}}
```
   Contoh tata lain (cukup kunci yang dipakai):
```json
{"tata": "promo", "brand": "ARVEPoS", "pill": "Promo akhir tahun", "judul": "Langganan Pro jadi *lebih hemat*",
 "angka": "50%", "angka_label": "Diskon", "coret": "Rp198rb", "sub": "Berlaku 22–31 Desember", "cta": "Daftar di arvepos.com"}
{"tata": "langkah", "brand": "ARVEPoS", "pill": "Tips usaha", "judul": "3 langkah stok *nggak bocor*",
 "poin": [{"judul": "Catat barang masuk", "teks": "Scan barcode saat barang datang."}, {"judul": "Jual lewat kasir"}],
 "cta": "Ikuti @arvepos"}
```
   Kunci lain: `logo` (PNG/JPG, menggantikan teks brand), `poin` (daftar maks 4 butir bercentang, untuk tips/fitur),
   `font` (bawaan Poppins, lalu Inter), `judul_baris_maks` (bawaan 3), `adegan_lembut` (false = tepi gambar AI tidak dipudarkan),
   `keluaran` (path SVG; bawaan `poster.svg` di folder json). Kata di dalam `*...*` berwarna aksen.
   Semua path gambar relatif terhadap folder kerja; hanya PNG/JPG. Hindari emoji di teks.
   Kunci yang tidak dipakai dihapus saja (mis. tanpa maskot: hapus `maskot`; tanpa `balon` tidak ada balon).
5. **Rakit + render.** `python3 poster/buat_poster.py poster/<slug>/poster.json`. Keluarannya menyebut perintah berikutnya,
   mis. `rsvg-convert -w 1080 -h 1350 -o poster/<slug>/poster.png poster/<slug>/poster.svg` — jalankan persis itu.
   Ada baris `PERINGATAN` (judul/kutipan/langkah kepanjangan, ruang sempit, balon/sub terlalu panjang) → pendekkan teks
   di json, ulangi. `GALAT: tata "x" butuh kunci "y"` → lengkapi kunci wajib tata itu.
6. **Cek.** `view_image poster/<slug>/poster.png`: judul terbaca dari jauh, adegan tidak menabrak teks, balon menunjuk maskot,
   tidak ada teks terpotong. Perbaiki json dan ulangi bila perlu (maks 2 putaran).
7. **Kirim.** `send_to_user poster/<slug>/poster.png` dengan caption singkat (masuk ke chat dan Dokumen).
   Tawarkan caption IG (hook, 1 ide, CTA, 3–5 hashtag). Posting/menjadwalkan HANYA setelah pengguna setuju
   (lihat skill sosmed-iklan untuk Buffer).

## Seri & carousel
Satu json per slide dengan `warna`, `brand`, `cta` yang sama; ganti judul/poin/adegan/tata. Pola carousel yang enak:
slide 1 `klasik` atau `minimal` (hook), tengah `langkah`/`statistik`, bukti `kutipan`, terakhir `promo` atau CTA.
Kirim semua PNG berurutan.

## Kalau gagal
- `rsvg-convert` tidak ada: minta pengguna memasang di server (bukan oleh agent): `sudo apt install -y librsvg2-bin`.
- Font jelek/"font tidak ditemukan": minta pengguna `sudo apt install -y fonts-inter`, atau salin file TTF Poppins
  (ExtraBold, SemiBold) ke `/usr/local/share/fonts/` lalu `sudo fc-cache -f`.
- `curl` gagal (server tanpa internet): minta pengguna menyalin `skills/poster-sosmed/buat_poster.py` dari repo
  ke `poster/buat_poster.py` di folder kerja.
- Generator gambar gratis: Pollinations (key gratis di enter.pollinations.ai) → `.env`:
  `ARVE_IMAGE_BASE_URL=https://gen.pollinations.ai/v1`, `ARVE_IMAGE_API_KEY=sk_…`, `ARVE_IMAGE_MODEL=flux`.
  Agent tidak pernah membaca/menulis key; pengguna yang mengisinya.

## Gaya
- Satu titik fokus, judul besar, banyak ruang kosong; maksimal 1 kalimat `sub` ATAU 3–4 `poin`, jangan keduanya panjang.
- Jangan pakai tata yang sama lebih dari 2 posting berturut-turut; ganti `tata` atau `adegan`.
- Warna: latar gelap dari warna brand, `aksen` terang (kata judul, pill, poin), `aksen2` untuk cahaya latar.
- Pill = konteks singkat (SEGERA HADIR, PROMO, TIPS USAHA, FITUR BARU). CTA = satu ajakan (Ikuti @akun, Coba gratis).
