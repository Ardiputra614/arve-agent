# Laporan bisnis: endpoint yang dibutuhkan dari ARVEPoS dan ARVEMART

> **Disarankan sekarang: arah dorong.** Projek yang mengirim ringkasan ke penerima agent, tanpa membuka endpoint apa pun di projek. Lihat [REPORT_INGEST.md](REPORT_INGEST.md). Halaman ini menjelaskan arah tarik (agent membaca endpoint projek), yang tetap didukung.

ARVE AGENT hanya **membaca** laporan. Sisi agent sudah siap; repo ARVEPoS dan ARVEMART belum diubah. Bagian ini adalah kontrak yang nanti perlu dibuat di kedua sistem itu.

## Menyambungkan

Di `~/.arve/.env` (atau lewat panel / `PATCH` di masa depan):

```
ARVEPOS_REPORT_URL=https://<domain-arvepos>/api/agent/v1
ARVEPOS_REPORT_TOKEN=<token baca-saja>
ARVEMART_REPORT_URL=https://<domain-arvemart>/api/agent/v1
ARVEMART_REPORT_TOKEN=<token baca-saja>
```

URL kosong berarti sumber mati, dan tool `business_report` tidak dikirim ke model (hemat token). URL wajib https, kecuali `localhost`. Redirect tidak diikuti. Jawaban maksimal 512 KB.

## Kontrak umum

```
GET {BASE}/reports/{laporan}?start=YYYY-MM-DD&end=YYYY-MM-DD[&outlet=<kode>]
Authorization: Bearer <token>
Accept: application/json
```

- Token khusus agent, **hanya bisa membaca laporan**, bisa dicabut dari sistem bisnis. Jangan pakai token admin.
- Rentang maksimal 366 hari. Default dari agent: 7 hari terakhir.
- Nilai uang dalam rupiah, bilangan bulat. Tanggal ISO, zona waktu toko.
- Kode galat: 401 token salah, 403 token tanpa izin laporan, 404 laporan belum ada, 422 parameter salah.
- Jangan kirim data pribadi pelanggan (nama, nomor HP, alamat). Agregat saja.

## ARVEPoS

| Laporan | Isi yang disarankan |
|---|---|
| `sales` | `{"currency": "IDR", "rows": [{"date", "transactions", "gross", "discount", "net"}], "total": {...}}` |
| `products` | `{"rows": [{"sku", "name", "qty", "net", "margin"}]}` urut penjualan terbesar, maksimal 100 baris |
| `outlets` | `{"rows": [{"outlet", "transactions", "net", "avg_ticket"}]}` |
| `revenue` | `{"gross", "discount", "tax", "net", "payment_methods": [{"method", "net"}], "previous_period": {...}}` |
| `stock` | `{"rows": [{"sku", "name", "outlet", "on_hand", "avg_daily_sold", "days_left"}]}` stok menipis dulu |

`outlet` opsional untuk semua laporan ARVEPoS.

## ARVEMART

| Laporan | Isi yang disarankan |
|---|---|
| `sales` | `{"currency": "IDR", "rows": [{"date", "orders", "gross", "net"}], "total": {...}}` |
| `transactions` | `{"orders", "paid", "pending", "cancelled", "refunded", "avg_order_value"}` |
| `products` | `{"rows": [{"sku", "name", "qty", "net", "views", "conversion"}]}` maksimal 100 baris |
| `revenue` | `{"gross", "discount", "shipping", "fees", "net", "previous_period": {...}}` |

## Di sisi agent

- Tool `business_report(source, report, start, end, outlet)` untuk CEO dan semua divisi.
- `GET /api/v1/integrations` dan `GET /api/v1/reports/{source}/{report}?start=&end=&outlet=` untuk aplikasi dan dashboard.
- Aksi yang mengubah data (harga, produk, promo) **tidak** ada. Tahap lanjutan spesifikasi itu wajib lewat persetujuan dan baru dibuat setelah endpoint baca-saja berjalan.
