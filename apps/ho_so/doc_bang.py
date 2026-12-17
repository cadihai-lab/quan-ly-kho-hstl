"""Đọc bảng tính ở mọi định dạng thường gặp (người dùng 17/12/2026: "file excel định dạng nào cũng đọc được").

Nhận diện theo NỘI DUNG tệp, không chỉ theo đuôi tên (tệp xuất từ phần mềm khác hay đặt sai đuôi):
- Excel 2007 trở lên: .xlsx, .xlsm (có macro: chỉ đọc dữ liệu, không chạy macro), .xltx, .xltm.
- Excel 97–2003: .xls (thư viện xlrd).
- OpenDocument (LibreOffice, WPS): .ods.
- CSV/TSV/TXT: dấu phân cách , ; tab hoặc |; mã UTF-8, UTF-16 hoặc Windows-1258 (tiếng Việt cũ).
- Tệp .xls thực chất là trang HTML (nhiều phần mềm ngân hàng xuất kiểu này) và tệp "XML Spreadsheet 2003".
Không đọc được: .xlsb (dạng nhị phân) và tệp đặt mật khẩu: báo rõ cách lưu lại.

Kết quả: danh sách (tên trang tính, [(số dòng trong tệp, [giá trị ô…])…]); ô ngày giữ kiểu date/datetime,
ô số giữ kiểu số; số dòng là số dòng người dùng thấy khi mở tệp (để báo lỗi đúng chỗ).
"""
import csv
import datetime
import io
import re
import unicodedata
import zipfile
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

from django.core.exceptions import ValidationError

TOI_DA_COT = 200
TOI_DA_DONG_DOC = 20000
DUOI_NHAN = ".xlsx,.xlsm,.xltx,.xltm,.xls,.ods,.csv,.tsv,.txt,.xml,.htm,.html"
MO_TA_DINH_DANG = "Excel (.xlsx, .xlsm, .xls), LibreOffice/WPS (.ods), CSV/TXT"

OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def _loi(chu):
    return ValidationError(chu)


def doc_bang(noi_dung, ten_tep=""):
    """bytes -> [(tên trang, [(số dòng, [giá trị…])…])…]. Báo ValidationError dễ hiểu nếu không đọc được."""
    if not noi_dung:
        raise _loi("Tệp trống (0 byte).")
    ten = (ten_tep or "").lower()
    if noi_dung[:4] == b"PK\x03\x04":
        return _doc_zip(noi_dung, ten)
    if noi_dung[:8] == OLE:
        return _doc_xls(noi_dung)
    chu = _giai_ma(noi_dung)
    dau = chu[:4096].lstrip("\ufeff \r\n\t").lower()
    if dau.startswith("<?xml") or dau.startswith("<workbook"):
        if "urn:schemas-microsoft-com:office:spreadsheet" in chu[:4096]:
            return _doc_xml_2003(chu)
        raise _loi("Tệp XML này không phải bảng tính Excel. Hãy mở bằng Excel rồi lưu lại dạng .xlsx.")
    if "<table" in chu[:200000].lower() and ("<html" in dau or "<table" in dau or "<!doctype" in dau or
                                             "<meta" in dau or "<style" in dau or ten.endswith((".xls", ".htm", ".html"))):
        return _doc_html(chu)
    if ten.endswith((".pdf", ".doc", ".docx", ".jpg", ".png")) or "\x00" in chu[:2000]:
        raise _loi("Đây không phải tệp bảng tính. Hãy chọn tệp Excel (" + MO_TA_DINH_DANG + ").")
    return _doc_csv(chu)


# ---------------- Excel 2007+, OpenDocument ----------------

def _doc_zip(noi_dung, ten):
    try:
        z = zipfile.ZipFile(io.BytesIO(noi_dung))
        ten_trong = set(z.namelist())
    except zipfile.BadZipFile as e:
        raise _loi("Tệp bị hỏng hoặc tải lên chưa hết. Mở lại bằng Excel, lưu lại rồi thử lần nữa.") from e
    if "mimetype" in ten_trong and z.read("mimetype").startswith(b"application/vnd.oasis.opendocument.spreadsheet"):
        return _doc_ods(z.read("content.xml"))
    if "xl/workbook.bin" in ten_trong:
        raise _loi("Tệp dạng Excel nhị phân (.xlsb) chưa đọc được. Mở bằng Excel, chọn Lưu thành (Save As) "
                   "kiểu 'Excel Workbook (*.xlsx)' rồi tải lên lại.")
    if "xl/workbook.xml" not in ten_trong:
        if "word/document.xml" in ten_trong:
            raise _loi("Đây là tệp Word, không phải Excel. Hãy chọn tệp Excel.")
        raise _loi("Tệp nén này không phải bảng tính Excel. Hãy chọn tệp Excel (" + MO_TA_DINH_DANG + ").")
    from openpyxl import load_workbook

    try:
        wb = load_workbook(io.BytesIO(noi_dung), read_only=True, data_only=True)
    except Exception as e:  # tệp hỏng
        raise _loi("Không đọc được tệp Excel (tệp có thể bị hỏng). Mở bằng Excel, lưu lại rồi thử lần nữa.") from e
    try:
        ket_qua = []
        for ws in wb.worksheets:
            if getattr(ws, "sheet_state", "visible") != "visible" and len(wb.worksheets) > 1:
                continue  # trang ẩn: bỏ qua
            dong = []
            for i, r in enumerate(ws.iter_rows(values_only=True), start=1):
                if i > TOI_DA_DONG_DOC:
                    break
                dong.append((i, list(r[:TOI_DA_COT])))
            ket_qua.append((ws.title, dong))
        return ket_qua
    finally:
        wb.close()


