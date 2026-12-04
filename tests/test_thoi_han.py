"""Sửa thời hạn bảo quản từng hồ sơ và theo lô (yêu cầu 04/12/2026). Dữ liệu thử tự đặt."""
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.ho_so import thoi_han
from apps.ho_so.models import HoSo
from apps.nhat_ky.models import NhatKyHeThong
from apps.xet_huy import dich_vu as xh

from .test_xet_huy import XetHuyCoSo

HS = HoSo.TrangThai


class DichVuTest(XetHuyCoSo):
    def test_nhap_tay_bat_buoc_can_cu_va_ghi_nhat_ky(self):
        h = self.hs[0]  # vĩnh viễn
        with self.assertRaisesMessage(ValidationError, "căn cứ"):
            thoi_han.ap_dung([h.pk], loai="SO_NAM", so_nam=10, can_cu=" ", nguoi_dung=self.luu_tru)
        h.can_ra_soat = "Thiếu thời hạn"
        h.save()
        so = thoi_han.ap_dung([h.pk], loai="SO_NAM", so_nam=10, can_cu="Theo bìa hồ sơ", xong_ra_soat=True,
                              nguoi_dung=self.luu_tru)
        self.assertEqual(so, 1)
        h.refresh_from_db()
        self.assertEqual((h.thoi_han_loai, h.thoi_han_so_nam, h.thoi_han_hien_thi, h.thoi_han_can_cu, h.can_ra_soat),
                         ("SO_NAM", 10, "10 năm", "Theo bìa hồ sơ", ""))
        nk = NhatKyHeThong.objects.filter(doi_tuong="ho_so.HoSo", doi_tuong_id=str(h.pk)).latest("id")
        self.assertIn("Vĩnh viễn → 10 năm", nk.mo_ta)
        self.assertEqual(nk.du_lieu_truoc["thoi_han"], "Vĩnh viễn")
        # Lần hai cùng giá trị: không đổi gì, không ghi thêm nhật ký.
        self.assertEqual(thoi_han.ap_dung([h.pk], loai="SO_NAM", so_nam=10, can_cu="Theo bìa hồ sơ",
                                          nguoi_dung=self.luu_tru), 0)

    def test_theo_danh_muc_gan_ca_loai_ho_so(self):
        h = self.hs[1]
        thoi_han.ap_dung([h.pk], loai_ho_so=self.loai_vv, can_cu="Mục 101", nguoi_dung=self.luu_tru)
        h.refresh_from_db()
        self.assertEqual((h.loai_ho_so_id, h.thoi_han_hien_thi), (self.loai_vv.pk, "Vĩnh viễn"))
        self.assertIsNone(h.nam_het_han)

    def test_khong_sua_ho_so_dang_xet_huy_ca_lo_dung(self):
        dot = self.dot()
        xh.them_ho_so(dot, self.luu_tru, [self.het], ly_do="HET_HAN")
        self.assertIn("xét hủy", thoi_han.ly_do_khong_sua(self.het))
        with self.assertRaisesMessage(ValidationError, "xét hủy"):
            thoi_han.ap_dung([self.hs[0].pk, self.het.pk], loai="VINH_VIEN", can_cu="x", nguoi_dung=self.luu_tru)
        self.hs[0].refresh_from_db()
        self.assertEqual(self.hs[0].thoi_han_can_cu, "")  # không sửa dở dang
        duoc, khong = thoi_han.tach_sua_duoc(HoSo.objects.all())
        self.assertEqual(list(khong), [self.het])


