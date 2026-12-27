"""API /api/v1: token, tugas, persetujuan, pemakaian, setelan, audit. Server panel sungguhan (subprocess)."""
import json
import os
import pathlib
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A, TMP, free_port, workdir  # noqa: E402


class TestApiV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = TMP / "home-v1"
        (cls.home / ".arve").mkdir(parents=True)
        cls.port = free_port()
        (cls.home / ".arve" / ".env").write_text(
            f"ARVE_PANEL_PASSWORD=rahasia123\nARVE_PANEL_PORT={cls.port}\nOPENROUTER_API_KEY=sk-or-XYZ\n"
            "ARVE_COMPANY=1\nARVE_UPDATE_CHECK=0\n")
        env = {**os.environ, "HOME": str(cls.home)}
        cls.proc = subprocess.Popen([sys.executable, str(pathlib.Path(A.__file__)), "--panel", "-p", "ollama",
                                     "--base-url", "http://127.0.0.1:9/v1"], cwd=workdir("v1"), env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.base = f"http://127.0.0.1:{cls.port}"
        for _ in range(100):
            try:
                urllib.request.urlopen(cls.base + "/api/v1/health", timeout=1).close()
                break
            except OSError:
                time.sleep(0.1)
        code, body = cls.req("POST", "/api/v1/auth/login", {"password": "rahasia123", "device": "tes"})
        assert code == 200, body
        cls.tok = body["token"]

    @classmethod
    def tearDownClass(cls):
        cls.proc.kill()
        cls.proc.wait()

    @classmethod
    def req(cls, method, path, body=None, tok=None, headers=None):
        h = {"Content-Type": "application/json", **(headers or {})}
        if tok:
            h["Authorization"] = "Bearer " + tok
        r = urllib.request.Request(cls.base + path, None if body is None else json.dumps(body).encode(), h,
                                   method=method)
        try:
            with urllib.request.urlopen(r, timeout=15) as x:
                return x.status, json.loads(x.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def r(self, method, path, body=None):
        return self.req(method, path, body, self.tok)

    def test_plain_chat_is_not_a_task(self):
        code, c = self.r("POST", "/api/v1/chat", {"text": "halo bro"})
        self.assertEqual(code, 202, c)
        for _ in range(100):      # penyedia AI sengaja mati: giliran berakhir gagal, tetap bukan "tugas"
            t = self.r("GET", f"/api/v1/tasks/{c['task_id']}")[1]
            if t["status"] in A.DB.FINAL:
                break
            time.sleep(0.1)
        self.assertEqual(t["owner"], "chat")
        listed = [x["id"] for x in self.r("GET", "/api/v1/tasks?limit=500")[1]["items"]]
        self.assertNotIn(c["task_id"], listed)
        raw = [x["id"] for x in self.r("GET", "/api/v1/tasks?owner=chat")[1]["items"]]
        self.assertIn(c["task_id"], raw)
        summary = self.r("GET", "/api/v1/dashboard/summary")[1]["tasks"]
        self.assertEqual(sum(summary["by_status"].values()), len(listed))

    def say(self, text, cid=None):
        """Kirim satu pesan chat dan tunggu selesai. Hasil: (conversation_id, jawaban)."""
        code, c = self.r("POST", "/api/v1/chat", {"text": text, **({"conversation_id": cid} if cid else {})})
        self.assertEqual(code, 202, c)
        for _ in range(150):
            t = self.r("GET", f"/api/v1/tasks/{c['task_id']}")[1]
            if t["status"] in A.DB.FINAL:
                break
            time.sleep(0.1)
        msgs = self.r("GET", f"/api/v1/conversations/{c['conversation_id']}/messages")[1]["items"]
        return c["conversation_id"], msgs[-1]["content"]

    def test_slash_commands_answer_without_ai(self):     # penyedia AI sengaja mati: jawaban harus dari server
        cid, out = self.say("/help")
        self.assertIn("/skills", out)
        self.assertIn("/company", out)
        for text, want in (("/status", "ARVE AGENT"), ("/usage", "Sesi ini"), ("/skills", "Perbarui"),
                           ("/jobs", ""), ("/memory", ""), ("/rules", "Mode izin"),
                           ("/version", "ARVE AGENT"), ("/role", "ceo"), ("/approvals", "persetujuan"),
                           ("/stop", "Tidak ada tugas"), ("/deljob 99", "/jobs"), ("/approve x", "Pakai"),
                           ("/undo", "")):
            _, out = self.say(text, cid)
            self.assertNotIn("Error", out, (text, out))
            self.assertIn(want, out, (text, out))

    def test_commands_list_for_the_app(self):
        code, r = self.r("GET", "/api/v1/commands")
        self.assertEqual(code, 200, r)
        names = [x["command"] for x in r["items"]]
        self.assertIn("/status", names)
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(self.req("GET", "/api/v1/commands")[0], 401)

    def test_key_in_command_is_not_stored(self):
        cid, _ = self.say("/tavily off")
        _, out = self.say("/imagegen sk-rahasia-sekali-123", cid)
        self.assertIn("aktif", out)
        self.say("/mcp add contoh http://127.0.0.1:9/mcp token-rahasia-456", cid)
        msgs = self.r("GET", f"/api/v1/conversations/{cid}/messages")[1]["items"]
        tasks = self.r("GET", "/api/v1/tasks?owner=chat&limit=500")[1]["items"]
        audit = self.r("GET", "/api/v1/audit?limit=200")[1]
        for blob in (json.dumps(msgs), json.dumps(tasks), json.dumps(audit)):
            self.assertNotIn("rahasia-sekali", blob)
            self.assertNotIn("token-rahasia", blob)
        self.say("/imagegen off", cid)
        self.say("/mcp remove contoh", cid)

    def test_darurat_from_chat_can_be_switched_off_again(self):
        cid, out = self.say("/darurat")
        try:
            self.assertIn("AKTIF", out)
            self.assertEqual(self.r("POST", "/api/v1/chat", {"text": "halo", "conversation_id": cid})[0], 423)
            self.assertEqual(self.r("POST", "/api/v1/chat", {"text": "/undo", "conversation_id": cid})[0], 423)
        finally:
            _, out = self.say("/darurat off", cid)
        self.assertIn("dimatikan", out)

    def test_skill_read_and_edit(self):
        folder = self.home / ".arve" / "skills" / "coba-edit"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SKILL.md").write_text("---\nname: coba-edit\ndescription: lama\n---\n\nisi lama\n")
        code, sk = self.r("GET", "/api/v1/skills/coba-edit")
        self.assertEqual((code, sk["editable"]), (200, True), sk)
        self.assertIn("isi lama", sk["text"])
        new = sk["text"].replace("isi lama", "isi baru")
        self.assertEqual(self.r("PATCH", "/api/v1/skills/coba-edit", {"text": new})[0], 200)
        self.assertEqual((folder / "SKILL.md").read_text(), new)
        self.assertEqual(self.r("PATCH", "/api/v1/skills/coba-edit", {"text": "  "})[0], 400)
        self.assertEqual(self.r("PATCH", "/api/v1/skills/tidak-ada", {"text": "x"})[0], 404)
        self.assertEqual(self.r("PATCH", "/api/v1/skills/..", {"text": "x"})[0], 404)
        self.assertEqual(self.req("PATCH", "/api/v1/skills/coba-edit", {"text": "x"})[0], 401)

    def test_topics(self):
        code, t = self.r("POST", "/api/v1/topics", {"name": "  Toko  ", "note": "jual kopi"})
        self.assertEqual((code, t["name"], t["note"]), (201, "Toko", "jual kopi"), t)
        cid = t["conversation_id"]
        self.assertIn(cid, [x["conversation_id"] for x in self.r("GET", "/api/v1/topics")[1]["items"]])
        self.assertEqual(self.r("GET", f"/api/v1/conversations/{cid}")[1]["title"], "Toko")
        code, t = self.r("PATCH", f"/api/v1/topics/{cid}", {"note": "x" * 900})
        self.assertEqual((code, t["name"], len(t["note"])), (200, "Toko", 600))
        self.assertEqual(self.r("POST", "/api/v1/topics", {"name": " "})[0], 400)
        self.assertEqual(self.r("POST", "/api/v1/topics", {"name": "a", "conversation_id": 999999})[0], 400)
        self.assertEqual(self.r("PATCH", "/api/v1/topics/999999", {"name": "a"})[0], 404)
        # lepas label: percakapannya tetap ada
        self.assertEqual(self.r("DELETE", f"/api/v1/topics/{cid}")[0], 200)
        self.assertEqual(self.r("GET", f"/api/v1/conversations/{cid}")[0], 200)
        # hapus percakapan: topiknya ikut hilang
        cid = self.r("POST", "/api/v1/topics", {"name": "Lirasa"})[1]["conversation_id"]
        self.assertEqual(self.r("DELETE", f"/api/v1/conversations/{cid}")[0], 200)
        self.assertNotIn(cid, [x["conversation_id"] for x in self.r("GET", "/api/v1/topics")[1]["items"]])

    def test_rules_and_free_mode(self):
        code, r = self.r("POST", "/api/v1/rules", {"action": "allow", "pattern": "github__create_branch"})
        self.assertEqual((code, r["pattern"], r["warning"]), (201, "github:create_branch", None))
        code, w = self.r("POST", "/api/v1/rules", {"action": "allow", "pattern": "github:delete_repository"})
        self.assertIn("batas keras", w["warning"])
        self.assertEqual(self.r("POST", "/api/v1/rules", {"action": "allow", "pattern": "*"})[0], 400)
        self.assertEqual(self.r("POST", "/api/v1/rules", {"action": "maybe", "pattern": "x"})[0], 400)
        code, c = self.r("POST", "/api/v1/rules/check", {"key": "github:create_branch"})
        self.assertEqual((c["decision"], c["hard_limit"]), ("allow", None))
        self.assertEqual(self.r("PATCH", f"/api/v1/rules/{r['id']}", {"action": "never"})[1]["action"], "never")
        code, lst = self.r("GET", "/api/v1/rules")
        self.assertEqual(len(lst["items"]), 2)
        self.assertTrue(lst["hard_limits"])
        self.assertEqual(self.r("DELETE", f"/api/v1/rules/{r['id']}")[0], 200)
        self.assertEqual(self.r("DELETE", f"/api/v1/rules/{w['id']}")[0], 200)
        self.assertEqual(self.r("DELETE", "/api/v1/rules/nope")[0], 404)
        self.assertEqual(self.req("GET", "/api/v1/rules")[0], 401)
        code, f = self.r("POST", "/api/v1/rules/free-mode", {"minutes": 60})
        self.assertTrue(f["on"])
        self.assertTrue(self.r("GET", "/api/v1/dashboard/summary")[1]["free_mode"]["on"])
        self.assertEqual(self.r("POST", "/api/v1/rules/free-mode", {"minutes": 99999})[0], 400)
        self.assertFalse(self.r("DELETE", "/api/v1/rules/free-mode")[1]["on"])

    def test_skills(self):
        code, r = self.r("GET", "/api/v1/skills")
        self.assertEqual(code, 200)
        riset = next(x for x in r["items"] if x["name"] == "riset")     # bawaan server: tanpa sumber GitHub
        self.assertEqual((riset["updatable"], riset["source"]), (False, None))
        self.assertEqual(self.r("POST", "/api/v1/skills/riset/update")[0], 409)
        self.assertEqual(self.r("POST", "/api/v1/skills/tidak-ada/update")[0], 404)
        self.assertEqual(self.req("GET", "/api/v1/skills")[0], 401)
        for m, p in (("GET", "/api/v1/skills/search?q=pdf"), ("GET", "/api/v1/skills/preview?source=o/r"),
                     ("POST", "/api/v1/skills/install")):
            self.assertEqual(self.req(m, p, {} if m == "POST" else None)[0], 401, p)
        self.assertEqual(self.r("GET", "/api/v1/skills/preview?source=bukan-alamat")[0], 424)
        self.assertEqual(self.r("POST", "/api/v1/skills/install", {"source": "o/r"})[0], 400)
        self.assertEqual(self.req("POST", "/api/v1/skills/riset/update", {})[0], 401)

    def test_health_public_rest_needs_auth(self):
        self.assertEqual(self.req("GET", "/api/v1/health"), (200, {"status": "ok"}))
        for m, p in (("GET", "/api/v1/me"), ("GET", "/api/v1/tasks"), ("POST", "/api/v1/tasks"),
                     ("GET", "/api/v1/settings"), ("PATCH", "/api/v1/settings"), ("GET", "/api/v1/audit")):
            self.assertEqual(self.req(m, p, {} if m != "GET" else None)[0], 401, p)
            self.assertEqual(self.req(m, p, {} if m != "GET" else None, tok="arve_palsu")[0], 401, p)

    def test_wrong_password(self):
        code, _ = self.req("POST", "/api/v1/auth/login", {"password": "salah"})
        self.assertEqual(code, 401)

    def test_token_refresh_and_logout(self):
        _, b = self.req("POST", "/api/v1/auth/login", {"password": "rahasia123"})
        t1 = b["token"]
        code, b = self.req("POST", "/api/v1/auth/refresh", {}, t1)
        self.assertEqual(code, 200)
        t2 = b["token"]
        self.assertEqual(self.req("GET", "/api/v1/me", tok=t1)[0], 401)          # token lama dicabut
        self.assertEqual(self.req("GET", "/api/v1/me", tok=t2)[1]["role"], "owner")
        self.assertEqual(self.req("POST", "/api/v1/auth/logout", {}, t2)[0], 200)
        self.assertEqual(self.req("GET", "/api/v1/me", tok=t2)[0], 401)
        ids = [x["id"] for x in self.r("GET", "/api/v1/auth/tokens")[1]["items"]]
        self.assertTrue(ids)

    def test_tasks_lifecycle(self):
        code, t = self.r("POST", "/api/v1/tasks", {"title": "Riset harga", "owner": "ceo", "detail": "pesaing"})
        self.assertEqual((code, t["status"]), (201, "pending"))
        self.assertEqual(t["events"][0]["kind"], "task.created")
        tid = t["id"]
        self.assertEqual(self.r("POST", "/api/v1/tasks", {"title": " "})[0], 400)
        items = self.r("GET", "/api/v1/tasks?status=pending")[1]["items"]
        self.assertIn(tid, [x["id"] for x in items])
        code, t = self.r("POST", f"/api/v1/tasks/{tid}/cancel", {"reason": "batal"})
        self.assertEqual((code, t["status"]), (200, "cancelled"))
        self.assertEqual(self.r("POST", f"/api/v1/tasks/{tid}/cancel", {})[0], 409)
        ev = self.r("GET", f"/api/v1/tasks/{tid}/events")[1]["items"]
        self.assertEqual(ev[1]["data"], {"from": "pending", "to": "cancelled"})
        self.assertTrue(ev[1]["actor"].startswith("token:"))
        self.assertEqual(self.r("PATCH", f"/api/v1/tasks/{tid}", {"status": "pending"})[1]["status"], "pending")
        self.assertEqual(self.r("GET", "/api/v1/tasks/99999")[0], 404)
        self.assertEqual(self.r("GET", "/api/v1/tasks/abc")[0], 404)
        s = self.r("GET", "/api/v1/dashboard/summary")[1]
        self.assertGreaterEqual(s["tasks"]["open"], 1)
        self.assertIn("month", s["usage"])

    def test_approvals(self):
        self.assertEqual(self.r("GET", "/api/v1/approvals")[1]["items"], [])
        self.assertEqual(self.r("POST", "/api/v1/approvals/1/decision", {"decision": "approve"})[0], 404)

    def test_settings(self):
        code, b = self.r("PATCH", "/api/v1/settings", {"ARVE_DAILY_TOKENS": "500000"})
        self.assertEqual((code, b["changed"]), (200, ["ARVE_DAILY_TOKENS"]))
        self.assertEqual(self.r("GET", "/api/v1/settings")[1]["editable"]["ARVE_DAILY_TOKENS"], "500000")
        self.assertIn("ARVE_DAILY_TOKENS=500000", (self.home / ".arve" / ".env").read_text())
        for bad in ({"OPENROUTER_API_KEY": "x"}, {"ARVE_APPROVAL": "bebas"}, {"ARVE_DAILY_TOKENS": "1\nX=1"}):
            self.assertEqual(self.r("PATCH", "/api/v1/settings", bad)[0], 400, bad)
        self.assertNotIn("X=1", (self.home / ".arve" / ".env").read_text())
        self.assertEqual(self.r("GET", "/api/v1/usage/summary")[1]["limits"]["daily_tokens"], 500000)

    def test_audit_and_workflows_and_agents(self):
        self.r("PATCH", "/api/v1/settings", {"ARVE_APPROVAL_TTL_HOURS": "12"})
        acts = [a["action"] for a in self.r("GET", "/api/v1/audit")[1]["items"]]
        self.assertIn("v1.settings", acts)
        self.assertIn("v1.login", acts)
        self.assertEqual(self.r("GET", "/api/v1/workflows")[1]["items"], [])
        self.assertEqual(self.r("POST", "/api/v1/workflows", {"schedule": "ngawur", "prompt": "x"})[0], 400)
        code, b = self.r("POST", "/api/v1/workflows", {"schedule": "daily 07:00", "prompt": "cek web"})
        self.assertEqual(code, 201)
        jid = b["items"][-1]["id"]
        self.assertFalse(self.r("PATCH", f"/api/v1/workflows/{jid}", {"enabled": False})[1]["enabled"])
        self.assertIn("ceo", [a["id"] for a in self.r("GET", "/api/v1/agents")[1]["items"]])
        self.assertEqual(self.r("GET", "/api/v1/agents/tidakada")[0], 404)
        self.assertEqual(self.r("GET", "/api/v1/rute-ngawur")[0], 404)

    def test_agent_tools_checkboxes(self):
        code, d = self.r("GET", "/api/v1/agents/riset")
        self.assertEqual(code, 200)
        groups = {g["id"]: g for g in d["tool_groups"]}
        self.assertEqual(set(groups), {"read", "write", "shell", "web", "memory", "mcp", "claude", "image"})
        self.assertTrue(all(g["label"] and g["description"] for g in d["tool_groups"]))
        self.assertTrue(groups["web"]["enabled"])
        self.assertFalse(groups["shell"]["enabled"])
        code, d = self.r("PATCH", "/api/v1/agents/riset", {"tools": ["read", "web", "image"]})
        self.assertEqual(code, 200, d)
        self.assertEqual(d["tools"], ["read", "web", "image"])
        self.assertIn("tools: read, web, image", d["text"])
        self.assertIn("agent.tools", [a["action"] for a in self.r("GET", "/api/v1/audit")[1]["items"]])
        # nama tak dikenal dan daftar kosong ditolak, file tidak berubah
        self.assertEqual(self.r("PATCH", "/api/v1/agents/riset", {"tools": ["read", "root"]})[0], 400)
        self.assertEqual(self.r("PATCH", "/api/v1/agents/riset", {"tools": []})[0], 400)
        self.assertEqual(self.r("GET", "/api/v1/agents/riset")[1]["tools"], ["read", "web", "image"])
        # CEO tidak bisa diberi tulis/shell/Claude Code, baik lewat centang maupun lewat isi file
        ceo = {g["id"]: g for g in self.r("GET", "/api/v1/agents/ceo")[1]["tool_groups"]}
        self.assertTrue(ceo["write"]["locked"] and ceo["shell"]["locked"] and ceo["claude"]["locked"])
        code, b = self.r("PATCH", "/api/v1/agents/ceo", {"tools": ["read", "write"]})
        self.assertEqual(code, 400)
        self.assertIn("write", b["error"])
        text = self.r("GET", "/api/v1/agents/ceo")[1]["text"]
        import re as _re
        forced = _re.sub(r"(?m)^tools:.*$", "tools: read, web, write, shell", text, count=1)
        d = self.r("PATCH", "/api/v1/agents/ceo", {"text": forced})[1]
        self.assertEqual(d["tools"], ["read", "web"])
        self.assertFalse({g["id"]: g for g in d["tool_groups"]}["write"]["enabled"])
        # simpan isi lengkap (dengan frontmatter) tidak menggandakan frontmatter
        self.assertEqual(d["text"].count("\n---"), 1)
        self.r("PATCH", "/api/v1/agents/ceo", {"text": text})

    def test_cookie_session_needs_csrf_header(self):
        import http.cookiejar
        jar = http.cookiejar.CookieJar()
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        lg = urllib.request.Request(self.base + "/api/login", json.dumps({"password": "rahasia123"}).encode(),
                                    {"Content-Type": "application/json", "X-Arve": "1"})
        op.open(lg, timeout=10).close()
        with op.open(self.base + "/api/v1/me", timeout=10) as x:
            self.assertEqual(json.loads(x.read())["auth"], "panel")
        r = urllib.request.Request(self.base + "/api/v1/tasks", json.dumps({"title": "csrf"}).encode(),
                                   {"Content-Type": "application/json"}, method="POST")
        with self.assertRaises(urllib.error.HTTPError) as e:
            op.open(r, timeout=10)
        self.assertEqual(e.exception.code, 403)

    def test_dashboard_page(self):
        with urllib.request.urlopen(self.base + "/dashboard", timeout=5) as x:
            html = x.read().decode()
            self.assertIn("default-src 'self'", x.headers["Content-Security-Policy"])
        for p in ("overview", "chat", "tasks", "agents", "automations", "approvals", "usage", "integrations",
                  "audit", "settings", "Hentikan semua (darurat)", "/api/v1"):
            self.assertIn(p, html)

    def test_chat_sse(self):
        """Chat lewat API: tugas dibuat, SSE mengirim event sampai tugas selesai (di sini gagal: model tidak ada)."""
        code, r = self.r("POST", "/api/v1/chat", {"text": "halo"})
        self.assertEqual(code, 202, r)
        req = urllib.request.Request(self.base + r["stream"], headers={"Authorization": "Bearer " + self.tok})
        with urllib.request.urlopen(req, timeout=60) as x:
            self.assertIn("text/event-stream", x.headers["Content-Type"])
            raw = x.read().decode()
        kinds = [ln[7:] for ln in raw.splitlines() if ln.startswith("event: ")]
        self.assertEqual(kinds[0], "task.status")
        self.assertEqual(kinds[-1], "task.failed")
        code, t = self.r("GET", f"/api/v1/tasks/{r['task_id']}")
        self.assertEqual((t["status"], t["conversation_id"]), ("failed", r["conversation_id"]))
        code, m = self.r("GET", f"/api/v1/conversations/{r['conversation_id']}/messages")
        self.assertEqual([x["role"] for x in m["items"]], ["user", "assistant"])
        # tanpa token: ditolak
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(self.base + r["stream"], timeout=5)

    def test_background_api(self):
        """Tugas latar belakang lewat API: dibuat, terlihat di daftar dan percakapan, catatan, batal."""
        code, c = self.r("POST", "/api/v1/conversations", {"title": "latar"})
        self.assertEqual(code, 201)
        self.assertEqual(self.r("POST", "/api/v1/background", {"conversation_id": 999999, "instruction": "x"})[0], 400)
        self.assertEqual(self.r("POST", "/api/v1/background", {"conversation_id": c["id"]})[0], 400)
        code, r = self.r("POST", "/api/v1/background", {"conversation_id": c["id"], "title": "Riset",
                                                         "instruction": "Riset harga kompetitor"})
        self.assertEqual(code, 202, r)
        code, lst = self.r("GET", f"/api/v1/background?conversation_id={c['id']}")
        self.assertEqual(code, 200)
        self.assertTrue(lst["enabled"])
        # model tiruan tidak ada, jadi tugas gagal cepat; hasilnya tetap masuk ke chat
        for _ in range(100):
            if self.r("GET", f"/api/v1/tasks/{r['task_id']}")[1]["status"] in ("failed", "completed"):
                break
            time.sleep(0.1)
        code, t = self.r("GET", f"/api/v1/tasks/{r['task_id']}")
        self.assertEqual((t["owner"], t["status"]), ("background", "failed"))
        code, m = self.r("GET", f"/api/v1/conversations/{c['id']}/messages")
        self.assertEqual([x["role"] for x in m["items"]], ["user", "assistant"])
        self.assertIn(f"Tugas latar belakang #{r['task_id']}", m["items"][-1]["content"])
        self.assertEqual(self.r("POST", f"/api/v1/background/{r['task_id']}/note", {"text": "lanjut"})[0], 409)
        self.assertEqual(self.r("POST", f"/api/v1/background/{r['task_id']}/cancel")[0], 409)
        code, conv = self.r("GET", f"/api/v1/conversations/{c['id']}")
        self.assertEqual(conv["background"], [])

    def test_files_attach_save_delete(self):
        """Lampiran seperti WhatsApp: unggah, kirim di chat, unduh, simpan ke Dokumen, hapus."""
        import base64
        raw = "tanggal,total\n2026-12-01,150000\n".encode()
        code, f = self.r("POST", "/api/v1/files", {"name": "../../penjualan.csv", "mime": "text/csv",
                                                   "data": base64.b64encode(raw).decode()})
        self.assertEqual(code, 201, f)
        self.assertEqual((f["name"], f["kind"], f["size"], f["saved"]), ("penjualan.csv", "text", len(raw), False))
        self.assertIn("150000", f["summary"])
        self.assertIn("expires_ts", f)
        self.assertEqual(self.r("POST", "/api/v1/files", {"name": "x", "data": "bukan base64!"})[0], 400)
        req = urllib.request.Request(self.base + f["url"], headers={"Authorization": "Bearer " + self.tok})
        with urllib.request.urlopen(req, timeout=5) as x:
            self.assertEqual(x.read(), raw)
            self.assertIn("attachment", x.headers["Content-Disposition"])
            self.assertIn("sandbox", x.headers["Content-Security-Policy"])
        with self.assertRaises(urllib.error.HTTPError):                      # tanpa token
            urllib.request.urlopen(self.base + f["url"], timeout=5)
        code, r = self.r("POST", "/api/v1/chat", {"text": "", "files": [f["id"]]})
        self.assertEqual(code, 202, r)
        code, m = self.r("GET", f"/api/v1/conversations/{r['conversation_id']}/messages")
        self.assertEqual(m["items"][0]["meta"]["files"][0]["id"], f["id"])
        # lampiran yang sudah dipakai tidak bisa dipakai lagi di pesan lain
        self.assertEqual(self.r("POST", "/api/v1/chat", {"text": "lagi", "files": [f["id"]]})[0], 400)
        code, s = self.r("PATCH", f"/api/v1/files/{f['id']}", {"saved": True})
        self.assertTrue(s["saved"])
        self.assertNotIn("expires_ts", s)
        self.assertIn(f["id"], [x["id"] for x in self.r("GET", "/api/v1/files?saved=1")[1]["items"]])
        # percakapan dihapus: dokumen tersimpan tetap ada
        for _ in range(100):
            if self.r("GET", f"/api/v1/tasks/{r['task_id']}")[1]["status"] in ("failed", "completed"):
                break
            time.sleep(0.1)
        self.assertEqual(self.r("DELETE", f"/api/v1/conversations/{r['conversation_id']}")[0], 200)
        self.assertEqual(self.r("GET", f"/api/v1/files/{f['id']}")[0], 200)
        self.assertEqual(self.r("DELETE", f"/api/v1/files/{f['id']}")[0], 200)
        self.assertEqual(self.r("GET", f"/api/v1/files/{f['id']}")[0], 404)


if __name__ == "__main__":
    unittest.main()
