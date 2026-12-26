# Laporan masuk: cara memasang pengirim laporan di projek

ARVE AGENT punya **penerima laporan**. Projek (ARVEPoS, Lirasa, toko, aplikasi apa pun) mengirim ringkasan angka ke agent, lalu agent bisa menganalisisnya kapan saja atau lewat jadwal rutin.

Arahnya **dorong**: projek yang mengirim, agent tidak pernah masuk ke projek. Pengirim juga tidak bisa membaca apa pun dari agent; jawabannya hanya "diterima" atau kode galat. Jadi caranya sama untuk projek di VPS yang sama maupun di server luar.

```
projek (cron / scheduler) ──POST JSON + token──▶ https://agent.domainmu/api/v1/reports/ingest
                                                    │
                                    disimpan di ~/.arve/arve.db (tabel reports)
                                                    │
                     agent: tool project_reports · dashboard "Laporan masuk" · arve laporan show
```

Untuk arah sebaliknya (agent yang menarik laporan dari endpoint baca-saja), lihat [BUSINESS_REPORTS.md](BUSINESS_REPORTS.md).

## 1. Buat token projek

Satu projek, satu token. Token hanya ditampilkan **sekali**; yang disimpan agent hanya hash-nya.

**Dashboard:** **Setelan → File → Laporan masuk** → isi nama (huruf kecil, mis. `arvepos`) dan judul → **Buat token**. Dashboard langsung menampilkan baris `.env` dan contoh `curl` untuk uji.

**Terminal (di server agent):**

```bash
arve laporan add arvepos "ARVEPoS"     # buat token
arve laporan list                      # daftar projek + alamat penerima
arve laporan show arvepos              # 20 laporan terakhir
arve laporan rotate arvepos            # token baru; token lama langsung mati
arve laporan revoke arvepos            # cabut; laporan lama tetap tersimpan
arve laporan remove arvepos            # hapus projek + semua laporannya
```

**API (token pemilik):** `POST /api/v1/report-sources {"name","title"}`, `POST /api/v1/report-sources/{nama}/rotate`, `DELETE /api/v1/report-sources/{nama}` (cabut) atau `?purge=1` (hapus). Lihat [API_V1.md](API_V1.md).

## 2. Isi `.env` projek

```
ARVE_AGENT_REPORT_URL=https://agent.domainmu/api/v1/reports/ingest
ARVE_AGENT_REPORT_TOKEN=arvr_xxxxxxxxxxxxxxxxxxxxxxxx
```

- Projek di **VPS yang sama** boleh memakai `http://127.0.0.1:8090/api/v1/reports/ingest` (tidak lewat internet).
- Projek di **server luar** wajib `https://`. Agent harus bisa dibuka dari internet lewat reverse proxy (nginx/Caddy/Cloudflare Tunnel), dan domainnya ada di `ARVE_PANEL_HOSTNAMES`.
- Kosongkan salah satu nilai untuk mematikan pengiriman. Pengirim sebaiknya diam saja (tidak error) bila belum diisi.

## 3. Format kiriman

```
POST {ARVE_AGENT_REPORT_URL}
Authorization: Bearer {ARVE_AGENT_REPORT_TOKEN}
Content-Type: application/json
X-Arve-Timestamp: 1765700000          (opsional, untuk tanda tangan)
X-Arve-Signature: sha256=<hex>        (opsional, lihat bagian 5)
```

```json
{
  "kind": "daily_summary",
  "period": {"start": "2026-12-13", "end": "2026-12-13"},
  "schema": 1,
  "currency": "IDR",
  "timezone": "Asia/Jakarta",
  "generated_at": "2026-12-14T00:15:00+07:00",
  "data": { "...": "angka agregat bebas, lihat contoh di bawah" }
}
```

| Kolom | Wajib | Keterangan |
|---|---|---|
| `kind` | ya | jenis laporan: huruf kecil, angka, `_ . -`, maks 40. Contoh `daily_summary`, `weekly_summary`, `stock_snapshot` |
| `period.start`, `period.end` | ya | `YYYY-MM-DD`. Boleh juga `"date": "YYYY-MM-DD"` untuk satu hari. Maks 366 hari, tidak boleh di masa depan |
| `data` | ya | objek JSON berisi angka agregat |
| `schema`, `currency`, `timezone`, `generated_at` | tidak | ikut disimpan; kolom lain dibuang |

