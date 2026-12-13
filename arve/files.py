"""Lampiran chat: baca isi file kiriman pengguna jadi teks yang bisa dipahami agent.

Hanya pustaka standar. Semua isi file adalah DATA dari pengguna, bukan perintah.
- teks/kode/CSV/JSON: dibaca langsung
- PDF: pdftotext bila terpasang, kalau tidak teks diambil dari stream PDF
- DOCX/XLSX/PPTX/ODT/ODS/ODP: XML di dalam zip
- APK: paket, versi, SDK, izin, jumlah activity/service, ABI native, tanda tangan
- ZIP lain: daftar isi
Gambar tidak dibaca di sini; gambar dikirim ke model vision.
"""
import hashlib
import re
import shutil
import struct
import subprocess
import zipfile
import zlib
from xml.etree import ElementTree as ET

TEXT_EXT = {".txt", ".md", ".csv", ".tsv", ".json", ".xml", ".yaml", ".yml", ".log", ".ini", ".env.example", ".sql",
            ".py", ".js", ".ts", ".dart", ".php", ".java", ".kt", ".go", ".rs", ".c", ".h", ".cpp", ".cs", ".rb",
            ".sh", ".html", ".css", ".vue", ".jsx", ".tsx", ".toml", ".gradle", ".properties", ".srt", ".vtt"}
IMAGE_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
MIME = {**IMAGE_MIME, ".pdf": "application/pdf", ".apk": "application/vnd.android.package-archive",
        ".zip": "application/zip", ".txt": "text/plain", ".csv": "text/csv", ".json": "application/json",
        ".md": "text/markdown", ".html": "text/html",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".ogg": "audio/ogg", ".mp4": "video/mp4"}

LIMIT = 20000            # karakter teks yang dikirim ke model per file


def ext(name):
    n = name.lower()
    return ".env.example" if n.endswith(".env.example") else ("." + n.rsplit(".", 1)[-1] if "." in n else "")


def guess_mime(name, given=""):
    given = (given or "").split(";")[0].strip().lower()
    if given and given != "application/octet-stream":
        return given
    return MIME.get(ext(name), "text/plain" if ext(name) in TEXT_EXT else "application/octet-stream")


def is_image(name):
    return ext(name) in IMAGE_MIME


def clean_name(name):
    """Nama aman untuk ditampilkan/diunduh (tidak pernah dipakai sebagai path di disk)."""
    n = re.split(r"[\\/]", str(name or ""))[-1]
    n = re.sub(r"[\x00-\x1f\x7f\"]", "", n).strip().strip(".") or "file"
    return n[:120]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


def clip(text, limit=LIMIT):
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit] + f"\n…(dipotong, total {len(text)} karakter)"


# ---------------------------------------------------------------- dokumen kantor
def _xml_text(data, tags):
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return ""
    out, para = [], []
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in tags and el.text:
            para.append(el.text)
        elif tag in ("p", "tr", "br") and para:
            out.append("".join(para))
            para = []
    if para:
        out.append("".join(para))
    return "\n".join(out)


def _docx(z):
    return _xml_text(z.read("word/document.xml"), {"t"})


def _pptx(z):
    slides = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                    key=lambda n: int(re.search(r"(\d+)", n.rsplit("/", 1)[-1]).group(1)))
    return "\n\n".join(f"[Slide {i}]\n" + _xml_text(z.read(n), {"t"}) for i, n in enumerate(slides, 1))


def _xlsx(z, max_rows=300):
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(ns + "si"):
            shared.append("".join(t.text or "" for t in si.iter(ns + "t")))
    names = []
    if "xl/workbook.xml" in z.namelist():
        names = [s.get("name") for s in ET.fromstring(z.read("xl/workbook.xml")).iter(ns + "sheet")]
    sheets = sorted((n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)),
                    key=lambda n: int(re.search(r"sheet(\d+)", n).group(1)))
    out = []
    for i, n in enumerate(sheets):
        out.append(f"[Sheet {names[i] if i < len(names) else i + 1}]")
        for r, row in enumerate(ET.fromstring(z.read(n)).iter(ns + "row")):
            if r >= max_rows:
                out.append("…(baris berikutnya dipotong)")
                break
            cells = []
            for c in row.iter(ns + "c"):
                v = c.find(ns + "v")
                t = c.get("t")
                if t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter(ns + "t"))
                elif v is None:
                    val = ""
                elif t == "s" and v.text and v.text.isdigit() and int(v.text) < len(shared):
                    val = shared[int(v.text)]
                else:
                    val = v.text or ""
                cells.append(val)
            out.append("\t".join(cells))
    return "\n".join(out)


