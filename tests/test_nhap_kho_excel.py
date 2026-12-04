"""Nhập hồ sơ vào kho từ tệp Excel. Dữ liệu thử tự đặt, không dùng dữ liệu khách hàng."""
import datetime
import io

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from openpyxl import Workbook, load_workbook

from apps.ho_so.models import HoSo
from apps.ho_so.nhap_excel import TIEU_DE_MAU
from apps.kho import dich_vu as kho
from apps.kho.models import Hop, ViTri
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.models import PhanCong, VaiTro

from .test_ho_so import CoSo


def tep(*dong, tieu_de=TIEU_DE_MAU):
    wb = Workbook()
    ws = wb.active
    ws.append(tieu_de)
    for d in dong:
        ws.append(list(d))
    b = io.BytesIO()
    wb.save(b)
    return SimpleUploadedFile("nhap_thu.xlsx", b.getvalue())


class NhapKhoExcelTest(CoSo):
    def setUp(self):
        self.kho = ViTri.objects.create(ma="K1", ten="Kho 1", loai="KHO", don_vi_quan_ly=self.th)
        self.ke = ViTri.objects.create(ma="K1-KE1", ten="Kệ 1", loai="KE", vi_tri_cha=self.kho)
        self.tang = ViTri.objects.create(ma="K1-KE1-T1", ten="Tầng 1", loai="NGAN", vi_tri_cha=self.ke)
        self.hop = kho.tao_hop(Hop(ma="H-009", vi_tri=self.tang, don_vi=self.th), self.ql_kho)
        PhanCong.objects.create(nguoi_dung=self.luu_tru, vai_tro=VaiTro.objects.get(ma="QUAN_LY_KHO"))

    def tai(self, f):
        return self.client.post(reverse("nhap_kho_tu_tep"), {"tep": f})

    def test_tep_mau_va_quyen(self):
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("nhap_kho_tep_mau"))
        wb = load_workbook(io.BytesIO(r.content))
        self.assertEqual([c.value for c in wb.active[1]], TIEU_DE_MAU)
        # Chỉ quản lý kho (thiếu quyền nhập dữ liệu cũ) thì không vào được
        self.client.force_login(self.ql_kho)
        self.assertEqual(self.client.get(reverse("nhap_kho_tu_tep")).status_code, 403)

    def test_nhap_thanh_cong(self):
        self.client.force_login(self.luu_tru)
        f = tep(["X-1", "Chứng từ thử 1", "KTNQ", datetime.date(2013, 1, 2), datetime.date(2013, 1, 2), "20 năm",
                 "", 150, "k1-ke1-t1", ""],
                ["X-2", "Hồ sơ thử 2", "TH", "01/2015", "", "", "102", "", "H-009", "ghi chú"],
                ["X-3", "Hồ sơ thử 3", "Phòng Tổng hợp", "", "2016", "", "", "12,", "K1-KE1-T1", ""])
        self.assertRedirects(self.tai(f), reverse("nhap_kho_tu_tep"))
        r = self.client.get(reverse("nhap_kho_tu_tep"))
        self.assertEqual((len(r.context["ket_qua"]), r.context["loi"]), (3, []))
        r = self.client.post(reverse("nhap_kho_tu_tep"), {"nhap": "1"})
        h1, h2, h3 = HoSo.objects.filter(ma__startswith="X-").order_by("ma")
        self.assertEqual((h1.trang_thai, h1.vi_tri, h1.hop, h1.nam_ket_thuc, h1.thoi_han_so_nam, h1.can_ra_soat),
                         ("TRONG_KHO", self.tang, None, 2013, 20, ""))
        self.assertEqual((h1.don_vi, h1.nguon), (self.kt, "DU_LIEU_CU"))
        # Mã loại 102 trong danh mục đang hiệu lực: lấy thời hạn và gắn loại hồ sơ; thiếu năm kết thúc -> rà soát
        self.assertEqual((h2.hop, h2.loai_ho_so, h2.thoi_han_so_nam), (self.hop, self.loai_5, 5))
        self.assertIn("kết thúc", h2.can_ra_soat)
        self.assertIn("thời hạn", h3.can_ra_soat)
        self.assertIn("Số tờ", h3.can_ra_soat)
        self.assertTrue(NhatKyHeThong.objects.filter(hanh_dong="NHAP_DU_LIEU", du_lieu_sau__so_ho_so=3).exists())
        # Cùng tệp không nhập lại
        self.tai(tep(["X-1", "Chứng từ thử 1", "KTNQ", datetime.date(2013, 1, 2), datetime.date(2013, 1, 2),
                      "20 năm", "", 150, "k1-ke1-t1", ""],
                     ["X-2", "Hồ sơ thử 2", "TH", "01/2015", "", "", "102", "", "H-009", "ghi chú"],
                     ["X-3", "Hồ sơ thử 3", "Phòng Tổng hợp", "", "2016", "", "", "12,", "K1-KE1-T1", ""]))
        self.assertEqual(HoSo.objects.filter(ma__startswith="X-").count(), 3)

    def test_loi_chan_khong_ghi_gi(self):
        self.client.force_login(self.luu_tru)
        self.tai(tep(["Y-1", "Thử", "KTNQ", "", "2013", "", "", "", "K1", ""],             # cấp kho
                     ["Y-2", "Thử", "KHONGCO", "", "2013", "", "", "", "K1-KE1-T1", ""],   # sai đơn vị
                     ["Y-3", "Thử", "KTNQ", "", "2013", "10 năm", "102", "", "K1-KE1-T1", ""],  # thời hạn lệch mã loại
                     ["Y-4", "Thử", "KTNQ", "", "2013", "", "", "", "K1-KE1-T1", ""],
                     ["y-4", "Thử", "KTNQ", "", "2013", "", "", "", "K1-KE1-T1", ""],      # trùng mã trong tệp
                     ["Y-5", "(Ví dụ, xóa dòng này) x", "KTNQ", "", "", "", "", "", "K1-KE1-T1", ""],
                     ["", "Thiếu mã", "KTNQ", "", "", "", "", "", "K1-KE1-T1", ""]))
        r = self.client.get(reverse("nhap_kho_tu_tep"))
        self.assertEqual(len(r.context["loi"]), 6)
        self.assertNotContains(r, 'name="nhap"')
        self.client.post(reverse("nhap_kho_tu_tep"), {"nhap": "1"})
        self.assertFalse(HoSo.objects.filter(ma__istartswith="Y-").exists())

    def test_trung_ma_da_co(self):
        HoSo.objects.create(ma="Z-1", tieu_de="Có sẵn", don_vi=self.kt, nguoi_tao=self.luu_tru,
                            nguon="DU_LIEU_CU", trang_thai="DA_NOP_LUU")
        self.client.force_login(self.luu_tru)
        self.tai(tep(["z-1", "Thử", "KTNQ", "", "2013", "", "", "", "K1-KE1-T1", ""]))
        r = self.client.get(reverse("nhap_kho_tu_tep"))
        self.assertIn("đã có", r.context["loi"][0])
