"""Phòng lập hồ sơ trên hệ thống (QT 2719 Điều 5) và in M01–M03; trang in mẫu không cần tài khoản."""
from django.test import override_settings
from django.urls import reverse

from apps.ho_so.doc_so import doc_so
from apps.ho_so.models import ChungTuKetThuc, DotNopLuu, HoSo, VanBanHoSo

from .test_ho_so import CoSo


class LapHoSo(CoSo):
    def mo(self, nguoi=None, don_vi=None):
        self.client.force_login(nguoi or self.lap_th)
        r = self.client.post(reverse("ho_so_mo"), {"don_vi": (don_vi or self.th).pk, "loai_ho_so": self.loai_vv.pk,
                                                   "tieu_de": "Hồ sơ đang lập thử", "ngay_mo": "2026-12-01",
                                                   "hinh_thuc": "GIAY"})
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["form"].errors)
        return HoSo.objects.get(tieu_de="Hồ sơ đang lập thử")

    def them_vb(self, hs, stt, **kw):
        d = {"stt": stt, "so_ky_hieu": f"{stt}/TB-TH", "ngay": "2026-12-0%d" % stt, "trich_yeu": f"Thông báo {stt}",
             "tac_gia": "Nguyễn A, Giám đốc", "to_so": str(stt)}
        d.update(kw)
        return self.client.post(reverse("ho_so_lap", args=[hs.pk]), d)

    def ket_thuc(self, hs, **kw):
        d = {"tieu_de": hs.tieu_de, "thoi_gian_bat_dau": "01/12/2026",
             "thoi_gian_ket_thuc": "03/12/2026", "so_to_trang": 12, "ghi_muc_luc": "on", "tu_so": "1", "den_so": "12",
             "so_trung": "5a", "ngay_lap": "2026-12-05"}
        d.update(kw)
        return self.client.post(reverse("ho_so_ket_thuc", args=[hs.pk]), d)

    def test_quy_trinh_mo_nhap_ket_thuc_nop(self):
        hs = self.mo()
        self.assertEqual((hs.trang_thai, hs.dot_nop_luu_id, hs.thoi_han_loai), ("NHAP", None, "VINH_VIEN"))
        self.them_vb(hs, 1)
        self.them_vb(hs, 2)
        r = self.them_vb(hs, 2)
        self.assertContains(r, "Số TT này đã có")
        self.assertEqual(hs.van_ban.count(), 2)
        # chưa kết thúc thì không đưa vào đợt được
        dot = DotNopLuu.objects.create(don_vi=self.th, nguoi_lap=self.lap_th)
        self.client.post(reverse("dot_ho_so_da_lap", args=[dot.pk]), {"id": [hs.pk]})
        hs.refresh_from_db()
        self.assertIsNone(hs.dot_nop_luu_id)
        r = self.ket_thuc(hs, so_to_trang="")
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, 'name="ma"')  # phòng không ghi ký hiệu
        self.ket_thuc(hs, ma="TH-2026-01")  # có gửi lên cũng bỏ qua
        hs.refresh_from_db()
        self.assertEqual((hs.ma, hs.so_to_trang, hs.nam_ket_thuc), ("", 12, 2026))
        self.assertTrue(ChungTuKetThuc.objects.get(ho_so=hs).ghi_muc_luc)
        # in
        r = self.client.get(reverse("ho_so_in_lap", args=[hs.pk, "m01"]))
        self.assertContains(r, "Mẫu: M01")
        self.assertNotContains(r, 'class="qr"')  # chưa có ký hiệu thì chưa có QR
        self.assertContains(r, "CHI NHÁNH THỬ")
        self.assertContains(r, "PHÒNG TỔNG HỢP")
        r = self.client.get(reverse("ho_so_in_lap", args=[hs.pk, "m02"]))
        self.assertContains(r, "Thông báo 2")
        self.assertContains(r, "Mười hai tờ")
        self.assertContains(r, "5a")
        r = self.client.get(reverse("ho_so_in_lap", args=[hs.pk, "m03"]))
        self.assertContains(r, "Chứng từ kết thúc")
        # đưa vào đợt, gửi
        self.client.post(reverse("dot_ho_so_da_lap", args=[dot.pk]), {"id": [hs.pk]})
        hs.refresh_from_db()
        self.assertEqual(hs.dot_nop_luu_id, dot.pk)
        # bỏ khỏi đợt: trở về đang lập, không hủy
        self.client.post(reverse("ho_so_huy_nhap", args=[hs.pk]))
        hs.refresh_from_db()
        self.assertEqual((hs.trang_thai, hs.dot_nop_luu_id), ("NHAP", None))
        self.client.post(reverse("dot_ho_so_da_lap", args=[dot.pk]), {"id": [hs.pk]})
        self.client.post(reverse("dot_gui", args=[dot.pk]))
        hs.refresh_from_db()
        self.assertEqual(hs.trang_thai, "CHO_TIEP_NHAN")
        # đã gửi: không sửa văn bản được
        self.them_vb(hs, 3)
        self.assertEqual(hs.van_ban.count(), 2)

    def test_pham_vi_don_vi(self):
        hs = self.mo()
        self.client.force_login(self.lap_kt)
        r = self.them_vb(hs, 1)
        self.assertFalse(VanBanHoSo.objects.exists())
        self.assertNotEqual(r.status_code, 302)
        # đợt của đơn vị khác không lấy được hồ sơ phòng khác
        self.client.force_login(self.lap_th)
        self.ket_thuc(hs)
        dot_kt = DotNopLuu.objects.create(don_vi=self.kt, nguoi_lap=self.lap_kt)
        self.client.force_login(self.lap_kt)
        self.client.post(reverse("dot_ho_so_da_lap", args=[dot_kt.pk]), {"id": [hs.pk]})
        hs.refresh_from_db()
        self.assertIsNone(hs.dot_nop_luu_id)

    def test_bo_van_ban_ghi_nhat_ky(self):
        from apps.nhat_ky.models import NhatKyHeThong

        hs = self.mo()
        self.them_vb(hs, 1)
        vb = hs.van_ban.get()
        self.client.post(reverse("van_ban_xoa", args=[hs.pk, vb.pk]))
        self.assertFalse(hs.van_ban.exists())
        nk = NhatKyHeThong.objects.filter(mo_ta__startswith="Bỏ văn bản").get()
        self.assertEqual(nk.du_lieu_truoc["trich_yeu"], "Thông báo 1")

    def test_nguoi_khong_quyen_lap(self):
        self.client.force_login(self.nsd)
        r = self.client.get(reverse("ho_so_mo"))
        self.assertNotEqual(r.status_code, 200)

    def test_doc_so(self):
        self.assertEqual(doc_so(21), "Hai mươi mốt")
        self.assertEqual(doc_so(105), "Một trăm lẻ năm")
        self.assertEqual(doc_so(1015), "Một nghìn không trăm mười lăm")

    def test_ds_dang_lap_loc_va_roi_khi_vao_dot(self):
        hs = self.mo()
        url = reverse("ho_so_dang_lap")
        r = self.client.get(url)
        self.assertContains(r, "Hồ sơ đang lập thử")
        self.assertContains(r, "1 hồ sơ")
        self.assertNotContains(self.client.get(url, {"tinh_trang": "da_ket_thuc"}), "Hồ sơ đang lập thử")
        self.assertNotContains(self.client.get(url, {"q": "khong co"}), "Hồ sơ đang lập thử")
        self.assertContains(self.client.get(url, {"q": "dang lap"}), "Hồ sơ đang lập thử")
        self.ket_thuc(hs)
        self.assertContains(self.client.get(url, {"tinh_trang": "da_ket_thuc"}), "Hồ sơ đang lập thử")
        dot = DotNopLuu.objects.create(don_vi=self.th, nguoi_lap=self.lap_th)
        self.client.post(reverse("dot_ho_so_da_lap", args=[dot.pk]), {"id": [hs.pk]})
        self.assertNotContains(self.client.get(url), "Hồ sơ đang lập thử")


