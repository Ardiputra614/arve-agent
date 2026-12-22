"""Pencari skill tanpa AI: katalog lokal dari repo skill publik di GitHub, dicari dengan kode biasa.

Server mengunduh arsip tiap repo dari codeload.github.com (bukan API GitHub, jadi tidak memakai jatah 60 permintaan/jam),
hanya membaca nama dan deskripsi SKILL.md di dalamnya, lalu menyimpannya ke satu file JSON. Arsip tidak pernah ditulis
ke disk. Pencarian berjalan di file itu: tanpa token AI, dan kata yang dicari tidak dikirim ke mana pun.
"""
import json
import os
import re
import tarfile
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

# Repo resmi pembuat produknya, ditambah beberapa kumpulan yang banyak dipakai. Tambah sendiri: ARVE_SKILL_REPOS.
REPOS = ("anthropics/skills", "anthropics/knowledge-work-plugins", "openai/skills", "google-gemini/gemini-skills",
         "vercel-labs/agent-skills", "flutter/skills", "supabase/agent-skills", "cloudflare/skills",
         "hashicorp/agent-skills", "expo/skills", "remotion-dev/skills", "huggingface/skills",
         "coreyhaines31/marketingskills", "obra/superpowers", "wshobson/agents", "nextlevelbuilder/ui-ux-pro-max-skill")
MAX_AGE = 7 * 86400                      # katalog lebih tua dari ini diperbarui di belakang layar
RETRY = 60                               # jeda sebelum mencoba lagi bila GitHub tidak terjangkau
MAX_DOWNLOAD, MAX_UNPACKED = 40 * 2**20, 400 * 2**20       # per repo, supaya VPS kecil tetap aman
MAX_FILES, MAX_BYTES, MAX_FILE = 60, 2 * 2**20, 512 * 2**10    # sama dengan batas skill_install

# Deskripsi skill hampir semuanya berbahasa Inggris: kata Indonesia dicari juga padanannya.
KAMUS = {
    "aplikasi": "app application", "android": "mobile", "hp": "mobile app", "analisis": "analysis analyze analytics",
    "analisa": "analysis analyze analytics", "anggaran": "budget", "artikel": "article blog", "bahasa": "language",
    "bayar": "payment", "berita": "news", "bug": "debug debugging", "buku": "book", "data": "database",
    "desain": "design", "dokumen": "document docx", "email": "mail", "faktur": "invoice", "foto": "photo image",
    "gambar": "image", "grafik": "chart visualization", "gudang": "inventory warehouse", "harga": "pricing price",
    "hukum": "legal", "iklan": "ads ad advertising", "jadwal": "schedule calendar", "jualan": "sales", "kasir": "pos",
    "keamanan": "security", "kecepatan": "performance", "keuangan": "finance financial", "kode": "code coding",
    "konten": "content", "kontrak": "contract", "laporan": "report reporting", "lamaran": "resume",
    "layanan": "service support", "logo": "brand", "media": "social", "medsos": "social", "merek": "brand",
    "musik": "music", "pajak": "tax", "pasar": "market", "pelanggan": "customer", "pemasaran": "marketing",
    "pembayaran": "payment", "pembukuan": "accounting", "penjualan": "sales", "perbaiki": "fix debug",
    "pesaing": "competitor competitive", "poster": "design canvas", "presentasi": "presentation slides pptx",
    "produk": "product", "rapat": "meeting", "riset": "research", "ringkas": "summary summarize", "situs": "website web",
    "sosmed": "social", "stok": "inventory", "suara": "audio voice", "tabel": "spreadsheet table xlsx",
    "terjemah": "translate translation", "tes": "test testing", "toko": "store ecommerce", "tugas": "task",
    "tulis": "writing write", "tulisan": "writing", "uji": "test testing", "video": "", "warna": "color",
    "excel": "xlsx spreadsheet", "word": "docx", "powerpoint": "pptx slides",
}
ABAIKAN = set("skill skills untuk yang dan atau di ke dari buat buatkan bikin cari carikan cara membuat agar supaya dengan "
              "the a an and or for to of in with how".split())