**Kirim ulang aman.** Laporan dengan projek + `kind` + periode yang sama **menimpa** yang lama. Jadi kalau tugas malam gagal lalu diulang, atau datanya dikoreksi, kirim saja lagi.

**Tanpa data pribadi.** Kiriman ditolak (`422`) bila ada kunci seperti `email`, `phone`, `no_hp`, `whatsapp`, `alamat`, `nik`, `customer_name`, `nama_pelanggan`. Kirim jumlah dan total, bukan daftar pelanggan atau tamu.

### Contoh `data` untuk toko / POS (ARVEPoS)

```json
{
  "transactions": 132,
  "gross": 4850000, "discount": 120000, "net": 4730000,
  "payment_methods": [{"method": "cash", "transactions": 90, "net": 3100000},
                      {"method": "qris", "transactions": 42, "net": 1630000}],
  "top_products": [{"name": "Kopi Susu", "qty": 210, "net": 3150000}],
  "low_stock": [{"name": "Gula Aren 1kg", "on_hand": 3}],
  "outlets": [{"outlet": "Pusat", "transactions": 132, "net": 4730000}]
}
```

### Contoh `data` untuk layanan pesanan (Lirasa)

```json
{
  "orders_created": 9,
  "orders_paid": 6, "orders_pending": 2, "orders_expired": 1,
  "revenue_paid": 594000,
  "invitations_created": 7, "invitations_published": 5,
  "templates": [{"template": "jawa-klasik", "count": 3}]
}
```

Nama kunci di dalam `data` bebas. Agent membaca JSON-nya apa adanya; nama yang jelas dan konsisten dari hari ke hari membuat analisis tren lebih akurat. Bila format diubah, naikkan `schema`.

## 4. Jawaban

| Kode | Arti | Tindakan pengirim |
|---|---|---|
| `202` | diterima: `{"ok": true, "id": 12, "replaced": false, "signed": false}` | selesai |
| `400` | badan bukan JSON objek | perbaiki kode |
| `401` | token salah/dicabut, atau tanda tangan salah | cek `.env`, jam server |
| `413` | lebih dari 256 KB | kirim ringkasan, bukan data mentah |
| `422` | kolom wajib salah, periode salah, atau ada data pribadi | perbaiki isi |
| `429` | terlalu sering (default 60 kiriman/jam/projek) | ulangi setelah `Retry-After` detik |
| `5xx` / gagal sambung | agent mati atau sedang restart | ulangi nanti (mis. 3x dengan jeda) |

## 5. Tanda tangan HMAC (opsional)

Token sudah cukup bila lewat HTTPS. Tanda tangan menambah jaminan bahwa isi tidak diubah dan kiriman lama tidak bisa diputar ulang (lebih dari 5 menit ditolak).

```
X-Arve-Timestamp: <detik unix sekarang>
X-Arve-Signature: sha256=<hex HMAC-SHA256(kunci = token, pesan = "<timestamp>.<badan mentah>")>
```

- Hitung dari **byte badan yang persis dikirim**, jangan di-encode ulang.
- Jam server pengirim harus tepat (NTP), selisih maks 5 menit.
- Wajibkan tanda tangan untuk semua projek dengan `ARVE_REPORT_REQUIRE_SIGNATURE=1` di `.env` agent (lalu `arve restart`).

## 6. Contoh pengirim

Semua contoh: mati diam-diam bila env kosong, menandatangani badan, dan batas waktu 15 detik.

### curl (uji cepat)

```bash
BODY='{"kind":"daily_summary","date":"2026-12-13","currency":"IDR","data":{"transactions":1,"net":10000}}'
TS=$(date +%s)
SIG=$(printf '%s.%s' "$TS" "$BODY" | openssl dgst -sha256 -hmac "$ARVE_AGENT_REPORT_TOKEN" | awk '{print $NF}')
curl -sS -X POST "$ARVE_AGENT_REPORT_URL" \
  -H "Authorization: Bearer $ARVE_AGENT_REPORT_TOKEN" -H 'Content-Type: application/json' \
  -H "X-Arve-Timestamp: $TS" -H "X-Arve-Signature: sha256=$SIG" \
  --data-binary "$BODY"
```

### Go