class MauCongKhai(CoSo):
    def test_in_khong_luu(self):
        so_hs = HoSo.objects.count()
        r = self.client.get(reverse("mau_ho_so_cong_khai"))
        self.assertContains(r, "không lưu")
        r = self.client.post(reverse("mau_ho_so_cong_khai"), {
            "mau": "m01", "don_vi": self.th.pk, "ma": "TH-01", "tieu_de": "Hồ sơ ngoài", "ngay_mo": "2026-12-01",
            "so_to": "7", "thoi_han": "Vĩnh viễn"})
        self.assertContains(r, "PHÒNG TỔNG HỢP")
        self.assertContains(r, "<svg")
        r = self.client.post(reverse("mau_ho_so_cong_khai"), {
            "mau": "m02", "tieu_de": "Hồ sơ ngoài", "so_to": "7", "ten_don_vi": "Đơn vị tự ghi",
            "vb_stt": ["1", ""], "vb_trich_yeu": ["Quyết định A", ""], "vb_ngay": ["2026-12-01", ""],
            "vb_so_ky_hieu": ["", ""], "vb_tac_gia": ["", ""], "vb_to_so": ["", ""], "vb_ghi_chu": ["", ""]})
        self.assertContains(r, "Quyết định A")
        self.assertContains(r, "Bảy tờ")
        self.assertContains(r, "ĐƠN VỊ TỰ GHI")
        self.assertEqual(HoSo.objects.count(), so_hs)

    @override_settings(MANG_NOI_BO=["10.9.9.0/24"])
    def test_ngoai_mang(self):
        r = self.client.get(reverse("mau_ho_so_cong_khai"))
        self.assertEqual(r.status_code, 403)


