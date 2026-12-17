"""Mở nhiều hồ sơ (M01) từ Excel: nhiều định dạng tệp, kéo thả, báo lỗi đúng dòng/cột/ô, tệp mẫu, tệp đánh dấu lỗi."""
import base64
import datetime
import io
import unicodedata
import zipfile
import zlib

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from openpyxl import Workbook, load_workbook

from apps.ho_so.doc_bang import doc_bang
from apps.ho_so.mo_ho_so_excel import TIEU_DE_MAU
from apps.ho_so.models import HoSo
from apps.nhat_ky.models import NhatKyHeThong

from .test_ho_so import CoSo

TT = HoSo.TrangThai
URL = "ho_so_mo_excel"

# Tệp Excel 97-2003 (.xls) một dòng: TH | 101 | Hồ sơ thử từ tệp xls | 05/01/2026 | Giấy (tạo bằng xlwt, nén zlib)
XLS = (
    "eNrtWF1IVEEU/s7dXXdX/Nm1NdLgchEyNUmil150LSh9USyEIoJSV9pF3ZXVInsoy3wMgiAoelnQh16sXvqhgnwqKDD0IQiiNemh"
    "rIegIEK9nTl7d1uNwKUSjPtd5sw5Z+bMmTtnZu7MfTHlTyZul89iBRrgwJLpRV6Wjjh504IPXG6aik3nHk6mjXUFr4cDmefCg8Ln"
    "bhVDFe9ZaLjlnGQKvOV0BP1ojUW7jTXEHulDB6k+1DMlXGdNEcqkVyVCu4RuEHpTaj4U2iiai0LruW6SDmMq2Fqzy5rFh7QKKSuC"
    "aveu2LwSzQ6U4qmaxWcvUaquC7vjkY7edVagOwswBg5oU3e0O67kYowjHwiF6vr66oYYSQQ42GP4ahrAl/SqfmzY+rXVE1j/bbne"
    "/Ru9h4O4Un9ZcwLDMI/JIhnlffmRM7UZt8SMcMwYiC1gWrZtryxv8lGCotzISTzTN4FaMMdCL2JI6BHmwpjRDQwgQQaqEEIHoqwz"
    "0Id3eheqUQhqRwQfcIKVfprUs03coFYcRxJDYvFG94Ka8dFqYpDpe25EzctwxOgKf+c1194cUHV+OlW1Pukqnxf6RO9n21PcxQE4"
    "QU3sfFwfUpMZqc3Lt2zzKpRFXcA0hGLh/bK0fTwiCzc+T7d0tgWPimZYPlipz9oWNYowcU5ZsHGRlGhIt1oj/Dah56XVzcKXCw3w"
    "uuO8sq3UYvaNSJ0LUlrJfnYKZoJbs/gq5kfn99/TR+eC1cxPNM2eDky8DCZQwbEKsb16RlBLtXTtqsL9YDonawt8LbTsl+3Qo/ms"
    "vpvWt7sYizJm4PFQSElqdCgjadZYpSQHS46M5GTJmZFcLLksPyTycj8kftTIndHy5T38uEKwypQfd6bMwe+yfUqzypQfFZcGrQR3"
    "JACNWUeQfNiwYcOGDRs2bNj4I5B1zHXIEQ9yqFPHNrf1X2eR05L9m+S/xQG++MX4lmVgL9/SBhHnq1su2AgXpduiVdqk/xcqHGTv"
    "cfSgU/rRk/P85WsQZb/Pqg19f28J5ep/KZd+/mP/PwBNy/0i"
)


def xlsx(*dong, tieu_de=TIEU_DE_MAU, ten="mo_ho_so.xlsx", dong_tren=()):
    wb = Workbook()
    ws = wb.active
    for d in dong_tren:
        ws.append(list(d))
    ws.append(list(tieu_de))
    for d in dong:
        ws.append(list(d))
    b = io.BytesIO()
    wb.save(b)
    return SimpleUploadedFile(ten, b.getvalue())


def cp1258(chu):
    """Mã hóa Windows-1258 như Excel cũ: chữ có sẵn trong bảng mã giữ nguyên, còn lại tách dấu thanh tổ hợp."""
    ra = b""
    for c in chu:
        try:
            ra += c.encode("cp1258")
            continue
        except UnicodeEncodeError:
            pass
        tach = unicodedata.normalize("NFD", c)
        goc, dau = tach[0], tach[1:]
        while dau and len(unicodedata.normalize("NFC", goc + dau[0])) == 1:
            thu = unicodedata.normalize("NFC", goc + dau[0])
            try:
                thu.encode("cp1258")
            except UnicodeEncodeError:
                break
            goc, dau = thu, dau[1:]
        ra += (goc + dau).encode("cp1258")
    return ra


