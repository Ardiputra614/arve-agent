"""Skill tambahan di folder skills/ repo ini (dipasang pengguna dengan `arve skill add …/skills/<nama>`)."""
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

os.environ.setdefault("ARVE_UPDATE_CHECK", "0")
if "arve_agent" not in sys.modules:             # dijalankan sendiri: jangan sentuh ~/.arve asli
    os.environ["HOME"] = tempfile.mkdtemp(prefix="arve-skill-test-")
    sys.argv = ["arve_agent.py"]
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import arve_agent as A  # noqa: E402

POSTER = ROOT / "skills" / "poster-sosmed"


def perakit():
    spec = importlib.util.spec_from_file_location("buat_poster", POSTER / "buat_poster.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class RepoSkills(unittest.TestCase):
    def test_frontmatter_valid(self):
        files = sorted((ROOT / "skills").glob("*/SKILL.md"))
        self.assertTrue(files)
        for f in files:
            name, desc, body = A._parse_skill(f)
            self.assertEqual(name, f.parent.name)                       # sama dengan nama folder (syarat skill_install)
            self.assertRegex(name, r"^[a-z0-9][a-z0-9-]{0,63}$")
            self.assertTrue(20 <= len(desc) <= 400, f"{name}: description")
            self.assertTrue(body.strip())
            self.assertLessEqual(len(body), A.MAX_OUT, f"{name}: load_skill memotong isi")

    def test_poster_skill_body(self):
        body = A._parse_skill(POSTER / "SKILL.md")[2]
        for tool in ("generate_image", "view_image", "send_to_user"):  # load_skill menyalakan tool cadangan ini
            self.assertIn(tool, body)
        url = "https://raw.githubusercontent.com/Ardiputra614/arve-agent/main/skills/poster-sosmed/buat_poster.py"
        self.assertIn(url, body)                                       # agent mengunduh perakit dari path ini

    def test_poster_generator(self):
        mod = perakit()
        tmp = tempfile.mkdtemp(prefix="poster-")
        self.addCleanup(shutil.rmtree, tmp, True)
        for uk, (w, h) in (("feed", (1080, 1350)), ("story", (1080, 1920)), ("persegi", (1080, 1080))):
            for ad in mod.ADEGAN:
                cfg = {"ukuran": uk, "brand": "ARVEPoS", "pill": "Segera hadir", "judul": "Stok sering nggak *cocok?*",
                       "sub": "Cek stok otomatis.", "poin": ["Satu", "Dua"], "adegan": ad, "balon": "Halo!",
                       "cta": "Ikuti @arvepos"}
                svg, ukuran = mod.rakit(cfg, tmp)
                self.assertEqual(ukuran, (w, h))
                root = ET.fromstring(svg)                               # SVG valid
                self.assertEqual((root.get("width"), root.get("height")), (str(w), str(h)))
                self.assertNotIn("http://", svg.replace("http://www.w3.org/2000/svg", ""))
                self.assertNotIn("https://", svg)                       # tanpa sumber luar
                self.assertIn("cocok?", svg)

    def test_poster_tata_letak(self):
        mod = perakit()
        tmp = tempfile.mkdtemp(prefix="poster-")
        self.addCleanup(shutil.rmtree, tmp, True)
        umum = {"brand": "ARVEPoS", "pill": "Tips", "judul": "Stok *aman* tiap hari", "sub": "Cek stok otomatis.",
                "cta": "Ikuti @arvepos"}
        khusus = {"klasik": {"adegan": "grafik"},
                  "promo": {"angka": "50%", "angka_label": "Diskon", "coret": "Rp198rb", "cta": "Daftar sekarang"},
                  "kutipan": {"kutipan": "Tutup toko kini *5 menit*, kas selalu cocok.", "nama": "Bu Rina",
                              "peran": "Pemilik warung", "bintang": 4},
                  "langkah": {"poin": [{"judul": "Catat", "teks": "Scan barcode."}, "Jual lewat kasir", {"judul": "Cek"}]},
                  "statistik": {"statistik": [{"angka": "3x", "teks": "lebih cepat"}, {"angka": "0", "teks": "selisih kas"}]},
                  "belah": {"adegan": "kasir"},
                  "minimal": {}}
        self.assertEqual(set(khusus), set(mod.TATA))
        for tata, extra in khusus.items():
            for uk in mod.UKURAN:
                mod.PERINGATAN.clear()
                svg, _ = mod.rakit(dict(umum, tata=tata, ukuran=uk, **extra), tmp)
                ET.fromstring(svg)
                self.assertNotIn("https://", svg)
                self.assertFalse([p for p in mod.PERINGATAN if p.split(":")[0].isupper()], (tata, uk, mod.PERINGATAN))
        with self.assertRaises(SystemExit) as e:
            mod.rakit({"tata": "kutipan", "judul": "Halo"}, tmp)
        self.assertIn("kutipan", str(e.exception))
        with self.assertRaises(SystemExit):
            mod.rakit({"tata": "tidak-ada", "judul": "Halo"}, tmp)
        self.assertIn(">,", mod.teks_svg([[("beres", True), (",", False)]], 0, 0, 10, 10, "x", 800, "#fff", "#000"))

    def test_poster_cli_and_render(self):
        tmp = tempfile.mkdtemp(prefix="poster-")
        self.addCleanup(shutil.rmtree, tmp, True)
        cfg = os.path.join(tmp, "poster.json")
        with open(cfg, "w") as f:
            json.dump({"judul": "Kasir cepat, antrean *beres*", "adegan": "kasir", "cta": "Ikuti @arvepos"}, f)
        r = subprocess.run([sys.executable, str(POSTER / "buat_poster.py"), cfg], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("rsvg-convert -w 1080 -h 1350", r.stdout)
        self.assertIn("tata=klasik", r.stdout)                         # SKILL.md memakai ini untuk mengenali perakit lama
        svg = os.path.join(tmp, "poster.svg")
        self.assertTrue(os.path.exists(svg))
        if shutil.which("rsvg-convert"):
            png = os.path.join(tmp, "poster.png")
            subprocess.run(["rsvg-convert", "-w", "1080", "-h", "1350", "-o", png, svg], check=True)
            with open(png, "rb") as f:
                self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()
