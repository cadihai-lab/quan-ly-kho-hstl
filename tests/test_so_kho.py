"""Sổ M09 (ra vào kho) và M11 (bàn giao chìa khóa) trên hệ thống, duyệt/xác nhận điện tử."""
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.kho.models import SoBanGiaoChiaKhoa, SoRaVaoKho, ViTri
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.models import NguoiDung, PhanCong, VaiTro
from apps.to_chuc.models import DonVi

MK = "MatKhauThu@2026"


class SoKho(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cn = DonVi.objects.create(ma="CN", ten="Chi nhánh thử", loai="CHI_NHANH")
        cls.th = DonVi.objects.create(ma="TH", ten="Phòng Tổng hợp", loai="PHONG", don_vi_cha=cls.cn)
        cls.ql = cls.tao("qlkho", "QUAN_LY_KHO")
        cls.ld = cls.tao("lanhdao", "LANH_DAO_LUU_TRU", chuc_vu="Trưởng phòng")
        cls.nsd = cls.tao("nsd", "NGUOI_SU_DUNG")
        cls.kho = ViTri.objects.create(ma="K1", ten="Kho thử", loai="KHO")

    @classmethod
    def tao(cls, ten, vai_tro, chuc_vu=""):
        u = NguoiDung(username=ten, ho_ten=ten.upper(), chuc_vu=chuc_vu, don_vi=cls.th, bat_buoc_doi_mat_khau=False)
        u.set_password(MK)
        u.save()
        PhanCong.objects.create(nguoi_dung=u, vai_tro=VaiTro.objects.get(ma=vai_tro))
        return u

    def dang_nhap(self, u):
        self.client.force_login(u)

    def ghi_m09(self):
        self.dang_nhap(self.ql)
        r = self.client.post(reverse("so_ra_vao"), {"kho": self.kho.pk, "ngay": "2026-12-05", "gio_vao": "08:00",
                                                    "muc_dich": "Tra tìm hồ sơ", "ho_ten": "Người A"})
        self.assertEqual(r.status_code, 302)
        return SoRaVaoKho.objects.get()

    def test_ghi_duyet_m09(self):
        o = self.ghi_m09()
        self.assertEqual(o.trang_thai, "CHO_DUYET")
        # người ghi (quản lý kho) không có quyền duyệt
        r = self.client.post(reverse("so_ra_vao_duyet", args=[o.pk]), {"ket_qua": "duyet"})
        self.assertNotEqual(r.status_code, 302)
        self.dang_nhap(self.ld)
        self.client.post(reverse("so_ra_vao_duyet", args=[o.pk]), {"ket_qua": "duyet"})
        o.refresh_from_db()
        self.assertEqual(o.trang_thai, "DA_DUYET")
        self.assertEqual(o.nguoi_duyet, self.ld)
        self.assertEqual(o.lanh_dao_duyet, "LANHDAO, Trưởng phòng")
        self.assertTrue(NhatKyHeThong.objects.filter(doi_tuong="kho.SoRaVaoKho", mo_ta__startswith="Duyệt").exists())
        # duyệt lần hai không đổi
        self.client.post(reverse("so_ra_vao_duyet", args=[o.pk]), {"ket_qua": "tu_choi", "ly_do": "x"})
        o.refresh_from_db()
        self.assertEqual(o.trang_thai, "DA_DUYET")

    def test_tu_choi_can_ly_do(self):
        o = self.ghi_m09()
        self.dang_nhap(self.ld)
        self.client.post(reverse("so_ra_vao_duyet", args=[o.pk]), {"ket_qua": "tu_choi"})
        o.refresh_from_db()
        self.assertEqual(o.trang_thai, "CHO_DUYET")
        self.client.post(reverse("so_ra_vao_duyet", args=[o.pk]), {"ket_qua": "tu_choi", "ly_do": "Không có tờ trình"})
        o.refresh_from_db()
        self.assertEqual((o.trang_thai, o.ly_do_tu_choi), ("TU_CHOI", "Không có tờ trình"))

    def test_khong_tu_duyet(self):
        PhanCong.objects.create(nguoi_dung=self.ld, vai_tro=VaiTro.objects.get(ma="QUAN_LY_KHO"))
        self.dang_nhap(self.ld)
        self.client.post(reverse("so_ra_vao"), {"kho": self.kho.pk, "ngay": "2026-12-05", "gio_vao": "08:00",
                                                "muc_dich": "Kiểm tra", "ho_ten": "Người B"})
        o = SoRaVaoKho.objects.get()
        self.client.post(reverse("so_ra_vao_duyet", args=[o.pk]), {"ket_qua": "duyet"})
        o.refresh_from_db()
        self.assertEqual(o.trang_thai, "CHO_DUYET")

    def test_gio_ra_mot_lan_va_khong_xoa(self):
        o = self.ghi_m09()
        self.client.post(reverse("so_ra_vao_gio_ra", args=[o.pk]), {"gio_ra": "07:00"})
        o.refresh_from_db()
        self.assertIsNone(o.gio_ra)  # trước giờ vào
        self.client.post(reverse("so_ra_vao_gio_ra", args=[o.pk]), {"gio_ra": "09:30"})
        self.client.post(reverse("so_ra_vao_gio_ra", args=[o.pk]), {"gio_ra": "10:30"})
        o.refresh_from_db()
        self.assertEqual(o.gio_ra.strftime("%H:%M"), "09:30")
        with self.assertRaises(ValidationError):
            o.delete()

    def test_in_va_doi_chieu(self):
        o = self.ghi_m09()
        r = self.client.get(reverse("so_ra_vao") + "?in=1")
        self.assertContains(r, "Mẫu: M09")
        self.assertContains(r, "CHI NHÁNH THỬ")
        self.assertContains(r, "<svg")
        self.assertContains(r, "Sổ được đánh số trang và đóng dấu giáp lai.")
        r = self.client.get(reverse("so_kho_xac_minh", args=[o.ma_xac_minh]))
        self.assertContains(r, "Người A")
        self.dang_nhap(self.nsd)
        r = self.client.get(reverse("so_kho_xac_minh", args=[o.ma_xac_minh]))
        self.assertNotContains(r, "Người A", status_code=r.status_code)

    def test_nguoi_dung_thuong_khong_ghi(self):
        self.dang_nhap(self.nsd)
        self.client.post(reverse("so_ra_vao"), {"kho": self.kho.pk, "ngay": "2026-12-05", "gio_vao": "08:00",
                                                "muc_dich": "x", "ho_ten": "y"})
        self.assertFalse(SoRaVaoKho.objects.exists())

    def test_m11_xac_nhan(self):
        self.dang_nhap(self.ql)
        r = self.client.post(reverse("so_chia_khoa"), {"kho": self.kho.pk, "thoi_gian": "2026-12-05T08:00",
                                                       "loai": "DU_PHONG", "ly_do": "Gửi dự phòng",
                                                       "nguoi_quan_ly_kho": "QL", "nguoi_nhan": self.ld.pk})
        self.assertEqual(r.status_code, 200)  # thiếu người giữ dự phòng
        self.client.post(reverse("so_chia_khoa"), {"kho": self.kho.pk, "thoi_gian": "2026-12-05T08:00",
                                                   "loai": "DU_PHONG", "ly_do": "Gửi dự phòng",
                                                   "nguoi_quan_ly_kho": "QL", "nguoi_giu_du_phong": "LĐ, Phó GĐ",
                                                   "nguoi_nhan": self.ld.pk})
        o = SoBanGiaoChiaKhoa.objects.get()
        # người khác không xác nhận thay
        self.client.post(reverse("so_chia_khoa_xac_nhan", args=[o.pk]))
        o.refresh_from_db()
        self.assertIsNone(o.thoi_diem_xac_nhan)
        self.dang_nhap(self.ld)
        self.client.post(reverse("so_chia_khoa_xac_nhan", args=[o.pk]))
        o.refresh_from_db()
        self.assertIsNotNone(o.thoi_diem_xac_nhan)
        r = self.client.get(reverse("so_chia_khoa") + "?in=1")
        self.assertContains(r, "Mẫu: M11")
        self.assertContains(r, "xác nhận trên hệ thống")
        with self.assertRaises(ValidationError):
            o.save()