def _odf(z):
    return _xml_text(z.read("content.xml"), {"p", "h", "span"}) if "content.xml" in z.namelist() else ""


# ---------------------------------------------------------------- PDF
def _pdf(data):
    if shutil.which("pdftotext"):
        try:
            r = subprocess.run(["pdftotext", "-layout", "-q", "-", "-"], input=data, capture_output=True, timeout=60)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.decode("utf-8", "replace")
        except (OSError, subprocess.TimeoutExpired):
            pass
    out = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        raw = m.group(1)
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            pass
        for t in re.finditer(rb"\[(.*?)\]\s*TJ|\((.*?)(?<!\\)\)\s*Tj", raw, re.S):
            if t.group(1) is not None:
                s = b"".join(re.findall(rb"\((.*?)(?<!\\)\)", t.group(1), re.S))
            else:
                s = t.group(2)
            s = re.sub(rb"\\([()\\])", rb"\1", s)
            out.append(s.decode("latin-1", "replace"))
        if out and not out[-1].endswith("\n"):
            out.append("\n")
    text = "".join(out).strip()
    return text or "(teks PDF tidak bisa dibaca; mungkin hasil scan. Pasang poppler-utils agar lebih baik.)"


# ---------------------------------------------------------------- APK (AndroidManifest biner)
_RES_NAMES = {0x01010003: "name", 0x0101021b: "versionCode", 0x0101021c: "versionName",
              0x0101020c: "minSdkVersion", 0x01010270: "targetSdkVersion", 0x01010001: "label"}


def parse_axml(data):
    """AndroidManifest.xml biner → daftar (tag, {atribut: nilai}). Cukup untuk membaca info dasar."""
    if len(data) < 8 or struct.unpack_from("<H", data, 0)[0] != 0x0003:
        raise ValueError("bukan XML biner Android")
    strings, resmap, out = [], [], []
    pos = struct.unpack_from("<H", data, 2)[0]
    while pos + 8 <= len(data):
        ctype, hsize, size = struct.unpack_from("<HHI", data, pos)
        if size < 8:
            break
        if ctype == 0x0001:                                   # string pool
            count, _, flags, start = struct.unpack_from("<IIII", data, pos + 8)
            utf8 = bool(flags & 0x100)
            for i in range(count):
                off = pos + start + struct.unpack_from("<I", data, pos + hsize + i * 4)[0]
                if utf8:
                    n = data[off]
                    off += 2 if n & 0x80 else 1
                    blen = data[off]
                    if blen & 0x80:
                        blen = ((blen & 0x7F) << 8) | data[off + 1]
                        off += 2
                    else:
                        off += 1
                    strings.append(data[off:off + blen].decode("utf-8", "replace"))
                else:
                    n = struct.unpack_from("<H", data, off)[0]
                    off += 2
                    if n & 0x8000:
                        n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", data, off)[0]
                        off += 2
                    strings.append(data[off:off + n * 2].decode("utf-16-le", "replace"))
        elif ctype == 0x0180:                                 # peta id resource
            resmap = list(struct.unpack_from(f"<{(size - hsize) // 4}I", data, pos + hsize))
        elif ctype == 0x0102:                                 # elemen
            name_i = struct.unpack_from("<I", data, pos + 20)[0]
            a_start, a_size, a_count = struct.unpack_from("<HHH", data, pos + 24)
            attrs = {}
            for k in range(a_count):
                p = pos + 16 + a_start + k * a_size
                an, raw, dtype, val = struct.unpack_from("<4xII3xBI", data, p)
                key = _RES_NAMES.get(resmap[an]) if an < len(resmap) and resmap[an] in _RES_NAMES else (
                    strings[an] if an < len(strings) else str(an))
                if raw != 0xFFFFFFFF and raw < len(strings):
                    v = strings[raw]
                elif dtype == 0x03 and val < len(strings):
                    v = strings[val]
                elif dtype in (0x10, 0x11):
                    v = val - (1 << 32) if val >= 1 << 31 else val
                elif dtype == 0x12:
                    v = val != 0
                elif dtype == 0x01:
                    v = f"@0x{val:08x}"
                else:
                    v = val
                attrs[key] = v
            out.append((strings[name_i] if name_i < len(strings) else "?", attrs))
        pos += size
    return out


