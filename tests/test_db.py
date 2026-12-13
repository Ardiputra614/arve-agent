"""Penyimpanan SQLite (arve/db.py) dan perpindahan data JSON versi lama."""
import json
import os
import pathlib
import sqlite3
import stat
import sys
import tarfile
import tempfile
import threading
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from arve import db as DB  # noqa: E402


class TestDB(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix="arve-db-"))
        self.f = self.dir / "arve.db"

    def test_schema_and_permissions(self):
        self.assertEqual(DB.version(self.f), len(DB.MIGRATIONS))
        self.assertEqual(stat.S_IMODE(self.f.stat().st_mode), 0o600)
        with sqlite3.connect(self.f) as con:
            self.assertEqual(con.execute("PRAGMA journal_mode").fetchone()[0], "wal")

    def test_newer_schema_refused(self):
        DB.version(self.f)
        with sqlite3.connect(self.f) as con:
            con.execute("PRAGMA user_version = 999")
        with self.assertRaises(RuntimeError):
            DB.connect(self.f)

    def test_tasks(self):
        tid = DB.task_add(self.f, "Judul", "ceo", "todo", "rinci", "pemilik", "kemarin")
        t = DB.task_update(self.f, tid, "sekarang", status="doing", note="mulai")
        self.assertEqual((t["status"], t["notes"], t["updated"]), ("running", ["mulai"], "sekarang"))
        for i in range(12):
            DB.task_update(self.f, tid, "x", note=str(i))
        self.assertEqual(len(DB.task_get(self.f, tid)["notes"]), 10)
        self.assertIsNone(DB.task_update(self.f, 999, "x", status="done"))
        self.assertTrue(DB.task_delete(self.f, tid))
        self.assertEqual(DB.tasks(self.f), [])

    def test_approval_claim_once(self):
        aid = DB.approval_add(self.f, role="r", tool="t", args={"a": 1}, status="pending", ts=time.time())
        self.assertEqual(DB.approval_get(self.f, aid)["args"], {"a": 1})
        wins = []
        def claim():
            wins.append(DB.approval_set(self.f, aid, only_if_status="pending", status="running"))
        th = [threading.Thread(target=claim) for _ in range(8)]
        [x.start() for x in th]
        [x.join() for x in th]
        self.assertEqual(wins.count(True), 1)

    def test_usage(self):
        DB.usage_add(self.f, "2026-12-01", 100, 20, 5, "openrouter", "m1")
        DB.usage_add(self.f, "2026-12-01", 10, 2)
        DB.usage_add(self.f, "2026-12-02", 1, 1)
        u = DB.usage_by_day(self.f)
        self.assertEqual(u["2026-12-01"], {"in": 110, "out": 22, "cached": 5, "calls": 2})
        self.assertEqual(list(DB.usage_by_day(self.f, "2026-12-02")), ["2026-12-02"])

    def test_import_json_once(self):
        board = [{"id": 7, "title": "lama", "owner": "ceo", "status": "review", "detail": "", "notes": ["n"],
                  "by": "pemilik", "updated": "x"}]
        aps = [{"id": 3, "role": "r", "tool": "t", "args": {"k": "v"}, "status": "approved", "ts": 1.0, "result": "ok"}]
        usage = {"2026-11-30": {"in": 5, "out": 6, "cached": 1, "calls": 2}}
        self.assertEqual(DB.import_json(self.f, board, aps, usage), ["board", "approvals", "usage"])
        self.assertEqual(DB.import_json(self.f, board, aps, usage), [])         # tidak terulang
        self.assertEqual(DB.tasks(self.f)[0]["id"], 7)
        self.assertEqual(DB.task_add(self.f, "baru", "ceo", "todo", "", "", ""), 8)   # id lanjut
        self.assertEqual(DB.approval_get(self.f, 3)["result"], "ok")
        self.assertEqual(DB.usage_by_day(self.f)["2026-11-30"]["calls"], 2)

    def test_snapshot(self):
        DB.task_add(self.f, "a", "ceo", "todo", "", "", "")
        dst = self.dir / "copy.db"
        DB.snapshot(self.f, dst)
        self.assertEqual(DB.tasks(dst)[0]["title"], "a")