class GiaoDienTest(XetHuyCoSo):
    def test_sua_tung_ho_so(self):
        h = self.hs[0]
        c = self.client
        c.force_login(self.nguoi_dung)
        self.assertNotContains(c.get(reverse("ho_so_chi_tiet", args=[self.hs[2].pk])), "Sửa thời hạn")
        self.assertEqual(c.get(reverse("ho_so_sua_thoi_han", args=[h.pk])).status_code, 403)
        c.force_login(self.luu_tru)
        self.assertContains(c.get(reverse("ho_so_chi_tiet", args=[h.pk])), "Sửa thời hạn")
        url = reverse("ho_so_sua_thoi_han", args=[h.pk])
        r = c.post(url, {"cach": "NHAP_TAY", "thoi_han": "SO_NAM", "so_nam": 100, "can_cu": "x"})
        self.assertContains(r, "nhỏ hơn hoặc bằng với 70")
        self.assertNotContains(r, "Nhập số năm.")
        r = c.post(url, {"cach": "DANH_MUC", "loai_ho_so": self.loai_5.pk, "can_cu": "Mục 102 QĐ thử"})
        self.assertRedirects(r, reverse("ho_so_chi_tiet", args=[h.pk]))
        h.refresh_from_db()
        self.assertEqual((h.thoi_han_hien_thi, h.loai_ho_so_id), ("5 năm", self.loai_5.pk))
        self.assertContains(c.get(reverse("ho_so_chi_tiet", args=[h.pk])), "Căn cứ: Mục 102 QĐ thử")

    def test_sua_theo_lo_xem_truoc_roi_ap_dung(self):
        c = self.client
        c.force_login(self.luu_tru)
        r = c.get(reverse("ho_so_ds"), {"q": "thu"})
        self.assertContains(r, "Sửa thời hạn tất cả 4 hồ sơ khớp bộ lọc")
        url = reverse("ho_so_thoi_han_lo")
        r = c.get(url, {"tat_ca": "1", "loc": "q=thu"})
        self.assertContains(r, "<strong>4</strong> hồ sơ sửa được")
        du_lieu = {"tat_ca": "1", "loc": "q=thu", "cach": "NHAP_TAY", "thoi_han": "SO_NAM", "so_nam": "20",
                   "can_cu": "Mục 1203 QĐ thử", "xem_truoc": "1"}
        r = c.post(url, du_lieu)
        self.assertContains(r, "Áp dụng cho 4 hồ sơ")
        self.assertContains(r, "bỏ Vĩnh viễn")
        self.assertFalse(HoSo.objects.filter(thoi_han_hien_thi="20 năm").exists())  # xem trước chưa ghi
        du_lieu.pop("xem_truoc")
        r = c.post(url, dict(du_lieu, ap_dung="1", so_xac_nhan="3"))  # số lượng lệch: không ghi
        self.assertContains(r, "đã thay đổi")
        r = c.post(url, dict(du_lieu, ap_dung="1", so_xac_nhan="4"))
        self.assertRedirects(r, reverse("ho_so_ds") + "?q=thu", fetch_redirect_response=False)
        self.assertEqual(HoSo.objects.filter(thoi_han_hien_thi="20 năm", thoi_han_can_cu="Mục 1203 QĐ thử").count(), 4)

    def test_lo_theo_o_chon_bo_qua_ho_so_khong_sua_duoc(self):
        dot = self.dot()
        xh.them_ho_so(dot, self.luu_tru, [self.het], ly_do="HET_HAN")
        c = self.client
        c.force_login(self.luu_tru)
        url = reverse("ho_so_thoi_han_lo")
        ids = [self.hs[0].pk, self.het.pk]
        r = c.get(url, {"id": ids})
        self.assertContains(r, "<strong>1</strong> hồ sơ sửa được")
        self.assertContains(r, "Hồ sơ bị bỏ qua (1)")
        c.post(url, {"id": ids, "cach": "NHAP_TAY", "thoi_han": "VINH_VIEN", "can_cu": "Bìa", "ap_dung": "1",
                     "so_xac_nhan": "1"})
        self.hs[0].refresh_from_db()
        self.het.refresh_from_db()
        self.assertEqual(self.hs[0].thoi_han_can_cu, "Bìa")
        self.assertEqual(self.het.thoi_han_can_cu, "")

    def test_khong_xem_ho_so_ngoai_pham_vi(self):
        c = self.client
        c.force_login(self.lap_th)  # không có quyền tiếp nhận
        self.assertEqual(c.get(reverse("ho_so_thoi_han_lo"), {"id": [self.hs[0].pk]}).status_code, 403)
