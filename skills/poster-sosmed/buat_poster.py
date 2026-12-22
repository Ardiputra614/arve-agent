#!/usr/bin/env python3
"""Perakit poster sosmed SVG untuk skill poster-sosmed ARVE Agent (hanya pustaka standar Python).

Pakai:  python3 poster/buat_poster.py poster/<slug>/poster.json
Hasil:  file SVG (kunci "keluaran", bawaan poster.svg di folder json), lalu ubah ke PNG:
        rsvg-convert -w 1080 -h 1350 -o poster/<slug>/poster.png poster/<slug>/poster.svg

Isi json (semua opsional kecuali yang disebut per tata; path relatif terhadap folder kerja):
  tata     tata letak: "klasik" (bawaan) | "promo" | "kutipan" | "langkah" | "statistik" | "belah" | "minimal"
  ukuran   "feed" (1080x1350) | "story" (1080x1920) | "persegi" (1080x1080)
  brand    teks merek kiri atas            logo   path PNG/JPG logo (menggantikan teks brand)
  pill     label pendek, mis. "SEGERA HADIR"
  judul    judul; kata di dalam *...* diberi warna aksen, mis. "Stok sering nggak *cocok?*"
  sub      kalimat pendek di bawah judul   poin   daftar poin (maks 4): teks atau {"judul","teks"}
  adegan   path PNG/JPG gambar AI tanpa tulisan, ATAU nama adegan bawaan: "rak" | "kasir" | "grafik"
  maskot   path PNG transparan maskot      balon  teks balon ucapan maskot
  cta      tombol bawah, mis. "Ikuti @arvepos" (ada @ = ikon Instagram, selain itu ikon panah)
  warna    {"bg1","bg2","aksen","aksen2","teks","gelap"}   font  "Poppins" | "Inter" | ...
Kunci khusus tata:
  klasik    judul (+ sub/poin, adegan, maskot, balon)
  promo     judul, angka ("50%", "Rp49rb"), angka_label ("DISKON"), coret (harga lama dicoret), sub (periode/syarat)
  kutipan   kutipan, nama, peran, bintang (0-5, bawaan 5), foto (PNG/JPG), judul opsional
  langkah   judul, poin (2-4 langkah)       statistik  judul, statistik: [{"angka": "3x", "teks": "..."}] (maks 3)
  belah     judul, sub, adegan (+ maskot)   minimal    judul besar di tengah, sub
"""
import base64, json, math, os, re, struct, subprocess, sys
from xml.sax.saxutils import escape

UKURAN = {"feed": (1080, 1350, 84, 84), "story": (1080, 1920, 230, 300), "persegi": (1080, 1080, 72, 72)}
WARNA = {"bg1": "#0a1a45", "bg2": "#1747b5", "aksen": "#ffd23f", "aksen2": "#5ec8ff",
         "teks": "#ffffff", "gelap": "#0a1a45"}
PERINGATAN = []


# ---------------------------------------------------------------- ukur teks dari file font (TTF/OTF)
class Font:
    def __init__(self, path):
        self.lebar, self.peta, self.upm = {}, {}, 1000
        with open(path, "rb") as f:
            data = f.read()
        if data[:4] == b"ttcf":
            data_off = struct.unpack(">I", data[12:16])[0]
        else:
            data_off = 0
        n = struct.unpack(">H", data[data_off + 4:data_off + 6])[0]
        tab = {}
        for i in range(n):
            tag, _, off, ln = struct.unpack(">4sIII", data[data_off + 12 + 16 * i:data_off + 28 + 16 * i])
            tab[tag.decode("latin1")] = (off, ln)
        self.upm = struct.unpack(">H", data[tab["head"][0] + 18:tab["head"][0] + 20])[0]
        nhm = struct.unpack(">H", data[tab["hhea"][0] + 34:tab["hhea"][0] + 36])[0]
        ho = tab["hmtx"][0]
        adv = [struct.unpack(">H", data[ho + 4 * i:ho + 4 * i + 2])[0] for i in range(nhm)]
        self.adv = adv
        co = tab["cmap"][0]
        best = None
        for i in range(struct.unpack(">H", data[co + 2:co + 4])[0]):
            pid, eid, off = struct.unpack(">HHI", data[co + 4 + 8 * i:co + 12 + 8 * i])
            fmt = struct.unpack(">H", data[co + off:co + off + 2])[0]
            if fmt == 12 or (fmt == 4 and best is None):
                best = (fmt, co + off)
        fmt, o = best
        if fmt == 4:
            seg = struct.unpack(">H", data[o + 6:o + 8])[0] // 2
            ends = struct.unpack(f">{seg}H", data[o + 14:o + 14 + 2 * seg])
            p = o + 16 + 2 * seg
            starts = struct.unpack(f">{seg}H", data[p:p + 2 * seg])
            deltas = struct.unpack(f">{seg}h", data[p + 2 * seg:p + 4 * seg])
            ro = p + 4 * seg
            ranges = struct.unpack(f">{seg}H", data[ro:ro + 2 * seg])
            for s in range(seg):
                for c in range(starts[s], min(ends[s], 0x2FFF) + 1):
                    if ranges[s] == 0:
                        g = (c + deltas[s]) & 0xFFFF
                    else:
                        gp = ro + 2 * s + ranges[s] + 2 * (c - starts[s])
                        g = struct.unpack(">H", data[gp:gp + 2])[0]
                        g = (g + deltas[s]) & 0xFFFF if g else 0
                    self.peta[c] = g
        else:
            for i in range(struct.unpack(">I", data[o + 12:o + 16])[0]):
                a, b, g = struct.unpack(">III", data[o + 16 + 12 * i:o + 28 + 12 * i])
                for c in range(a, min(b, 0x2FFF) + 1):
                    self.peta[c] = g + c - a

    def ukur(self, teks, size, spasi=0):
        tot = 0
        for ch in teks:
            g = self.peta.get(ord(ch), 0)
            tot += self.adv[min(g, len(self.adv) - 1)]
        return tot * size / self.upm + spasi * len(teks)


class FontKira:  # cadangan bila file font tidak terbaca
    def ukur(self, teks, size, spasi=0):
        return sum(0.33 if c in " il.,:;'|!" else 0.78 if c in "mwMW@" else 0.6 for c in teks) * size + spasi * len(teks)


def cari_font(nama, berat):
    for fam in [nama, "Poppins", "Inter", "Montserrat", "DejaVu Sans"]:
        try:
            out = subprocess.run(["fc-match", "-f", "%{family}|%{file}", f"{fam}:weight={berat}"],
                                 capture_output=True, text=True, timeout=10).stdout
            famili, path = out.split("|", 1)
            if fam.lower() in famili.lower():
                return fam, Font(path)
        except Exception:
            continue
    PERINGATAN.append("font tidak ditemukan, ukuran teks hanya perkiraan (pasang fonts-inter)")
    return "sans-serif", FontKira()


# ---------------------------------------------------------------- utilitas
def hexrgb(h):
    h = h.lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def campur(h, ke, t):
    a, b = hexrgb(h), hexrgb(ke)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def terang(h, t): return campur(h, "#ffffff", t)
def gelap(h, t): return campur(h, "#000000", t)
def redup(h, t): return campur(h, "#1b2b5c", t)   # bayangan kebiruan untuk sisi kotak