class LapKhongDangNhapTest(CoSo):
    def mo(self, **kw):
        d = {"don_vi": self.th.pk, "loai_ho_so": self.loai_5.pk, "tieu_de": "Hồ sơ mở ngoài", "ngay_mo": "2026-12-01",
             "hinh_thuc": "GIAY", "ho_ten": "Nguyễn Văn Thử", "so_dien_thoai": "0901234567"}
        d.update(kw)
        return self.client.post(reverse("mo_cong_khai"), d)

    def test_mo_nhap_ket_thuc_va_nop(self):
        from apps.ho_so.models import LapKhongDangNhap
        from apps.nhat_ky.models import NhatKyHeThong

        r = self.mo()
        self.assertEqual(r.status_code, 302)
        url = r["Location"]
        hs = HoSo.objects.get(tieu_de="Hồ sơ mở ngoài")
        self.assertIsNone(hs.nguoi_tao_id)
        lk = LapKhongDangNhap.objects.get(ho_so=hs)
        self.assertEqual(lk.ip_tao, "127.0.0.1")
        self.assertNotIn(lk.ma_sua_bam, url)  # chỉ lưu băm
        self.client.post(url, {"stt": 1, "trich_yeu": "Tờ trình", "ngay": "2026-12-02"})
        self.assertEqual(hs.van_ban.count(), 1)
        self.assertTrue(NhatKyHeThong.objects.filter(ten_dang_nhap="(không đăng nhập)",
                                                     mo_ta__startswith="Thêm văn bản").exists())
        self.client.post(url + "ket-thuc/", {"ma": "TH-NGOAI-1", "tieu_de": hs.tieu_de, "thoi_gian_bat_dau": "12/2026",
                                             "thoi_gian_ket_thuc": "12/2026", "so_to_trang": 3,
                                             "ngay_lap": "2026-12-05"})
        self.assertTrue(ChungTuKetThuc.objects.filter(ho_so=hs).exists())
        r = self.client.get(url + "in/m03/")
        self.assertContains(r, "Ba tờ")
        # đường dẫn sai thì không vào được
        self.assertEqual(self.client.get(reverse("lap_cong_khai", args=["sai-ma"])).status_code, 404)
        # người có tài khoản của phòng đưa vào đợt
        self.client.force_login(self.lap_th)
        r = self.client.get(reverse("ho_so_dang_lap"))
        self.assertContains(r, "Nguyễn Văn Thử")
        dot = DotNopLuu.objects.create(don_vi=self.th, nguoi_lap=self.lap_th)
        self.client.post(reverse("dot_ho_so_da_lap", args=[dot.pk]), {"id": [hs.pk]})
        self.client.post(reverse("dot_gui", args=[dot.pk]))
        self.client.logout()
        # đã gửi: đường dẫn không sửa được nữa
        r = self.client.post(url, {"stt": 2, "trich_yeu": "Thêm sau"})
        self.assertEqual(hs.van_ban.count(), 1)
        self.assertEqual(self.client.get(url + "ket-thuc/").status_code, 404)

    def test_bat_buoc_danh_tinh_va_gioi_han(self):
        r = self.mo(ho_ten="")
        self.assertEqual(r.status_code, 200)
        with self.settings(LAP_HO_SO_KHONG_DANG_NHAP_MOI_GIO=2):
            self.mo(tieu_de="A")
            self.mo(tieu_de="B")
            r = self.mo(tieu_de="C")
            self.assertContains(r, "trong 1 giờ qua")
        self.assertFalse(HoSo.objects.filter(tieu_de="C").exists())

    @override_settings(MANG_NOI_BO=["10.9.9.0/24"])
    def test_ngoai_mang(self):
        self.assertEqual(self.mo().status_code, 403)
        self.assertFalse(HoSo.objects.filter(tieu_de="Hồ sơ mở ngoài").exists())


