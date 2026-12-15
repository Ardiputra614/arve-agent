"""Skill tambahan di folder skills/ repo ini (dipasang pengguna dengan `arve skill add …/skills/<nama>`)."""
import os
import pathlib
import re
import sys
import tempfile
import unittest

os.environ.setdefault("ARVE_UPDATE_CHECK", "0")
if "arve_agent" not in sys.modules:             # dijalankan sendiri: jangan sentuh ~/.arve asli
    os.environ["HOME"] = tempfile.mkdtemp(prefix="arve-skill-test-")
    sys.argv = ["arve_agent.py"]
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import arve_agent as A  # noqa: E402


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

    def test_poster_template(self):
        body = A._parse_skill(ROOT / "skills" / "poster-sosmed" / "SKILL.md")[2]
        html = re.search(r"```html\n(.*?)```", body, re.S).group(1)
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertNotRegex(html, r"(src|href)=[\"']?https?://")        # render di sandbox tanpa jaringan
        self.assertNotIn("url(http", html)
        for tool in ("generate_image", "view_image", "send_to_user"):  # load_skill menyalakan tool cadangan ini
            self.assertIn(tool, body)


if __name__ == "__main__":
    unittest.main()