def gambar(path):
    """Baca PNG/JPG -> (data URI, lebar, tinggi)."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        mime = "image/png"
    elif data[:2] == b"\xff\xd8":
        i, w, h = 2, 0, 0
        while i < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            m = data[i + 1]
            ln = struct.unpack(">H", data[i + 2:i + 4])[0]
            if m in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                break
            i += 2 + ln
        mime = "image/jpeg"
    else:
        raise SystemExit(f"GALAT: {path} harus PNG atau JPG")
    return f"data:{mime};base64," + base64.b64encode(data).decode(), w, h


def token(teks):
    """'Stok *cocok?*' -> [(kata, aksen?)]"""
    hasil, aksen = [], False
    for bag in re.split(r"(\*)", teks):
        if bag == "*":
            aksen = not aksen
            continue
        hasil += [(k, aksen) for k in bag.split()]
    return hasil


def bungkus(kata, font, size, maks, spasi=0):
    baris, kini = [], []
    for k in kata:
        uji = " ".join(x for x, _ in kini + [k])
        if kini and font.ukur(uji, size, spasi) > maks:
            baris.append(kini)
            kini = [k]
        else:
            kini.append(k)
    if kini:
        baris.append(kini)
    return baris


def lebar_terlebar(baris, font, size, spasi=0):
    return max((font.ukur(" ".join(x for x, _ in b), size, spasi) for b in baris), default=0)


def teks_svg(baris, x, y, size, lh, fam, berat, warna, aksen, anchor="start", extra=""):
    out = []
    for i, b in enumerate(baris):
        isi = []
        for j, (k, a) in enumerate(b):
            sp = " " if j and k[:1] not in ",.!?;:)" else ""
            isi.append(f'<tspan fill="{aksen}">{sp}{escape(k)}</tspan>' if a else escape(sp + k))
        out.append(f'<text x="{x:.0f}" y="{y + i * lh:.0f}" font-family="{fam}" font-weight="{berat}" '
                   f'font-size="{size}" fill="{warna}" text-anchor="{anchor}" xml:space="preserve"{extra}>'
                   + "".join(isi) + "</text>")
    return "\n".join(out)


# ---------------------------------------------------------------- adegan isometrik bawaan (viewBox 1000x700)
C30 = math.cos(math.radians(30))
BATAS = []   # titik yang dipakai adegan, untuk menghitung viewBox otomatis


def P(x, y, z):
    t = (500 + (x - y) * C30, 380 + (x + y) * 0.5 - z)
    BATAS.append(t)
    return t


def poly(pts, fill, op=1, garis=None):
    d = " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
    st = f' stroke="{garis}" stroke-width="1.5" stroke-linejoin="round"' if garis else ""
    return f'<polygon points="{d}" fill="{fill}" opacity="{op}"{st}/>'


def kotak(x, y, z, w, d, h, c):
    g = redup(c, 0.45)
    atas = [P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + d, z + h), P(x, y + d, z + h)]
    kiri = [P(x, y + d, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x, y + d, z + h)]
    kanan = [P(x + w, y, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x + w, y, z + h)]
    return poly(kiri, redup(c, 0.08), garis=g) + poly(kanan, redup(c, 0.28), garis=g) + poly(atas, terang(c, 0.18), garis=g)


def atas(x, y, z, w, d, c, op=1):
    return poly([P(x, y, z), P(x + w, y, z), P(x + w, y + d, z), P(x, y + d, z)], c, op)


def muka_y(x, y, z, w, h, c, op=1):   # bidang menghadap kiri-bawah (y tetap)
    return poly([P(x, y, z), P(x + w, y, z), P(x + w, y, z + h), P(x, y, z + h)], c, op)


def koin(x, y, z, n, c):
    out = []
    for i in range(n):
        cx, cy = P(x, y, z + i * 9)
        out.append(f'<rect x="{cx - 26:.1f}" y="{cy - 9:.1f}" width="52" height="9" fill="{gelap(c, 0.25)}"/>'
                   f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="26" ry="15" fill="{gelap(c, 0.25)}"/>'
                   f'<ellipse cx="{cx:.1f}" cy="{cy - 9:.1f}" rx="26" ry="15" fill="{terang(c, 0.15)}" '
                   f'stroke="{gelap(c, 0.3)}" stroke-width="1.5"/>')
    return "".join(out)


def layar_ui(x, y, z, w, d, W):
    """UI aplikasi di layar yang rebah (bidang z)."""
    s = atas(x, y, z, w, d, "#eaf2ff")
    s += atas(x + 6, y + 6, z, w - 12, d * 0.18, W["aksen2"])
    for i, (pj, c) in enumerate([(0.8, W["aksen"]), (0.55, "#7aa2ff"), (0.68, "#22c55e")]):
        s += atas(x + 8, y + d * (0.32 + i * 0.2), z, (w - 16) * pj, d * 0.11, c)
    return s


def platform(W, l=560, dlm=440):
    return kotak(-l / 2, -dlm / 2, -26, l, dlm, 26, terang(W["bg2"], 0.75)) + atas(-l / 2 + 20, -dlm / 2 + 20, 0, l - 40, dlm - 40, terang(W["bg2"], 0.88))


def adegan_rak(W):
    s = platform(W)
    kayu, putih = "#f3f6ff", "#ffffff"
    s += kotak(-230, -200, 0, 14, 100, 330, "#c9d6f5")
    for lv, z in enumerate([0, 108, 216, 324]):
        s += kotak(-230, -200, z, 300, 100, 12, kayu)
        if z < 324:
            isi = [("#ff8a3d", 70, 75), (W["aksen"], 60, 62), ("#7aa2ff", 80, 85)] if lv != 1 else \
                  [(W["aksen2"], 64, 80), ("#ff8a3d", 90, 70), (W["aksen"], 56, 58)]
            xx = -205
            for c, w, h in isi:
                s += kotak(xx, -185, z + 12, w, 70, h, c)
                s += muka_y(xx + w * 0.3, -115, z + 12 + h * 0.45, w * 0.4, h * 0.2, putih, 0.8)
                xx += w + 12
    s += kotak(56, -200, 0, 14, 100, 330, "#c9d6f5")
    s += kotak(60, 20, 0, 190, 150, 110, putih)
    s += muka_y(60, 170, 70, 190, 14, W["aksen"])
    s += kotak(80, 40, 110, 130, 100, 9, "#1f2a44")
    s += layar_ui(88, 48, 119, 114, 84, W)
    s += koin(-160, 120, 0, 4, W["aksen"]) + koin(-90, 150, 0, 2, W["aksen"])
    s += kotak(-40, 80, 0, 70, 70, 60, "#ff8a3d") + muka_y(-40, 150, 35, 70, 8, "#ffffff", 0.7)
    return s


def adegan_kasir(W):
    s = platform(W)
    s += kotak(-200, -60, 0, 330, 150, 120, "#ffffff")
    s += muka_y(-200, 90, 40, 330, 30, W["aksen"])
    s += kotak(-150, -40, 120, 70, 60, 50, "#1f2a44")
    s += kotak(-110, -20, 170, 150, 12, 110, "#1f2a44")
    s += muka_y(-104, -8, 178, 138, 96, "#eaf2ff")
    s += muka_y(-98, -8, 250, 126, 16, W["aksen2"])
    for i, (pj, c) in enumerate([(0.8, W["aksen"]), (0.5, "#7aa2ff"), (0.65, "#22c55e")]):
        s += muka_y(-98, -8, 226 - i * 22, 126 * pj, 12, c)
    s += kotak(60, -30, 120, 60, 60, 40, "#e3e9f8")
    s += muka_y(70, 30, 160, 40, 90, "#ffffff")
    for i in range(4):
        s += muka_y(76, 30, 230 - i * 16, 28 - (i % 2) * 8, 5, "#9aa9c9")
    s += kotak(170, 60, 0, 80, 56, 120, "#ff8a3d")
    hx, hy = P(210, 116, 120)
    s += f'<path d="M{hx - 26:.1f},{hy - 8:.1f} q26,-50 52,0" fill="none" stroke="{gelap("#ff8a3d", 0.3)}" stroke-width="7" stroke-linecap="round"/>'
    s += koin(-170, 140, 0, 3, W["aksen"]) + koin(-110, 165, 0, 5, W["aksen"])
    return s


def adegan_grafik(W):
    s = platform(W)
    tinggi = [70, 120, 105, 175, 250]
    warna = ["#7aa2ff", W["aksen2"], "#7aa2ff", W["aksen2"], W["aksen"]]
    for i, (h, c) in enumerate(zip(tinggi, warna)):
        s += kotak(-200 + i * 78, -80 - i * 10, 0, 56, 56, h, c)
    a = [P(-200 + i * 78 + 28, -80 - i * 10 + 28, h + 70) for i, h in enumerate(tinggi)]
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in a)
    s += f'<path d="{d}" fill="none" stroke="{W["aksen"]}" stroke-width="14" stroke-linecap="round" stroke-linejoin="round"/>'
    x2, y2 = a[-1]
    s += f'<polygon points="{x2 + 26:.1f},{y2 - 22:.1f} {x2 - 22:.1f},{y2 - 10:.1f} {x2 + 6:.1f},{y2 + 30:.1f}" fill="{W["aksen"]}"/>'
    s += koin(110, 110, 0, 6, W["aksen"]) + koin(170, 70, 0, 3, W["aksen"]) + koin(40, 150, 0, 2, W["aksen"])
    s += kotak(-210, 90, 0, 120, 90, 10, "#1f2a44") + layar_ui(-202, 98, 10, 104, 74, W)
    return s


ADEGAN = {"rak": adegan_rak, "kasir": adegan_kasir, "grafik": adegan_grafik}


# ---------------------------------------------------------------- perakit
class Kanvas:
    """Kanvas poster: warna, ukuran, font, dan empat lapis SVG (defs, latar, isi, depan)."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.W = dict(WARNA, **cfg.get("warna", {}))
        self.uk = cfg.get("ukuran", "feed")
        if self.uk not in UKURAN:
            raise SystemExit(f"GALAT: ukuran harus salah satu dari {', '.join(UKURAN)}")
        self.LW, self.LH, self.TOP, self.BOT = UKURAN[self.uk]
        self.M = 80
        self.fam, self.fb = cari_font(cfg.get("font", "Poppins"), "extrabold")
        _, self.fs = cari_font(self.fam, "semibold")
        self.defs = ['<filter id="bayang" x="-20%" y="-20%" width="140%" height="160%"><feGaussianBlur in="SourceAlpha" '
                     'stdDeviation="10"/><feOffset dy="10"/><feComponentTransfer><feFuncA type="linear" slope="0.35"/>'
                     '</feComponentTransfer><feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
                     '<filter id="kabur"><feGaussianBlur stdDeviation="22"/></filter>']
        self.latar, self.isi, self.depan = [], [], []

    def path(self, p):
        q = p if os.path.isabs(p) else os.path.join(os.getcwd(), p)
        if not os.path.exists(q):
            raise SystemExit(f"GALAT: file tidak ada: {p}")
        return q

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.LW}" height="{self.LH}" '
                f'viewBox="0 0 {self.LW} {self.LH}">\n<defs>{"".join(self.defs)}</defs>\n'
                + "\n".join(self.latar + self.isi + self.depan) + "\n</svg>\n")