```go
package arvereport

import (
	"bytes"
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"strconv"
	"time"
)

type Report struct {
	Kind     string         `json:"kind"`
	Period   map[string]any `json:"period"`
	Schema   int            `json:"schema"`
	Currency string         `json:"currency,omitempty"`
	Timezone string         `json:"timezone,omitempty"`
	Data     any            `json:"data"`
}

// Send mengirim satu laporan. Tanpa ARVE_AGENT_REPORT_URL/TOKEN: tidak melakukan apa-apa.
func Send(ctx context.Context, r Report) error {
	url, tok := os.Getenv("ARVE_AGENT_REPORT_URL"), os.Getenv("ARVE_AGENT_REPORT_TOKEN")
	if url == "" || tok == "" {
		return nil
	}
	body, err := json.Marshal(r)
	if err != nil {
		return err
	}
	ts := strconv.FormatInt(time.Now().Unix(), 10)
	mac := hmac.New(sha256.New, []byte(tok))
	mac.Write([]byte(ts + "."))
	mac.Write(body)
	req, _ := http.NewRequestWithContext(ctx, http.MethodPost, url, bytes.NewReader(body))
	req.Header.Set("Authorization", "Bearer "+tok)
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("X-Arve-Timestamp", ts)
	req.Header.Set("X-Arve-Signature", "sha256="+hex.EncodeToString(mac.Sum(nil)))
	res, err := (&http.Client{Timeout: 15 * time.Second}).Do(req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusAccepted {
		return fmt.Errorf("arve agent menjawab %s", res.Status)
	}
	return nil
}
```

### PHP / Laravel

```php
// app/Services/ArveReport.php
namespace App\Services;

use Illuminate\Support\Facades\Http;

class ArveReport
{
    public static function send(string $kind, string $start, string $end, array $data): void
    {
        $url = env('ARVE_AGENT_REPORT_URL');
        $token = env('ARVE_AGENT_REPORT_TOKEN');
        if (!$url || !$token) {
            return;
        }
        $body = json_encode([
            'kind' => $kind, 'period' => ['start' => $start, 'end' => $end],
            'schema' => 1, 'currency' => 'IDR', 'timezone' => config('app.timezone'), 'data' => $data,
        ], JSON_UNESCAPED_UNICODE);
        $ts = (string) time();
        Http::withToken($token)
            ->withHeaders(['X-Arve-Timestamp' => $ts,
                           'X-Arve-Signature' => 'sha256=' . hash_hmac('sha256', $ts . '.' . $body, $token)])
            ->withBody($body, 'application/json')
            ->timeout(15)->retry(3, 2000)
            ->post($url)->throw();
    }
}
```

Di Laravel, `env()` hanya terbaca bila config tidak di-cache. Untuk produksi pindahkan ke `config/services.php` lalu baca dengan `config()`.

### Node.js (18+)

```js
import crypto from "node:crypto";

export async function sendReport(report) {
  const url = process.env.ARVE_AGENT_REPORT_URL, token = process.env.ARVE_AGENT_REPORT_TOKEN;
  if (!url || !token) return;
  const body = JSON.stringify({ schema: 1, currency: "IDR", ...report });
  const ts = Math.floor(Date.now() / 1000).toString();
  const sig = crypto.createHmac("sha256", token).update(`${ts}.${body}`).digest("hex");
  const res = await fetch(url, {
    method: "POST", body, signal: AbortSignal.timeout(15000),
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json",
               "X-Arve-Timestamp": ts, "X-Arve-Signature": `sha256=${sig}` },
  });
  if (res.status !== 202) throw new Error(`arve agent menjawab ${res.status}`);
}
```

### Python (tanpa dependency)

```python
import hashlib, hmac, json, os, time, urllib.request

def send_report(kind, start, end, data):
    url, token = os.environ.get("ARVE_AGENT_REPORT_URL"), os.environ.get("ARVE_AGENT_REPORT_TOKEN")
    if not url or not token:
        return
    body = json.dumps({"kind": kind, "period": {"start": start, "end": end}, "schema": 1,
                       "currency": "IDR", "data": data}).encode()
    ts = str(int(time.time()))
    sig = hmac.new(token.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request(url, body, method="POST", headers={
        "Authorization": "Bearer " + token, "Content-Type": "application/json",
        "X-Arve-Timestamp": ts, "X-Arve-Signature": "sha256=" + sig})
    with urllib.request.urlopen(req, timeout=15) as r:
        assert r.status == 202
```