class TestLifecycle(unittest.TestCase):
    def setUp(self):
        self.f = pathlib.Path(tempfile.mkdtemp(prefix="arve-db-")) / "arve.db"

    def test_transitions_and_events(self):
        tid = DB.task_add(self.f, "x", "ceo", "todo", "", "pemilik", "")
        self.assertEqual(DB.task_get(self.f, tid)["status"], "pending")          # nama lama diterima
        with self.assertRaises(DB.TransitionError):
            DB.task_update(self.f, tid, "", status="completed")                  # tidak boleh lompat
        with self.assertRaises(DB.TransitionError):
            DB.task_update(self.f, tid, "", status="ngawur")
        t = DB.task_update(self.f, tid, "", status="doing", actor="ceo")
        self.assertEqual(t["status"], "running")
        self.assertTrue(t["started_ts"])
        t = DB.task_update(self.f, tid, "", status="done", note="beres", result="hasil")
        self.assertEqual((t["status"], t["result"]), ("completed", "hasil"))
        self.assertTrue(t["finished_ts"])
        t = DB.task_update(self.f, tid, "", status="pending")                     # dibuka lagi
        self.assertIsNone(t["finished_ts"])
        ev = DB.task_events(self.f, tid)
        self.assertEqual([e["kind"] for e in ev],
                         ["task.created", "task.status", "task.status", "task.note", "task.status"])
        self.assertEqual(ev[1]["data"], {"from": "pending", "to": "running"})
        self.assertEqual(ev[1]["actor"], "ceo")
        self.assertEqual(len(DB.task_events(self.f, tid, after_id=ev[2]["id"])), 2)
        DB.task_update(self.f, tid, "", status="failed", force=True)              # pemilik boleh paksa
        DB.task_delete(self.f, tid)
        self.assertEqual(DB.task_events(self.f, tid), [])                         # ikut terhapus

    def test_upgrade_from_v1(self):
        con = sqlite3.connect(self.f)
        for stmt in DB.MIGRATIONS[0].split(";"):
            if stmt.strip():
                con.execute(stmt)
        con.execute("PRAGMA user_version = 1")
        for i, st in enumerate(("todo", "doing", "review", "done", "blocked"), 1):
            con.execute("INSERT INTO tasks(id, title, owner, status, created_ts, updated_ts) VALUES(?,?,?,?,0,0)",
                        (i, "t", "ceo", st))
        con.commit()
        con.close()
        self.assertEqual([t["status"] for t in DB.tasks(self.f)],
                         ["pending", "running", "review", "completed", "approval_required"])
        self.assertEqual(DB.version(self.f), len(DB.MIGRATIONS))
        snap = f"{self.f}.sebelum-v{len(DB.MIGRATIONS)}"                       # salinan sebelum naik skema
        self.assertEqual(oct(os.stat(snap).st_mode & 0o777), "0o600")
        with sqlite3.connect(snap) as old:
            self.assertEqual(old.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(old.execute("SELECT status FROM tasks WHERE id = 1").fetchone()[0], "todo")

    def test_audit(self):
        DB.audit(self.f, "env", "OPENROUTER_API_KEY", "panel:127.0.0.1", fields=["key", "value"])
        DB.audit(self.f, "restart", actor="panel")
        a = DB.audit_list(self.f)
        self.assertEqual([x["action"] for x in a], ["restart", "env"])
        self.assertEqual(a[1]["detail"], {"fields": ["key", "value"]})
        self.assertEqual(len(DB.audit_list(self.f, before_id=a[0]["id"])), 1)


class TestAgentStorage(unittest.TestCase):
    """Data JSON versi ≤1.16 dipindah sekali saat pertama dipakai; file aslinya disimpan."""
    def test_migration_from_json(self):
        home = pathlib.Path(tempfile.mkdtemp(prefix="arve-home-"))
        arve = home / ".arve"
        (arve / "company").mkdir(parents=True)
        (arve / "company" / "board.json").write_text(json.dumps(
            [{"id": 2, "title": "T lama", "owner": "ceo", "status": "todo", "detail": "", "notes": [],
              "by": "pemilik", "updated": "x"}]))
        (arve / "usage.json").write_text(json.dumps({"2026-12-01": {"in": 1, "out": 2, "cached": 0, "calls": 1}}))
        code = ("import arve_agent as A; print(A.t_task_list()); A.t_task_add('baru', 'ceo'); "
                "print(A.DB.usage_by_day(A.db_path()))")
        env = {k: v for k, v in os.environ.items() if not k.startswith("ARVE_")}
        env.update(HOME=str(home), PYTHONPATH=str(ROOT))
        import subprocess
        r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, cwd=str(home))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("T2 [ceo] T lama", r.stdout)
        self.assertIn("2026-12-01", r.stdout)
        self.assertFalse((arve / "company" / "board.json").exists())
        self.assertTrue((arve / "company" / "board.json.dipindah").exists())
        self.assertTrue((arve / "usage.json.dipindah").exists())
        self.assertEqual([t["id"] for t in DB.tasks(arve / "arve.db")], [2, 3])


if __name__ == "__main__":
    unittest.main()