# ---------------- Excel 97–2003 ----------------

def _doc_xls(noi_dung):
    if "EncryptedPackage".encode("utf-16-le") in noi_dung[:200000]:
        raise _loi("Tệp đang đặt mật khẩu. Mở bằng Excel, bỏ mật khẩu (File > Info > Protect Workbook), "
                   "lưu lại rồi tải lên.")
    try:
        import xlrd
    except ImportError as e:  # máy chủ chưa cài gói
        raise _loi("Máy chủ chưa cài gói đọc tệp .xls. Tạm thời mở bằng Excel, lưu lại dạng .xlsx.") from e
    try:
        book = xlrd.open_workbook(file_contents=noi_dung, on_demand=True)
    except Exception as e:
        if "WordDocument".encode("utf-16-le") in noi_dung[:200000]:
            raise _loi("Đây là tệp Word, không phải Excel. Hãy chọn tệp Excel.") from e
        raise _loi("Không đọc được tệp .xls (tệp hỏng hoặc có mật khẩu). Mở bằng Excel, lưu lại dạng .xlsx "
                   "rồi tải lên.") from e
    ket_qua = []
    try:
        for sh in book.sheets():
            if getattr(sh, "visibility", 0) and book.nsheets > 1:
                continue
            dong = []
            for i in range(min(sh.nrows, TOI_DA_DONG_DOC)):
                gia_tri = []
                for j in range(min(sh.ncols, TOI_DA_COT)):
                    o = sh.cell(i, j)
                    if o.ctype == xlrd.XL_CELL_DATE:
                        try:
                            d = xlrd.xldate.xldate_as_datetime(o.value, book.datemode)
                            gia_tri.append(d.date() if d.time() == datetime.time() else d)
                        except Exception:
                            gia_tri.append(o.value)
                    elif o.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK, xlrd.XL_CELL_ERROR):
                        gia_tri.append(None)
                    elif o.ctype == xlrd.XL_CELL_BOOLEAN:
                        gia_tri.append(bool(o.value))
                    else:
                        gia_tri.append(o.value)
                dong.append((i + 1, gia_tri))
            ket_qua.append((sh.name, dong))
    finally:
        book.release_resources()
    return ket_qua


# ---------------- OpenDocument (.ods) ----------------

NS_T = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
NS_O = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
NS_X = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"


def _gia_tri_ods(o):
    kieu = o.get(f"{NS_O}value-type")
    if kieu in ("float", "percentage", "currency"):
        v = float(o.get(f"{NS_O}value"))
        return int(v) if v.is_integer() else v
    if kieu == "date":
        s = o.get(f"{NS_O}date-value", "")
        try:
            return datetime.datetime.fromisoformat(s) if "T" in s else datetime.date.fromisoformat(s)
        except ValueError:
            return s
    if kieu == "boolean":
        return o.get(f"{NS_O}boolean-value") == "true"
    doan = ["".join(p.itertext()) for p in o.iter(f"{NS_X}p")]
    chu = "\n".join(doan)
    return chu if chu != "" else None


def _doc_ods(xml):
    try:
        goc = ET.fromstring(xml)
    except ET.ParseError as e:
        raise _loi("Tệp .ods bị hỏng. Mở lại, lưu lại rồi thử lần nữa.") from e
    ket_qua = []
    for bang in goc.iter(f"{NS_T}table"):
        dong, so = [], 0
        for r in bang.iter(f"{NS_T}table-row"):
            lap = int(r.get(f"{NS_T}number-rows-repeated", "1"))
            gia_tri = []
            for o in r:
                if o.tag not in (f"{NS_T}table-cell", f"{NS_T}covered-table-cell"):
                    continue
                n = min(int(o.get(f"{NS_T}number-columns-repeated", "1")), TOI_DA_COT)
                gia_tri.extend([_gia_tri_ods(o)] * n)
                if len(gia_tri) >= TOI_DA_COT:
                    break
            while gia_tri and gia_tri[-1] is None:
                gia_tri.pop()
            if not gia_tri:
                so += lap
                continue
            for _ in range(min(lap, 50)):
                so += 1
                dong.append((so, list(gia_tri[:TOI_DA_COT])))
            so += max(lap - 50, 0)
            if so > TOI_DA_DONG_DOC:
                break
        ket_qua.append((bang.get(f"{NS_T}name", "Trang 1"), dong))
    return ket_qua


# ---------------- XML Spreadsheet 2003 ----------------

