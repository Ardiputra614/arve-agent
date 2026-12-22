"""Skill tambahan di folder skills/ repo ini (dipasang pengguna dengan `arve skill add …/skills/<nama>`)."""
import importlib.util
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import unittest.mock
import xml.etree.ElementTree as ET

os.environ.setdefault("ARVE_UPDATE_CHECK", "0")
if "arve_agent" not in sys.modules:             # dijalankan sendiri: jangan sentuh ~/.arve asli
    os.environ["HOME"] = tempfile.mkdtemp(prefix="arve-skill-test-")
    sys.argv = ["arve_agent.py"]
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import arve_agent as A  # noqa: E402
from arve import skill_search as S  # noqa: E402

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


def arsip(files):
    """Arsip .tar.gz seperti dari codeload.github.com (satu folder teratas)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for path, data in files.items():
            m = tarfile.TarInfo("repo-HEAD/" + path)
            m.size = len(data)
            t.addfile(m, io.BytesIO(data))
    return io.BytesIO(buf.getvalue())


def skill_md(name, desc):
    return f"---\nname: {name}\ndescription: {desc}\n---\nisi".encode()


class SkillSearch(unittest.TestCase):
    """Pencari skill: katalog dari arsip repo, tanpa AI, dan yang dipasang harus sama dengan yang dilihat."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="skill-cari-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.files = {"SKILL.md": skill_md("Faktur PDF", "Create invoices"), "scripts/buat.py": b"print(1)"}
        self.repos, self.asked = {}, []
        for obj, k, v in ((A, "HOME", self.tmp), (A, "_gh_list", self.gh_list), (A, "_gh_get", lambda u, raw=False: self.files[u]),
                          (A, "audit_log", lambda *a, **k: self.asked.append(a)), (S, "REPOS", ("o/satu", "o/dua")),
                          (S, "fetch_repo", self.fetch),
                          (S, "_state", {"file": None, "repos": {}, "updated": 0, "tried": 0, "error": ""})):
            self.addCleanup(setattr, obj, k, getattr(obj, k))
            setattr(obj, k, v)

    def gh_list(self, owner, repo, ref, path):
        if path.endswith("scripts"):
            return [{"name": "buat.py", "path": f"{path}/buat.py", "type": "file", "size": 8, "download_url": "scripts/buat.py"}]
        if path.endswith(".md"):
            return {"type": "file"}
        return [{"name": "SKILL.md", "path": f"{path}/SKILL.md", "type": "file", "size": 50, "download_url": "SKILL.md"},
                {"name": "scripts", "path": f"{path}/scripts", "type": "dir"}]

    def fetch(self, repo, ref="HEAD", prefix=""):
        if repo not in self.repos:
            raise OSError("tidak terjangkau")
        return S.read_archive(arsip(self.repos[repo]), repo, prefix)

    def test_deskripsi_yaml_berlipat(self):
        meta, body = S.frontmatter("---\nname: x\ndescription: >-\n  baris satu\n  baris: dua\nmetadata:\n  name: lain\n---\nisi")
        self.assertEqual((meta["name"], meta["description"], body), ("x", "baris satu baris: dua", "isi"))
        self.assertEqual(S.frontmatter("tanpa meta"), ({}, "tanpa meta"))

    def test_arsip_dibaca_dan_dibatasi(self):
        banyak = {f"besar/{i}.txt": b"x" for i in range(61)}
        got = S.read_archive(arsip({"skills/a/SKILL.md": skill_md("a", "satu"), "salinan/lagi/a/SKILL.md": skill_md("a", "satu"),
                                    "skills/a/x.py": b"1", "besar/SKILL.md": skill_md("besar", "b"), **banyak,
                                    "kosong/SKILL.md": b"tanpa deskripsi"}), "o/r")
        self.assertEqual(got, [{"name": "a", "description": "satu", "source": "o/r/skills/a", "files": 2}])
        self.assertEqual(S.read_archive(arsip({"SKILL.md": skill_md("r", "akar")}), "o/r")[0]["source"], "o/r")
        with unittest.mock.patch.object(S, "MAX_UNPACKED", 10), self.assertRaises(ValueError):
            S.read_archive(arsip({"a/SKILL.md": skill_md("a", "satu")}), "o/r")

    def test_cari_dan_katalog_tersimpan(self):
        self.repos = {"o/satu": {"s/invoice-maker/SKILL.md": skill_md("invoice-maker", "Create an invoice"),
                                 "s/seo/SKILL.md": skill_md("seo-audit", "Audit a website")}}
        code, r = A.skill_search("buatkan faktur")                  # kata Indonesia, padanan Inggris
        self.assertEqual((code, [x["name"] for x in r["items"]]), (200, ["invoice-maker"]))
        self.assertEqual((r["catalog"]["repos"], r["catalog"]["building"]), (1, False))
        self.assertIn("o/dua", r["catalog"]["error"])               # satu repo gagal tidak menggagalkan yang lain
        self.assertEqual(A.skill_search("zzz")[1]["items"], [])
        self.repos = {}
        S._state["file"] = None                                     # seperti server dinyalakan ulang
        self.assertEqual(A.skill_search("seo")[1]["items"][0]["source"], "o/satu/s/seo")
        self.assertIn("/skills add o/satu/s/seo", A.skill_command("cari seo"))

    def test_katalog_tidak_terjangkau(self):
        self.assertEqual(A.skill_search("seo")[0], 424)

    def test_alamat_repo_langsung(self):
        self.repos = {"x/y": {"k/a/SKILL.md": skill_md("a", "satu"), "b/SKILL.md": skill_md("b", "dua")}}
        self.assertEqual([s["name"] for s in A.skill_search("x/y")[1]["items"]], ["b", "a"])
        r = A.skill_search("https://github.com/x/y/tree/dev/k")[1]["items"]
        self.assertEqual([s["source"] for s in r], ["https://github.com/x/y/tree/dev/k/a"])

    def test_pratinjau_lalu_pasang(self):
        code, p = A.skill_preview("o/r/s/faktur")
        self.assertEqual((code, p["name"], p["source"]), (200, "faktur-pdf", "https://github.com/o/r/s/faktur"))
        self.assertEqual(p["web_url"], "https://github.com/o/r/tree/HEAD/s/faktur")
        self.assertEqual([f["path"] for f in p["files"] if f["script"]], ["scripts/buat.py"])
        self.assertEqual(len(p["warnings"]), 1)
        self.assertFalse((self.tmp / "skills").exists())             # melihat tidak memasang apa pun
        self.assertEqual(A.skill_add("o/r/s/faktur", "")[0], 400)
        code, r = A.skill_add("o/r/s/faktur", p["digest"], "tes")
        self.assertEqual(code, 200, r)
        d = self.tmp / "skills" / "faktur-pdf"
        self.assertEqual((d / "scripts" / "buat.py").stat().st_mode & 0o111, 0)
        self.assertEqual(self.asked[0][:3], ("skill.install", "faktur-pdf", "tes"))
        self.assertTrue(next(x for x in A.skill_list() if x["name"] == "faktur-pdf")["updatable"])
        self.assertEqual(A.skill_add("o/r/s/faktur", p["digest"])[0], 409)      # tidak menimpa
        self.assertEqual([x.name for x in (self.tmp / "skills").iterdir()], ["faktur-pdf"])

    def test_isi_berubah_setelah_dilihat_ditolak(self):
        digest = A.skill_preview("o/r/s/faktur")[1]["digest"]
        self.files["scripts/buat.py"] = b"print(2)"
        self.assertEqual(A.skill_add("o/r/s/faktur", digest)[0], 409)
        self.assertFalse((self.tmp / "skills").exists())

    def test_karakter_tersembunyi_dan_file_biasa(self):
        self.files["SKILL.md"] = skill_md("x", "y") + "\u200b".encode()
        self.assertTrue(any("tak terlihat" in w for w in A.skill_preview("o/r/x")[1]["warnings"]))
        self.assertEqual(A.skill_preview("o/r/README.md")[0], 424)

    def test_tidak_ada_tool_agent(self):
        self.assertFalse([t for t in A.TOOLS if "skill" in t and t not in ("load_skill", "save_skill")])


if __name__ == "__main__":
    unittest.main()