class NoiQuyTrinhTest(CoSo):
    """Nút Nộp lưu / Rút khỏi đợt / Hủy hồ sơ trên trang lập, trang chung không đăng nhập, nhập kho từ đợt."""

    def mo_ngoai(self, tieu_de="Hồ sơ nối quy trình"):
        r = self.client.post(reverse("mo_cong_khai"), {
            "don_vi": self.th.pk, "loai_ho_so": self.loai_5.pk, "tieu_de": tieu_de, "ngay_mo": "2026-12-01",
            "hinh_thuc": "GIAY", "ho_ten": "Người Thử", "so_dien_thoai": "0900000000"})
        self.assertEqual(r.status_code, 302)
        return r["Location"], HoSo.objects.get(tieu_de=tieu_de)

    def ket_thuc(self, url, hs):
        self.client.post(url + "ket-thuc/", {"tieu_de": hs.tieu_de, "thoi_gian_bat_dau": "12/2026",
                                             "thoi_gian_ket_thuc": "12/2026", "so_to_trang": 3,
                                             "ngay_lap": "2026-12-05"})

    def test_trang_chung_khong_dang_nhap(self):
        r = self.client.get(reverse("trang_chu"))
        self.assertContains(r, "Tra cứu hồ sơ")
        self.assertContains(r, reverse("lap_phieu_cong_khai"))
        self.assertContains(r, reverse("mo_cong_khai"))
        self.assertContains(self.client.get(reverse("mo_cong_khai")), "Chỉ in, không lưu")
        self.assertContains(self.client.get(reverse("mau_ho_so_cong_khai")), "Lưu trên hệ thống")
        with override_settings(MANG_NOI_BO=["10.9.9.0/24"]):
            r = self.client.get(reverse("trang_chu"))
            self.assertEqual(r.status_code, 302)
            self.assertIn(reverse("dang_nhap"), r["Location"])

    def test_nop_luu_khong_dang_nhap_tao_dot_roi_rut(self):
        url, hs = self.mo_ngoai()
        # chưa kết thúc: không nộp được
        self.client.post(url + "viec/nop/")
        hs.refresh_from_db()
        self.assertIsNone(hs.dot_nop_luu_id)
        self.ket_thuc(url, hs)
        self.assertContains(self.client.get(url), "Nộp lưu")
        self.client.post(url + "viec/nop/")
        hs.refresh_from_db()
        dot = DotNopLuu.objects.get()
        self.assertEqual((hs.dot_nop_luu_id, dot.don_vi_id, dot.nguoi_lap_id, dot.trang_thai),
                         (dot.pk, self.th.pk, None, "NHAP"))
        # hồ sơ thứ hai vào cùng đợt đang lập, không tạo đợt mới
        url2, hs2 = self.mo_ngoai("Hồ sơ thứ hai")
        self.ket_thuc(url2, hs2)
        self.client.post(url2 + "viec/nop/")
        self.assertEqual(DotNopLuu.objects.count(), 1)
        self.assertEqual(dot.ho_so.count(), 2)
        # rút khỏi đợt chưa gửi
        self.client.post(url2 + "viec/rut/")
        hs2.refresh_from_db()
        self.assertIsNone(hs2.dot_nop_luu_id)
        # đã vào đợt thì không hủy được
        self.client.post(url + "viec/huy/")
        hs.refresh_from_db()
        self.assertEqual(hs.trang_thai, "NHAP")
        # người có tài khoản của phòng gửi đợt; người không đăng nhập không gửi được
        self.assertNotEqual(self.client.post(reverse("dot_gui", args=[dot.pk])).status_code, 200)
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, "NHAP")
        self.client.force_login(self.lap_th)
        self.client.post(reverse("dot_gui", args=[dot.pk]))
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, "CHO_TIEP_NHAN")

    def test_huy_giu_vet(self):
        from apps.nhat_ky.models import NhatKyHeThong

        url, hs = self.mo_ngoai()
        self.client.post(url, {"stt": 1, "trich_yeu": "Tờ trình", "ngay": "2026-12-02"})
        self.client.post(url + "viec/huy/")
        hs.refresh_from_db()
        self.assertEqual(hs.trang_thai, "HUY_NHAP")
        self.assertEqual(hs.van_ban.count(), 1)  # không xóa dữ liệu
        self.assertTrue(NhatKyHeThong.objects.filter(mo_ta__startswith="Hủy hồ sơ đang lập").exists())
        self.client.force_login(self.lap_th)
        self.assertNotContains(self.client.get(reverse("ho_so_dang_lap")), "Hồ sơ nối quy trình")
        # việc không hợp lệ
        self.assertEqual(self.client.post(reverse("ho_so_thao_tac_lap", args=[hs.pk, "xoa"])).status_code, 404)

    def test_huy_xong_tu_ve_danh_sach(self):
        """Sau khi hủy, trang lập của hồ sơ đã hủy không còn: phải tự về danh sách, không về trang báo 404."""
        url, hs = self.mo_ngoai()
        self.client.force_login(self.lap_th)
        r = self.client.post(reverse("ho_so_thao_tac_lap", args=[hs.pk, "huy"]), follow=True)
        self.assertEqual(r.redirect_chain[-1][0], reverse("ho_so_dang_lap"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Đã hủy hồ sơ")

    def test_duong_dan_cu_cua_ho_so_da_huy_ve_danh_sach(self):
        url, hs = self.mo_ngoai()
        self.client.force_login(self.lap_th)
        self.client.post(reverse("ho_so_thao_tac_lap", args=[hs.pk, "huy"]))
        r = self.client.get(reverse("ho_so_lap", args=[hs.pk]), follow=True)
        self.assertEqual(r.redirect_chain[-1][0], reverse("ho_so_dang_lap"))
        self.assertContains(r, "đã hủy nên không còn trang lập")

    def test_huy_khong_dang_nhap_ve_trang_chung(self):
        url, hs = self.mo_ngoai()
        r = self.client.post(url + "viec/huy/", follow=True)
        self.assertEqual(r.redirect_chain[-1][0], reverse("trang_chu"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Đã hủy hồ sơ")

    def test_dang_nhap_nop_luu_va_nhap_kho_tu_dot(self):
        url, hs = self.mo_ngoai()
        self.ket_thuc(url, hs)
        self.client.force_login(self.lap_th)
        r = self.client.post(reverse("ho_so_thao_tac_lap", args=[hs.pk, "nop"]))
        self.assertRedirects(r, reverse("ho_so_lap", args=[hs.pk]))
        hs.refresh_from_db()
        dot = hs.dot_nop_luu
        self.assertEqual(dot.nguoi_lap_id, self.lap_th.pk)
        # phòng khác không thao tác được
        self.client.force_login(self.lap_kt)
        self.client.post(reverse("ho_so_thao_tac_lap", args=[hs.pk, "rut"]))
        hs.refresh_from_db()
        self.assertEqual(hs.dot_nop_luu_id, dot.pk)
        self.client.force_login(self.lap_th)
        self.client.post(reverse("dot_gui", args=[dot.pk]))
        self.client.force_login(self.luu_tru)
        tiep = {"phong": self.phong.pk, f"sql_{hs.pk}": "1", f"shs_{hs.pk}": "1", f"ma_{hs.pk}": "TH-NQT-1"}
        self.client.post(reverse("dot_tiep_nhan", args=[dot.pk]), tiep)
        self.client.force_login(self.kiem_soat)
        self.client.post(reverse("dot_kiem_soat", args=[dot.pk]), {"ket_qua": "dat"})
        self.client.force_login(self.lanh_dao)
        self.client.post(reverse("dot_phe_duyet", args=[dot.pk]), {"ket_qua": "dat"})
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("dot_nop_luu_chi_tiet", args=[dot.pk]))
        self.assertContains(r, "Lập đợt nhập kho cho 1 hồ sơ này")
        hs.refresh_from_db()
        self.assertContains(self.client.get(reverse("ho_so_lap", args=[hs.pk])), 'text-bg-primary">5. Đã phê duyệt')
        du_lieu = {"nguoi_nhan": self.ql_kho.pk, "tinh_trang": "Tốt"}
        r = self.client.post(reverse("nhap_kho_them") + f"?tu_dot={dot.pk}", du_lieu)
        self.assertEqual(r.status_code, 302)
        hs.refresh_from_db()
        self.assertIsNotNone(hs.dot_nhap_kho_id)
