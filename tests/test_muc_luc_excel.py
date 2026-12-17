"""Nhập mục lục (M02) từ Excel và tệp Excel mẫu ở mọi chỗ nhập bằng Excel.

Dữ liệu thử tự đặt, hư cấu; không dùng tên, CIF của khách hàng thật.
"""
import datetime
import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from openpyxl import Workbook, load_workbook

from apps.danh_muc import dich_vu as dm
from apps.ho_so import so_cu
from apps.ho_so.models import DotNopLuu, HoSo, VanBanHoSo
from apps.ho_so.muc_luc_excel import TIEU_DE_MAU
from apps.nhat_ky.models import NhatKyHeThong

from .test_ho_so import CoSo

TT = HoSo.TrangThai


def tep(*dong, tieu_de=TIEU_DE_MAU, ten="muc_luc_thu.xlsx"):
    wb = Workbook()
    ws = wb.active
    ws.append(tieu_de)
    for d in dong:
        ws.append(list(d))
    b = io.BytesIO()
    wb.save(b)
    return SimpleUploadedFile(ten, b.getvalue())


def dong(ma="", stt="", so="", ngay="", trich_yeu="", tac_gia="", to_so="", ghi_chu="", kh="", cif="", tk="", dv=""):
    return [ma, stt, so, ngay, trich_yeu, tac_gia, to_so, ghi_chu, kh, cif, tk, dv]


