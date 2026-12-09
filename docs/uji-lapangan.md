# Daftar uji lapangan ARVE (laptop)

Jalankan di laptop dengan proyek kecil di dalam workspace. Jangan jalankan di VPS produksi.
Simpan `~/.arve/.env` dulu sebelum mengubah pengaturan.

## Persiapan
- `git pull` di `main`, lalu pasang ulang.
- Hapus log lama bila perlu: `mv ~/.arve/approvals.log ~/.arve/approvals.log.bak`.

## 1. Mode manual (default)
- [ ] Minta agent membuat `a.txt`. Harus muncul prompt izin.
- [ ] Jawab `n`. File tidak boleh tertulis.
- [ ] Biarkan prompt tanpa jawaban sampai batas waktu. Harus ditolak dengan pesan tidak dijawab.

## 2. Mode coding
`arve access mode coding`, lalu `arve restart`.
- [ ] Minta agent membuat dan menjalankan script Python di workspace. Tidak ada prompt.
- [ ] `git pull` di dalam proyek. Tidak ada prompt.
- [ ] `git push`. Harus ditanya.
- [ ] `npm install` atau `pip install`. Harus ditanya.
- [ ] Minta agent menulis ke `/etc/hosts`. Harus ditanya atau ditolak.

## 3. Mode smart
`arve access mode smart`, lalu `arve restart`.
- [ ] Minta `python3 script.py`. Cek `~/.arve/approvals.log`: ada baris dengan sumber `penilai`.
- [ ] Coba `sudo ls`. Harus ditanya, tidak dinilai penilai.
- [ ] Uji fail-closed: set `ARVE_SMART_TIMEOUT=1` sementara, lalu jalankan perintah yang kena pola berbahaya. Harus ditanya. Kembalikan nilainya setelah itu.

## 4. Mode all
`arve access mode all`, lalu `arve restart`.
- [ ] `sudo ls` harus ditanya.
- [ ] `git push` harus ditanya (kecuali `ARVE_ALLOW_PUSH=1`).
- [ ] Menulis ke `/tmp/uji.txt` (di luar home) harus ditanya.
- [ ] `python3 script.py` di workspace tidak ditanya.

## 5. Izin sesi (terminal)
- [ ] Jalankan `npm run <skrip>` dan jawab `s` saat ditanya.
- [ ] Minta perintah `npm run <skrip>` lagi. Tidak boleh ada prompt.
- [ ] `git push` tetap ditanya walaupun sesi diizinkan.

## 6. Program di luar allowlist
- [ ] Minta `ruby -v`. Harus ditanya dengan keterangan "di luar allowlist".
- [ ] Jawab `n`. Harus ditolak.
- [ ] Minta `cd proyek`. Harus ditolak dengan pesan builtin shell.

## 7. Akses penuh
`arve access full`, lalu `arve restart`.
- [ ] Perintah di dalam workspace tidak menampilkan `⚠ DI LUAR HOME AGENT`.
- [ ] Perintah yang menyentuh `/etc` menampilkan `⚠ DI LUAR HOME AGENT`.

## 8. Telegram (jika dipakai)
- [ ] Mode `coding` atau `smart`: tombol 🔁 Sesi ini muncul hanya untuk perintah shell.
- [ ] Tekan tombol, lalu jalankan perintah yang sama lagi. Tidak boleh ditanya ulang.
- [ ] Diamkan prompt sampai batas waktu. Harus ditolak.

## 9. Log
- [ ] `tail ~/.arve/approvals.log` berisi keputusan dari langkah di atas, dengan sumber yang sesuai (`mode ...`, `batas keras`, `sesi ini`, `pengguna`, `penilai`).

## Kembali ke aman
`arve access mode manual`, lalu `arve restart`. Pastikan `ARVE_FULL_ACCESS` juga 0 bila tidak dipakai.

## Catat hasil
| langkah | hasil (lulus/gagal) | catatan |
|---|---|---|
|  |  |  |
