#!/usr/bin/env python3
"""Perakit poster sosmed SVG untuk skill poster-sosmed ARVE Agent (hanya pustaka standar Python).

Pakai:  python3 poster/buat_poster.py poster/<slug>/poster.json
Hasil:  file SVG (kunci "keluaran", bawaan poster.svg di folder json), lalu ubah ke PNG:
        rsvg-convert -w 1080 -h 1350 -o poster/<slug>/poster.png poster/<slug>/poster.svg

Isi json (semua opsional kecuali judul; path relatif terhadap folder kerja):
  ukuran   "feed" (1080x1350) | "story" (1080x1920) | "persegi" (1080x1080)
  brand    teks merek kiri atas            logo   path PNG/JPG logo (menggantikan teks brand)
  pill     label kuning, mis. "SEGERA HADIR"
  judul    judul; kata di dalam *...* diberi warna aksen, mis. "Stok sering nggak *cocok?*"
  sub      kalimat pendek di bawah judul   poin   daftar poin (maks 4) dengan ikon centang
  adegan   path PNG/JPG gambar AI tanpa tulisan, ATAU nama adegan bawaan: "rak" | "kasir" | "grafik"
  maskot   path PNG transparan maskot      balon  teks balon ucapan maskot
  cta      tombol bawah, mis. "Ikuti @arvepos"
  warna    {"bg1","bg2","aksen","aksen2","teks","gelap"}   font  "Poppins" | "Inter" | ...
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
        data = open(path, "rb").read()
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
    data = open(path, "rb").read()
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
            sp = " " if j else ""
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
def rakit(cfg, dasar):
    W = dict(WARNA, **cfg.get("warna", {}))
    uk = cfg.get("ukuran", "feed")
    if uk not in UKURAN:
        raise SystemExit(f"GALAT: ukuran harus salah satu dari {', '.join(UKURAN)}")
    LW, LH, TOP, BOT = UKURAN[uk]
    M = 80
    fam, fb = cari_font(cfg.get("font", "Poppins"), "extrabold")
    _, fs = cari_font(fam, "semibold")
    defs, latar, isi, depan = [], [], [], []

    def path(p):
        q = p if os.path.isabs(p) else os.path.join(os.getcwd(), p)
        if not os.path.exists(q):
            raise SystemExit(f"GALAT: file tidak ada: {p}")
        return q

    # latar
    defs.append(f'<linearGradient id="bg" x1="0.15" y1="0" x2="0.85" y2="1"><stop offset="0" stop-color="{W["bg1"]}"/>'
                f'<stop offset="1" stop-color="{W["bg2"]}"/></linearGradient>'
                f'<radialGradient id="g1"><stop offset="0" stop-color="{W["aksen2"]}" stop-opacity="0.30"/>'
                f'<stop offset="1" stop-color="{W["aksen2"]}" stop-opacity="0"/></radialGradient>'
                f'<radialGradient id="g2"><stop offset="0" stop-color="{W["aksen2"]}" stop-opacity="0.38"/>'
                f'<stop offset="1" stop-color="{W["aksen2"]}" stop-opacity="0"/></radialGradient>'
                f'<pattern id="titik" width="34" height="34" patternUnits="userSpaceOnUse">'
                f'<circle cx="17" cy="17" r="2" fill="#ffffff" opacity="0.10"/></pattern>'
                f'<linearGradient id="pudar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/>'
                f'<stop offset="0.55" stop-color="#fff" stop-opacity="0"/></linearGradient>'
                f'<mask id="mtitik"><rect width="{LW}" height="{LH}" fill="url(#pudar)"/></mask>'
                f'<filter id="bayang" x="-20%" y="-20%" width="140%" height="160%"><feGaussianBlur in="SourceAlpha" stdDeviation="10"/>'
                f'<feOffset dy="10"/><feComponentTransfer><feFuncA type="linear" slope="0.35"/></feComponentTransfer>'
                f'<feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
                f'<filter id="kabur"><feGaussianBlur stdDeviation="22"/></filter>')
    latar.append(f'<rect width="{LW}" height="{LH}" fill="url(#bg)"/>'
                 f'<circle cx="{LW * 0.92:.0f}" cy="{LH * 0.08:.0f}" r="{LW * 0.55:.0f}" fill="url(#g1)"/>'
                 f'<circle cx="{LW * 0.05:.0f}" cy="{LH * 0.8:.0f}" r="{LW * 0.6:.0f}" fill="url(#g2)"/>'
                 f'<rect width="{LW}" height="{LH}" fill="url(#titik)" mask="url(#mtitik)"/>'
                 f'<circle cx="{LW - 40}" cy="{TOP + 60}" r="150" fill="none" stroke="#ffffff" stroke-opacity="0.10" stroke-width="3"/>')

    y = TOP
    # brand / logo
    if cfg.get("logo"):
        uri, w, h = gambar(path(cfg["logo"]))
        tw = 64 * w / max(h, 1)
        isi.append(f'<image x="{M}" y="{y}" width="{tw:.0f}" height="64" href="{uri}"/>')
        y += 64
    elif cfg.get("brand"):
        isi.append(f'<rect x="{M}" y="{y + 4}" width="40" height="40" rx="11" fill="{W["aksen"]}"/>'
                   f'<text x="{M + 20}" y="{y + 36}" font-family="{fam}" font-weight="800" font-size="28" '
                   f'fill="{W["gelap"]}" text-anchor="middle">{escape(cfg["brand"][0])}</text>'
                   f'<text x="{M + 56}" y="{y + 38}" font-family="{fam}" font-weight="800" font-size="38" '
                   f'fill="{W["teks"]}">{escape(cfg["brand"])}</text>')
        y += 48
    y += 38
    # pill
    if cfg.get("pill"):
        t = cfg["pill"].upper()
        pw = fb.ukur(t, 28, 2) + 64
        if pw > LW - 2 * M:
            PERINGATAN.append("teks pill terlalu panjang")
        isi.append(f'<rect x="{M}" y="{y}" width="{pw:.0f}" height="58" rx="29" fill="{W["aksen"]}" filter="url(#bayang)"/>'
                   f'<text x="{M + 32}" y="{y + 39}" font-family="{fam}" font-weight="800" font-size="28" letter-spacing="2" '
                   f'fill="{W["gelap"]}">{escape(t)}</text>')
        y += 58 + 34
    # judul: kecilkan sampai muat 3 baris
    kata = token(cfg.get("judul", ""))
    if not kata:
        raise SystemExit("GALAT: judul kosong")
    size = {"feed": 92, "story": 100, "persegi": 80}[uk]
    maks_baris = int(cfg.get("judul_baris_maks", 3))
    while True:
        baris = bungkus(kata, fb, size, LW - 2 * M)
        if (len(baris) <= maks_baris and lebar_terlebar(baris, fb, size) <= LW - 2 * M) or size <= 52:
            break
        size -= 4
    if len(baris) > maks_baris or lebar_terlebar(baris, fb, size) > LW - 2 * M:
        PERINGATAN.append("JUDUL TERLALU PANJANG: pendekkan judulnya")
    lh = size * 1.1
    isi.append(teks_svg(baris, M, y + size * 0.82, size, lh, fam, 800, W["teks"], W["aksen"],
                        extra=' filter="url(#bayang)"'))
    y += lh * len(baris) + 6
    # sub
    if cfg.get("sub"):
        sb = bungkus(token(cfg["sub"]), fs, 36, LW - 2 * M)
        if len(sb) > 3:
            PERINGATAN.append("sub lebih dari 3 baris: pendekkan")
        y += 18
        isi.append(teks_svg(sb, M, y + 30, 36, 48, fam, 600, terang(W["teks"], 0) , W["aksen"],
                            extra=' opacity="0.88"'))
        y += 48 * len(sb)
    # poin
    poin = cfg.get("poin", [])[:4]
    if len(cfg.get("poin", [])) > 4:
        PERINGATAN.append("poin dibatasi 4")
    if poin:
        y += 26
        for p in poin:
            pb = bungkus(token(p), fs, 34, LW - 2 * M - 64)[:2]
            isi.append(f'<circle cx="{M + 22}" cy="{y + 22}" r="22" fill="{W["aksen"]}"/>'
                       f'<path d="M{M + 12},{y + 23} l7,7 l13,-14" fill="none" stroke="{W["gelap"]}" stroke-width="5" '
                       f'stroke-linecap="round" stroke-linejoin="round"/>')
            isi.append(teks_svg(pb, M + 64, y + 34, 34, 44, fam, 600, W["teks"], W["aksen"]))
            y += 44 * len(pb) + 16
    # CTA
    cta_top = LH - BOT - 80
    if cfg.get("cta"):
        t = cfg["cta"]
        cw = fb.ukur(t, 32) + 72 + 50
        cx = (LW - cw) / 2
        ix, iy = cx + 36, cta_top + 22
        depan.append(f'<g filter="url(#bayang)"><rect x="{cx:.0f}" y="{cta_top}" width="{cw:.0f}" height="80" rx="40" fill="#ffffff"/></g>'
                     f'<rect x="{ix:.0f}" y="{iy}" width="36" height="36" rx="11" fill="none" stroke="{W["gelap"]}" stroke-width="4"/>'
                     f'<circle cx="{ix + 18:.0f}" cy="{iy + 18}" r="8" fill="none" stroke="{W["gelap"]}" stroke-width="4"/>'
                     f'<circle cx="{ix + 28:.0f}" cy="{iy + 8}" r="2.6" fill="{W["gelap"]}"/>'
                     f'<text x="{ix + 50:.0f}" y="{cta_top + 52}" font-family="{fam}" font-weight="800" font-size="32" '
                     f'fill="{W["gelap"]}">{escape(t)}</text>')
    else:
        cta_top = LH - BOT
    # adegan
    ay, ab = y + 24, cta_top - 24
    ah = ab - ay
    if ah < 300:
        PERINGATAN.append(f"ruang adegan sempit ({ah:.0f}px): kurangi teks/poin")
    ax, aw = 30, LW - 60
    geser = -LW * 0.07 if cfg.get("maskot") else 0
    isi.append(f'<ellipse cx="{LW / 2 + geser:.0f}" cy="{ay + ah * 0.52:.0f}" rx="{aw * 0.42:.0f}" ry="{ah * 0.42:.0f}" '
               f'fill="{W["aksen2"]}" opacity="0.22" filter="url(#kabur)"/>')
    ad = cfg.get("adegan", "rak")
    if ad in ADEGAN:
        isi.append(f'<ellipse cx="{LW / 2 + geser:.0f}" cy="{ab - ah * 0.07:.0f}" rx="{aw * 0.36:.0f}" ry="{ah * 0.07:.0f}" '
                   f'fill="#000" opacity="0.28" filter="url(#kabur)"/>')
        BATAS.clear()
        gbr = ADEGAN[ad](W)
        x0, x1 = min(p[0] for p in BATAS) - 20, max(p[0] for p in BATAS) + 20
        y0, y1 = min(p[1] for p in BATAS) - 20, max(p[1] for p in BATAS) + 20
        isi.append(f'<svg x="{ax + geser:.0f}" y="{ay:.0f}" width="{aw}" height="{ah:.0f}" '
                   f'viewBox="{x0:.0f} {y0:.0f} {x1 - x0:.0f} {y1 - y0:.0f}" preserveAspectRatio="xMidYMid meet">{gbr}</svg>')
    else:
        uri, w, h = gambar(path(ad))
        s = min(aw / w, ah / h)
        iw, ih = w * s, h * s
        ix, iy = (LW - iw) / 2 + geser, ay + (ah - ih) / 2
        defs.append('<radialGradient id="fade" cx="0.5" cy="0.5" r="0.5"><stop offset="0.62" stop-color="#fff"/>'
                    '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
                    f'<mask id="madegan"><rect x="{ix:.0f}" y="{iy:.0f}" width="{iw:.0f}" height="{ih:.0f}" fill="url(#fade)"/></mask>')
        lembut = ' mask="url(#madegan)"' if cfg.get("adegan_lembut", True) else ""
        isi.append(f'<image x="{ix:.0f}" y="{iy:.0f}" width="{iw:.0f}" height="{ih:.0f}" href="{uri}"{lembut}/>')
    # maskot + balon
    if cfg.get("maskot"):
        uri, w, h = gambar(path(cfg["maskot"]))
        mh = min(ah * 0.62, 440)
        mw = mh * w / max(h, 1)
        mx, my = LW - M - mw + 20, ab - mh + 10
        isi.append(f'<image x="{mx:.0f}" y="{my:.0f}" width="{mw:.0f}" height="{mh:.0f}" href="{uri}" filter="url(#bayang)"/>')
        ekor_x, ekor_y = mx + mw * 0.25, my + mh * 0.18
    else:
        ekor_x = ekor_y = None
    if cfg.get("balon"):
        bb = bungkus(token(cfg["balon"]), fs, 30, 360)
        if len(bb) > 3:
            PERINGATAN.append("teks balon lebih dari 3 baris: pendekkan")
        bw = lebar_terlebar(bb, fs, 30) + 56
        bh = len(bb) * 40 + 38
        if ekor_x is not None:
            bx = max(M, ekor_x - bw - 10)
            by = max(ay, ekor_y - bh - 30)
            ek = f'M{bx + bw - 60:.0f},{by + bh - 2:.0f} L{ekor_x:.0f},{ekor_y:.0f} L{bx + bw - 26:.0f},{by + bh - 2:.0f} Z'
        else:
            bx, by = M, ay + 10
            ek = f'M{bx + 50:.0f},{by + bh - 2:.0f} L{bx + 60:.0f},{by + bh + 34:.0f} L{bx + 90:.0f},{by + bh - 2:.0f} Z'
        depan.append(f'<g filter="url(#bayang)"><rect x="{bx:.0f}" y="{by:.0f}" width="{bw:.0f}" height="{bh:.0f}" rx="26" '
                     f'fill="#ffffff"/><path d="{ek}" fill="#ffffff"/></g>')
        depan.append(teks_svg(bb, bx + 28, by + 50, 30, 40, fam, 600, W["gelap"], gelap(W["aksen"], 0.35)))
    # sparkle
    kilau = [(0.12, 0.25, 14), (0.18, 0.82, 10)] + ([] if cfg.get("maskot") else [(0.86, 0.5, 18)])
    for sx, sy, r in kilau:
        px, py = ax + aw * sx, ay + ah * sy
        depan.append(f'<path d="M{px:.0f},{py - r:.0f} Q{px:.0f},{py:.0f} {px + r:.0f},{py:.0f} Q{px:.0f},{py:.0f} '
                     f'{px:.0f},{py + r:.0f} Q{px:.0f},{py:.0f} {px - r:.0f},{py:.0f} Q{px:.0f},{py:.0f} {px:.0f},{py - r:.0f} Z" '
                     f'fill="{W["aksen"]}" opacity="0.85"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{LW}" height="{LH}" viewBox="0 0 {LW} {LH}">\n'
            f'<defs>{"".join(defs)}</defs>\n' + "\n".join(latar + isi + depan) + "\n</svg>\n"), (LW, LH)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    dasar = os.path.dirname(sys.argv[1])
    svg, (w, h) = rakit(cfg, dasar)
    out = cfg.get("keluaran") or os.path.join(dasar, "poster.svg")
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    png = os.path.splitext(out)[0] + ".png"
    print(f"OK: {out} ({w}x{h})")
    print(f"Lanjut: rsvg-convert -w {w} -h {h} -o {png} {out}")
    for p in PERINGATAN:
        print("PERINGATAN:", p)
    sys.exit(2 if any(p.isupper() or p.startswith("JUDUL") for p in PERINGATAN) else 0)


if __name__ == "__main__":
    main()
