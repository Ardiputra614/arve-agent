"""Pembacaan lampiran: dokumen kantor, PDF, APK (manifest biner), dan penyimpanan/pembersihan."""
import io
import pathlib
import struct
import sys
import time
import unittest
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_arve import A  # noqa: E402
from arve import files as F  # noqa: E402


def axml(elements):
    """Bangun AndroidManifest.xml biner kecil: elements = [(tag, {atribut: str|int})]."""
    strings = []
    def si(s):
        if s not in strings:
            strings.append(s)
        return strings.index(s)
    body = b""
    for tag, attrs in elements:
        ti = si(tag)
        packed = b""
        for k, v in attrs.items():
            ki = si(k)
            if isinstance(v, int):
                packed += struct.pack("<IIIHBBI", 0xFFFFFFFF, ki, 0xFFFFFFFF, 8, 0, 0x10, v)
            else:
                vi = si(v)
                packed += struct.pack("<IIIHBBI", 0xFFFFFFFF, ki, vi, 8, 0, 0x03, vi)
        head = struct.pack("<HHIII", 0x0102, 16, 36 + len(packed), 1, 0xFFFFFFFF)
        head += struct.pack("<IIHHHHHH", 0xFFFFFFFF, ti, 20, 20, len(attrs), 0, 0, 0)
        body += head + packed
    offs, data = [], b""
    for s in strings:
        offs.append(len(data))
        data += struct.pack("<H", len(s)) + s.encode("utf-16-le") + b"\0\0"
    data += b"\0" * (-len(data) % 4)
    start = 28 + 4 * len(strings)
    pool = struct.pack("<HHIIIIII", 0x0001, 28, start + len(data), len(strings), 0, 0, start, 0)
    pool += b"".join(struct.pack("<I", o) for o in offs) + data
    whole = pool + body
    return struct.pack("<HHI", 0x0003, 8, 8 + len(whole)) + whole


def zbytes(entries):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, d in entries.items():
            z.writestr(n, d)
    return buf.getvalue()


class TestExtract(unittest.TestCase):
    def test_apk(self):
        man = axml([("manifest", {"package": "com.arve.pos", "versionName": "1.5.34", "versionCode": 134}),
                    ("uses-sdk", {"minSdkVersion": 21, "targetSdkVersion": 35}),
                    ("uses-permission", {"name": "android.permission.INTERNET"}),
                    ("uses-permission", {"name": "android.permission.CAMERA"}),
                    ("application", {"label": "ARVEPoS"}),
                    ("activity", {"name": ".MainActivity"})])
        apk = zbytes({"AndroidManifest.xml": man, "classes.dex": b"dex", "lib/arm64-v8a/libflutter.so": b"x",
                      "META-INF/CERT.RSA": b"sig"})
        kind, text = F.extract("app.apk", apk)
        self.assertEqual(kind, "apk")
        for want in ("com.arve.pos", "1.5.34", "134", "minimal 21, target 35", "INTERNET", "Izin sensitif: CAMERA",
                     "arm64-v8a", "Flutter", "Activity 1"):
            self.assertIn(want, text)

    def test_broken_apk_still_described(self):
        kind, text = F.extract("rusak.apk", zbytes({"AndroidManifest.xml": b"bukan", "classes.dex": b""}))
        self.assertEqual(kind, "apk")
        self.assertIn("manifest tidak terbaca", text)

    def test_office(self):
        docx = zbytes({"word/document.xml": '<w:document xmlns:w="w"><w:body><w:p><w:r><w:t>Halo </w:t></w:r>'
                                            '<w:r><w:t>dunia</w:t></w:r></w:p></w:body></w:document>'})
        self.assertEqual(F.extract("a.docx", docx), ("office", "Halo dunia"))
        ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
        xlsx = zbytes({"xl/workbook.xml": f'<workbook {ns}><sheets><sheet name="Jual"/></sheets></workbook>',
                       "xl/sharedStrings.xml": f'<sst {ns}><si><t>Produk</t></si><si><t>Kopi</t></si></sst>',
                       "xl/worksheets/sheet1.xml": f'<worksheet {ns}><sheetData><row><c t="s"><v>0</v></c><c><v>Qty</v></c></row>'
                                                   f'<row><c t="s"><v>1</v></c><c><v>12</v></c></row></sheetData></worksheet>'})
        kind, text = F.extract("b.xlsx", xlsx)
        self.assertEqual(kind, "office")
        self.assertEqual(text.splitlines(), ["[Sheet Jual]", "Produk\tQty", "Kopi\t12"])

    def test_pdf_and_misc(self):
        import zlib
        stream = zlib.compress(b"BT /F1 12 Tf (Total Rp 150.000) Tj ET")
        pdf = b"%PDF-1.4\n1 0 obj<</Filter/FlateDecode>>stream\n" + stream + b"\nendstream\nendobj\n%%EOF"
        kind, text = F.extract("nota.pdf", pdf)
        self.assertEqual(kind, "pdf")
        self.assertIn("Total Rp 150.000", text)
        self.assertEqual(F.extract("foto.JPG", b"\xff\xd8")[0], "image")
        self.assertEqual(F.extract("data.bin", b"\x00\x01")[0], "binary")
        self.assertEqual(F.clean_name('../..\\rahasia"\n.txt'), "rahasia.txt")


class TestStoreAndCleanup(unittest.TestCase):
    def test_old_unsaved_files_cleaned(self):
        old = A.file_store("lama.txt", b"a")
        kept = A.file_store("dokumen.txt", b"b")
        A.DB.file_set(A.db_path(), kept["id"], saved=1, created_ts=time.time() - 90 * 86400)
        A.DB.file_set(A.db_path(), old["id"], created_ts=time.time() - 31 * 86400)
        fresh = A.file_store("baru.txt", b"c")
        A.files_cleanup()
        self.assertIsNone(A.DB.file_get(A.db_path(), old["id"]))
        self.assertFalse((A.files_dir() / str(old["id"])).exists())
        self.assertIsNotNone(A.DB.file_get(A.db_path(), kept["id"]))
        self.assertIsNotNone(A.DB.file_get(A.db_path(), fresh["id"]))

    def test_documents_tool_and_agent_file(self):
        f = A.file_store("catatan.md", "# Rencana\nbuka cabang".encode())
        A.DB.file_set(A.db_path(), f["id"], saved=1)
        self.assertIn(f"#{f['id']} catatan.md", A.t_documents("list"))
        self.assertIn("buka cabang", A.t_documents("read", f["id"]))
        self.assertIn("documents", A.ALWAYS_TOOLS)
        tid = A.DB.task_add(A.db_path(), "x", "agent", A.DB.RUNNING, "", "api", "x")
        ui = A.ApiUI(A.TaskStream.open(tid), None)
        src = A.WORKSPACE / "hasil.txt"
        src.write_text("ok")
        try:
            ui.send_file(src, "ini hasilnya")
        finally:
            src.unlink()
        self.assertEqual(ui.files[0]["name"], "hasil.txt")
        self.assertEqual(ui.files[0]["origin"], "agent")
        self.assertEqual([e["event"] for e in ui.s.events][-1], "file")


if __name__ == "__main__":
    unittest.main()
