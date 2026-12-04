"""Tra cứu và lập phiếu không cần tài khoản (chi nhánh xác nhận 04/12/2026). Dữ liệu thử tự đặt."""
from django.test import override_settings
from django.urls import reverse

from apps.khai_thac import dich_vu as kt
from apps.khai_thac.models import PhieuYeuCau
from apps.nhat_ky.models import NhatKyHeThong

from .test_khai_thac import KhaiThacCoSo

NOI_BO = {"REMOTE_ADDR": "192.168.1.20"}
NGOAI = {"REMOTE_ADDR": "203.0.113.5"}


class TraCuuCongKhaiTest(KhaiThacCoSo):
    def test_chi_mang_noi_bo(self):
        r = self.client.get(reverse("tra_cuu_cong_khai"), {"q": "ho so"}, **NGOAI)
        self.assertEqual(r.status_code, 403)
        self.assertContains(r, "đăng nhập", status_code=403)
        self.assertEqual(self.client.get(reverse("lap_phieu_cong_khai"), **NGOAI).status_code, 403)
        self.assertEqual(self.client.post(reverse("lap_phieu_cong_khai"), {}, **NGOAI).status_code, 403)

    @override_settings(MANG_NOI_BO=["10.1.0.0/16"])
    def test_dai_mang_cau_hinh_duoc(self):
        self.assertEqual(self.client.get(reverse("tra_cuu_cong_khai"), **NOI_BO).status_code, 403)
        self.assertEqual(self.client.get(reverse("tra_cuu_cong_khai"), REMOTE_ADDR="10.1.2.3").status_code, 200)

    def test_tim_va_chi_hien_truong_gioi_han(self):
        h = self.hs[0]
        h.ghi_chu = "GHI CHU NOI BO"
        h.save()
        r = self.client.get(reverse("tra_cuu_cong_khai"), {"q": "ho so thu"}, **NOI_BO)
        self.assertEqual(len(r.context["ket_qua"]), 2)
        self.assertContains(r, h.tieu_de)
        self.assertNotContains(r, "H-001")  # không hiện nơi đặt
        self.assertNotContains(r, "GHI CHU NOI BO")
        # chưa gõ từ khóa thì không liệt kê
        self.assertIsNone(self.client.get(reverse("tra_cuu_cong_khai"), **NOI_BO).context["ket_qua"])
        # hồ sơ đơn vị đang lập không hiện
        h.trang_thai = "NHAP"
        h.save()
        r = self.client.get(reverse("tra_cuu_cong_khai"), {"q": "ho so thu"}, **NOI_BO)
        self.assertEqual(len(r.context["ket_qua"]), 1)

    def du_lieu_phieu(self, **kw):
        d = {"ho_ten": "Nguyễn Thử", "chuc_vu": "Chuyên viên", "don_vi": self.kt.pk, "so_dien_thoai": "0900000000",
             "hinh_thuc": "TAI_CHO", "muc_dich": "Đối chiếu", "noi_dung": "Hồ sơ thử 0", "so_luong": 1,
             "han_tra": "2030-01-01", "da_duyet_van_ban": "on"}
        d.update(kw)
        return d

    def test_lap_phieu_va_xu_ly(self):
        r = self.client.get(reverse("lap_phieu_cong_khai"), {"hs": [self.hs[0].pk]}, **NOI_BO)
        self.assertContains(r, self.hs[0].tieu_de)
        r = self.client.post(reverse("lap_phieu_cong_khai"), self.du_lieu_phieu(so_dien_thoai=""), **NOI_BO)
        self.assertEqual(PhieuYeuCau.objects.count(), 0)
        r = self.client.post(reverse("lap_phieu_cong_khai"), self.du_lieu_phieu(), follow=True, **NOI_BO)
        self.assertContains(r, "Đã gửi Phiếu yêu cầu số")
        p = PhieuYeuCau.objects.get()
        self.assertEqual((p.trang_thai, p.khong_dang_nhap, p.nguoi_lap, p.ip_lap), ("CHO_KIEM_TRA", True, None,
                                                                                    "192.168.1.20"))
        self.assertTrue(NhatKyHeThong.objects.filter(doi_tuong="khai_thac.PhieuYeuCau", doi_tuong_id=str(p.pk),
                                                     dia_chi_ip="192.168.1.20").exists())
        # cán bộ lưu trữ thấy nhãn riêng; không đạt thì kết thúc
        self.client.force_login(self.ql_kho)
        self.assertContains(self.client.get(reverse("phieu_ds")), "không đăng nhập")
        self.assertContains(self.client.get(reverse("phieu_chi_tiet", args=[p.pk])), "Lập không đăng nhập")
        kt.kiem_tra(p, self.ql_kho, dat=False, y_kien="Không rõ người yêu cầu")
        p.refresh_from_db()
        self.assertEqual(p.trang_thai, "TU_CHOI")

    def test_luong_duyet_va_giao(self):
        self.client.post(reverse("lap_phieu_cong_khai"), self.du_lieu_phieu(), **NOI_BO)
        p = PhieuYeuCau.objects.get()
        kt.kiem_tra(p, self.ql_kho, dat=True)
        kt.duyet(p, self.lanh_dao, dong_y=True)
        kt.giao(p, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=1)
        p.refresh_from_db()
        self.assertEqual(p.trang_thai, "DANG_SU_DUNG")

    @override_settings(PHIEU_KHONG_DANG_NHAP_MOI_GIO=2)
    def test_gioi_han_moi_gio(self):
        for _ in range(3):
            self.client.post(reverse("lap_phieu_cong_khai"), self.du_lieu_phieu(), **NOI_BO)
        self.assertEqual(PhieuYeuCau.objects.count(), 2)
        r = self.client.post(reverse("lap_phieu_cong_khai"), self.du_lieu_phieu(), **NOI_BO)
        self.assertContains(r, "trong 1 giờ qua")
        self.client.post(reverse("lap_phieu_cong_khai"), self.du_lieu_phieu(), REMOTE_ADDR="192.168.1.21")
        self.assertEqual(PhieuYeuCau.objects.count(), 3)

    def test_trang_dang_nhap_co_lien_ket(self):
        self.assertContains(self.client.get(reverse("dang_nhap")), reverse("tra_cuu_cong_khai"))
