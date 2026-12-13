"""Laporan bisnis baca-saja dari ARVEPoS dan ARVEMART.

Sisi agent saja: sistem bisnisnya perlu menyediakan endpoint laporan (lihat docs/BUSINESS_REPORTS.md).
Setiap sumber dinyalakan lewat .env, tanpa domain yang ditanam di kode:

    ARVEPOS_REPORT_URL=https://pos.contoh.com/api/agent/v1
    ARVEPOS_REPORT_TOKEN=...          (token baca-saja dari sistem itu)
    ARVEMART_REPORT_URL=...
    ARVEMART_REPORT_TOKEN=...

Kosongkan URL untuk mematikan sumber. Hanya permintaan GET; tidak ada aksi yang mengubah data.
"""
import datetime as dt
import ipaddress
import json
import re
import urllib.error
import urllib.parse
import urllib.request

SOURCES = {
    "arvepos": {"env": "ARVEPOS", "title": "ARVEPoS",
                "reports": {"sales": "penjualan per hari", "products": "performa produk", "outlets": "performa outlet",
                            "revenue": "ringkasan pendapatan", "stock": "analisis stok"}},
    "arvemart": {"env": "ARVEMART", "title": "ARVEMART",
                 "reports": {"sales": "penjualan per hari", "transactions": "ringkasan transaksi",
                             "products": "performa produk", "revenue": "ringkasan pendapatan"}},
}
MAX_BYTES = 512 * 1024
MAX_DAYS = 366


class ReportError(Exception):
    pass


def configured(env):
    """{nama: url} sumber yang URL-nya diisi."""
    return {n: env.get(s["env"] + "_REPORT_URL", "").strip().rstrip("/")
            for n, s in SOURCES.items() if env.get(s["env"] + "_REPORT_URL", "").strip()}


def _check_url(url):
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("https", "http") or not u.hostname or u.username or u.password:
        raise ReportError("URL laporan harus berupa http(s)://host/... tanpa user/password")
    if u.scheme == "http":
        try:
            local = ipaddress.ip_address(u.hostname).is_loopback
        except ValueError:
            local = u.hostname == "localhost"
        if not local:
            raise ReportError("URL laporan harus https (http hanya untuk localhost)")
    return u


def _date(s, name):
    if not s:
        return None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(s)):
        raise ReportError(f"{name} harus berformat YYYY-MM-DD")
    return dt.date.fromisoformat(str(s))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def fetch(env, source, report, start=None, end=None, outlet=None, timeout=20, opener=None):
    """Ambil satu laporan. Hasil: objek JSON dari sistem bisnis."""
    source = (source or "").strip().lower()
    if source not in SOURCES:
        raise ReportError(f"sumber tidak dikenal. Pilihan: {', '.join(SOURCES)}")
    spec = SOURCES[source]
    if report not in spec["reports"]:
        raise ReportError(f"laporan {spec['title']} yang tersedia: {', '.join(spec['reports'])}")
    base = configured(env).get(source)
    if not base:
        raise ReportError(f"{spec['title']} belum disambungkan (isi {spec['env']}_REPORT_URL dan "
                          f"{spec['env']}_REPORT_TOKEN di .env)")
    _check_url(base)
    today = dt.date.today()
    d1, d0 = _date(end, "end") or today, _date(start, "start")
    d0 = d0 or d1 - dt.timedelta(days=6)
    if d0 > d1:
        raise ReportError("start harus sebelum end")
    if (d1 - d0).days >= MAX_DAYS:
        raise ReportError(f"rentang maksimal {MAX_DAYS} hari")
    q = {"start": d0.isoformat(), "end": d1.isoformat()}
    if outlet:
        q["outlet"] = str(outlet)[:80]
    url = f"{base}/reports/{report}?{urllib.parse.urlencode(q)}"
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "arve-agent"})
    tok = env.get(spec["env"] + "_REPORT_TOKEN", "").strip()
    if tok:
        req.add_header("Authorization", "Bearer " + tok)
    op = opener or urllib.request.build_opener(_NoRedirect)
    try:
        with op.open(req, timeout=timeout) as r:
            data = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        hint = {401: "token ditolak", 403: "token tidak punya izin laporan", 404: "endpoint laporan belum ada"}
        raise ReportError(f"{spec['title']} menjawab HTTP {e.code}" + (f" ({hint[e.code]})" if e.code in hint else ""))
    except (urllib.error.URLError, OSError) as e:
        raise ReportError(f"{spec['title']} tidak bisa dihubungi: {getattr(e, 'reason', e)}")
    if len(data) > MAX_BYTES:
        raise ReportError("jawaban terlalu besar; persempit rentang tanggal")
    try:
        return json.loads(data)
    except ValueError:
        raise ReportError(f"{spec['title']} tidak menjawab JSON")


def describe(env):
    on = configured(env)
    out = []
    for n, s in SOURCES.items():
        st = "tersambung" if n in on else f"belum (isi {s['env']}_REPORT_URL)"
        out.append(f"{s['title']} ({n}): {st}. Laporan: " + ", ".join(f"{k} = {v}" for k, v in s["reports"].items()))
    return "\n".join(out)
