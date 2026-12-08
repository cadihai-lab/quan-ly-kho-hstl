"""Tên đơn vị ghi ở đầu mẫu biểu."""
from django.test import SimpleTestCase, TestCase

from apps.to_chuc.models import DonVi, ten_in_mau


class TenTrenMauTest(SimpleTestCase):
    def test_bo_chu_agribank_o_dau(self):
        self.assertEqual(ten_in_mau("Agribank Chi nhánh Khánh Hòa"), "Chi nhánh Khánh Hòa")
        self.assertEqual(ten_in_mau("AGRIBANK CHI NHÁNH KHÁNH HÒA"), "CHI NHÁNH KHÁNH HÒA")
        self.assertEqual(ten_in_mau("Chi nhánh Nha Trang Khánh Hòa"), "Chi nhánh Nha Trang Khánh Hòa")
        # chỉ bỏ chữ đứng đầu
        self.assertEqual(ten_in_mau("Chi nhánh Agribank Cam Ranh"), "Chi nhánh Agribank Cam Ranh")
        self.assertEqual(ten_in_mau(""), "")


class TenTrenMauDonViTest(TestCase):
    def test_phong_lay_ten_chi_nhanh_da_bo_agribank(self):
        cn = DonVi.objects.create(ma="CNX", ten="Agribank Chi nhánh Khánh Hòa", loai="CHI_NHANH")
        ph = DonVi.objects.create(ma="THX", ten="Phòng Tổng hợp", loai="PHONG", don_vi_cha=cn)
        self.assertEqual(ph.ten_tren_mau, "Chi nhánh Khánh Hòa")
        self.assertEqual(cn.ten_tren_mau, "Chi nhánh Khánh Hòa")
        cn.refresh_from_db()
        self.assertEqual(cn.ten, "Agribank Chi nhánh Khánh Hòa")  # dữ liệu giữ nguyên
