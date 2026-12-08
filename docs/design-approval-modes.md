# Rancangan: satu pengaturan persetujuan untuk ARVE

Status: disetujui dengan keputusan di bagian "Keputusan". Implementasi di `feat/approval-modes`. Dibuat setelah banyak variabel persetujuan saling bertabrakan.

## Masalah sekarang

Ada enam variabel yang masing-masing punya pengecekan sendiri di `_confirm`:
`ARVE_AUTO`, `ARVE_AUTO_ALL`, `ARVE_ASK_PATHS`, `ARVE_FULL_ACCESS`, `ARVE_CODING`, `ARVE_SMART`.

Akibat nyata:
- `ARVE_FULL_ACCESS=1` menandai setiap perintah shell sebagai `risky` (`PROD_MARK`), sehingga `ARVE_AUTO`, `ARVE_CODING`, dan `ARVE_SMART` tidak pernah berlaku. Hanya `ARVE_AUTO_ALL` yang tersisa.
- Kombinasi yang masuk akal bisa saling menggagalkan, dan pengguna harus menghafal urutannya.
- `git pull` dan `fetch` di dalam workspace ikut ditanya walau mode `coding` aktif.

## Usulan

Satu pengaturan: `ARVE_APPROVAL`, dengan nilai:

| nilai    | arti                                                                                     |
|----------|------------------------------------------------------------------------------------------|
| manual   | semua aksi tulis dan shell minta izin (default)                                          |
| auto     | edit di home dan perintah aman (`SAFE_AUTO`) jalan tanpa tanya                            |
| coding   | semua aksi di dalam workspace jalan tanpa tanya, termasuk `git pull/fetch/clone` dan instalasi paket |
| smart    | perintah shell berisiko di workspace dinilai model; daftar blokir tetap tidak pernah lolos |
| all      | semua aksi sesi pemilik jalan tanpa tanya, kecuali batas keras                            |

Mode saling eksklusif. Tidak ada kombinasi.

### Batas keras (selalu tanya, di mode apa pun)

- `git push`
- tulis atau hapus di luar folder yang diizinkan
- file rahasia (`.env`, kunci, `~/.arve`)
- `sudo`, `systemctl`, `journalctl`, `crontab`, `kill -9`, dan daftar blokir `smart`
- folder di `ARVE_ASK_PATHS`
- tugas terjadwal, mode perusahaan, dan sub-agent (tidak pernah dapat persetujuan otomatis)

Catatan: mode `all` tetap tidak melewati batas keras. Usulan: `git push` tetap ditanya walau mode `all` aktif, karena paling sulit dibatalkan. Ini perlu konfirmasi pengguna (lihat pertanyaan terbuka).

### Urutan keputusan di `_confirm`

1. Batas keras → tanya.
2. Mode aktif memutuskan: `manual` tanya; `auto`, `coding`, `smart`, `all` masing-masing menerapkan aturannya.
3. Jika tidak ada yang cocok → tanya.

### Akses penuh

`ARVE_FULL_ACCESS` hanya memperluas folder yang boleh dijangkau. Ia tidak lagi menandai perintah sebagai `risky`. Peringatan `⚠ DI LUAR HOME AGENT` hanya muncul untuk perintah yang benar-benar menyentuh path di luar home, dihitung per path, bukan per perintah.

### Path, bukan flag global

Untuk setiap perintah, cek path yang disentuh (argumen dan `cwd`) terhadap workspace dan home. Perintah yang seluruh path-nya di dalam workspace dianggap aman dari sisi lokasi.

### Log

Setiap keputusan otomatis dicatat ke `~/.arve/approvals.log` (sudah ada untuk `smart`; diperluas ke semua mode).

### Migrasi

- Jika `ARVE_APPROVAL` tidak diset, baca variabel lama dan pilih mode paling permisif yang aktif.
- `arve access` menampilkan peringatan jika variabel lama masih dipakai, dan menyarankan `ARVE_APPROVAL`.
- Variabel lama tetap dibaca selama satu rilis.

## Rencana tes

Matriks keputusan: setiap mode × setiap skenario (workspace, home, luar home, `git push`, `git pull`, `sudo`, file rahasia, folder `ARVE_ASK_PATHS`, sesi jadwal).

Yang wajib lolos:
- batas keras tidak pernah diloloskan di mode apa pun
- `ARVE_FULL_ACCESS=1` tidak mengubah keputusan untuk perintah di dalam workspace
- `git push` selalu tanya
- `git pull` lolos di `coding` dan `all`, dan tanya di `manual` dan `auto`
- sesi jadwal, perusahaan, dan sub-agent tidak pernah dapat persetujuan otomatis
- migrasi variabel lama menghasilkan mode yang sama dengan sebelumnya

## Keputusan

1. `git push` di mode `all`: default tetap tanya. Bisa dibuka dengan opt-in eksplisit `ARVE_ALLOW_PUSH=1`.
2. Instalasi paket (`npm install`, `pip install`) di `coding`: tetap tanya. Pertanyaan menampilkan perintah lengkap dan keterangan bahwa perintah butuh jaringan.
3. Nama final: `ARVE_APPROVAL`. `ARVE_AUTO_ALL` dibaca sebagai alias `all` selama satu rilis.

## Pertanyaan terbuka (sudah dijawab, dipertahankan untuk riwayat)

1. `git push` di mode `all`: tetap tanya (usulan) atau ikut lolos?
2. Instalasi paket (`npm install`, `pip install`) di `coding`: lolos otomatis, atau tanya karena butuh jaringan?
3. Apakah `ARVE_AUTO_ALL` diganti nama menjadi `ARVE_APPROVAL=all`, atau tetap dipertahankan sebagai alias?

## Di luar cakupan

- Memperluas daftar `SHELL_ALLOW` secara umum.
- Dukungan `&&` dan `cd` di dalam satu perintah.