class MucLucExcelTest(CoSo):
    def setUp(self):
        self.h1 = self.ho_so("THU-0001", self.kt)
        self.h2 = self.ho_so("THU-0002", self.th)
        VanBanHoSo.objects.create(ho_so=self.h1, stt=1, so_ky_hieu="01/TB", trich_yeu="Thông báo có sẵn",
                                  ngay=datetime.date(2024, 1, 2))

    def ho_so(self, ma, don_vi, trang_thai=TT.DA_NOP_LUU):
        return HoSo.objects.create(ma=ma, tieu_de=f"Hồ sơ thử {ma}", don_vi=don_vi, trang_thai=trang_thai,
                                   nguon=HoSo.Nguon.DU_LIEU_CU, nguoi_tao=self.luu_tru)

    def tai(self, f, url=None):
        return self.client.post(url or reverse("muc_luc_nhap_excel"), {"tep": f})

    def xem(self, url=None):
        return self.client.get(url or reverse("muc_luc_nhap_excel"))

    def test_tep_mau_dong_vi_du_bi_chan(self):
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("muc_luc_tep_mau"))
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual([c.value for c in wb.worksheets[0][1]], TIEU_DE_MAU)
        self.assertIn("Huong dan", wb.sheetnames)
        # Tải nguyên tệp mẫu: mọi dòng ví dụ bị báo lỗi, không ghi gì
        self.tai(SimpleUploadedFile("mau.xlsx", r.content))
        r = self.xem()
        self.assertEqual(len(r.context["ket_qua"]), 0)
        self.assertEqual(len(r.context["loi"]), 3)
        self.assertTrue(all("ví dụ" in l for l in r.context["loi"]))
        self.client.post(reverse("muc_luc_nhap_excel"), {"nhap": "1"})
        self.assertEqual(VanBanHoSo.objects.count(), 1)

    def test_nhap_nhieu_ho_so_thanh_cong(self):
        self.client.force_login(self.luu_tru)
        f = tep(dong("thu-0001", "", "VD0001", "04/12/2024", "Giấy đề nghị phát hành thẻ", "Lê Văn Thử - PGĐ", 3,
                     "Bản gốc", "Phạm Thị Hư Cấu", "0000123"),
                dong("THU-0001", 7, "", datetime.date(2024, 12, 5), "Hợp đồng thử", tk="VD-HD-9"),
                dong("THU-0002", "", "", "", "Quyết định thử", ghi_chu="Bản sao"))
        self.assertRedirects(self.tai(f), reverse("muc_luc_nhap_excel"))
        r = self.xem()
        self.assertEqual((len(r.context["ket_qua"]), r.context["loi"], r.context["so_ho_so"]), (3, [], 2))
        self.client.post(reverse("muc_luc_nhap_excel"), {"nhap": "1"})
        v = list(self.h1.van_ban.order_by("stt"))
        # Số TT trống -> số tiếp theo số lớn nhất của hồ sơ và của tệp
        self.assertEqual([x.stt for x in v], [1, 7, 8])
        v = [v[0], v[2], v[1]]
        self.assertEqual(v[1].trich_yeu, "Giấy đề nghị phát hành thẻ. KH: Phạm Thị Hư Cấu. CIF: 0000123")
        self.assertEqual((v[1].ngay, v[1].to_so, v[1].nguoi_ghi), (datetime.date(2024, 12, 4), "3", self.luu_tru))
        self.assertIn("pham thi hu cau", v[1].tim_kiem)
        self.assertEqual((v[2].so_ky_hieu, v[2].ngay), ("VD-HD-9", datetime.date(2024, 12, 5)))
        self.assertEqual(list(self.h2.van_ban.values_list("stt", "ghi_chu")), [(1, "Bản sao")])
        nk = NhatKyHeThong.objects.get(hanh_dong="NHAP_DU_LIEU", du_lieu_sau__kieu="muc_luc_excel")
        self.assertEqual((nk.du_lieu_sau["so_van_ban"], nk.du_lieu_sau["so_ho_so"]), (3, 2))
        self.assertEqual(NhatKyHeThong.objects.filter(hanh_dong="TAO", doi_tuong="ho_so.HoSo",
                                                      mo_ta__contains="mục lục").count(), 2)
        # Cùng tệp: không nhập lại
        r = self.tai(tep(dong("thu-0001", "", "VD0001", "04/12/2024", "Giấy đề nghị phát hành thẻ", "Lê Văn Thử - PGĐ",
                              3, "Bản gốc", "Phạm Thị Hư Cấu", "0000123"),
                         dong("THU-0001", 7, "", datetime.date(2024, 12, 5), "Hợp đồng thử", tk="VD-HD-9"),
                         dong("THU-0002", "", "", "", "Quyết định thử", ghi_chu="Bản sao")))
        self.assertEqual(VanBanHoSo.objects.count(), 4)

    def test_loi_tung_dong_khong_ghi_gi(self):
        self.client.force_login(self.luu_tru)
        self.tai(tep(dong("THU-0001", 1, trich_yeu="Trùng Số TT đã có"),
                     dong("THU-0001", 5, trich_yeu="Văn bản A"),
                     dong("THU-0001", 5, trich_yeu="Văn bản B"),                       # Số TT trùng trong tệp
                     dong("THU-0001", "", "01/TB", "02/01/2024", "Thông báo có sẵn"),  # trùng nội dung đã có
                     dong("THU-0002", "", "", "31/02/2024", "Ngày sai"),
                     dong("KHONG-CO", "", trich_yeu="Mã không có"),
                     dong("THU-0002", "x", trich_yeu="Số TT sai"),
                     dong("THU-0002", "", so="5/QĐ"),                                   # thiếu trích yếu
                     dong("", 3, trich_yeu="Thiếu mã"),
                     dong("THU-0002", "", trich_yeu="Lặp", so="9"),
                     dong("THU-0002", "", trich_yeu="Lặp", so="9")))
        r = self.xem()
        loi = " | ".join(r.context["loi"])
        for chu in ("Dòng 2: Số TT 1 đã có", "Dòng 4: Số TT 5 trùng với dòng 3", "Dòng 5: văn bản này đã có",
                    "Dòng 6: ngày văn bản '31/02/2024'", "Dòng 7: không tìm thấy hồ sơ mã 'KHONG-CO'",
                    "Dòng 8: Số TT 'x'", "Dòng 9: thiếu Tên loại", "Dòng 10: thiếu Mã hồ sơ",
                    "Dòng 12: trùng nội dung với dòng 11"):
            self.assertIn(chu, loi)
        self.assertEqual(len(r.context["loi"]), 9)
        self.client.post(reverse("muc_luc_nhap_excel"), {"nhap": "1"})
        self.assertEqual(VanBanHoSo.objects.count(), 1)

    def test_ma_trung_giua_don_vi_can_cot_don_vi(self):
        self.ho_so("THU-0001", self.th)
        self.client.force_login(self.luu_tru)
        self.tai(tep(dong("THU-0001", trich_yeu="Văn bản X")))
        self.assertIn("ghi thêm cột Đơn vị", self.xem().context["loi"][0])
        self.client.get(reverse("muc_luc_nhap_excel") + "?huy=1")
        self.tai(tep(dong("THU-0001", trich_yeu="Văn bản X", dv="TH")))
        r = self.xem()
        self.assertEqual((r.context["loi"], r.context["ket_qua"][0]["hs"].don_vi), ([], self.th))

    def test_quyen(self):
        # Người sử dụng thường: không vào trang
        self.client.force_login(self.nsd)
        self.assertEqual(self.xem().status_code, 403)
        # Phòng lập hồ sơ: không bổ sung mục lục hồ sơ đã trong kho
        self.client.force_login(self.lap_th)
        self.assertEqual(self.xem().status_code, 200)
        self.assertEqual(self.client.get(reverse("ho_so_muc_luc_excel", args=[self.h2.pk])).status_code, 403)
        self.tai(tep(dong("THU-0002", trich_yeu="Văn bản X")))
        self.assertIn("chỉ cán bộ lưu trữ", self.xem().context["loi"][0])
        # Hồ sơ đã hủy: lưu trữ cũng không bổ sung
        self.client.force_login(self.luu_tru)
        HoSo.objects.filter(pk=self.h2.pk).update(trang_thai=TT.DA_HUY)
        self.assertEqual(self.client.get(reverse("ho_so_muc_luc_excel", args=[self.h2.pk])).status_code, 403)

    def test_nhap_tu_trang_ho_so_dang_lap(self):
        self.client.force_login(self.lap_th)
        self.client.post(reverse("ho_so_mo"), {"don_vi": self.th.pk, "loai_ho_so": self.loai_vv.pk,
                                               "tieu_de": "Hồ sơ đang lập thử", "ngay_mo": "2026-12-01",
                                               "hinh_thuc": "GIAY"})
        hs = HoSo.objects.get(tieu_de="Hồ sơ đang lập thử")
        r = self.client.get(reverse("ho_so_lap", args=[hs.pk]))
        self.assertContains(r, reverse("ho_so_muc_luc_excel", args=[hs.pk]))
        url = reverse("ho_so_muc_luc_excel", args=[hs.pk])
        self.assertRedirects(self.tai(tep(dong("", "", "1/TB", "01/12/2026", "Thông báo một"),
                                          dong("", "", "2/TB", "02/12/2026", "Thông báo hai")), url), url)
        r = self.client.post(url, {"nhap": "1"})
        self.assertRedirects(r, reverse("ho_so_lap", args=[hs.pk]))
        self.assertEqual(list(hs.van_ban.values_list("stt", flat=True)), [1, 2])
        # Phòng khác không vào được trang của hồ sơ này
        self.client.force_login(self.lap_kt)
        self.assertIn(self.client.get(url).status_code, (403, 404))
        # Đã gửi nộp lưu: phòng không bổ sung nữa
        dot = DotNopLuu.objects.create(don_vi=self.th, nguoi_lap=self.lap_th, trang_thai="CHO_TIEP_NHAN")
        HoSo.objects.filter(pk=hs.pk).update(dot_nop_luu=dot)
        self.client.force_login(self.lap_th)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_nut_tren_trang_chi_tiet(self):
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("ho_so_chi_tiet", args=[self.h1.pk]))
        self.assertContains(r, reverse("ho_so_muc_luc_excel", args=[self.h1.pk]))
        self.client.force_login(self.lap_kt)
        r = self.client.get(reverse("ho_so_chi_tiet", args=[self.h1.pk]))
        self.assertNotContains(r, reverse("ho_so_muc_luc_excel", args=[self.h1.pk]))


