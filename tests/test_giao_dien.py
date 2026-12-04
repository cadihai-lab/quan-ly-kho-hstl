"""Kiểm thử khung giao diện mới và trang Tổng quan. Dữ liệu thử tự đặt."""
from django.urls import reverse

from .test_khai_thac import KhaiThacCoSo


class TongQuanTest(KhaiThacCoSo):
    def _so(self, r, ten):
        return next(t["so"] for t in r.context["the_so"] if t["ten"] == ten)

    def test_so_lieu_theo_pham_vi(self):
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("trang_chu"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual((self._so(r, "Hồ sơ đang quản lý"), self._so(r, "Trong kho")), (2, 2))
        # Người dùng phòng khác không thấy hồ sơ của phòng TH trên trang tổng quan
        self.client.force_login(self.nguoi_dung)
        r = self.client.get(reverse("trang_chu"))
        self.assertEqual(self._so(r, "Hồ sơ đang quản lý"), 0)

    def test_viec_can_xu_ly_theo_vai_tro(self):
        p = self.phieu()
        from apps.khai_thac import dich_vu as kt

        kt.gui(p, p.nguoi_lap)
        self.client.force_login(self.ql_kho)
        viec = {v["ten"]: v["so"] for v in self.client.get(reverse("trang_chu")).context["viec"]}
        self.assertEqual(viec["Phiếu yêu cầu chờ kiểm tra"], 1)
        self.assertNotIn("Phiếu yêu cầu chờ duyệt", viec)
        self.client.force_login(self.lanh_dao)
        viec = {v["ten"]: v["so"] for v in self.client.get(reverse("trang_chu")).context["viec"]}
        self.assertEqual(viec["Phiếu yêu cầu chờ duyệt"], 0)

    def test_menu_an_theo_quyen(self):
        self.client.force_login(self.nguoi_dung)
        html = self.client.get(reverse("trang_chu")).content.decode()
        self.assertIn('id="thanh-ben"', html)
        self.assertNotIn(reverse("nhat_ky_ds"), html)
        self.assertNotIn(reverse("bao_cao_thong_ke"), html)

    def test_trang_khong_dang_nhap_khong_co_khung(self):
        r = self.client.get(reverse("dang_nhap"))
        self.assertNotContains(r, 'id="thanh-ben"')
        self.assertContains(r, "trang-dang-nhap")
