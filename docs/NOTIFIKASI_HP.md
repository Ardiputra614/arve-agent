# Notifikasi HP lewat Firebase

Server ARVE Agent mengirim notifikasi ke aplikasi Android lewat Firebase Cloud Messaging (FCM), jadi hasil jadwal dan permintaan persetujuan sampai walau aplikasi ditutup. FCM gratis. Butuh server **2.19.0** dan aplikasi **1.0.11** atau lebih baru.

Yang dikirim lewat Google hanya teks umum seperti "Tugas terjadwal #3 selesai" atau "Ada aksi yang menunggu persetujuanmu (#5)". Isi hasil, judul tugas, dan nama alat tidak ikut.

## 1. Buat project Firebase (sekali saja)

Lakukan sendiri dengan akun Google-mu (ada persetujuan syarat Firebase). Boleh dari HP atau laptop.

1. Buka <https://console.firebase.google.com> lalu pilih **Create a project** (atau **Add project**).
2. Beri nama, misalnya `arve-agent`, setujui syaratnya, dan **matikan Google Analytics** (tidak dipakai). Tunggu sampai project jadi.
3. Di halaman project, tambahkan aplikasi **Android** (ikon Android, atau **Add app**).
4. **Android package name** harus persis `id.arve.arve_agent_app`. Nama panggilan bebas, SHA-1 kosongkan. Pilih **Register app**.
5. **Download google-services.json**. Langkah "Add Firebase SDK" sesudahnya lewati saja (**Next** sampai selesai): aplikasinya sudah siap.
6. Ikon roda gigi → **Project settings** → tab **Service accounts** → **Generate new private key** → **Generate key**. Satu file `.json` terunduh.

File di langkah 6 adalah **kunci rahasia**: siapa pun yang memegangnya bisa mengirim notifikasi atas nama project-mu. Jangan kirim lewat chat, jangan commit ke repo, dan hapus dari HP atau laptop setelah dipasang. Kalau bocor, hapus kuncinya di Google Cloud console (IAM → Service accounts → Keys) lalu buat yang baru.

## 2. Pasang di server (pilih salah satu)

**Dari dashboard:** Setelan → **Notifikasi HP (Firebase)** → pilih kedua file, isi password panel (dan kode autentikator bila aktif) → **Pasang**.

**Dari aplikasi:** Setelan → Server dan akun → **Notifikasi HP** (aplikasi sampai 1.0.11: Lainnya → Settings) → **Pasang Firebase** → pilih kedua file, isi password → **Simpan**.

**Lewat SSH:**

```bash
arve push setup kunci-service-account.json google-services.json
rm kunci-service-account.json google-services.json
```

Tidak perlu restart, dan APK tidak perlu dibangun ulang. Dari dashboard dan aplikasi, server menolak kalau koneksinya HTTP biasa (bila reverse proxy mengirim `X-Forwarded-Proto`); aplikasi juga menolak alamat publik tanpa HTTPS.

## 3. Daftarkan HP

1. Buka aplikasi ARVE Agent sekali (tutup dulu kalau sedang terbuka) dan pilih **Izinkan** saat diminta izin notifikasi.
2. Uji: **Notifikasi HP → Kirim notifikasi uji**, atau `arve push test` di server. Banner hanya muncul saat aplikasi **tidak** sedang dibuka, jadi untuk uji paling jelas: jalankan `arve push test` dengan aplikasi ditutup.

## Perintah

```bash
arve push            # status: aktif/mati, project, jumlah HP
arve push test       # kirim notifikasi uji
arve push off        # matikan dan hapus kunci dari server
```

## Kalau tidak muncul

| Gejala | Periksa |
|---|---|
| `Belum ada HP terdaftar` | Buka aplikasi 1.0.11+, pastikan sudah login dan lihat Setelan → Server dan akun → Notifikasi HP |
| `Google menolak kunci` | Buat kunci baru (langkah 1.6) dan pastikan jam server benar |
| `FCM menolak (403 …)` | Project settings → Cloud Messaging: **Firebase Cloud Messaging API (V1)** harus aktif |
| Terkirim tapi tidak muncul | Izin notifikasi aplikasi di pengaturan HP, mode hemat baterai, dan jangan "Paksa berhenti" aplikasinya |
| Berhenti setelah lama | Sesi aplikasi berlaku 30 hari; login lagi di aplikasi |

Notifikasi butuh HP dengan layanan Google Play. `arve backup` ikut menyimpan kunci Firebase, jadi simpan file backup dengan aman.