def perlu(cfg, *kunci):
    for k in kunci:
        if not cfg.get(k):
            raise SystemExit(f"GALAT: tata \"{cfg.get('tata', 'klasik')}\" butuh kunci \"{k}\"")


def ukuran_judul(k, dasar):
    return {"feed": dasar, "story": dasar + 8, "persegi": dasar - 12}[k.uk]


# ---------------------------------------------------------------- bagian bersama
def latar_gelap(k, cincin=True):
    W, LW, LH = k.W, k.LW, k.LH
    k.defs.append(f'<linearGradient id="bg" x1="0.15" y1="0" x2="0.85" y2="1"><stop offset="0" stop-color="{W["bg1"]}"/>'
                  f'<stop offset="1" stop-color="{W["bg2"]}"/></linearGradient>'
                  f'<radialGradient id="g1"><stop offset="0" stop-color="{W["aksen2"]}" stop-opacity="0.30"/>'
                  f'<stop offset="1" stop-color="{W["aksen2"]}" stop-opacity="0"/></radialGradient>'
                  f'<radialGradient id="g2"><stop offset="0" stop-color="{W["aksen2"]}" stop-opacity="0.38"/>'
                  f'<stop offset="1" stop-color="{W["aksen2"]}" stop-opacity="0"/></radialGradient>'
                  f'<pattern id="titik" width="34" height="34" patternUnits="userSpaceOnUse">'
                  f'<circle cx="17" cy="17" r="2" fill="#ffffff" opacity="0.10"/></pattern>'
                  f'<linearGradient id="pudar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/>'
                  f'<stop offset="0.55" stop-color="#fff" stop-opacity="0"/></linearGradient>'
                  f'<mask id="mtitik"><rect width="{LW}" height="{LH}" fill="url(#pudar)"/></mask>')
    k.latar.append(f'<rect width="{LW}" height="{LH}" fill="url(#bg)"/>'
                   f'<circle cx="{LW * 0.92:.0f}" cy="{LH * 0.08:.0f}" r="{LW * 0.55:.0f}" fill="url(#g1)"/>'
                   f'<circle cx="{LW * 0.05:.0f}" cy="{LH * 0.8:.0f}" r="{LW * 0.6:.0f}" fill="url(#g2)"/>'
                   f'<rect width="{LW}" height="{LH}" fill="url(#titik)" mask="url(#mtitik)"/>')
    if cincin:
        k.latar.append(f'<circle cx="{LW - 40}" cy="{k.TOP + 60}" r="150" fill="none" stroke="#ffffff" '
                       f'stroke-opacity="0.10" stroke-width="3"/>')


def latar_terang(k):
    W, LW, LH = k.W, k.LW, k.LH
    k.defs.append(f'<radialGradient id="gt"><stop offset="0" stop-color="{W["aksen2"]}" stop-opacity="0.35"/>'
                  f'<stop offset="1" stop-color="{W["aksen2"]}" stop-opacity="0"/></radialGradient>'
                  f'<pattern id="titikg" width="34" height="34" patternUnits="userSpaceOnUse">'
                  f'<circle cx="17" cy="17" r="2" fill="{W["gelap"]}" opacity="0.07"/></pattern>')
    k.latar.append(f'<rect width="{LW}" height="{LH}" fill="{terang(W["bg2"], 0.93)}"/>'
                   f'<circle cx="{LW * 0.95:.0f}" cy="{LH * 0.05:.0f}" r="{LW * 0.5:.0f}" fill="url(#gt)"/>'
                   f'<circle cx="{LW * 0.02:.0f}" cy="{LH * 0.95:.0f}" r="{LW * 0.45:.0f}" fill="url(#gt)"/>'
                   f'<rect width="{LW}" height="{LH}" fill="url(#titikg)"/>')