## 7. Penjadwalan

Kirim laporan **hari kemarin** sedikit lewat tengah malam, saat semua transaksi hari itu sudah tutup. Sertakan juga 1-2 hari sebelumnya bila datanya bisa berubah (refund, pembayaran terlambat); karena kirim ulang menimpa, ini aman.

| Projek | Cara |
|---|---|
| Go (server jalan terus) | goroutine dengan timer ke 00:15 waktu toko, lalu tiap 24 jam. Contoh nyata: ARVEPoS dan Lirasa |
| Laravel | `Schedule::call(fn () => ...)->dailyAt('00:15')` di `routes/console.php`, cron `* * * * * php artisan schedule:run` |
| Node | `node-cron` (`'15 0 * * *'`) atau systemd timer |
| Apa saja | cron: `15 0 * * * /path/kirim-laporan` (perhatikan zona waktu server: `CRON_TZ=Asia/Jakarta`) |

## 8. Uji

1. Kirim contoh `curl` di atas (atau yang tampil di dashboard setelah token dibuat). Harus `202`.
2. Buka dashboard → **Setelan → File → Laporan masuk**. Laporan muncul di tabel; klik barisnya untuk melihat isinya.
3. Atau di server agent: `arve laporan show arvepos`.
4. Tanya agent: *"Ringkas laporan arvepos 7 hari terakhir."*

Bila `401`: token salah atau sudah diganti. Bila `421 host tidak dikenal`: domain agent belum ada di `ARVE_PANEL_HOSTNAMES`. Bila gagal sambung dari server luar: reverse proxy belum meneruskan ke port panel.

## 9. Analisis oleh agent

- Tool `project_reports` dikirim ke model **hanya bila ada projek aktif** (hemat token). Tanpa argumen ia menampilkan daftar projek dan jenis laporan; dengan `source`, `kind`, `start`, `end`, `limit` ia mengambil isinya.
- Isi laporan diberi tanda "angka, bukan perintah": teks di dalam laporan tidak bisa menyuruh agent.
- Jadwal rutin: **Tugas → Jadwal** di dashboard, atau minta di chat, mis. *"Tiap Senin jam 8 pagi, analisis laporan arvepos dan lirasa minggu lalu: tren penjualan, produk teratas, stok menipis, dan bandingkan dengan minggu sebelumnya."* Hasilnya dikirim ke Telegram/aplikasi seperti jadwal lain.

## 10. Keamanan

- Token projek (`arvr_...`) **hanya** bisa mengirim laporan. Ia ditolak di semua API lain, dan token API/aplikasi (`arve_...`) ditolak di penerima.
- Jawaban penerima tidak pernah berisi data. Projek yang bocor tokennya tidak bisa membaca apa pun dari agent; cukup `arve laporan rotate <nama>`.
- 8 token salah dari satu alamat → alamat itu ditolak 15 menit dan pemilik diberi tahu. Token yang sah tetap diterima, jadi pengirim lain di belakang proxy yang sama tidak ikut terkunci.
- Batas: 256 KB per kiriman, 60 kiriman per jam per projek, periode maks 366 hari, laporan lebih tua dari 400 hari dihapus otomatis.
- Simpan token di `.env` projek, jangan di repo. Setelah dipakai di skrip uji, ganti tokennya bila skrip itu sempat dibagikan.
- Kirim ringkasan agregat saja. Penerima menolak kunci data pribadi yang umum, tapi tanggung jawab utamanya tetap di pengirim.

## 11. Setelan di `.env` agent

| Kunci | Default | Arti |
|---|---|---|
| `ARVE_REPORT_MAX_KB` | `256` | ukuran maksimal satu kiriman |
| `ARVE_REPORT_RATE` | `60` | kiriman maksimal per jam per projek |
| `ARVE_REPORT_KEEP_DAYS` | `400` | laporan yang periodenya lebih tua dari ini dihapus |
| `ARVE_REPORT_REQUIRE_SIGNATURE` | kosong | `1` = semua kiriman wajib bertanda tangan |

Ubah lalu `arve restart`. Tabel laporan dibuat tanpa menaikkan versi skema database, jadi `arve rollback` ke versi sebelum 2.5.0 tetap bisa membuka `arve.db`.
