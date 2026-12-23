"""Mở thẳng địa chỉ chỉ nhận gửi biểu mẫu, và giới hạn dung lượng tệp trên trang (dữ liệu thử tự đặt)."""
from django.test import override_settings
from django.urls import reverse

from apps.tai_khoan.phuong_thuc import trang_cha

from .test_xet_huy import XetHuyCoSo


class GuiBieuMauTest(XetHuyCoSo):
    def setUp(self):
        super().setUp()
        self.d = self.dot(chi_nhanh=self.cn)
        self.tep_url = reverse("dot_xet_huy_tep", args=[self.d.pk])
        self.dot_url = reverse("dot_xet_huy_chi_tiet", args=[self.d.pk])

    def test_het_phien_khi_tai_tep_len(self):
        """Hết phiên, bấm Tải lên, đăng nhập lại: về trang có hướng dẫn và nút mở lại đợt, không phải trang trắng."""
        r = self.client.post(self.tep_url, {"loai": "M16"})
        self.assertRedirects(r, f"{reverse('dang_nhap')}?next={self.tep_url}")
        self.client.force_login(self.luu_tru)
        r = self.client.get(self.tep_url)
        self.assertContains(r, f'href="{self.dot_url}">Mở lại trang trước đó', status_code=405)
        self.assertEqual(r["Allow"], "POST")

    def test_chua_dang_nhap(self):
        self.assertContains(self.client.get(self.tep_url), "chưa được ghi", status_code=405)

    def test_trang_cha(self):
        self.assertEqual(trang_cha("/xet-huy/1/thanh-vien/2/bo/"), "/xet-huy/1/thanh-vien/")
        self.assertEqual(trang_cha("/xet-huy/1/thanh-vien/"), "/xet-huy/1/")
        self.assertEqual(trang_cha("/khong-co/abc/"), "/")

    @override_settings(TEP_TAI_LEN_TOI_DA_MB=7)
    def test_trang_co_gioi_han_tep(self):
        self.client.force_login(self.luu_tru)
        self.assertContains(self.client.get(self.dot_url), 'data-toi-da-mb="7"')