def tulis_brand(k, y, warna=None, kotak=None, huruf=None, tengah=False):
    """Logo atau teks brand; kembalikan tinggi yang dipakai."""
    c, W = k.cfg, k.W
    warna, kotak, huruf = warna or W["teks"], kotak or W["aksen"], huruf or W["gelap"]
    if c.get("logo"):
        uri, w, h = gambar(k.path(c["logo"]))
        tw = 64 * w / max(h, 1)
        x = (k.LW - tw) / 2 if tengah else k.M
        k.isi.append(f'<image x="{x:.0f}" y="{y}" width="{tw:.0f}" height="64" href="{uri}"/>')
        return 64
    if c.get("brand"):
        b = c["brand"]
        x = (k.LW - 56 - k.fb.ukur(b, 38)) / 2 if tengah else k.M
        k.isi.append(f'<rect x="{x:.0f}" y="{y + 4}" width="40" height="40" rx="11" fill="{kotak}"/>'
                     f'<text x="{x + 20:.0f}" y="{y + 36}" font-family="{k.fam}" font-weight="800" font-size="28" '
                     f'fill="{huruf}" text-anchor="middle">{escape(b[0])}</text>'
                     f'<text x="{x + 56:.0f}" y="{y + 38}" font-family="{k.fam}" font-weight="800" font-size="38" '
                     f'fill="{warna}">{escape(b)}</text>')
        return 48
    return 0


def tulis_pill(k, y, isi_warna, teks_warna, tengah=False):
    if not k.cfg.get("pill"):
        return 0
    t = k.cfg["pill"].upper()
    pw = k.fb.ukur(t, 28, 2) + 64
    if pw > k.LW - 2 * k.M:
        PERINGATAN.append("teks pill terlalu panjang")
    x = (k.LW - pw) / 2 if tengah else k.M
    k.isi.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{pw:.0f}" height="58" rx="29" fill="{isi_warna}" filter="url(#bayang)"/>'
                 f'<text x="{x + 32:.0f}" y="{y + 39:.0f}" font-family="{k.fam}" font-weight="800" font-size="28" '
                 f'letter-spacing="2" fill="{teks_warna}">{escape(t)}</text>')
    return 58


def atur_judul(k, size, maks_baris, lebar=None, minsize=52):
    """Bungkus judul dan kecilkan sampai muat; kembalikan (baris, size)."""
    kata = token(k.cfg.get("judul", ""))
    if not kata:
        raise SystemExit("GALAT: judul kosong")
    lebar = lebar or k.LW - 2 * k.M
    while True:
        baris = bungkus(kata, k.fb, size, lebar)
        if (len(baris) <= maks_baris and lebar_terlebar(baris, k.fb, size) <= lebar) or size <= minsize:
            break
        size -= 4
    if len(baris) > maks_baris or lebar_terlebar(baris, k.fb, size) > lebar:
        PERINGATAN.append("JUDUL TERLALU PANJANG: pendekkan judulnya")
    return baris, size


def tulis_judul(k, y, warna, aksen, size, maks_baris, bayang=True, tengah=False, lebar=None, lh=1.1):
    baris, size = atur_judul(k, size, maks_baris, lebar)
    x = k.LW / 2 if tengah else k.M
    k.isi.append(teks_svg(baris, x, y + size * 0.82, size, size * lh, k.fam, 800, warna, aksen,
                          anchor="middle" if tengah else "start", extra=' filter="url(#bayang)"' if bayang else ""))
    return y + size * lh * len(baris) + 6


def tulis_teks(k, teks, y, size, lh, warna, aksen, maks_baris, nama, tengah=False, lebar=None, op=0.88):
    baris = bungkus(token(teks), k.fs, size, lebar or k.LW - 2 * k.M)
    if len(baris) > maks_baris:
        PERINGATAN.append(f"{nama} lebih dari {maks_baris} baris: pendekkan")
    x = k.LW / 2 if tengah else k.M
    k.isi.append(teks_svg(baris, x, y + size * 0.83, size, lh, k.fam, 600, warna, aksen,
                          anchor="middle" if tengah else "start", extra=f' opacity="{op}"'))
    return y + lh * len(baris)


def cta_atas(k):
    return k.LH - k.BOT - 80 if k.cfg.get("cta") else k.LH - k.BOT


