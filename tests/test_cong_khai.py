"""Tra cứu phải đăng nhập (29/12/2026); lập phiếu không cần tài khoản (04/12/2026). Dữ liệu thử tự đặt."""
from django.test import override_settings
from django.urls import reverse

from apps.khai_thac import dich_vu as kt
from apps.khai_thac.models import PhieuYeuCau
from apps.nhat_ky.models import NhatKyHeThong

from .test_khai_thac import KhaiThacCoSo

NOI_BO = {"REMOTE_ADDR": "192.168.1.20"}
NGOAI = {"REMOTE_ADDR": "203.0.113.5"}


class TraCuuCongKhaiTest(KhaiThacCoSo):
    def test_chua_dang_nhap_khong_tra_cuu_duoc(self):
        """Chi nhánh yêu cầu 29/12/2026: không có tài khoản thì không tra cứu được hồ sơ."""
        for dia_chi in (NOI_BO, NGOAI):
            r = self.client.get(reverse("tra_cuu_cong_khai"), {"q": "ho so thu"}, **dia_chi)
            self.assertRedirects(r, reverse("dang_nhap") + "?next=/tra-cuu/%3Fq%3Dho%2Bso%2Bthu",
                                 fetch_redirect_response=False)

    def test_chua_dang_nhap_khong_do_tieu_de_qua_phieu(self):
        # /tra-cuu/lap-phieu/?hs=<số> điền sẵn tiêu đề: chưa đăng nhập thì không được dò theo số
        r = self.client.get(reverse("lap_phieu_cong_khai"), {"hs": [h.pk for h in self.hs]}, **NOI_BO)
        self.assertEqual(r.status_code, 200)
        for h in self.hs:
            self.assertNotContains(r, h.tieu_de)

    def test_khong_trang_nao_lo_tieu_de_khi_chua_dang_nhap(self):
        from django.urls import NoReverseMatch, get_resolver

        so_trang = 0
        for ten in {k for k in get_resolver().reverse_dict if isinstance(k, str)}:
            for args in ([], [self.hs[0].pk]):
                try:
                    url = reverse(ten, args=args)
                except NoReverseMatch:
                    continue
                r = self.client.get(url, {"q": "ho so thu", "hs": self.hs[0].pk}, **NOI_BO)
                so_trang += 1
                if not r.streaming:
                    self.assertNotIn(self.hs[0].tieu_de, r.content.decode("utf-8", "ignore"), url)
        self.assertGreater(so_trang, 50)

    def test_lap_phieu_chi_mang_noi_bo(self):
        r = self.client.get(reverse("lap_phieu_cong_khai"), **NGOAI)
        self.assertContains(r, "mạng nội bộ", status_code=403)
        self.assertEqual(self.client.post(reverse("lap_phieu_cong_khai"), {}, **NGOAI).status_code, 403)

    @override_settings(MANG_NOI_BO=["10.1.0.0/16"])
    def test_dai_mang_cau_hinh_duoc(self):
        self.assertEqual(self.client.get(reverse("lap_phieu_cong_khai"), **NOI_BO).status_code, 403)
        self.assertEqual(self.client.get(reverse("lap_phieu_cong_khai"), REMOTE_ADDR="10.1.2.3").status_code, 200)

    def test_dang_nhap_tim_va_chi_hien_truong_gioi_han(self):
        self.client.force_login(self.ql_kho)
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

    def test_dang_nhap_co_loi_vao_tra_cuu_toan_chi_nhanh(self):
        self.client.force_login(self.nguoi_dung)
        self.assertContains(self.client.get(reverse("ho_so_ds")), f'href="{reverse("tra_cuu_cong_khai")}"')

    def test_dang_nhap_lap_phieu_tu_ho_so_da_chon(self):
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("lap_phieu_cong_khai"), {"hs": [self.hs[0].pk]}, **NOI_BO)
        self.assertContains(r, self.hs[0].tieu_de)

    def du_lieu_phieu(self, **kw):
        d = {"ho_ten": "Nguyễn Thử", "chuc_vu": "Chuyên viên", "don_vi": self.kt.pk, "so_dien_thoai": "0900000000",
             "hinh_thuc": "TAI_CHO", "muc_dich": "Đối chiếu", "noi_dung": "Hồ sơ thử 0", "so_luong": 1,
             "han_tra": "2030-01-01", "da_duyet_van_ban": "on"}
        d.update(kw)
        return d

    def test_lap_phieu_va_xu_ly(self):
        r = self.client.post(reverse("lap_phieu_cong_khai"), self.du_lieu_phieu(so_dien_thoai=""), **NOI_BO)
        self.assertEqual(PhieuYeuCau.objects.count(), 0)
        r = self.client.post(reverse("lap_phieu_cong_khai"), self.du_lieu_phieu(), follow=True, **NOI_BO)
        self.assertEqual(r.redirect_chain, [(reverse("trang_chu"), 302)])  # không dẫn sang trang phải đăng nhập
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

    def test_trang_chua_dang_nhap_khong_moi_tra_cuu(self):
        for ten in ("dang_nhap", "trang_chu", "lap_phieu_cong_khai"):
            r = self.client.get(reverse(ten), **NOI_BO)
            self.assertNotContains(r, f'href="{reverse("tra_cuu_cong_khai")}"', msg_prefix=ten)
        self.assertContains(self.client.get(reverse("dang_nhap")), reverse("lap_phieu_cong_khai"))

    def test_huong_dan_chua_dang_nhap_khong_dan_toi_tra_cuu(self):
        r = self.client.get(reverse("huong_dan_du_lieu"), **NOI_BO)
        cac_url = [b["url"] for g in r.json()["ds"] for b in g["buoc"]]
        self.assertIn(reverse("lap_phieu_cong_khai"), cac_url)
        self.assertNotIn(reverse("tra_cuu_cong_khai"), cac_url)
        r = self.client.get(reverse("trang_chu"), **NOI_BO)
        self.assertNotIn("Tra cứu hồ sơ", str(r.context["kich_ban_cong_khai"]))