_state = {"file": None, "repos": {}, "updated": 0, "tried": 0, "error": ""}
_lock = threading.Lock()
_build = None                            # thread pembuat katalog yang sedang berjalan


def frontmatter(text):
    """(meta, isi) dari SKILL.md. Mendukung nilai YAML berlipat: `description: >`, `|`, dan baris lanjutan menjorok."""
    m = re.match(r"^\ufeff?---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if not m:
        return {}, text
    meta, key = {}, None
    for line in m.group(1).splitlines():
        if line[:1] in (" ", "\t") or not line.strip():
            if key and line.strip():
                meta[key] = (meta[key] + " " + line.strip()).strip()
            continue
        k, sep, v = line.partition(":")
        key = k.strip() if sep else None
        if key:
            v = v.strip()
            meta[key] = "" if re.fullmatch(r"[>|][+-]?\d?", v) else v
    return {k: v.strip("\"'") for k, v in meta.items() if v}, m.group(2)


class _Batas:
    """Pembungkus respons HTTP yang berhenti setelah MAX_DOWNLOAD byte."""
    def __init__(self, r):
        self.r, self.n = r, 0

    def read(self, size=-1):
        b = self.r.read(size)
        self.n += len(b)
        if self.n > MAX_DOWNLOAD:
            raise ValueError("repo terlalu besar untuk dicari")
        return b


def read_archive(fileobj, repo, prefix=""):
    """Baca arsip .tar.gz sebuah repo sebagai aliran → daftar skill yang bisa dipasang."""
    sizes, metas, total = [], {}, 0
    with tarfile.open(fileobj=fileobj, mode="r|gz") as t:
        for m in t:
            total += max(0, m.size)
            if total > MAX_UNPACKED:
                raise ValueError("repo terlalu besar untuk dicari")
            path = m.name.partition("/")[2]          # buang folder teratas arsip
            if not m.isfile() or not path or (prefix and not path.startswith(prefix + "/")):
                continue
            sizes.append((path, m.size))
            if path.rsplit("/", 1)[-1] == "SKILL.md" and m.size <= MAX_FILE:
                metas[path[:-len("SKILL.md")].rstrip("/")] = frontmatter(
                    t.extractfile(m).read().decode("utf-8", "replace"))[0]
    out, seen = [], set()
    for d, meta in sorted(metas.items(), key=lambda x: (x[0].count("/"), x[0])):
        name = re.sub(r"[^a-z0-9-]+", "-", (meta.get("name") or d.rsplit("/", 1)[-1] or repo.split("/")[1]).lower()).strip("-")[:64]
        desc = " ".join(meta.get("description", "").split())[:600]
        if not name or not desc or (name, desc) in seen:      # salinan skill yang sama di folder lain
            continue
        base = d + "/" if d else ""
        files = [(p, s) for p, s in sizes if p.startswith(base) and s <= MAX_FILE and p[len(base):].count("/") <= 3]
        if len(files) > MAX_FILES or sum(s for _, s in files) > MAX_BYTES:
            continue                                          # tidak akan bisa dipasang
        seen.add((name, desc))
        out.append({"name": name, "description": desc, "source": repo + ("/" + d if d else ""), "files": len(files)})
    return out


def fetch_repo(repo, ref="HEAD", prefix=""):
    url = f"https://codeload.github.com/{repo}/tar.gz/{urllib.parse.quote(ref)}"
    req = urllib.request.Request(url, headers={"User-Agent": "arve-agent"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return read_archive(_Batas(r), repo, prefix)


def repos():
    extra = [x.strip() for x in os.environ.get("ARVE_SKILL_REPOS", "").split(",")]
    return list(dict.fromkeys([*REPOS, *(x for x in extra if re.fullmatch(r"[\w.-]+/[\w.-]+", x))]))


def _load(file):
    if _state["file"] == file:
        return
    d = {}
    try:
        d = json.loads(file.read_text())
    except (OSError, ValueError):
        pass
    d = d if isinstance(d, dict) and isinstance(d.get("repos"), dict) else {}
    _state.update(file=file, repos=d.get("repos", {}), updated=d.get("updated", 0), tried=0, error="")


def _make(file, want):
    ok, errors = 0, []

    def one(repo):
        nonlocal ok
        try:
            items = fetch_repo(repo)
        except Exception as e:                       # satu repo gagal tidak menghentikan yang lain; isi lama repo ini tetap dipakai
            errors.append(f"{repo}: {e}")
            return
        with _lock:
            ok += 1
            _state["repos"] = {**_state["repos"], repo: items}
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, want))
    with _lock:
        _state["error"] = "; ".join(errors)[:500]
        _state["repos"] = {r: x for r, x in _state["repos"].items() if r in want}
        if not ok:
            return
        _state["updated"] = int(time.time())
        data = json.dumps({"updated": _state["updated"], "repos": _state["repos"]}, ensure_ascii=False)
    try:
        tmp = file.with_name(file.name + ".tmp")
        tmp.write_text(data)
        tmp.replace(file)
    except OSError as e:
        _state["error"] = str(e)


def catalog(file, wait=15):
    """Katalog dari `file`. Dibuat bila belum ada (menunggu paling lama `wait` detik), disegarkan di belakang layar."""
    global _build
    with _lock:
        _load(file)
        want, now = repos(), time.time()
        fresh = now - _state["updated"] < MAX_AGE and all(r in _state["repos"] or r in _state["error"] for r in want)
        if not fresh and not (_build and _build.is_alive()) and now - _state["tried"] > RETRY:
            _state["tried"] = now
            _build = threading.Thread(target=_make, args=(file, want), daemon=True)
            _build.start()
        b, empty = _build, not _state["updated"]
    if b and b.is_alive() and empty:
        b.join(wait)
    with _lock:
        items = [s for r in _state["repos"].values() for s in r]
        return items, {"skills": len(items), "repos": len(_state["repos"]), "updated_at": _state["updated"] or None,
                       "building": bool(b and b.is_alive() and not _state["updated"]), "error": _state["error"] or None}


def _kata(text):
    return re.findall(r"[a-z0-9+#]+", text.lower())


def _cocok(kata, tokens):
    """2 = kata utuh, 1 = awalan kata (minimal 3 huruf), 0 = tidak ada."""
    if kata in tokens:
        return 2
    return 1 if len(kata) >= 3 and any(t.startswith(kata) for t in tokens) else 0


def search(items, query, limit=30):
    """Urutkan berdasarkan jumlah kata yang cocok, lalu di mana cocoknya (nama lebih berat dari deskripsi)."""
    words = list(dict.fromkeys(w for w in _kata(query) if w not in ABAIKAN))[:8]
    if not words:
        return []
    groups = [[w, *KAMUS.get(w, "").split()] for w in words]
    phrase, out = "-".join(words), []
    for s in items:
        name, desc = _kata(s["name"]), set(_kata(s["description"]))
        hit = score = 0
        for g in groups:
            best = 0
            for i, w in enumerate(g):
                v = 5 * _cocok(w, name) + 2 * _cocok(w, desc)
                best = max(best, v if i == 0 else v * 0.8)     # kata yang diketik sedikit lebih berat dari padanannya
            hit += best > 0
            score += best
        if hit:
            out.append((-hit, -(score + (10 if s["name"] == phrase else 0)), len(s["name"]), s["name"], s["source"], s))
    out.sort(key=lambda x: x[:5])
    need = max(1, (len(groups) + 1) // 2)                      # minimal separuh kata harus cocok
    return [x[-1] for x in out if -x[0] >= need][:limit]
