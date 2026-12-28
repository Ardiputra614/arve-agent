"""Video promo vertikal (1080x1920, 30 fps) dari potongan siap pakai.

AI hanya menyusun naskah dan memilih potongan (JSON kecil, model gratis pun bisa); aturannya diperiksa
di sini tanpa AI, lalu dirender dengan Pillow, numpy, dan ffmpeg. Modul ini hanya memakai pustaka standar
di tingkat atas, jadi pemeriksaan bisa jalan tanpa ketiganya.

Render (dipanggil agent sebagai proses terpisah): python3 video.py spec.json keluaran.mp4 lembar.jpg
"""
import json
import math
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import wave

W, H, FPS = 1080, 1920, 30
ADEGAN = 3.0                       # lama tiap adegan: pembuka, isi, penutup

PILIHAN = {
    "tema": ("api", "mint", "royal", "ungu"),             # merah-emas, hijau-biru, biru-kuning, ungu-merah muda
    "judul": ("pita", "zoom", "neon"),
    "partikel": ("petir", "berlian", "koin", "bintang"),
    "hp": ("solo", "duo", "melayang"),
    "kartu": ("dinding", "geser", "orbit"),
    "transisi": ("kilat", "sapu"),
}
CIRI = ("tema", "judul", "partikel", "hp", "kartu")        # kombinasi yang tidak boleh sama dengan 5 video terakhir
RIWAYAT_CEK = 5
MAKS_KATA, MAKS_HURUF = 4, 24

# janji/harga yang tidak boleh dikarang
TERLARANG = re.compile(r"\brp\.?\s*\d|\d\s*(rb|ribu|jt|juta|k)\b|%|\b(diskon|promo|gratis|free|cashback|bonus|"
                       r"(ter)?murah|garansi|terbaik|termurah|tercepat|nomor\s*(1|satu)|no\.?\s*1)\b", re.I)
# klaim yang hanya boleh bila situsnya sendiri menyebutnya (teks halaman disimpan saat mengambil aset)
KLAIM = re.compile(r"\b(\d+\s*jam|\d+\s*menit|\d+\s*detik|instan|otomatis|resmi|aman|amanah|terpercaya)\b", re.I)


def _baris(v, nama, galat):
    """Teks satu adegan: 1-2 baris, tiap baris maksimal 4 kata."""
    if isinstance(v, str):
        v = [v]
    if not isinstance(v, list) or not 1 <= len(v) <= 2 or not all(isinstance(x, str) and x.strip() for x in v):
        galat.append(f"{nama}: isi 1 atau 2 baris teks")
        return []
    out = [" ".join(x.split()) for x in v]
    for x in out:
        kata = [k for k in x.split() if re.search(r"\w", k)]
        if len(kata) > MAKS_KATA:
            galat.append(f"{nama}: '{x}' lebih dari {MAKS_KATA} kata")
        if len(x) > MAKS_HURUF:
            galat.append(f"{nama}: '{x}' lebih dari {MAKS_HURUF} huruf")
    return out


def rapikan(spec):
    """Bentuk baku spec (tanpa memeriksa aturan)."""
    s = dict(spec)
    for k in ("gambar", "tangkapan", "layanan"):
        v = s.get(k) or []
        s[k] = [v] if isinstance(v, str) else list(v)
    s["merek"] = str(s.get("merek") or "").strip()
    s["ajakan"] = " ".join(str(s.get("ajakan") or "").split())
    return s


def teks_spec(s):
    """Semua teks yang tampil di video."""
    out = []
    for v in [s.get("pembuka")] + list(s.get("isi") or []):
        out += [v] if isinstance(v, str) else [str(x) for x in (v or [])]
    return [str(x) for x in out] + [s.get("ajakan", "")] + [str(x) for x in s.get("layanan", [])]