def _doc_xml_2003(chu):
    ns = "{urn:schemas-microsoft-com:office:spreadsheet}"
    try:
        goc = ET.fromstring(re.sub(r"^\s*<\?xml[^>]*\?>", "", chu.lstrip("\ufeff")).encode("utf-8"))
    except ET.ParseError as e:
        raise _loi("Tệp XML bảng tính bị hỏng. Mở bằng Excel, lưu lại dạng .xlsx.") from e
    ket_qua = []
    for ws in goc.iter(f"{ns}Worksheet"):
        dong, so = [], 0
        for r in ws.iter(f"{ns}Row"):
            so = int(r.get(f"{ns}Index", so + 1))
            gia_tri, j = [], 0
            for o in r.iter(f"{ns}Cell"):
                j = int(o.get(f"{ns}Index", j + 1))
                while len(gia_tri) < j - 1:
                    gia_tri.append(None)
                d = o.find(f"{ns}Data")
                v = None
                if d is not None:
                    v = "".join(d.itertext())
                    kieu = d.get(f"{ns}Type")
                    if kieu == "Number":
                        try:
                            f = float(v)
                            v = int(f) if f.is_integer() else f
                        except ValueError:
                            pass
                    elif kieu == "DateTime":
                        try:
                            dt = datetime.datetime.fromisoformat(v[:19])
                            v = dt.date() if dt.time() == datetime.time() else dt
                        except ValueError:
                            pass
                gia_tri.append(v)
            if any(x not in (None, "") for x in gia_tri):
                dong.append((so, gia_tri[:TOI_DA_COT]))
        ket_qua.append((ws.get(f"{ns}Name", "Trang 1"), dong))
    return ket_qua


# ---------------- HTML (tệp .xls do phần mềm khác xuất) ----------------

class _BangHtml(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.bang, self._dong, self._o, self._gop = [], None, None, 1

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.bang.append([])
        elif tag == "tr" and self.bang:
            self._dong = []
        elif tag in ("td", "th") and self._dong is not None:
            self._o = []
            try:
                self._gop = max(1, min(int(dict(attrs).get("colspan") or 1), 50))
            except ValueError:
                self._gop = 1
        elif tag == "br" and self._o is not None:
            self._o.append("\n")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._o is not None and self._dong is not None:
            chu = re.sub(r"[ \t\r\f\v\xa0]+", " ", "".join(self._o)).strip()
            self._dong.extend([chu or None] + [None] * (self._gop - 1))
            self._o = None
        elif tag == "tr" and self._dong is not None and self.bang:
            self.bang[-1].append(self._dong)
            self._dong = None

    def handle_data(self, data):
        if self._o is not None:
            self._o.append(data)


def _doc_html(chu):
    p = _BangHtml()
    p.feed(chu)
    ket_qua = []
    for i, bang in enumerate(p.bang, start=1):
        if bang:
            ket_qua.append((f"Bảng {i}", [(j, d[:TOI_DA_COT]) for j, d in enumerate(bang[:TOI_DA_DONG_DOC], start=1)]))
    if not ket_qua:
        raise _loi("Không thấy bảng nào trong tệp. Hãy mở bằng Excel, lưu lại dạng .xlsx.")
    return ket_qua


# ---------------- CSV, TXT ----------------

def _giai_ma(noi_dung):
    if noi_dung[:3] == b"\xef\xbb\xbf":
        return noi_dung[3:].decode("utf-8", errors="replace")
    if noi_dung[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return noi_dung.decode("utf-16", errors="replace")
    mau = noi_dung[:2000]
    if mau and mau.count(b"\x00") > len(mau) // 4:  # UTF-16 không có BOM
        return noi_dung.decode("utf-16-le" if mau[1:2] == b"\x00" else "utf-16-be", errors="replace")
    try:
        return noi_dung.decode("utf-8")
    except UnicodeDecodeError:
        # Windows tiếng Việt: dấu ghi dạng tổ hợp, gộp lại thành chữ dựng sẵn
        return unicodedata.normalize("NFC", noi_dung.decode("cp1258", errors="replace"))


def _doc_csv(chu):
    chu = chu.lstrip("\ufeff")
    dong_dau = chu.splitlines()[:20]
    mau = "\n".join(dong_dau)
    try:
        dau = csv.Sniffer().sniff(mau, delimiters=",;\t|").delimiter
    except csv.Error:
        dem = {d: sum(x.count(d) for x in dong_dau) for d in (",", ";", "\t", "|")}
        dau = max(dem, key=dem.get) if any(dem.values()) else ","
    dong = []
    for i, r in enumerate(csv.reader(io.StringIO(chu), delimiter=dau), start=1):
        if i > TOI_DA_DONG_DOC:
            break
        dong.append((i, [c if c.strip() != "" else None for c in r[:TOI_DA_COT]]))
    if not any(any(c for c in r) for _, r in dong):
        raise _loi("Tệp trống, không có dòng dữ liệu.")
    return [("CSV", dong)]


def ten_cot_excel(j):
    """0 -> A, 25 -> Z, 26 -> AA."""
    s, j = "", j + 1
    while j:
        j, r = divmod(j - 1, 26)
        s = chr(65 + r) + s
    return s
