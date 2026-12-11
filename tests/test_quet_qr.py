"""Kiểm thử nhãn QR từng hồ sơ và quét QR hồ sơ khi kiểm kê, tra cứu. Dữ liệu thử tự đặt."""
from urllib.parse import quote

from django.urls import reverse

from apps.kho.models import ViTri
from apps.nhat_ky.models import NhatKyHeThong

from .test_kiem_ke import KiemKeCoSo


class QuetQrHoSoTest(KiemKeCoSo):
    def test_quet_ma_ho_so_mo_dung_hop_khi_kiem_ke(self):
        dot = self.dot()
        hs = self.hs[0]
        hk = self.dong(dot, hs).hop_kiem_ke
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("kiem_ke_chi_tiet", args=[dot.pk]), {"hop": hs.ma.lower()})
        self.assertRedirects(r, reverse("kiem_ke_hop", args=[dot.pk, hk.pk]) + "?quet=" + quote(hs.ma.lower()))
        r = self.client.get(reverse("kiem_ke_hop", args=[dot.pk, hk.pk]))
        self.assertContains(r, f'data-ma="{hs.ma.upper()}"')
        self.assertContains(r, 'id="quet-ho-so"')

    def test_nhan_qr_ho_so_theo_vi_tri_va_quyen(self):
        k = ViTri.objects.get(ma="K1")
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("ho_so_nhan_qr"), {"vi_tri": k.pk})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(sorted(n["hs"].pk for n in r.context["nhan"]), sorted(h.pk for h in self.hs))
        self.assertTrue(NhatKyHeThong.objects.filter(hanh_dong="IN_NHAN", doi_tuong="ho_so.HoSo").exists())
        self.assertContains(r, "Thời hạn:")
        self.assertNotContains(r, "Hết hạn")
        # Người dùng thường không in nhãn
        self.client.force_login(self.nguoi_dung)
        self.assertEqual(self.client.get(reverse("ho_so_nhan_qr"), {"id": self.hs[0].pk}).status_code, 403)

    def test_tra_cuu_dung_ma_mo_luon_ho_so(self):
        self.client.force_login(self.luu_tru)
        hs = self.hs[1]
        self.assertRedirects(self.client.get(reverse("ho_so_ds"), {"q": hs.ma, "qr": "1"}),
                             reverse("ho_so_chi_tiet", args=[hs.pk]))
        # Gõ đúng nguyên mã (không qua nút quét) cũng mở thẳng hồ sơ (anh Long chọn 11/12/2026); kèm bộ lọc khác
        # hoặc gõ một phần mã thì vẫn ra danh sách.
        self.assertRedirects(self.client.get(reverse("ho_so_ds"), {"q": hs.ma}), reverse("ho_so_chi_tiet", args=[hs.pk]))
        self.assertEqual(self.client.get(reverse("ho_so_ds"), {"q": hs.ma, "trang_thai": "TRONG_KHO"}).status_code, 200)
        self.assertEqual(self.client.get(reverse("ho_so_ds"), {"q": hs.ma[:-1]}).status_code, 200)