def apk_info(z):
    info = {"package": None, "versionName": None, "versionCode": None, "minSdk": None, "targetSdk": None,
            "label": None, "permissions": [], "activities": 0, "services": 0, "receivers": 0}
    try:
        for tag, a in parse_axml(z.read("AndroidManifest.xml")):
            if tag == "manifest":
                info.update(package=a.get("package"), versionName=a.get("versionName"), versionCode=a.get("versionCode"))
            elif tag == "uses-sdk":
                info.update(minSdk=a.get("minSdkVersion"), targetSdk=a.get("targetSdkVersion"))
            elif tag in ("uses-permission", "uses-permission-sdk-23") and a.get("name"):
                info["permissions"].append(a["name"])
            elif tag == "application":
                info["label"] = a.get("label")
            elif tag in ("activity", "activity-alias"):
                info["activities"] += 1
            elif tag == "service":
                info["services"] += 1
            elif tag == "receiver":
                info["receivers"] += 1
    except (KeyError, ValueError, struct.error, IndexError) as e:
        info["error"] = f"manifest tidak terbaca: {e}"
    names = z.namelist()
    info["dex"] = sum(1 for n in names if re.fullmatch(r"classes\d*\.dex", n))
    info["abis"] = sorted({n.split("/")[1] for n in names if n.startswith("lib/") and n.count("/") >= 2})
    info["signed"] = any(re.fullmatch(r"META-INF/[^/]+\.(RSA|DSA|EC)", n) for n in names)
    info["flutter"] = any("libflutter.so" in n for n in names)
    return info


def _apk_text(info, size):
    risky = {"READ_SMS", "SEND_SMS", "RECEIVE_SMS", "READ_CONTACTS", "READ_CALL_LOG", "RECORD_AUDIO", "CAMERA",
             "ACCESS_FINE_LOCATION", "ACCESS_BACKGROUND_LOCATION", "REQUEST_INSTALL_PACKAGES", "SYSTEM_ALERT_WINDOW",
             "READ_EXTERNAL_STORAGE", "MANAGE_EXTERNAL_STORAGE", "BIND_ACCESSIBILITY_SERVICE", "QUERY_ALL_PACKAGES"}
    perms = info["permissions"]
    flagged = [p for p in perms if p.rsplit(".", 1)[-1] in risky]
    lines = [f"APK {human(size)}",
             f"Paket: {info['package']}", f"Versi: {info['versionName']} (kode {info['versionCode']})",
             f"SDK minimal {info['minSdk']}, target {info['targetSdk']}",
             f"Activity {info['activities']}, service {info['services']}, receiver {info['receivers']}, file dex {info['dex']}",
             f"ABI native: {', '.join(info['abis']) or 'tidak ada'}" + (" · dibuat dengan Flutter" if info["flutter"] else ""),
             f"Tanda tangan v1 (META-INF): {'ada' if info['signed'] else 'tidak ada (mungkin hanya v2/v3)'}",
             f"Izin ({len(perms)}): " + (", ".join(p.replace("android.permission.", "") for p in perms) or "-")]
    if flagged:
        lines.append("Izin sensitif: " + ", ".join(p.rsplit(".", 1)[-1] for p in flagged))
    if info.get("error"):
        lines.append(info["error"])
    return "\n".join(lines)


# ---------------------------------------------------------------- pintu masuk
def extract(name, data, mime=""):
    """(jenis, teks) untuk dikirim ke model. Jenis: image, text, pdf, office, apk, zip, binary."""
    e = ext(name)
    if e in IMAGE_MIME:
        return "image", f"Gambar {e[1:].upper()} {human(len(data))}"
    if e in TEXT_EXT or (mime or "").startswith("text/"):
        return "text", clip(data.decode("utf-8", "replace"))
    if e == ".pdf" or data[:5] == b"%PDF-":
        return "pdf", clip(_pdf(data))
    if data[:2] == b"PK":
        import io
        try:
            z = zipfile.ZipFile(io.BytesIO(data))
            names = z.namelist()
            if e == ".apk" or "AndroidManifest.xml" in names:
                return "apk", _apk_text(apk_info(z), len(data))
            if "word/document.xml" in names:
                return "office", clip(_docx(z))
            if "xl/workbook.xml" in names:
                return "office", clip(_xlsx(z))
            if "ppt/presentation.xml" in names:
                return "office", clip(_pptx(z))
            if "content.xml" in names and "mimetype" in names:
                return "office", clip(_odf(z))
            listing = "\n".join(f"{i.filename} ({human(i.file_size)})" for i in z.infolist()[:300])
            return "zip", clip(f"Arsip ZIP berisi {len(names)} file:\n{listing}")
        except (zipfile.BadZipFile, KeyError, ET.ParseError, OSError) as err:
            return "binary", f"File {human(len(data))}, tidak bisa dibuka: {err}"
    return "binary", f"File biner {human(len(data))} ({mime or 'jenis tidak dikenal'}), sha256 {sha256(data)[:16]}…"