class MoHoSoExcelTest(CoSo):
    def setUp(self):
        self.client.force_login(self.lap_th)

    def tai(self, f):
        return self.client.post(reverse(URL), {"tep": f})

    def xem(self):
        return self.client.get(reverse(URL))

    def test_trang_co_o_keo_tha_va_lien_ket(self):
        r = self.xem()
        self.assertContains(r, "data-keo-tha")
        self.assertContains(r, "data-tu-gui")
        self.assertContains(r, reverse("ho_so_mo_tep_mau"))
        self.assertContains(self.client.get(reverse("ho_so_dang_lap")), reverse(URL))
        self.assertContains(self.client.get(reverse("ho_so_mo")), reverse(URL))

    def test_tep_mau_co_danh_muc_o_chon_va_dong_vi_du_bi_chan(self):
        r = self.client.get(reverse("ho_so_mo_tep_mau"))
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["Mo ho so", "Huong dan", "Danh muc loai", "Don vi"])
        ws = wb["Mo ho so"]
        self.assertEqual([c.value for c in ws[1]], TIEU_DE_MAU)
        self.assertEqual(ws["A2"].value, "TH")
        self.assertEqual([r[0] for r in wb["Danh muc loai"].iter_rows(min_row=2, values_only=True)],
                         ["101", "102", "201"])
        self.assertEqual(len(ws.data_validations.dataValidation), 2)
        self.tai(SimpleUploadedFile("mau.xlsx", r.content))
        r = self.xem()
        self.assertEqual(len(r.context["ket_qua"]), 0)
        self.assertEqual([(x.o, x.loi) for x in r.context["loi"]],
                         [("C2", "dòng ví dụ của tệp mẫu"), ("C3", "dòng ví dụ của tệp mẫu")])

    def test_mo_thanh_cong_mac_dinh_va_ghi_nhat_ky(self):
        f = xlsx(["", "101", "Hồ sơ hội nghị thử 2026", datetime.date(2026, 1, 5), "", ""],
                 ["TH", "102 - Loại hai", "Tập công văn thử", "02/01/2026", "Điện tử", "Ghi chú thử"],
                 ["Phòng Tổng hợp", 201.0, "  Hồ sơ   thứ ba  ", "", "giấy", ""],
                 ["", "Loại ba", "Hồ sơ ghi tên loại", "", "", ""])
        self.assertRedirects(self.tai(f), reverse(URL))
        r = self.xem()
        self.assertEqual(r.context["loi"], [])
        kq = r.context["ket_qua"]
        self.assertEqual([k["loai"].ma for k in kq], ["101", "102", "201", "201"])
        self.assertEqual(kq[2]["tieu_de"], "Hồ sơ thứ ba")
        self.assertEqual(kq[2]["ngay_mo"], timezone.localdate())
        self.assertIn("đã hiểu là mã 201", " ".join(kq[3]["luu_y"]))
        r = self.client.post(reverse(URL), {"nhap": "1"})
        self.assertRedirects(r, reverse("ho_so_dang_lap"))
        hs = HoSo.objects.order_by("id")
        self.assertEqual(hs.count(), 4)
        self.assertTrue(all(h.trang_thai == TT.NHAP and h.don_vi == self.th and h.ma == "" and h.dot_nop_luu is None
                            and h.nguoi_tao == self.lap_th for h in hs))
        self.assertEqual(hs[0].thoi_han_hien_thi, self.loai_vv.thoi_han_hien_thi)
        self.assertEqual(hs[1].hinh_thuc, HoSo.HinhThuc.DIEN_TU)
        self.assertEqual(NhatKyHeThong.objects.filter(hanh_dong=NhatKyHeThong.HanhDong.TAO,
                                                      doi_tuong="ho_so.HoSo",
                                                      mo_ta__contains="từ tệp Excel").count(), 4)
        tom_tat = NhatKyHeThong.objects.get(hanh_dong=NhatKyHeThong.HanhDong.NHAP_DU_LIEU,
                                            du_lieu_sau__kieu="mo_ho_so_excel")
        self.assertEqual(tom_tat.du_lieu_sau["kieu"], "mo_ho_so_excel")
        # Cùng tệp: chặn ngay khi tải lên
        f.seek(0)
        self.tai(f)
        self.assertNotIn("mo_ho_so_excel", self.client.session)
        self.assertEqual(HoSo.objects.count(), 4)

    def test_loi_chi_ro_dong_cot_o_va_khong_ghi_gi(self):
        f = xlsx(["TH", "", "Thiếu mã loại", "", "", ""],
                 ["TH", "999", "Sai mã loại", "31/02/2026", "", ""],
                 ["KTNQ", "101", "Đơn vị ngoài quyền", "", "", ""],
                 ["XYZ", "101", "Đơn vị không có", (timezone.localdate() + datetime.timedelta(days=3)), "Băng", ""],
                 ["TH", "101", "", "", "", ""],
                 ["TH", "101", "Trùng trong tệp", "", "", ""],
                 ["TH", "101", "trùng  trong tệp.", "", "", ""],
                 ["TH", "102", "Hợp lệ", "", "", ""],
                 dong_tren=[["Danh sách hồ sơ mở năm 2026"], []])
        self.tai(f)
        r = self.xem()
        o = [(x.o, x.ten_cot) for x in r.context["loi"]]
        self.assertEqual(o, [("B4", "Mã loại hồ sơ"), ("B5", "Mã loại hồ sơ"), ("D5", "Ngày mở"), ("A6", "Đơn vị"),
                             ("A7", "Đơn vị"), ("D7", "Ngày mở"), ("E7", "Hình thức"), ("C8", "Tiêu đề hồ sơ"),
                             ("C10", "Tiêu đề hồ sơ")])
        loi = {x.o: x for x in r.context["loi"]}
        self.assertIn("không có quyền", loi["A6"].loi)
        self.assertEqual(loi["B5"].gia_tri, "999")
        self.assertIn("trùng với dòng 9", loi["C10"].loi)
        self.assertIn("Dòng 5, cột D (Ngày mở): ngày không có thật (đang ghi: '31/02/2026')", str(loi["D5"]))
        self.assertEqual(len(r.context["ket_qua"]), 2)
        self.assertContains(r, "Tải tệp đã đánh dấu lỗi")
        self.assertNotContains(r, 'name="nhap"')
        self.client.post(reverse(URL), {"nhap": "1"})
        self.assertEqual(HoSo.objects.count(), 0)
        # Tệp đánh dấu lỗi: đúng dòng, đúng cột như tệp gốc, ô sai tô đỏ, có cột lỗi
        r = self.client.get(reverse(URL) + "?tai_loi=1")
        ws = load_workbook(io.BytesIO(r.content)).active
        self.assertEqual(ws["A3"].value, "Đơn vị")
        self.assertEqual(ws["C5"].value, "Sai mã loại")
        self.assertEqual(ws["B5"].fill.fgColor.rgb[-6:], "F8D7DA")
        self.assertIsNotNone(ws["B5"].comment)
        self.assertIn("Lỗi cần sửa", ws["G3"].value)
        self.assertIn("Cột D (Ngày mở)", ws["G5"].value)
        self.assertIsNone(ws["G11"].value)
        # Sửa trên tệp đánh dấu lỗi rồi tải lên lại: cột lỗi được bỏ qua
        wb = load_workbook(io.BytesIO(r.content))
        ws = wb.active
        for hang in range(4, 12):
            ws[f"A{hang}"], ws[f"B{hang}"], ws[f"D{hang}"], ws[f"E{hang}"] = "TH", "101", None, None
            ws[f"C{hang}"] = f"Hồ sơ đã sửa {hang}"
        b = io.BytesIO()
        wb.save(b)
        self.tai(SimpleUploadedFile("da_sua.xlsx", b.getvalue()))
        r = self.xem()
        self.assertEqual((len(r.context["ket_qua"]), r.context["loi"]), (8, []))

    def test_trung_ho_so_dang_lap_va_quyen(self):
        HoSo.objects.create(don_vi=self.th, loai_ho_so=self.loai_vv, tieu_de="Hồ sơ đã mở", trang_thai=TT.NHAP,
                            ngay_mo=datetime.date(2026, 1, 1), nguoi_tao=self.lap_th)
        self.tai(xlsx(["TH", "101", "hồ sơ đã mở", "", "", ""]))
        loi = self.xem().context["loi"]
        self.assertEqual(len(loi), 1)
        self.assertIn("đã có hồ sơ đang lập", loi[0].loi)
        self.assertIn("01/01/2026", loi[0].loi)
        self.client.force_login(self.nsd)
        self.assertEqual(self.xem().status_code, 403)
        self.assertEqual(self.client.get(reverse("ho_so_mo_tep_mau")).status_code, 403)

    def test_thieu_cot_bat_buoc_bao_ro_cac_cot_dang_co(self):
        self.tai(xlsx(["TH", "Hồ sơ"], tieu_de=["Đơn vị", "Tiêu đề hồ sơ"]))
        r = self.xem()
        self.assertContains(r, "thiếu cột")
        self.assertContains(r, "A &#x27;Đơn vị&#x27;, B &#x27;Tiêu đề hồ sơ&#x27;")

    def test_tep_khong_phai_bang_tinh(self):
        self.tai(SimpleUploadedFile("a.docx", b"PK\x03\x04" + b"0" * 50))
        self.assertContains(self.xem(), "bị hỏng")

    # ---- các định dạng tệp ----

    def _mo_mot_dong(self, f, tieu_de="Hồ sơ thử"):
        self.assertRedirects(self.tai(f), reverse(URL))
        r = self.xem()
        self.assertEqual(r.context["loi"], [], msg=[str(x) for x in r.context["loi"]])
        self.assertEqual([k["tieu_de"] for k in r.context["ket_qua"]], [tieu_de])
        return r.context["ket_qua"][0]

    def test_doc_xls_97_2003(self):
        k = self._mo_mot_dong(SimpleUploadedFile("cu.xls", zlib.decompress(base64.b64decode("".join(XLS)))),
                              "Hồ sơ thử từ tệp xls")
        self.assertEqual((k["loai"].ma, k["ngay_mo"]), ("101", datetime.date(2026, 1, 5)))

    def test_doc_csv_cham_phay_windows_1258_va_utf16(self):
        chu = "Đơn vị;Mã loại hồ sơ;Tiêu đề hồ sơ;Ngày mở\nTH;101;Hồ sơ thử;05/01/2026\n"
        k = self._mo_mot_dong(SimpleUploadedFile("ds.csv", cp1258(chu)))
        self.assertEqual(k["ngay_mo"], datetime.date(2026, 1, 5))
        self.client.get(reverse(URL) + "?huy=1")
        self._mo_mot_dong(SimpleUploadedFile("ds.txt", chu.replace(";", "\t").encode("utf-16")))

    def test_doc_ods(self):
        ns = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
              'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
              'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"')

        def o(chu):
            return f'<table:table-cell office:value-type="string"><text:p>{chu}</text:p></table:table-cell>'

        noi_dung = (f'<office:document-content {ns}><office:body><office:spreadsheet><table:table table:name="DS">'
                    '<table:table-row>' + "".join(o(c) for c in TIEU_DE_MAU[:4]) + '</table:table-row>'
                    '<table:table-row table:number-rows-repeated="2"><table:table-cell table:number-columns-repeated="4"/></table:table-row>'
                    '<table:table-row>' + o("TH") + '<table:table-cell office:value-type="float" office:value="101"/>'
                    + o("Hồ sơ thử") + '<table:table-cell office:value-type="date" office:date-value="2026-01-05"/>'
                    '</table:table-row></table:table></office:spreadsheet></office:body></office:document-content>')
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
            z.writestr("content.xml", noi_dung)
        trang = doc_bang(b.getvalue(), "x.ods")
        self.assertEqual(trang[0][1][1][0], 4)  # dòng trống lặp được đếm: dữ liệu ở dòng 4
        k = self._mo_mot_dong(SimpleUploadedFile("ds.ods", b.getvalue()))
        self.assertEqual(k["ngay_mo"], datetime.date(2026, 1, 5))

    def test_doc_xls_dang_html_va_xml_2003(self):
        html = ("<html><head><meta charset='utf-8'></head><body><table>"
                "<tr><th>Đơn vị</th><th>Mã loại</th><th>Tiêu đề hồ sơ</th></tr>"
                "<tr><td>TH</td><td>101</td><td>Hồ sơ thử</td></tr></table></body></html>")
        self._mo_mot_dong(SimpleUploadedFile("xuat.xls", html.encode("utf-8")))
        self.client.get(reverse(URL) + "?huy=1")
        xml = ('<?xml version="1.0"?><Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" '
               'xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet ss:Name="DS"><Table>'
               '<Row><Cell><Data ss:Type="String">Mã loại</Data></Cell><Cell><Data ss:Type="String">Tiêu đề</Data>'
               '</Cell><Cell ss:Index="4"><Data ss:Type="String">Ngày mở</Data></Cell></Row>'
               '<Row ss:Index="3"><Cell><Data ss:Type="Number">101</Data></Cell><Cell><Data ss:Type="String">'
               'Hồ sơ thử</Data></Cell><Cell ss:Index="4"><Data ss:Type="DateTime">2026-01-05T00:00:00.000</Data>'
               '</Cell></Row></Table></Worksheet></Workbook>')
        k = self._mo_mot_dong(SimpleUploadedFile("xuat.xml", xml.encode("utf-8")))
        self.assertEqual(k["ngay_mo"], datetime.date(2026, 1, 5))

    def test_xlsb_va_mat_khau_bao_cach_luu_lai(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("xl/workbook.bin", b"x")
        self.tai(SimpleUploadedFile("a.xlsb", b.getvalue()))
        self.assertContains(self.xem(), "xlsb")
        ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + "EncryptedPackage".encode("utf-16-le") + b"\0" * 600
        self.tai(SimpleUploadedFile("mk.xlsx", ole))
        self.assertContains(self.xem(), "mật khẩu")