class TepMauKhacTest(CoSo):
    """Mỗi chỗ nhập bằng Excel có tệp mẫu; dòng ví dụ của tệp mẫu không bao giờ được nhập."""

    def tai_mau(self, ten_url, nguoi):
        self.client.force_login(nguoi)
        r = self.client.get(reverse(ten_url))
        self.assertEqual(r.status_code, 200)
        self.assertIn("spreadsheetml", r["Content-Type"])
        wb = load_workbook(io.BytesIO(r.content))
        self.assertIn("Huong dan", wb.sheetnames)
        return r.content

    def test_mau_dot_nop_luu(self):
        noi_dung = self.tai_mau("dot_tep_mau", self.lap_th)
        dot = DotNopLuu.objects.create(don_vi=self.th, nguoi_lap=self.lap_th)
        r = self.client.post(reverse("dot_nhap_tep", args=[dot.pk]), {"tep": SimpleUploadedFile("m.xlsx", noi_dung)})
        self.assertEqual(len(r.context["loi"]), 2)
        self.assertTrue(all("ví dụ" in l for l in r.context["loi"]))
        self.assertContains(self.client.get(reverse("dot_nhap_tep", args=[dot.pk])), reverse("dot_tep_mau"))
        # Tệp điền theo mẫu (tiêu đề tiếng Việt, ngày dạng ô ngày) nhập được
        wb = load_workbook(io.BytesIO(noi_dung))
        ws = wb.worksheets[0]
        ws.delete_rows(2, 2)
        ws.append(["101", "Báo cáo thử", datetime.date(2025, 1, 2), datetime.date(2025, 12, 31), 12, "Giấy", "", "",
                   ""])
        b = io.BytesIO()
        wb.save(b)
        r = self.client.post(reverse("dot_nhap_tep", args=[dot.pk]), {"tep": SimpleUploadedFile("m.xlsx", b.getvalue())})
        self.assertEqual(r.status_code, 302)
        h = dot.ho_so.get()
        self.assertEqual((h.thoi_gian_bat_dau, h.thoi_gian_ket_thuc, h.so_to_trang), ("02/01/2025", "31/12/2025", 12))

    def test_mau_danh_muc(self):
        noi_dung = self.tai_mau("danh_muc_tep_mau", self.luu_tru)
        ds, loi = dm.kiem_tra_dong(dm.doc_tep(SimpleUploadedFile("dm.xlsx", noi_dung)))
        self.assertEqual((ds, len(loi)), ([], 2))
        self.assertIn("ví dụ", loi[0])

    def test_mau_so_cu(self):
        noi_dung = self.tai_mau("so_cu_tep_mau", self.luu_tru)
        trang = so_cu.doc_so_cu(io.BytesIO(noi_dung))
        self.assertEqual((trang["So cu"]["dong"], trang["So cu"]["bo_qua"]), ([], 2))
        self.assertContains(self.client.get(reverse("du_lieu_cu")), reverse("so_cu_tep_mau"))
        self.client.force_login(self.nsd)
        self.assertEqual(self.client.get(reverse("so_cu_tep_mau")).status_code, 403)

    def test_mau_nhap_kho_co_nut(self):
        from apps.tai_khoan.models import PhanCong, VaiTro

        PhanCong.objects.create(nguoi_dung=self.luu_tru, vai_tro=VaiTro.objects.get(ma="QUAN_LY_KHO"))
        self.client.force_login(self.luu_tru)
        self.assertContains(self.client.get(reverse("nhap_kho_tu_tep")), "Tải file Excel mẫu")
