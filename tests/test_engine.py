"""Kendali mesin agent: emergency stop dan batas token bulanan."""
import json
import os
import pathlib
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, Mock, chat_reply  # noqa: E402


class TestEmergencyStop(unittest.TestCase):
    def tearDown(self):
        A.emergency_set(False, "tes")
        A.STOP.clear()

    def test_blocks_model_tools_jobs_and_approvals(self):
        srv = Mock(lambda *a: chat_reply({"role": "assistant", "content": "halo"}))
        try:
            llm = A.LLM(srv.url + "/v1", "k", "m", "ollama")
            self.assertEqual(llm.chat([{"role": "system", "content": "s"}])[0]["content"], "halo")
            self.assertIn("AKTIF", A.emergency_command("server aneh", "tes"))
            self.assertTrue(A.STOP.is_set())
            A.STOP.clear()
            with self.assertRaises(A.EmergencyStopped):
                llm.chat([{"role": "system", "content": "s"}])
            with self.assertRaises(A.Stopped):
                A._check_stop()
            self.assertEqual(len(srv.calls), 1)                   # model tidak dipanggil lagi
        finally:
            srv.close()
        A.CO.mkdir(parents=True, exist_ok=True)
        aid = A.approval_create("tes", "write_file", json.dumps({"path": "x.txt", "content": "x"}), "x")
        self.assertIn("emergency stop aktif", A.approval_decide(aid, True))
        self.assertEqual(A.DB.approval_get(A.db_path(), aid)["status"], "pending")
        jobs = A.load_jobs()
        try:
            A.save_jobs([{"id": 99, "prompt": "cek", "schedule": "every 30m", "next": time.time() - 5,
                          "last": 0, "enabled": True}])
            ran = []
            with mock.patch.object(A, "run_job", lambda *a: ran.append(a)):
                A.scheduler_tick(None, lambda c, t: None)
            self.assertEqual(ran, [])
            self.assertGreater(A.load_jobs()[0]["next"], time.time())   # dijadwalkan ulang, tidak menumpuk
        finally:
            A.save_jobs(jobs)
        got = []
        A.company_cycle(None, lambda c, t: got.append(t), lambda a: None)
        self.assertIn("tidak dijalankan", got[0])
        st = A.api_v1(None, "GET", "/api/v1/emergency", {}, {})[1]
        self.assertTrue(st["active"])
        self.assertEqual(st["state"]["reason"], "server aneh")
        self.assertIn("dimatikan", A.emergency_command("off", "tes"))
        self.assertIsNone(A.emergency_state())
        self.assertEqual(A.api_v1(None, "POST", "/api/v1/emergency", {}, {"active": "ya"})[0], 400)
        self.assertTrue(A.api_v1(None, "POST", "/api/v1/emergency", {}, {"active": True}, "token:1")[1]["active"])
        acts = [a["action"] for a in A.DB.audit_list(A.db_path(), 5)]
        self.assertIn("emergency.on", acts)
        self.assertIn("emergency.off", acts)


class TestMonthlyBudget(unittest.TestCase):
    def test_monthly_limit(self):
        with mock.patch.dict(os.environ, {"ARVE_MONTHLY_TOKENS": "100", "ARVE_DAILY_TOKENS": ""}):
            A.add_usage(80, 30)
            self.assertEqual(A.over_budget(), "bulanan")
            self.assertIn("Batas bulanan", A.usage_text())
        with mock.patch.dict(os.environ, {"ARVE_MONTHLY_TOKENS": "", "ARVE_DAILY_TOKENS": ""}):
            self.assertEqual(A.over_budget(), "")


if __name__ == "__main__":
    unittest.main()


class TestModelRouting(unittest.TestCase):
    def test_tiers(self):
        with mock.patch.dict(os.environ, {"ARVE_MODEL_ECONOMICAL": "kecil", "ARVE_MODEL_STRONG": ""}):
            self.assertEqual(A.resolve_model("hemat", "utama-m"), "kecil")
            self.assertEqual(A.resolve_model("kuat", "utama-m"), "utama-m")       # belum diset → model utama
            self.assertEqual(A.resolve_model("gpt-x", "utama-m"), "gpt-x")
            self.assertEqual(A.resolve_model("", "utama-m"), "utama-m")
            self.assertEqual(A.model_for("classification", "utama-m"), "kecil")
            self.assertEqual(A.model_for("planning", "utama-m"), "utama-m")
            llm = A.LLM("http://127.0.0.1:1/v1", "k", "utama-m", "ollama")
            self.assertEqual(llm.clone("hemat").model, "kecil")
            self.assertEqual(llm.clone().model, "utama-m")
            info = A.routing_info("utama-m")
            self.assertEqual(info["workloads"]["summary"], "kecil")

    def test_job_model_and_settings(self):
        jobs = A.load_jobs()
        try:
            A.save_jobs([{"id": 5, "prompt": "cek", "schedule": "every 30m", "next": time.time() + 999,
                          "last": 0, "enabled": True}])
            code, j = A.api_v1(None, "PATCH", "/api/v1/workflows/5", {}, {"model": "hemat"})
            self.assertEqual((code, j["model"]), (200, "hemat"))
            self.assertEqual(A.api_v1(None, "PATCH", "/api/v1/workflows/5", {}, {"model": "a b;"})[0], 400)
        finally:
            A.save_jobs(jobs)
