"""Kiểm thử phạm vi theo chi nhánh: hồ sơ của chi nhánh nào thì người của chi nhánh đó mới xem, nhập được."""
from django.urls import reverse

from apps.ho_so.models import DotNopLuu, HoSo
from apps.to_chuc.models import DonVi

from .test_ho_so import CoSo


class PhamViChiNhanhTest(CoSo):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.cr = DonVi.objects.create(ma="CR", ten="Chi nhánh Cam Ranh", loai="CHI_NHANH", don_vi_cha=cls.cn)
        cls.cr_kt = DonVi.objects.create(ma="CR-KTNQ", ten="Phòng KTNQ Cam Ranh", loai="PHONG", don_vi_cha=cls.cr)
        cls.nt = DonVi.objects.create(ma="NT", ten="Chi nhánh Nha Trang", loai="CHI_NHANH", don_vi_cha=cls.cn)
        cls.nt_kt = DonVi.objects.create(ma="NT-KTNQ", ten="Phòng KTNQ Nha Trang", loai="PHONG", don_vi_cha=cls.nt)
        cls.lap_cr = cls.tao("lapcr", "CAN_BO_LAP_HO_SO", cls.cr_kt)
        cls.luu_cr = cls.tao("luucr", "CAN_BO_LUU_TRU", cls.cr)
        cls.lanh_dao_cr = cls.tao("lanhdaocr", "LANH_DAO_LUU_TRU", cls.cr)
        cls.toan = cls.tao("toanquyen", "CAN_BO_LUU_TRU")  # không giới hạn đơn vị

    def setUp(self):
        self.dot_cr = self.dot_co_ho_so(2, don_vi=self.cr_kt, nguoi=self.lap_cr)
        self.dot_nt = self.dot_co_ho_so(3, don_vi=self.nt_kt, nguoi=self.lap_kt)
        self.dot_th = self.dot_co_ho_so(1, don_vi=self.th, nguoi=self.lap_th)

    def test_nguoi_chi_nhanh_chi_thay_ho_so_chi_nhanh_minh(self):
        hs_nt = HoSo.objects.filter(don_vi=self.nt_kt).first()
        hs_cr = HoSo.objects.filter(don_vi=self.cr_kt).first()
        for nguoi in (self.luu_cr, self.lanh_dao_cr, self.lap_cr):
            self.client.force_login(nguoi)
            self.assertEqual(self.client.get(reverse("ho_so_chi_tiet", args=[hs_cr.pk])).status_code, 200, nguoi)
            self.assertIn(self.client.get(reverse("ho_so_chi_tiet", args=[hs_nt.pk])).status_code, (403, 404), nguoi)
            r = self.client.get(reverse("ho_so_ds"))
            self.assertContains(r, "Hồ sơ thử 0")  # hồ sơ của chính chi nhánh
            self.assertEqual(r.content.decode().count("Hồ sơ thử"), HoSo.objects.filter(don_vi=self.cr_kt).count(),
                             nguoi)

    def test_toan_quyen_thay_het(self):
        self.client.force_login(self.toan)
        for hs in HoSo.objects.all():
            self.assertEqual(self.client.get(reverse("ho_so_chi_tiet", args=[hs.pk])).status_code, 200)

    def test_dot_nop_luu_chi_trong_chi_nhanh(self):
        self.client.force_login(self.luu_cr)
        r = self.client.get(reverse("dot_nop_luu_ds"))
        self.assertContains(r, reverse("dot_nop_luu_chi_tiet", args=[self.dot_cr.pk]))
        self.assertNotContains(r, reverse("dot_nop_luu_chi_tiet", args=[self.dot_nt.pk]))
        self.assertNotContains(r, reverse("dot_nop_luu_chi_tiet", args=[self.dot_th.pk]))
        self.assertIn(self.client.get(reverse("dot_nop_luu_chi_tiet", args=[self.dot_nt.pk])).status_code, (403, 404))

    def test_lap_dot_chi_cho_don_vi_cua_minh(self):
        self.client.force_login(self.lap_cr)
        r = self.client.get(reverse("dot_nop_luu_them"))
        self.assertContains(r, "Phòng KTNQ Cam Ranh")
        self.assertNotContains(r, "Phòng KTNQ Nha Trang")
        so_dot = DotNopLuu.objects.count()
        self.client.post(reverse("dot_nop_luu_them"), {"don_vi": self.nt_kt.pk})
        self.assertEqual(DotNopLuu.objects.count(), so_dot)

    def test_thong_ke_chi_tinh_trong_pham_vi(self):
        self.client.force_login(self.luu_cr)
        r = self.client.get(reverse("bao_cao_thong_ke"), {"tu": "2020-01-01", "den": "2030-12-31"})
        self.assertEqual(r.status_code, 200)
        sl = r.context["sl"]
        ma = {d["ma"] for d in sl["theo_dv"]}
        self.assertFalse(ma - {"CR-KTNQ", "CR"}, ma)
        self.assertIsNone(sl["kho"])  # sức chứa kho là số liệu toàn chi nhánh
        # chọn đơn vị ngoài phạm vi: bị từ chối (không có trong danh sách chọn)
        r = self.client.get(reverse("bao_cao_thong_ke"),
                            {"tu": "2020-01-01", "den": "2030-12-31", "don_vi": self.nt_kt.pk})
        self.assertIsNone(r.context["sl"])
        # người xem toàn chi nhánh vẫn thấy mọi đơn vị
        self.client.force_login(self.toan)
        r = self.client.get(reverse("bao_cao_thong_ke"), {"tu": "2020-01-01", "den": "2030-12-31"})
        self.assertIsNotNone(r.context["sl"]["kho"])
