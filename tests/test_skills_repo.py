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


class SkillUpdate(unittest.TestCase):
    """Tombol Perbarui di aplikasi: hanya skill terpasang dengan sumber GitHub yang diketahui."""

    def setUp(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="skill-update-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        self.skills = tmp / "skills"
        self.upstream = {"SKILL.md": b"---\nname: poster-sosmed\ndescription: versi baru\n---\nbaru"}
        self.asked = []
        for k, v in (("HOME", tmp), ("_gh_list", self.gh_list), ("_gh_get", self.gh_get)):
            self.addCleanup(setattr, A, k, getattr(A, k))
            setattr(A, k, v)

    def gh_list(self, owner, repo, ref, path):
        self.asked.append((owner, repo, ref, path))
        return [{"name": n, "path": f"{path}/{n}", "type": "file", "size": len(b), "download_url": n}
                for n, b in self.upstream.items()]

    def gh_get(self, url, raw=False):
        return self.upstream[url]

    def pasang(self, name, source=None):
        d = self.skills / name
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: lama\n---\nlama")
        if source:
            (d / ".source").write_text(source)
        return d

    def test_skill_bawaan_repo_tanpa_source(self):
        d = self.pasang("poster-sosmed")
        (self.skills / ".dari-repo").write_text("poster-sosmed\n")
        self.assertTrue(next(x for x in A.skill_list() if x["name"] == "poster-sosmed")["updatable"])
        code, obj = A.skill_update("poster-sosmed")
        self.assertEqual(code, 200, obj)
        self.assertIn("versi baru", (d / "SKILL.md").read_text())
        self.assertEqual(self.asked[0], ("Ardiputra614", "arve-agent", "main", "skills/poster-sosmed"))
        self.assertEqual((d / ".source").read_text(),
                         "https://github.com/Ardiputra614/arve-agent/tree/main/skills/poster-sosmed")

    def test_perintah_update_dengan_nama(self):
        self.pasang("poster-sosmed")
        (self.skills / ".dari-repo").write_text("poster-sosmed\n")
        self.assertIn("terpasang", A.skill_command("update poster-sosmed"))

    def test_ditolak_bila_tidak_dikenal(self):
        self.pasang("buatanku")
        self.pasang("aneh", "/etc/passwd")
        for name, want in (("tidak-ada", 404), ("../x", 404), ("o/r", 404), ("buatanku", 409), ("aneh", 409)):
            self.assertEqual(A.skill_update(name)[0], want, name)
        self.assertFalse(self.asked)                                # GitHub tidak pernah dihubungi

    def test_sumber_berganti_nama_tidak_menulis_apa_pun(self):
        d = self.pasang("lain", "https://github.com/o/r/skills/lain")
        code, obj = A.skill_update("lain")
        self.assertEqual(code, 424, obj)
        self.assertIn("lama", (d / "SKILL.md").read_text())
        self.assertFalse((self.skills / "poster-sosmed").exists())


if __name__ == "__main__":
    unittest.main()
