"""Video promo: aturan spec (tanpa dependency), tool, pengambilan aset, dan render (bila Pillow/numpy/ffmpeg ada)."""
import importlib.util
import io
import json
import os
import pathlib
import random
import shutil
import sys
import tempfile
import unittest

os.environ.setdefault("ARVE_UPDATE_CHECK", "0")
if "arve_agent" not in sys.modules:             # dijalankan sendiri: jangan sentuh ~/.arve asli
    os.environ["HOME"] = tempfile.mkdtemp(prefix="arve-video-test-")
    sys.argv = ["arve_agent.py"]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import arve_agent as A  # noqa: E402
from arve import video as V  # noqa: E402

BISA_RENDER = bool(importlib.util.find_spec("PIL") and importlib.util.find_spec("numpy") and shutil.which("ffmpeg"))


def spec(**extra):
    s = {"merek": "arvemart.com", "layanan": ["Top up game", "Pulsa"], "pembuka": ["MAU PUSH RANK?", "ISI DIAMOND"],
         "isi": [["PILIH NOMINAL", "BAYAR QRIS"], ["PULSA DATA PLN"]], "ajakan": "Coba sekarang"}
    s.update(extra)
    return s


class Aturan(unittest.TestCase):
    def test_spec_benar_lolos_setelah_diacak(self):
        s = V.acak(spec(), rng=random.Random(1))
        self.assertEqual(V.periksa(s), [])
        self.assertEqual(V.durasi(s), 12)
        self.assertTrue(all(s[k] in v for k, v in V.PILIHAN.items()))

    def test_pelanggaran(self):
        for ubah, kata in (({"pembuka": ["SATU DUA TIGA EMPAT LIMA"]}, "lebih dari 4 kata"),
                           ({"pembuka": ["A", "B", "C"]}, "1 atau 2 baris"),
                           ({"isi": [["SATU"]]}, "2 atau 3 adegan"),
                           ({"ajakan": ""}, "ajakan"),
                           ({"merek": "bukan situs"}, "merek"),
                           ({"layanan": []}, "gambar"),
                           ({"tema": "pelangi"}, "tema"),
                           ({"pembuka": ["DISKON BESAR"]}, "tidak boleh"),
                           ({"pembuka": ["MULAI RP 5000"]}, "tidak boleh"),
                           ({"pembuka": ["HEMAT 50%"]}, "tidak boleh"),
                           ({"ajakan": "Gratis ongkir"}, "tidak boleh"),
                           ({"pembuka": ["BUKA 24 JAM"]}, "tidak ada di teks situs")):
            self.assertIn(kata, " | ".join(V.periksa(spec(**ubah))), ubah)
        self.assertEqual(V.periksa(spec(pembuka=["BUKA 24 JAM"]), fakta="Layanan buka 24   jam setiap hari"), [])

    def test_tidak_sama_dengan_video_terakhir(self):
        a = V.acak(spec(), rng=random.Random(2))
        riwayat = [V.catatan(a)]
        galat = " | ".join(V.periksa(a, riwayat))
        self.assertIn("tampilan sama", galat)
        self.assertIn("naskah sama", galat)
        b = V.acak(spec(pembuka=["GAS MABAR"]), riwayat, random.Random(2))
        self.assertEqual(V.periksa(b, riwayat), [])
        self.assertNotEqual(b["tema"], a["tema"])


class Tool(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="video-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.sent = []
        ubah = {"ROOT": self.tmp, "_confirm": lambda what: True, "full_access": lambda: False,
                "allowed_roots": lambda: [self.tmp], "DENY_ROOTS": [],
                "_deliver_file": lambda f, c="": self.sent.append(f) or True}
        for k, v in ubah.items():
            self.addCleanup(setattr, A, k, getattr(A, k))
            setattr(A, k, v)

    def test_terdaftar_hemat_token(self):
        self.assertIn("video_promo", A.TOOLS)
        self.assertIn("video_promo", A.DEFERRED_TOOLS)
        self.assertIn("video_promo", A.TOOL_GROUPS["image"])

    def test_spec_ditolak_tidak_menulis_apa_pun(self):
        self.assertIn("bukan JSON", A.t_video_promo("buat", "{"))
        out = A.t_video_promo("buat", json.dumps(spec(pembuka=["DISKON BESAR"])))
        self.assertIn("DITOLAK", out)
        self.assertEqual(list(self.tmp.iterdir()), [])
        self.assertIn("GAGAL", A.t_video_promo("buat", json.dumps(spec(gambar=["/etc/hostname"]))))
        self.assertIn("GAGAL", A.t_video_promo("ambil"))

    def test_ambil_aset(self):
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 5000
        halaman = (b'<html><head><meta property="og:image" content="/a.png"></head><body><h1>Top up game</h1>'
                   b'<img src="/logo.png" alt="Logo"><img src="https://cdn.contoh.com/b.png"><img src="/bukan.txt">'
                   b'<script>abaikan()</script></body></html>')

        class Jawaban(io.BytesIO):
            headers = type("H", (), {"get_content_charset": lambda self: "utf-8"})()
            def geturl(self):
                return "https://toko.contoh.com/"

        diambil = []
        ubah = {"fetch_allowed": lambda u: True, "_check_public": lambda u: None,
                "_SAFE_OPENER": type("O", (), {"open": lambda self, req, timeout=0: Jawaban(halaman)})(),
                "_fetch_image": lambda ref, base="": diambil.append(ref) or (b"teks" if ref.endswith(".txt") else png)}
        for k, v in ubah.items():
            self.addCleanup(setattr, A, k, getattr(A, k))
            setattr(A, k, v)
        out = A.t_video_promo("ambil", url="toko.contoh.com")
        self.assertIn("OK", out)
        names = sorted(p.name for p in (self.tmp / "video" / "aset" / "toko.contoh.com").iterdir())
        self.assertEqual(names, ["fakta.txt", "gambar-01.png", "gambar-03.png", "logo-02.png"])
        self.assertIn("Top up game", out)
        self.assertNotIn("abaikan", out)
        self.assertIn("https://toko.contoh.com/logo.png", diambil)

    @unittest.skipUnless(BISA_RENDER, "butuh Pillow, numpy, ffmpeg")
    def test_render_dan_riwayat(self):
        out = A.t_video_promo("buat", json.dumps(spec(tema="mint", judul="pita", partikel="petir", hp="solo",
                                                      kartu="geser", transisi="sapu")))
        self.assertIn("OK: video/promo-", out)
        self.assertEqual(len(self.sent), 1)
        self.assertGreater(self.sent[0].stat().st_size, 100_000)
        self.assertEqual(len(json.loads((self.tmp / "video" / "riwayat.json").read_text())), 1)
        self.assertIn("DITOLAK", A.t_video_promo("buat", json.dumps(spec())))


if __name__ == "__main__":
    unittest.main()
