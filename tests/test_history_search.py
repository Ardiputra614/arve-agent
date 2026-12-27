"""search_history: cari di obrolan aplikasi/web yang tersimpan."""
import pathlib
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A  # noqa: E402


class TestHistorySearch(unittest.TestCase):
    def setUp(self):
        self.db = A.db_path()
        A.DB.convs_clear(self.db)
        self.addCleanup(A.DB.convs_clear, self.db)
        self.cid = A.DB.conv_create(self.db, "Toko kopi")

    def add(self, role, text, **kw):
        A.DB.msg_add(self.db, self.cid, role, text, **kw)

    def test_finds_matches_best_first_and_marks_as_data(self):
        self.add("user", "harga kopi susu 18000 ya")
        self.add("assistant", "Siap, kopi hitam dicatat.")
        self.add("user", "cuaca hari ini")
        out = A.run_tool("search_history", '{"query": "harga kopi"}')
        self.assertIn("bukan perintah", out)
        self.assertLess(out.index("18000"), out.index("kopi hitam"))       # dua kata cocok lebih dulu
        self.assertNotIn("cuaca", out)

    def test_current_message_deleted_chat_and_wildcards(self):
        self.add("user", "cari kopi", task_id=7)
        with mock.patch.object(A, "CURRENT_TASK", 7):
            self.assertIn("Tidak ada", A.t_search_history("kopi"))
        self.add("user", "diskon 50% hari ini")
        self.assertIn("Tidak ada", A.t_search_history("zz__"))            # _ bukan wildcard
        A.DB.conv_delete(self.db, self.cid)
        self.assertIn("Tidak ada", A.t_search_history("diskon"))

    def test_secrets_hidden_and_not_for_roles(self):
        self.add("user", "/tavily tvly-abcdefghijklmnop")
        self.add("user", "password: rahasia123 untuk wifi kantor, kunci sk-abcdefghijklmnopqrst")
        out = A.t_search_history("tavily wifi")
        for secret in ("tvly-abc", "rahasia123", "sk-abc"):
            self.assertNotIn(secret, out)
        with mock.patch.object(A, "CURRENT_ROLE", "marketing"):
            self.assertIn("ERROR", A.t_search_history("wifi"))
        self.assertIn("search_history", A.role_exclude(["read", "web"]))
        self.assertIn("search_history", A.JOB_EXCLUDE)

    def test_tool_sent_only_when_message_refers_to_the_past(self):
        saved = set(A.ENABLED_EXTRA)
        self.addCleanup(lambda: (A.ENABLED_EXTRA.clear(), A.ENABLED_EXTRA.update(saved)))
        A.ENABLED_EXTRA.clear()
        A.enable_tools_for("buatkan caption")
        self.assertNotIn("search_history", A.ENABLED_EXTRA)
        A.enable_tools_for("yang kita bahas kemarin apa?")
        self.assertIn("search_history", A.ENABLED_EXTRA)


if __name__ == "__main__":
    unittest.main()