def periksa(spec, riwayat=(), fakta=""):
    """Daftar pelanggaran aturan; kosong = boleh dirender."""
    s = rapikan(spec)
    galat = []
    _baris(s.get("pembuka"), "pembuka", galat)
    isi = s.get("isi")
    if not isinstance(isi, list) or not 2 <= len(isi) <= 3:
        galat.append("isi: harus 2 atau 3 adegan, mis. [[\"BARIS SATU\",\"BARIS DUA\"], [\"...\"]]")
    else:
        for i, v in enumerate(isi, 1):
            _baris(v, f"isi {i}", galat)
    if not s["ajakan"]:
        galat.append("ajakan: wajib, mis. 'Coba sekarang'")
    else:
        _baris(s["ajakan"], "ajakan", galat)
    if not re.fullmatch(r"(?=.{4,30}$)([A-Za-z0-9-]+\.)+[A-Za-z]{2,}(/[A-Za-z0-9-]+)?", s["merek"]):
        galat.append("merek: alamat situs, mis. arvemart.com")
    if not s["gambar"] and not s["layanan"]:
        galat.append("isi 'gambar' (file dari aksi ambil / milik pengguna) atau 'layanan' (kartu buatan sendiri)")
    if len(s["layanan"]) > 8 or any(len(str(x)) > MAKS_HURUF for x in s["layanan"]):
        galat.append(f"layanan: maksimal 8 nama, tiap nama maksimal {MAKS_HURUF} huruf")
    for k, v in PILIHAN.items():
        if s.get(k) not in (None, "") and s[k] not in v:
            galat.append(f"{k}: pilih salah satu dari {', '.join(v)}")
    rendah = fakta.lower()
    for t in teks_spec(s):
        m = TERLARANG.search(t)
        if m:
            galat.append(f"'{t}': harga, diskon, atau janji ('{m.group(0)}') tidak boleh ditulis")
        for m in KLAIM.finditer(t):
            if " ".join(m.group(0).lower().split()) not in " ".join(rendah.split()):
                galat.append(f"'{t}': klaim '{m.group(0)}' tidak ada di teks situs (aksi ambil), jangan ditulis")
    lama = list(riwayat)[-RIWAYAT_CEK:]
    if all(s.get(k) for k in CIRI) and any(all(r.get(k) == s[k] for k in CIRI) for r in lama):
        galat.append("tampilan sama persis dengan salah satu dari 5 video terakhir: ganti tema, judul, partikel, "
                     "hp, atau kartu (atau kosongkan agar diacak)")
    naskah = naskah_spec(s)
    if naskah and any(r.get("naskah") == naskah for r in lama):
        galat.append("naskah sama persis dengan salah satu dari 5 video terakhir: tulis naskah baru")
    return galat


def naskah_spec(s):
    out = []
    for v in [s.get("pembuka")] + list(s.get("isi") or []):
        out.append(" / ".join([v] if isinstance(v, str) else [str(x) for x in (v or [])]))
    return " | ".join(out).upper()


def acak(spec, riwayat=(), rng=random):
    """Isi potongan yang tidak disebut secara acak, beda dari video-video terakhir."""
    s = rapikan(spec)
    lama = list(riwayat)[-RIWAYAT_CEK:]
    kosong = [k for k in PILIHAN if not s.get(k)]
    akhir = lama[-1] if lama else {}
    for _ in range(200):
        c = dict(s)
        for k in kosong:
            c[k] = rng.choice([x for x in PILIHAN[k] if x != akhir.get(k)])
        if not any(all(r.get(k) == c[k] for k in CIRI) for r in lama):
            break
    return c


def catatan(s):
    """Baris riwayat untuk video yang sudah jadi."""
    return dict({k: s[k] for k in PILIHAN}, naskah=naskah_spec(s))


def durasi(s):
    return ADEGAN * (len(s["isi"]) + 2)