def tulis_cta(k, isi_warna="#ffffff", teks_warna=None):
    """Tombol bawah: ikon Instagram bila teks memuat @akun, selain itu ikon panah."""
    if not k.cfg.get("cta"):
        return
    t, fg, top = k.cfg["cta"], teks_warna or k.W["gelap"], cta_atas(k)
    cw = k.fb.ukur(t, 32) + 72 + 50
    cx = (k.LW - cw) / 2
    ix, iy = cx + 36, top + 22
    k.depan.append(f'<g filter="url(#bayang)"><rect x="{cx:.0f}" y="{top}" width="{cw:.0f}" height="80" rx="40" fill="{isi_warna}"/></g>')
    if "@" in t:
        k.depan.append(f'<rect x="{ix:.0f}" y="{iy}" width="36" height="36" rx="11" fill="none" stroke="{fg}" stroke-width="4"/>'
                       f'<circle cx="{ix + 18:.0f}" cy="{iy + 18}" r="8" fill="none" stroke="{fg}" stroke-width="4"/>'
                       f'<circle cx="{ix + 28:.0f}" cy="{iy + 8}" r="2.6" fill="{fg}"/>')
    else:
        k.depan.append(f'<circle cx="{ix + 18:.0f}" cy="{iy + 18}" r="18" fill="{fg}"/>'
                       f'<path d="M{ix + 9:.0f},{iy + 18} h17 m-7,-8 l8,8 l-8,8" fill="none" stroke="{isi_warna}" '
                       f'stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
    k.depan.append(f'<text x="{ix + 50:.0f}" y="{top + 52}" font-family="{k.fam}" font-weight="800" font-size="32" '
                   f'fill="{fg}">{escape(t)}</text>')


def tulis_adegan(k, ax, ay, aw, ah, geser=0):
    """Adegan bawaan (rak/kasir/grafik) atau gambar AI di kotak (ax, ay, aw, ah)."""
    W, LW = k.W, k.LW
    if ah < 300:
        PERINGATAN.append(f"ruang adegan sempit ({ah:.0f}px): kurangi teks/poin")
    cx = ax + aw / 2 + geser
    k.isi.append(f'<ellipse cx="{cx:.0f}" cy="{ay + ah * 0.52:.0f}" rx="{aw * 0.42:.0f}" ry="{ah * 0.42:.0f}" '
                 f'fill="{W["aksen2"]}" opacity="0.22" filter="url(#kabur)"/>')
    ad = k.cfg.get("adegan", "rak")
    if ad in ADEGAN:
        k.isi.append(f'<ellipse cx="{cx:.0f}" cy="{ay + ah * 0.93:.0f}" rx="{aw * 0.36:.0f}" ry="{ah * 0.07:.0f}" '
                     f'fill="#000" opacity="0.28" filter="url(#kabur)"/>')
        BATAS.clear()
        gbr = ADEGAN[ad](W)
        x0, x1 = min(p[0] for p in BATAS) - 20, max(p[0] for p in BATAS) + 20
        y0, y1 = min(p[1] for p in BATAS) - 20, max(p[1] for p in BATAS) + 20
        k.isi.append(f'<svg x="{ax + geser:.0f}" y="{ay:.0f}" width="{aw:.0f}" height="{ah:.0f}" '
                     f'viewBox="{x0:.0f} {y0:.0f} {x1 - x0:.0f} {y1 - y0:.0f}" preserveAspectRatio="xMidYMid meet">{gbr}</svg>')
    else:
        uri, w, h = gambar(k.path(ad))
        s = min(aw / w, ah / h)
        iw, ih = w * s, h * s
        ix, iy = ax + (aw - iw) / 2 + geser, ay + (ah - ih) / 2
        k.defs.append('<radialGradient id="fade" cx="0.5" cy="0.5" r="0.5"><stop offset="0.62" stop-color="#fff"/>'
                      '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
                      f'<mask id="madegan"><rect x="{ix:.0f}" y="{iy:.0f}" width="{iw:.0f}" height="{ih:.0f}" fill="url(#fade)"/></mask>')
        lembut = ' mask="url(#madegan)"' if k.cfg.get("adegan_lembut", True) else ""
        k.isi.append(f'<image x="{ix:.0f}" y="{iy:.0f}" width="{iw:.0f}" height="{ih:.0f}" href="{uri}"{lembut}/>')


def tulis_maskot_balon(k, ay, ab, ah):
    c, W, M = k.cfg, k.W, k.M
    ekor_x = ekor_y = None
    if c.get("maskot"):
        uri, w, h = gambar(k.path(c["maskot"]))
        mh = min(ah * 0.62, 440)
        mw = mh * w / max(h, 1)
        mx, my = k.LW - M - mw + 20, ab - mh + 10
        k.isi.append(f'<image x="{mx:.0f}" y="{my:.0f}" width="{mw:.0f}" height="{mh:.0f}" href="{uri}" filter="url(#bayang)"/>')
        ekor_x, ekor_y = mx + mw * 0.25, my + mh * 0.18
    if c.get("balon"):
        bb = bungkus(token(c["balon"]), k.fs, 30, 360)
        if len(bb) > 3:
            PERINGATAN.append("teks balon lebih dari 3 baris: pendekkan")
        bw = lebar_terlebar(bb, k.fs, 30) + 56
        bh = len(bb) * 40 + 38
        if ekor_x is not None:
            bx = max(M, ekor_x - bw - 10)
            by = max(ay, ekor_y - bh - 30)
            ek = f'M{bx + bw - 60:.0f},{by + bh - 2:.0f} L{ekor_x:.0f},{ekor_y:.0f} L{bx + bw - 26:.0f},{by + bh - 2:.0f} Z'
        else:
            bx, by = M, ay + 10
            ek = f'M{bx + 50:.0f},{by + bh - 2:.0f} L{bx + 60:.0f},{by + bh + 34:.0f} L{bx + 90:.0f},{by + bh - 2:.0f} Z'
        k.depan.append(f'<g filter="url(#bayang)"><rect x="{bx:.0f}" y="{by:.0f}" width="{bw:.0f}" height="{bh:.0f}" rx="26" '
                       f'fill="#ffffff"/><path d="{ek}" fill="#ffffff"/></g>')
        k.depan.append(teks_svg(bb, bx + 28, by + 50, 30, 40, k.fam, 600, W["gelap"], gelap(W["aksen"], 0.35)))


def kilau(k, titik, warna, op=0.85):
    for px, py, r in titik:
        k.depan.append(f'<path d="M{px:.0f},{py - r:.0f} Q{px:.0f},{py:.0f} {px + r:.0f},{py:.0f} Q{px:.0f},{py:.0f} '
                       f'{px:.0f},{py + r:.0f} Q{px:.0f},{py:.0f} {px - r:.0f},{py:.0f} Q{px:.0f},{py:.0f} {px:.0f},{py - r:.0f} Z" '
                       f'fill="{warna}" opacity="{op}"/>')


def bintang(cx, cy, r):
    pts = []
    for i in range(10):
        a = math.radians(-90 + 36 * i)
        rr = r if i % 2 == 0 else r * 0.45
        pts.append(f"{cx + rr * math.cos(a):.1f},{cy + rr * math.sin(a):.1f}")
    return " ".join(pts)


def butir(p):
    """Butir poin/langkah: teks biasa atau {"judul", "teks"}."""
    if isinstance(p, dict):
        return str(p.get("judul", "")), str(p.get("teks", ""))
    return str(p), ""


# ---------------------------------------------------------------- tata letak
def tata_klasik(k):
    """Brand, pill, judul besar, sub/poin, adegan 3D, maskot + balon, CTA. Latar gelap."""
    c, W, M, LW = k.cfg, k.W, k.M, k.LW
    perlu(c, "judul")
    latar_gelap(k)
    y = k.TOP + tulis_brand(k, k.TOP) + 38
    p = tulis_pill(k, y, W["aksen"], W["gelap"])
    y += p + 34 if p else 0
    y = tulis_judul(k, y, W["teks"], W["aksen"], ukuran_judul(k, 92), int(c.get("judul_baris_maks", 3)))
    if c.get("sub"):
        y = tulis_teks(k, c["sub"], y + 18, 36, 48, W["teks"], W["aksen"], 3, "sub")
    poin = c.get("poin", [])[:4]
    if len(c.get("poin", [])) > 4:
        PERINGATAN.append("poin dibatasi 4")
    if poin:
        y += 26
        for p in poin:
            pb = bungkus(token(butir(p)[0]), k.fs, 34, LW - 2 * M - 64)[:2]
            k.isi.append(f'<circle cx="{M + 22}" cy="{y + 22:.0f}" r="22" fill="{W["aksen"]}"/>'
                         f'<path d="M{M + 12},{y + 23:.0f} l7,7 l13,-14" fill="none" stroke="{W["gelap"]}" stroke-width="5" '
                         f'stroke-linecap="round" stroke-linejoin="round"/>')
            k.isi.append(teks_svg(pb, M + 64, y + 34, 34, 44, k.fam, 600, W["teks"], W["aksen"]))
            y += 44 * len(pb) + 16
    tulis_cta(k)
    ay, ab = y + 24, cta_atas(k) - 24
    ah, ax, aw = ab - ay, 30, LW - 60
    geser = -LW * 0.07 if c.get("maskot") else 0
    tulis_adegan(k, ax, ay, aw, ah, geser)
    tulis_maskot_balon(k, ay, ab, ah)
    titik = [(0.12, 0.25, 14), (0.18, 0.82, 10)] + ([] if c.get("maskot") else [(0.86, 0.5, 18)])
    kilau(k, [(ax + aw * sx, ay + ah * sy, r) for sx, sy, r in titik], W["aksen"])


def tata_promo(k):
    """Latar warna aksen bergaris, judul gelap, lencana angka besar (diskon/harga) di tengah."""
    c, W, M, LW, LH = k.cfg, k.W, k.M, k.LW, k.LH
    perlu(c, "judul", "angka")
    gl, biru = W["gelap"], W["bg2"]
    k.defs.append(f'<pattern id="garis" width="30" height="30" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
                  f'<rect width="11" height="30" fill="{gl}" opacity="0.05"/></pattern>'
                  f'<radialGradient id="gp"><stop offset="0" stop-color="#ffffff" stop-opacity="0.6"/>'
                  f'<stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>')
    k.latar.append(f'<rect width="{LW}" height="{LH}" fill="{W["aksen"]}"/><rect width="{LW}" height="{LH}" fill="url(#garis)"/>'
                   f'<circle cx="{LW * 0.5:.0f}" cy="{LH * 0.62:.0f}" r="{LW * 0.62:.0f}" fill="url(#gp)"/>')
    y = k.TOP + tulis_brand(k, k.TOP, warna=gl, kotak=gl, huruf=W["aksen"]) + 38
    p = tulis_pill(k, y, gl, W["aksen"])
    y += p + 30 if p else 0
    y = tulis_judul(k, y, gl, biru, ukuran_judul(k, 96), int(c.get("judul_baris_maks", 2)), bayang=False)
    tulis_cta(k, gl, W["aksen"])
    bawah = cta_atas(k) - 34
    if c.get("sub"):
        sb = bungkus(token(c["sub"]), k.fs, 34, LW - 2 * M)
        if len(sb) > 2:
            PERINGATAN.append("sub lebih dari 2 baris: pendekkan")
        bawah -= 46 * len(sb)
        k.isi.append(teks_svg(sb, LW / 2, bawah + 30, 34, 46, k.fam, 600, gl, biru, anchor="middle"))
        bawah -= 24
    atas = y + 24
    r = min((bawah - atas) / 2, LW * 0.36)
    if r < 150:
        PERINGATAN.append(f"ruang lencana angka sempit ({r:.0f}px): kurangi teks")
    cx, cy = LW / 2, atas + (bawah - atas) / 2
    titik = " ".join(f"{cx + (r if i % 2 == 0 else r * 0.87) * math.cos(math.radians(i * 7.5)):.1f},"
                     f"{cy + (r if i % 2 == 0 else r * 0.87) * math.sin(math.radians(i * 7.5)):.1f}" for i in range(48))
    angka, label, coret = str(c["angka"]), str(c.get("angka_label", "")).upper(), str(c.get("coret", ""))
    asz = r * 0.62
    while k.fb.ukur(angka, asz) > r * 1.45 and asz > 40:
        asz -= 4
    lsz = min(r * 0.15, 40)
    while label and k.fb.ukur(label, lsz, 3) > r * 1.25 and lsz > 18:
        lsz -= 2
    csz = r * 0.14
    tinggi = (lsz * 1.3 if label else 0) + asz * 0.78 + (csz * 1.6 if coret else 0)
    yy = cy - tinggi / 2
    g = [f'<g transform="rotate(-6 {cx:.0f} {cy:.0f})"><g filter="url(#bayang)"><polygon points="{titik}" fill="{gl}"/></g>'
         f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{r * 0.76:.0f}" fill="none" stroke="{W["aksen"]}" stroke-width="5" '
         f'stroke-dasharray="1 14" stroke-linecap="round"/>']
    if label:
        g.append(f'<text x="{cx:.0f}" y="{yy + lsz * 0.9:.0f}" font-family="{k.fam}" font-weight="800" font-size="{lsz:.0f}" '
                 f'letter-spacing="3" fill="{W["aksen"]}" text-anchor="middle">{escape(label)}</text>')
        yy += lsz * 1.3
    g.append(f'<text x="{cx:.0f}" y="{yy + asz * 0.74:.0f}" font-family="{k.fam}" font-weight="800" font-size="{asz:.0f}" '
             f'fill="#ffffff" text-anchor="middle">{escape(angka)}</text>')
    yy += asz * 0.78
    if coret:
        cw = k.fs.ukur(coret, csz)
        g.append(f'<text x="{cx:.0f}" y="{yy + csz * 1.25:.0f}" font-family="{k.fam}" font-weight="600" font-size="{csz:.0f}" '
                 f'fill="#ffffff" opacity="0.7" text-anchor="middle">{escape(coret)}</text>'
                 f'<line x1="{cx - cw / 2 - 6:.0f}" y1="{yy + csz * 0.9:.0f}" x2="{cx + cw / 2 + 6:.0f}" y2="{yy + csz * 0.9:.0f}" '
                 f'stroke="{W["aksen"]}" stroke-width="4"/>')
    k.isi.append("".join(g) + "</g>")
    kilau(k, [(cx - r * 1.08, cy - r * 0.6, 22), (cx + r * 1.1, cy + r * 0.45, 16), (cx + r * 0.9, cy - r * 0.95, 12)], gl, 0.9)


def tata_kutipan(k):
    """Testimoni: latar terang, kartu putih dengan tanda kutip, bintang, foto/inisial, nama, peran."""
    c, W, M, LW = k.cfg, k.W, k.M, k.LW
    perlu(c, "kutipan")
    latar_terang(k)
    gl, biru = W["gelap"], W["bg2"]
    abu = campur(gl, "#ffffff", 0.45)
    y = k.TOP
    b = tulis_brand(k, y, warna=gl)
    y += b + 38 if b else 0
    p = tulis_pill(k, y, W["aksen"], gl)
    y += p + 30 if p else 0
    if c.get("judul"):
        y = tulis_judul(k, y, gl, biru, ukuran_judul(k, 64), 2, bayang=False) + 10
    tulis_cta(k, biru, "#ffffff")
    atas, bawah = y + 20, cta_atas(k) - 40
    kx, kw, pad = M - 20, LW - 2 * (M - 20), 60
    jml = max(0, min(5, int(c.get("bintang", 5))))
    for qsz in range(60, 31, -2):
        qb = bungkus(token(c["kutipan"]), k.fs, qsz, kw - 2 * pad)
        h = pad + 80 + len(qb) * qsz * 1.35 + (64 if jml else 16) + 30 + 96 + pad
        if h <= bawah - atas:
            break
    if h > bawah - atas:
        PERINGATAN.append("KUTIPAN TERLALU PANJANG: pendekkan")
    ky = atas + max(0, (bawah - atas - h) * 0.4)
    k.isi.append(f'<circle cx="{kx + kw - 30:.0f}" cy="{ky + 10:.0f}" r="90" fill="{W["aksen"]}"/>'
                 f'<g filter="url(#bayang)"><rect x="{kx}" y="{ky:.0f}" width="{kw}" height="{h:.0f}" rx="40" fill="#ffffff"/></g>'
                 f'<text x="{kx + pad - 8}" y="{ky + pad + 120:.0f}" font-family="{k.fam}" font-weight="800" font-size="200" '
                 f'fill="{W["aksen"]}">\u201c</text>')
    yy = ky + pad + 80
    k.isi.append(teks_svg(qb, kx + pad, yy + qsz * 0.83, qsz, qsz * 1.35, k.fam, 600, gl, biru))
    yy += len(qb) * qsz * 1.35 + 16
    if jml:
        for i in range(5):
            k.isi.append(f'<polygon points="{bintang(kx + pad + 20 + i * 48, yy + 22, 20)}" '
                         f'fill="{W["aksen"] if i < jml else campur(gl, "#ffffff", 0.85)}"/>')
        yy += 48
    yy += 14
    k.isi.append(f'<line x1="{kx + pad}" y1="{yy:.0f}" x2="{kx + kw - pad}" y2="{yy:.0f}" stroke="{gl}" stroke-opacity="0.1" stroke-width="2"/>')
    yy += 16
    ax, ay = kx + pad + 48, yy + 48
    if c.get("foto"):
        uri, _, _ = gambar(k.path(c["foto"]))
        k.defs.append(f'<clipPath id="kfoto"><circle cx="{ax:.0f}" cy="{ay:.0f}" r="44"/></clipPath>')
        k.isi.append(f'<image x="{ax - 44:.0f}" y="{ay - 44:.0f}" width="88" height="88" href="{uri}" '
                     f'preserveAspectRatio="xMidYMid slice" clip-path="url(#kfoto)"/>')
    else:
        inisial = "".join(w[0] for w in str(c.get("nama", "?")).split()[:2]).upper() or "?"
        k.isi.append(f'<circle cx="{ax:.0f}" cy="{ay:.0f}" r="44" fill="{biru}"/>'
                     f'<text x="{ax:.0f}" y="{ay + 13:.0f}" font-family="{k.fam}" font-weight="800" font-size="36" '
                     f'fill="#ffffff" text-anchor="middle">{escape(inisial)}</text>')
    tx = ax + 68
    k.isi.append(f'<text x="{tx:.0f}" y="{ay - (2 if c.get("peran") else -12):.0f}" font-family="{k.fam}" font-weight="800" '
                 f'font-size="34" fill="{gl}">{escape(str(c.get("nama", "")))}</text>')
    if c.get("peran"):
        k.isi.append(f'<text x="{tx:.0f}" y="{ay + 36:.0f}" font-family="{k.fam}" font-weight="600" font-size="28" '
                     f'fill="{abu}">{escape(str(c["peran"]))}</text>')


def tata_langkah(k):
    """Tips/cara bertahap: judul, lalu 2-4 kartu putih bernomor yang tersambung garis. Latar gelap."""
    c, W, M, LW = k.cfg, k.W, k.M, k.LW
    perlu(c, "judul", "poin")
    latar_gelap(k)
    gl, biru = W["gelap"], W["bg2"]
    y = k.TOP + tulis_brand(k, k.TOP) + 38
    p = tulis_pill(k, y, W["aksen"], gl)
    y += p + 30 if p else 0
    y = tulis_judul(k, y, W["teks"], W["aksen"], ukuran_judul(k, 80), int(c.get("judul_baris_maks", 2)))
    if c.get("sub"):
        y = tulis_teks(k, c["sub"], y + 10, 32, 44, W["teks"], W["aksen"], 2, "sub")
    tulis_cta(k)
    item = [butir(x) for x in c["poin"][:4]]
    if len(c["poin"]) > 4:
        PERINGATAN.append("poin dibatasi 4")
    atas, bawah = y + 32, cta_atas(k) - 36
    cw, tx = LW - 2 * M, M + 124
    for s in (1.15, 1.0, 0.92, 0.84, 0.76, 0.7):
        ts, ds, pad = 40 * s, 30 * s, 30 * s
        susun = []
        for jd, tk in item:
            tb = bungkus(token(jd), k.fb, ts, M + cw - tx - 36)
            db = bungkus(token(tk), k.fs, ds, M + cw - tx - 36) if tk else []
            susun.append((tb, db, max(2 * pad + ts * 1.2 * len(tb) + (ds * 1.35 * len(db) + 6 if db else 0), 104 * s)))
        total = sum(t[2] for t in susun) + 22 * (len(susun) - 1)
        if total <= bawah - atas:
            break
    if total > bawah - atas:
        PERINGATAN.append("LANGKAH TERLALU PANJANG: pendekkan poin")
    jarak = 22 + (min((bawah - atas - total) / max(len(susun) - 1, 1), 34) if len(susun) > 1 and total < bawah - atas else 0)
    total = sum(t[2] for t in susun) + jarak * (len(susun) - 1)
    yy = atas + max(0, (bawah - atas - total) / 2)
    pusat, kartu = [], []
    for i, (tb, db, h) in enumerate(susun):
        cy = yy + h / 2
        pusat.append(cy)
        kartu.append(f'<g filter="url(#bayang)"><rect x="{M}" y="{yy:.0f}" width="{cw}" height="{h:.0f}" rx="30" fill="#ffffff"/></g>'
                     f'<circle cx="{M + 62}" cy="{cy:.0f}" r="38" fill="{W["aksen"]}"/>'
                     f'<text x="{M + 62}" y="{cy + 15:.0f}" font-family="{k.fam}" font-weight="800" font-size="42" '
                     f'fill="{gl}" text-anchor="middle">{i + 1}</text>')
        isi_h = ts * 1.2 * len(tb) + (ds * 1.35 * len(db) + 6 if db else 0)
        ty = cy - isi_h / 2
        kartu.append(teks_svg(tb, tx, ty + ts * 0.9, ts, ts * 1.2, k.fam, 800, gl, biru))
        if db:
            kartu.append(teks_svg(db, tx, ty + ts * 1.2 * len(tb) + 6 + ds * 0.95, ds, ds * 1.35, k.fam, 600,
                                  campur(gl, "#ffffff", 0.3), biru))
        yy += h + jarak
    if len(pusat) > 1:
        k.isi.append(f'<line x1="{M + 62}" y1="{pusat[0]:.0f}" x2="{M + 62}" y2="{pusat[-1]:.0f}" stroke="{W["aksen"]}" '
                     f'stroke-width="6" stroke-dasharray="2 14" stroke-linecap="round"/>')
    k.isi.extend(kartu)


def tata_statistik(k):
    """Angka/fakta: judul, lalu 1-3 kartu kaca berisi angka besar beraksen dan keterangannya."""
    c, W, M, LW, LH = k.cfg, k.W, k.M, k.LW, k.LH
    perlu(c, "judul", "statistik")
    k.defs.append(f'<linearGradient id="bgs" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{W["bg2"]}"/>'
                  f'<stop offset="1" stop-color="{W["bg1"]}"/></linearGradient>'
                  f'<pattern id="grid" width="60" height="60" patternUnits="userSpaceOnUse">'
                  f'<path d="M60,0 H0 V60" fill="none" stroke="#ffffff" stroke-opacity="0.07" stroke-width="2"/></pattern>'
                  f'<radialGradient id="gs"><stop offset="0" stop-color="{W["aksen2"]}" stop-opacity="0.35"/>'
                  f'<stop offset="1" stop-color="{W["aksen2"]}" stop-opacity="0"/></radialGradient>')
    k.latar.append(f'<rect width="{LW}" height="{LH}" fill="url(#bgs)"/><rect width="{LW}" height="{LH}" fill="url(#grid)"/>'
                   f'<circle cx="{LW * 0.85:.0f}" cy="{LH * 0.75:.0f}" r="{LW * 0.55:.0f}" fill="url(#gs)"/>')
    y = k.TOP + tulis_brand(k, k.TOP) + 38
    p = tulis_pill(k, y, W["aksen"], W["gelap"])
    y += p + 30 if p else 0
    y = tulis_judul(k, y, W["teks"], W["aksen"], ukuran_judul(k, 84), int(c.get("judul_baris_maks", 3)))
    if c.get("sub"):
        y = tulis_teks(k, c["sub"], y + 10, 32, 44, W["teks"], W["aksen"], 2, "sub")
    tulis_cta(k)
    item = [(str(x.get("angka", "")), str(x.get("teks", ""))) if isinstance(x, dict) else (str(x), "")
            for x in c["statistik"][:3]]
    if len(c["statistik"]) > 3:
        PERINGATAN.append("statistik dibatasi 3")
    atas, bawah = y + 40, cta_atas(k) - 40
    cw = LW - 2 * M
    for asz in range(120, 59, -6):
        kol = max(k.fb.ukur(a, asz) for a, _ in item) + 56
        if kol > cw * 0.55:
            continue
        tsz, pad = (34, 72) if asz >= 90 else (30, 48)
        susun = []
        for a, t in item:
            tb = bungkus(token(t), k.fs, tsz, cw - kol - 48) if t else []
            susun.append((a, tb, max(asz * 0.9, tsz * 1.35 * len(tb)) + pad))
        total = sum(s[2] for s in susun) + 26 * (len(susun) - 1)
        if total <= bawah - atas:
            break
    if total > bawah - atas or kol > cw * 0.55:
        PERINGATAN.append("STATISTIK TERLALU PANJANG: pendekkan angka/teks")
    jarak = 26 + (min((bawah - atas - total) / max(len(susun) - 1, 1), 40) if len(susun) > 1 and total < bawah - atas else 0)
    total = sum(s[2] for s in susun) + jarak * (len(susun) - 1)
    yy = atas + max(0, (bawah - atas - total) / 2)
    for a, tb, h in susun:
        cy = yy + h / 2
        k.isi.append(f'<rect x="{M}" y="{yy:.0f}" width="{cw}" height="{h:.0f}" rx="32" fill="#ffffff" fill-opacity="0.09" '
                     f'stroke="#ffffff" stroke-opacity="0.22" stroke-width="2"/>'
                     f'<rect x="{M}" y="{yy + 28:.0f}" width="8" height="{h - 56:.0f}" rx="4" fill="{W["aksen"]}"/>'
                     f'<text x="{M + 40}" y="{cy + asz * 0.36:.0f}" font-family="{k.fam}" font-weight="800" font-size="{asz}" '
                     f'fill="{W["aksen"]}" filter="url(#bayang)">{escape(a)}</text>')
        if tb:
            k.isi.append(teks_svg(tb, M + kol, cy - tsz * 1.35 * len(tb) / 2 + tsz * 0.95, tsz, tsz * 1.35, k.fam, 600,
                                  W["teks"], W["aksen2"]))
        yy += h + jarak


def tata_belah(k):
    """Atas gelap berisi adegan, bawah putih berisi pill, judul, sub, CTA; dipisah garis gelombang."""
    c, W, M, LW, LH = k.cfg, k.W, k.M, k.LW, k.LH
    perlu(c, "judul")
    latar_gelap(k, cincin=False)
    gl, biru = W["gelap"], W["bg2"]
    bagi = round(LH * {"feed": 0.5, "story": 0.5, "persegi": 0.47}[k.uk])
    k.latar.append(f'<path d="M0,{bagi + 30} C{LW * 0.3:.0f},{bagi - 40} {LW * 0.7:.0f},{bagi + 80} {LW},{bagi} '
                   f'L{LW},{LH} L0,{LH} Z" fill="#ffffff"/>')
    b = tulis_brand(k, k.TOP)
    ay = k.TOP + (b + 20 if b else 0)
    ab = bagi - 10
    geser = -LW * 0.07 if c.get("maskot") else 0
    tulis_adegan(k, 40, ay, LW - 80, ab - ay, geser)
    tulis_maskot_balon(k, ay, ab, ab - ay)
    y = bagi + 40
    p = tulis_pill(k, y, W["aksen"], gl)
    y += p + 28 if p else 0
    y = tulis_judul(k, y, gl, biru, ukuran_judul(k, 80), int(c.get("judul_baris_maks", 3)), bayang=False)
    if c.get("sub"):
        y = tulis_teks(k, c["sub"], y + 12, 34, 46, gl, biru, 3, "sub", op=0.75)
    tulis_cta(k, gl, "#ffffff")
    if y > cta_atas(k) - 16:
        PERINGATAN.append("TEKS BAWAH TERLALU PANJANG: pendekkan judul/sub")
    kilau(k, [(LW * 0.12, ay + 60, 14), (LW * 0.9, ay + 40, 18)], W["aksen"])


def tata_minimal(k):
    """Tipografi saja: judul sangat besar di tengah, bingkai tipis bersudut aksen, tanpa adegan."""
    c, W, M, LW, LH = k.cfg, k.W, k.M, k.LW, k.LH
    perlu(c, "judul")
    k.defs.append(f'<radialGradient id="gm"><stop offset="0" stop-color="{W["aksen2"]}" stop-opacity="0.28"/>'
                  f'<stop offset="1" stop-color="{W["aksen2"]}" stop-opacity="0"/></radialGradient>')
    k.latar.append(f'<rect width="{LW}" height="{LH}" fill="{W["bg1"]}"/>'
                   f'<circle cx="{LW / 2:.0f}" cy="{LH / 2:.0f}" r="{LW * 0.6:.0f}" fill="url(#gm)"/>'
                   f'<rect x="40" y="40" width="{LW - 80}" height="{LH - 80}" rx="28" fill="none" stroke="#ffffff" '
                   f'stroke-opacity="0.16" stroke-width="2"/>')
    for x, y, dx, dy in ((40, 40, 1, 1), (LW - 40, 40, -1, 1), (40, LH - 40, 1, -1), (LW - 40, LH - 40, -1, -1)):
        k.latar.append(f'<path d="M{x},{y + 70 * dy} V{y} H{x + 70 * dx}" fill="none" stroke="{W["aksen"]}" '
                       f'stroke-width="6" stroke-linecap="round"/>')
    b = tulis_brand(k, k.TOP, tengah=True)
    tulis_cta(k)
    atas, bawah = k.TOP + (b + 40 if b else 0), cta_atas(k) - 40
    lebar = LW - 2 * M - 40
    baris, size = atur_judul(k, ukuran_judul(k, 124), int(c.get("judul_baris_maks", 4)), lebar)
    sb = bungkus(token(c["sub"]), k.fs, 36, lebar) if c.get("sub") else []
    tinggi = (58 + 40 if c.get("pill") else 0) + size * 1.08 * len(baris) + 44 + 8 + (36 + 48 * len(sb) if sb else 0)
    if tinggi > bawah - atas:
        PERINGATAN.append("TEKS TERLALU PANJANG: pendekkan judul/sub")
    y = atas + max(0, (bawah - atas - tinggi) / 2)
    if tulis_pill(k, y, W["aksen"], W["gelap"], tengah=True):
        y += 58 + 40
    k.isi.append(teks_svg(baris, LW / 2, y + size * 0.82, size, size * 1.08, k.fam, 800, W["teks"], W["aksen"],
                          anchor="middle", extra=' filter="url(#bayang)"'))
    y += size * 1.08 * len(baris) + 44
    k.isi.append(f'<rect x="{LW / 2 - 50:.0f}" y="{y:.0f}" width="100" height="8" rx="4" fill="{W["aksen"]}"/>')
    if sb:
        if len(sb) > 3:
            PERINGATAN.append("sub lebih dari 3 baris: pendekkan")
        k.isi.append(teks_svg(sb, LW / 2, y + 44 + 30, 36, 48, k.fam, 600, W["teks"], W["aksen"], anchor="middle",
                              extra=' opacity="0.85"'))


TATA = {"klasik": tata_klasik, "promo": tata_promo, "kutipan": tata_kutipan, "langkah": tata_langkah,
        "statistik": tata_statistik, "belah": tata_belah, "minimal": tata_minimal}


def rakit(cfg, dasar):
    tata = cfg.get("tata", "klasik")
    if tata not in TATA:
        raise SystemExit(f"GALAT: tata harus salah satu dari {', '.join(TATA)}")
    k = Kanvas(cfg)
    TATA[tata](k)
    return k.svg(), (k.LW, k.LH)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as f:
        cfg = json.load(f)
    dasar = os.path.dirname(sys.argv[1])
    PERINGATAN.clear()
    svg, (w, h) = rakit(cfg, dasar)
    out = cfg.get("keluaran") or os.path.join(dasar, "poster.svg")
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    png = os.path.splitext(out)[0] + ".png"
    print(f"OK: {out} ({w}x{h}, tata={cfg.get('tata', 'klasik')})")
    print(f"Lanjut: rsvg-convert -w {w} -h {h} -o {png} {out}")
    for p in PERINGATAN:
        print("PERINGATAN:", p)
    sys.exit(2 if any(p.split(":")[0].isupper() for p in PERINGATAN) else 0)


if __name__ == "__main__":
    main()