# ------------------------------------------------------------------ musik
def musik(path, detik, potong):
    """Musik latar + efek bunyi 120 BPM, disintesis dari nol (tanpa sampel atau lagu orang lain)."""
    import numpy as np
    sr = 44100
    n = int(sr * detik)
    rng = np.random.default_rng(7)
    out = np.zeros(n)

    def taruh(t, s, v):
        i = int(t * sr)
        if 0 <= i < n:
            s = s[:n - i]
            out[i:i + len(s)] += s * v

    def waktu(d):
        return np.arange(int(sr * d)) / sr

    def nada(midi, d, luruh):
        t = waktu(d)
        f = 440.0 * 2 ** ((midi - 69) / 12)
        s = np.sin(2 * np.pi * f * t) + .35 * np.sin(4 * np.pi * f * t) * np.exp(-t * 4)
        return s * np.minimum(1, t / .004) * np.exp(-t / luruh) * np.minimum(1, (d - t) / .02)

    t = waktu(.35)
    kick = np.sin(2 * np.pi * np.cumsum(48 + 100 * np.exp(-t * 35)) / sr) * np.exp(-t * 11)
    t = waktu(.2)
    tepuk = np.diff(rng.uniform(-1, 1, len(t) + 1)) * np.exp(-t * 30)
    t = waktu(.06)
    hat = np.diff(rng.uniform(-1, 1, len(t) + 1)) * np.exp(-t * 70)
    akor = [(48, (60, 64, 67)), (43, (59, 62, 67)), (45, (60, 64, 69)), (41, (60, 65, 69))]
    for bar in range(int(detik // 2) + 1):
        t0 = bar * 2.0
        akar, a = akor[bar % 4]
        for m in a:
            taruh(t0, nada(m, 2.0, 2.0), .045)
        for i, m in enumerate((a[0], a[1], a[2], a[1] + 12, a[2], a[1], a[0] + 12, a[2])):
            taruh(t0 + i * .25, nada(m + 12, .3, .11), .11)
            if t0 + i * .25 >= ADEGAN:
                taruh(t0 + i * .25, nada(akar, .22, .18), .18)
        for i in range(4):
            x = t0 + i * .5
            taruh(x, kick, .55 if x >= ADEGAN else .35)
            if x >= ADEGAN and i % 2:
                taruh(x, tepuk, .14)
            taruh(x + .25, hat, .07)
    for c in potong:                                   # desir menuju tiap pergantian adegan
        t = waktu(.4)
        s = rng.uniform(-1, 1, len(t))
        s = np.convolve(s, np.ones(12) / 12, "same") * np.sin(np.pi * t / .4) ** 2
        taruh(c - .28, s, .5)
    for j, m in enumerate((84, 88, 91)):
        taruh(detik - ADEGAN + .4 + j * .14, nada(m, .7, .22), .14)
    out = np.tanh(out * 1.1)
    out *= .85 / max(1e-9, np.abs(out).max())
    a, b = int(.02 * sr), int(.6 * sr)
    out[:a] *= np.linspace(0, 1, a)
    out[-b:] *= np.linspace(1, 0, b)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((out * 32767).astype("<i2").tobytes())


# ------------------------------------------------------------------ gambar
def cari_font(berat):
    """Berkas font Inter (atau pengganti) untuk berat 'Black' | 'ExtraBold' | 'SemiBold'."""
    akar = [pathlib.Path(p) for p in ("/usr/share/fonts", "/usr/local/share/fonts")]
    ada = {f.name: str(f) for a in akar if a.is_dir() for f in a.rglob("*") if f.suffix.lower() in (".otf", ".ttf")}
    for nama in (f"InterDisplay-{berat}", f"Inter-{berat}", f"Poppins-{berat}", "DejaVuSans-Bold",
                 "LiberationSans-Bold"):
        for akhiran in (".otf", ".ttf"):
            if nama + akhiran in ada:
                return ada[nama + akhiran]
    raise SystemExit("GALAT: font tidak ditemukan. Pasang: sudo apt install -y fonts-inter")


def render(spec, keluaran, lembar=""):
    """Render spec yang sudah lolos periksa() dan sudah diacak. Path gambar harus mutlak."""
    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

    s = rapikan(spec)
    rng = random.Random(s.get("benih") or naskah_spec(s))
    fonts = {}

    def F(ukuran, berat="Black"):
        if (ukuran, berat) not in fonts:
            fonts[ukuran, berat] = ImageFont.truetype(cari_font(berat), ukuran)
        return fonts[ukuran, berat]

    def muat(teks, ukuran, lebar, berat="Black"):
        while ukuran > 24 and F(ukuran, berat).getlength(teks) > lebar:
            ukuran -= 4
        return F(ukuran, berat)

    def halus(x):
        return 1 - (1 - max(0.0, min(1.0, x))) ** 3

    def bulat(size, r):
        m = Image.new("L", (size[0] * 2, size[1] * 2), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] * 2 - 1, size[1] * 2 - 1), r * 2, fill=255)
        return m.resize(size, Image.LANCZOS)

    def buka(path):
        im = Image.open(path, formats=["PNG", "JPEG", "WEBP"])
        if im.width * im.height > 40_000_000:
            raise SystemExit(f"GALAT: gambar terlalu besar: {pathlib.Path(path).name}")
        return im.convert("RGBA")

    # --- tema
    yy, xx = np.ogrid[0:H, 0:W]
    yy, xx = yy.astype(np.float32), xx.astype(np.float32)

    def latar(dasar, cahaya):
        a = np.zeros((H, W, 3), np.float32) + np.array(dasar, np.float32)
        for x, y, r, col in cahaya:
            a += np.exp(-(((xx - x) ** 2 + (yy - y) ** 2) / (r * r)))[..., None] * np.array(col, np.float32)
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

    tema = {
        "api": ((22, 5, 12), [(540, 950, 600, (130, 30, 20)), (100, 200, 450, (90, 0, 60)), (1000, 1700, 500, (140, 80, 0))],
                (255, 205, 60), (255, 110, 80), (255, 200, 40), (255, 130, 60)),
        "mint": ((3, 18, 20), [(540, 900, 620, (0, 95, 85)), (950, 250, 450, (0, 50, 110)), (80, 1700, 480, (40, 90, 20))],
                 (110, 255, 190), (120, 220, 255), (110, 255, 190), (60, 255, 190)),
        "royal": ((6, 9, 24), [(540, 900, 560, (18, 60, 130)), (1000, 300, 420, (60, 20, 110)), (60, 1650, 460, (110, 70, 10))],
                  (0, 224, 255), (255, 205, 60), (255, 200, 40), (60, 200, 255)),
        "ungu": ((16, 6, 30), [(540, 960, 600, (90, 20, 120)), (980, 220, 430, (120, 10, 80)), (80, 1700, 500, (20, 40, 120))],
                 (255, 130, 220), (170, 150, 255), (255, 140, 220), (200, 100, 255)),
    }
    dasar, cahaya, WA, WB, TOMBOL, GARIS = tema[s["tema"]]
    bg = latar(dasar, cahaya)
    lantai = Image.new("RGBA", (W, H), GARIS + (0,))
    a = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(a)
    for i in range(-14, 15):
        d.line([(540 + i * 30, 1500), (540 + i * 260, H)], fill=60, width=2)
    lantai.putalpha(ImageChops.multiply(a, Image.fromarray(np.repeat((np.clip((yy - 1500) / 250, 0, 1) * 255).astype(np.uint8), W, 1))))
    bg.paste(lantai, (0, 0), lantai)
    del xx, yy

    # --- aset
    logo = None
    if s.get("logo"):
        logo = buka(s["logo"])
        logo = logo.crop(logo.getbbox() or (0, 0) + logo.size)
        k = min(760 / logo.width, 360 / logo.height)
        logo = logo.resize((max(1, int(logo.width * k)), max(1, int(logo.height * k))), Image.LANCZOS)
    gambar = [buka(p) for p in s["gambar"][:12]]

    def kartu_sendiri(i, nama):
        """Kartu buatan sendiri dari nama layanan (tanpa karya orang lain)."""
        col = (WA, WB, TOMBOL)[i % 3]
        im = Image.new("RGBA", (300, 420), (18, 22, 38, 255))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((8, 8, 291, 411), 24, outline=col, width=6)
        d.ellipse((90, 60, 210, 180), fill=col)
        d.text((150, 120), nama[:1].upper(), font=F(72), fill=(14, 16, 28), anchor="mm")
        kata, baris = nama.upper().split(), [""]
        for w in kata:
            coba = (baris[-1] + " " + w).strip()
            if F(36, "ExtraBold").getlength(coba) <= 260 or not baris[-1]:
                baris[-1] = coba
            else:
                baris.append(w)
        for j, b in enumerate(baris[:3]):
            d.text((150, 250 + j * 52), b, font=muat(b, 36, 260, "ExtraBold"), fill=(255, 255, 255), anchor="mm")
        return im

    kartu = []
    for im in gambar:
        c = im.copy()
        c.thumbnail((300, 420), Image.LANCZOS)
        c.putalpha(ImageChops.multiply(c.getchannel("A"), bulat(c.size, 28)))
        kartu.append(c)
    if not kartu:
        for i, nama in enumerate(s["layanan"]):
            c = kartu_sendiri(i, str(nama))
            c.putalpha(bulat(c.size, 28))
            kartu.append(c)

    def layar_dari(im, penuh):
        """Isi layar HP (540x1038): tangkapan layar web apa adanya, atau satu gambar di latar gelap."""
        scr = Image.new("RGBA", (540, 1038), (12, 15, 26, 255))
        if penuh:
            im = im.resize((540, max(1, int(im.height * 540 / im.width))), Image.LANCZOS)
            scr.alpha_composite(im.crop((0, 0, 540, min(1038, im.height))), (0, 0))
            return scr
        c = im.copy()
        k = min(480 / c.width, 700 / c.height)
        c = c.resize((max(1, int(c.width * k)), max(1, int(c.height * k))), Image.LANCZOS)
        scr.alpha_composite(c, ((540 - c.width) // 2, 180 + (760 - c.height) // 2))
        d = ImageDraw.Draw(scr)
        d.text((270, 110), s["merek"], font=muat(s["merek"], 46, 480, "ExtraBold"), fill=WA, anchor="mm")
        return scr

    def hp(isi_layar):
        body = Image.new("RGBA", (580, 1090), (0, 0, 0, 0))
        body.paste(Image.new("RGBA", body.size, (150, 160, 180, 255)), (0, 0), bulat(body.size, 84))
        body.paste(Image.new("RGBA", (570, 1080), (10, 12, 18, 255)), (5, 5), bulat((570, 1080), 80))
        body.paste(isi_layar, (20, 26), bulat(isi_layar.size, 62))
        ImageDraw.Draw(body).rounded_rectangle((225, 38, 355, 70), 16, fill=(4, 4, 6))
        return body

    if s["tangkapan"]:
        layar = [hp(layar_dari(buka(p), True)) for p in s["tangkapan"][:3]]
    elif gambar:
        layar = [hp(layar_dari(im, False)) for im in gambar[:3]]
    else:
        layar = [hp(layar_dari(k, False)) for k in kartu[:3]]

    # --- partikel
    bentuk = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    d = ImageDraw.Draw(bentuk)
    if s["partikel"] == "petir":
        d.polygon([(95, 4), (35, 92), (75, 92), (60, 156), (128, 62), (86, 62)], fill=(255, 222, 60))
    elif s["partikel"] == "berlian":
        d.polygon([(40, 35), (120, 35), (152, 70), (80, 148), (8, 70)], fill=(60, 190, 255))
        d.polygon([(40, 35), (80, 70), (120, 35)], fill=(190, 240, 255))
        d.polygon([(8, 70), (80, 70), (80, 148)], fill=(30, 140, 220))
    elif s["partikel"] == "koin":
        d.ellipse((2, 2, 157, 157), fill=(190, 130, 20))
        d.ellipse((12, 12, 147, 147), fill=(255, 203, 50))
        d.ellipse((28, 28, 131, 131), outline=(255, 232, 140), width=6)
        d.text((80, 80), "Rp", font=F(62), fill=(150, 100, 5), anchor="mm")
    else:
        d.polygon([(80 + (74 if i % 2 == 0 else 32) * math.sin(i * math.pi / 5),
                    80 - (74 if i % 2 == 0 else 32) * math.cos(i * math.pi / 5)) for i in range(10)], fill=WA)
    butiran = [(rng.uniform(40, 1040), rng.uniform(0, H), rng.uniform(-500, 900), rng.random() * 6,
                rng.uniform(60, 140)) for _ in range(14)]

    # --- proyeksi 3D
    def koef(dst, src):
        A, b = [], []
        for (x, y), (u, v) in zip(dst, src):
            A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
            b.append(u)
            A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
            b.append(v)
        return np.linalg.solve(np.array(A, float), np.array(b, float))

    def olah(img, z=0, ry=0, rx=0, rz=0, sc=1.0, tebal=0, kabur=0, teduh=True):
        """Gambar yang sudah diproyeksikan + posisinya relatif terhadap titik tengah."""
        w, h = img.size
        q = []
        for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
            x, y = x * sc, y * sc
            x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
            X, Z = x * math.cos(ry), x * math.sin(ry)
            Y, Z = y * math.cos(rx) - Z * math.sin(rx), y * math.sin(rx) + Z * math.cos(rx)
            k = 2400 / (2400 + Z + z)
            q.append((X * k, Y * k))
        xs, ys = [p[0] for p in q], [p[1] for p in q]
        pad = 60
        x0, y0 = int(min(xs)) - pad, int(min(ys)) - pad
        bw, bh = int(max(xs)) - x0 + pad, int(max(ys)) - y0 + pad
        if bw < 130 or bh < 130:
            return None
        c = koef([(x - x0, y - y0) for x, y in q], [(0, 0), (w, 0), (w, h), (0, h)])
        lay = img.transform((bw, bh), Image.PERSPECTIVE, c, Image.BICUBIC)
        if teduh:
            k = 1 - 0.28 * abs(math.sin(ry))
            r, g, b, al = lay.split()
            lay = Image.merge("RGBA", [ch.point(lambda v: int(v * k)) for ch in (r, g, b)] + [al])
        pendar = Image.new("RGBA", (bw, bh), WB + (0,))
        pendar.putalpha(lay.getchannel("A").point(lambda v: v // 3))
        pendar = pendar.filter(ImageFilter.GaussianBlur(24))
        if tebal:
            sisi = Image.new("RGBA", (bw, bh), (70, 84, 112, 0))
            sisi.putalpha(lay.getchannel("A"))
            geser_ = int(tebal * math.sin(ry))
            for i in range(abs(geser_), 0, -2):
                pendar.alpha_composite(ImageChops.offset(sisi, i if geser_ > 0 else -i, 0))
        pendar.alpha_composite(lay)
        if kabur:
            pendar = pendar.filter(ImageFilter.GaussianBlur(kabur))
        return pendar, x0, y0

    def tempel(fr, hasil, cx, cy):
        if hasil:
            lay, dx, dy = hasil
            x, y = int(cx) + dx, int(cy) + dy
            if x < W and y < H and x + lay.width > 0 and y + lay.height > 0:
                fr.paste(lay, (x, y), lay)

    def pasang(fr, img, cx, cy, **k):
        tempel(fr, olah(img, **k), cx, cy)

    dinding = {}                                   # kartu dinding hanya bergeser naik-turun: cukup diolah sekali

    n_isi = len(s["isi"])
    lama = durasi(s)
    akhir = lama - ADEGAN                                    # penutup mulai
    potong = [ADEGAN * i for i in range(1, n_isi + 2)]

    def partikel(fr, t, depan):
        for x, y, z, fase, ukuran in butiran:
            if (z < 0) != depan:
                continue
            arah = -1 if s["tema"] in ("api", "ungu") else 1
            y2 = (y + arah * t * (110 + ukuran)) % (H + 300) - 150
            pasang(fr, bentuk, x, y2, z=z, ry=t * 2.5 + fase, rz=0.3 * math.sin(fase + t), sc=ukuran / 170,
                   kabur=6 if z < -300 else (3 if z > 500 else 0))

    def kartu_belakang(fr, t):
        n = len(kartu)
        if s["kartu"] == "dinding":
            for col in range(5):
                x = 90 + col * 225
                laju = (1 if col % 2 else -1) * 170
                for baris in range(6):
                    y = (baris * 430 + t * laju + col * 140) % 2580 - 330
                    i = (col * 2 + baris) % n
                    if (i, col) not in dinding:
                        dinding[i, col] = olah(kartu[i], z=650 + abs(col - 2) * 130, ry=(col - 2) * -0.33, sc=0.86,
                                               kabur=2)
                    tempel(fr, dinding[i, col], x, y)

    def kartu_orbit(fr, t, depan):
        if s["kartu"] != "orbit" or t < 0.4:
            return
        banyak = max(6, len(kartu))
        daftar = []
        for i in range(banyak):
            sudut = i * math.tau / banyak + t * 0.75
            e = halus((t - 0.4 - i * 0.08) / 0.8)
            R = 470 * e + (1 - e) * 1500
            x = 540 + math.sin(sudut) * R
            if t > akhir - 0.2:
                x += halus((t - akhir + 0.2) / 0.5) * (1700 if x >= 540 else -1700)
            daftar.append((-math.cos(sudut) * 520, i, x, 1100 + math.sin(sudut * 2 + i) * 60 + math.cos(sudut) * 120, sudut))
        for z, i, x, y, sudut in sorted(daftar, reverse=True):
            if (z < 0) == depan:
                pasang(fr, kartu[i % len(kartu)], x, y + (330 if depan else 0), z=z, ry=math.sin(sudut) * 0.7,
                       sc=0.6 if depan else 0.72, kabur=3 if z > 300 else 0)

    def kartu_geser(fr, t):
        if s["kartu"] != "geser":
            return
        n = max(5, len(kartu))
        posisi = t * 1.25
        daftar = []
        for i in range(n):
            k = ((i - posisi + n / 2) % n) - n / 2
            daftar.append((abs(k), k, i))
        for jarak, k, i in sorted(daftar, reverse=True):
            pasang(fr, kartu[i % len(kartu)], 540 + k * 330, 1600 + jarak * 20 + halus((t - akhir + 0.2) / 0.5) * 700,
                   z=jarak * 260 - 120, ry=-max(-1, min(1, k)) * 0.75, sc=0.9)

    def lay_(i):
        return layar[min(i, len(layar) - 1)]

    def gambar_hp(fr, t):
        adegan = min(n_isi, int(t / ADEGAN))                 # 0 = pembuka
        i = adegan % len(layar)
        masuk = halus(t / 0.9)
        keluar = halus((t - akhir + 0.3) / 0.5)
        sapuan = 0.0
        for c in potong[:-1]:
            if abs(t - c) < 0.35 and len(layar) > 1:
                sapuan = math.copysign(1 - abs(t - c) / 0.35, c - t)
        if s["hp"] == "solo":
            pasang(fr, lay_(i), 540 + (1 - masuk) * 1100, 1035 - keluar * 1900,
                   ry=0.35 * math.sin(t * 1.4) + sapuan * 1.3, rz=(1 - masuk) * 0.8 + 0.04 * math.sin(t), sc=0.9,
                   tebal=34, teduh=False)
        elif s["hp"] == "duo":
            pasang(fr, lay_((i + 1) % len(layar)), 760 + (1 - masuk) * 900 + keluar * 900, 1065 + math.sin(t * 1.7) * 20,
                   z=330, ry=-0.55 + 0.12 * math.sin(t), rz=0.08, tebal=-34, teduh=False)
            pasang(fr, lay_(i), 370 - (1 - masuk) * 900 - keluar * 900, 1150 + math.sin(t * 1.7 + 2) * 20,
                   z=-80, ry=0.45 + 0.12 * math.sin(t * 1.2), rz=-0.06, sc=0.9, tebal=34, teduh=False)
        else:
            ry = 0.42 * math.sin(t * 1.05 + 0.3) + (1 - masuk) * 2.2 + sapuan * 1.35
            pasang(fr, lay_(i), 540, 1080 + (1 - masuk) * 900 + math.sin(t * 2.1) * 16 - keluar * 1900,
                   ry=max(-1.45, min(1.45, ry)), rx=0.06 * math.sin(t * 1.3), rz=0.03 * math.sin(t * 0.9), sc=0.93,
                   tebal=34, teduh=False)

    def judul(fr, teks, warna, u, sisa):
        al = min(halus(u / 0.3), halus(sisa / 0.25))
        if al <= 0:
            return
        atas, utama = (teks[0], teks[1]) if len(teks) == 2 else ("", teks[0])
        fa = muat(atas, 66, 880, "ExtraBold")
        fu = muat(utama, 112, 880)
        t = Image.new("RGBA", (W, 330), (0, 0, 0, 0))
        d = ImageDraw.Draw(t)
        if s["judul"] == "pita":
            dx = int((1 - halus(u / 0.4)) * -900)
            if atas:
                w = fa.getlength(atas) / 2 + 40
                d.rounded_rectangle((540 - w + dx, 35, 540 + w + dx, 130), 20, fill=(255, 255, 255))
                d.text((540 + dx, 82), atas, font=fa, fill=(14, 16, 28), anchor="mm")
            w = fu.getlength(utama) / 2 + 40
            d.rounded_rectangle((540 - w - dx, 150, 540 + w - dx, 290), 24, fill=warna)
            d.text((540 - dx, 220), utama, font=fu, fill=(14, 16, 28), anchor="mm")
        else:
            d.text((540, 80), atas, font=fa, fill=(255, 255, 255), anchor="mm")
            d.text((540, 205), utama, font=fu, fill=warna, anchor="mm")
        if s["judul"] == "neon":
            sinar = Image.new("RGBA", t.size, warna + (0,))
            sinar.putalpha(t.getchannel("A").point(lambda v: v // 2))
            sinar = sinar.filter(ImageFilter.GaussianBlur(18))
            sinar.alpha_composite(t)
            t = sinar
        t.putalpha(t.getchannel("A").point(lambda v: int(v * al)))
        if s["judul"] == "zoom":
            k = 1 + 1.4 * (1 - halus(u / 0.35))
            z = t.resize((int(W * k), int(330 * k)), Image.BICUBIC)
            fr.paste(z, (540 - z.width // 2, 285 - z.height // 2), z)
        else:
            y = 120 + (int((1 - halus(u / 0.45)) * 70) if s["judul"] == "neon" else 0)
            fr.paste(t, (0, y), t)

    teduhan = Image.new("RGBA", (W, 560), dasar + (0,))       # latar judul digelapkan supaya terbaca
    teduhan.putalpha(Image.fromarray((np.clip((560 - np.arange(560)) / 260, 0, 1)[:, None] * 190).repeat(W, 1)
                                     .astype(np.uint8)))

    teks = [s["pembuka"]] + list(s["isi"])
    teks = [[" ".join(x.split()).upper() for x in ([v] if isinstance(v, str) else v)] for v in teks]

    def bingkai(t):
        fr = bg.copy()
        if t < akhir + 0.2:
            kartu_belakang(fr, t)
        partikel(fr, t, False)
        if t < akhir + 0.3:
            kartu_orbit(fr, t, False)
            gambar_hp(fr, t)
            kartu_orbit(fr, t, True)
            kartu_geser(fr, t)
        partikel(fr, t, True)
        if t < akhir:
            fr.paste(teduhan, (0, 0), teduhan)
            i = int(t / ADEGAN)
            judul(fr, teks[i], (WA, WB)[i % 2], t - i * ADEGAN - 0.05, (i + 1) * ADEGAN - t)
        else:
            u = t - akhir
            d = ImageDraw.Draw(fr)
            if logo is not None:
                pasang(fr, logo, 540, 760, rz=(1 - halus(u / 0.6)) * -0.5, sc=max(0.2, halus(u / 0.5)), teduh=False)
            else:
                f = muat(s["merek"].split(".")[0].upper(), 170, 940)
                d.text((540, 1000 - 240 * halus(u / 0.5)), s["merek"].split(".")[0].upper(), font=f, fill=WA, anchor="mm")
            if u > 0.45:
                w = int(380 * halus((u - 0.45) / 0.4))
                if w > 80:
                    d.rounded_rectangle((540 - w, 1105, 540 + w, 1255), 75, fill=TOMBOL)
                    if w > 340:
                        d.text((540, 1180), s["merek"], font=muat(s["merek"], 76, 660), fill=(12, 16, 30), anchor="mm")
            if u > 0.85:
                d.text((540, 1345), s["ajakan"], font=muat(s["ajakan"], 54, 900, "SemiBold"), fill=(235, 240, 255),
                       anchor="mm")
        for c in potong:
            if 0 <= t - c < 0.22:
                k = (t - c) / 0.22
                if s["transisi"] == "kilat":
                    fr = Image.blend(fr, Image.new("RGB", (W, H), (255, 240, 220)), 0.5 * (1 - k))
                else:
                    y = int(k * (H + 600)) - 300
                    ImageDraw.Draw(fr).polygon([(0, y), (W, y - 260), (W, y - 60), (0, y + 200)], fill=WA)
        return fr

    total = int(lama * FPS)
    # satu contoh per adegan (tengah adegan) untuk dicek mata
    contoh = {int((i * ADEGAN + 1.7) * FPS): i for i in range(n_isi + 2)}
    with tempfile.TemporaryDirectory() as tmp:
        wav = pathlib.Path(tmp) / "musik.wav"
        musik(wav, lama, potong)
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
               "-threads", "1", "-x264-params", "rc-lookahead=10:ref=2", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-t", str(lama),
               "-movflags", "+faststart", str(keluaran)]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        kontak = Image.new("RGB", (360 * len(contoh), 640))
        try:
            for i in range(total):
                fr = bingkai(i / FPS)
                if i in contoh:
                    kontak.paste(fr.resize((360, 640)), (360 * contoh[i], 0))
                p.stdin.write(fr.tobytes())
            p.stdin.close()
        except BrokenPipeError:
            pass
        if p.wait() != 0:
            raise SystemExit("GALAT: ffmpeg gagal membuat video")
    if lembar:
        kontak.save(lembar, quality=85)
    return lama


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as fh:
        render(json.load(fh), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
