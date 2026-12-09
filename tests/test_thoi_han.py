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


class DeXuatThoiHanTest(XetHuyCoSo):
    """Đề xuất thời hạn theo tên hồ sơ (yêu cầu 09/12/2026): chỉ ghi khi người dùng bấm Nhập."""

    def chua_co_thoi_han(self, h, tieu_de, ra_soat="Chưa có thời hạn bảo quản."):
        HoSo.objects.filter(pk=h.pk).update(tieu_de=tieu_de, thoi_han_loai="KHAC", thoi_han_so_nam=None,
                                            thoi_han_hien_thi="", loai_ho_so=None, can_ra_soat=ra_soat)
        h.refresh_from_db()
        return h

    def test_quy_tac_va_ten_gan_giong(self):
        from apps.ho_so.de_xuat_thoi_han import de_xuat, ten_goc

        self.assertEqual(ten_goc("Chứng từ kế toán ngày 01/02/2010"), "Chứng từ kế toán")
        h = self.chua_co_thoi_han(self.hs[0], "Hồ sơ SMS Banking tháng 03/2019")
        d = de_xuat(h)
        self.assertEqual([(x["ma"], x["hien_thi"], x["muc_do"]) for x in d], [("1112", "10 năm", "can_xem")])
        self.assertTrue(d[0]["can_cu"].startswith("Mục 1112 QĐ 1876/QĐ-NHNo.KH-TH ("))
        # Dòng gộp hết nợ + bảo lãnh nhận ra qua nội dung cần rà soát: mức dài hơn đứng trước.
        h = self.chua_co_thoi_han(self.hs[0], "Hồ sơ QT … LS ngắn hạn tổ tháng 03/2009",
                                  "Chưa gán thời hạn: dòng này gộp hồ sơ cho vay đã thu hết nợ (mục 414) và bảo lãnh")
        self.assertEqual([x["ma"] for x in de_xuat(h)], ["414", "413"])
        h = self.chua_co_thoi_han(self.hs[0], "Sổ theo dõi gửi hòm tủ niêm phong năm 2015")
        self.assertEqual((de_xuat(h)[0]["ma"], de_xuat(h)[0]["hien_thi"]), ("SO5", "5 năm"))
        h = self.chua_co_thoi_han(self.hs[0], "Các quyết định thành lập Tổ năm 2012")
        self.assertEqual(de_xuat(h)[0]["ma"], "1611")
        h = self.chua_co_thoi_han(self.hs[0], "Hồ sơ tiếp quỹ máy ATM 07 tháng 05/2020")
        self.assertEqual(de_xuat(h), [])
        self.assertEqual(de_xuat(self.hs[1]), [])  # đã có thời hạn: không đề xuất

    def test_nhap_de_xuat_chi_bo_dong_thoi_han(self):
        h = self.chua_co_thoi_han(self.hs[0], "Hồ sơ trả lời tra soát tháng 03/2019",
                                  "Chưa có thời hạn bảo quản.\nChưa có vị trí trong kho.")
        c = self.client
        c.force_login(self.luu_tru)
        url_ct = reverse("ho_so_chi_tiet", args=[h.pk])
        r = c.get(url_ct)
        self.assertContains(r, "Đề xuất thời hạn bảo quản")
        self.assertContains(r, "Nhập 10 năm")
        r = c.get(reverse("ho_so_sua_thoi_han", args=[h.pk]) + "?de_xuat=1105")
        self.assertContains(r, 'value="Mục 1105 QĐ 1876')
        url = reverse("ho_so_nhap_de_xuat_thoi_han", args=[h.pk])
        self.assertEqual(c.get(url).status_code, 405)
        c.post(url, {"ma": "1203"})  # mã không nằm trong đề xuất: không ghi
        h.refresh_from_db()
        self.assertEqual(h.thoi_han_hien_thi, "")
        self.assertRedirects(c.post(url, {"ma": "1105"}), url_ct, fetch_redirect_response=False)
        h.refresh_from_db()
        self.assertEqual((h.thoi_han_loai, h.thoi_han_so_nam, h.thoi_han_hien_thi), ("SO_NAM", 10, "10 năm"))
        self.assertTrue(h.thoi_han_can_cu.startswith("Mục 1105"))
        self.assertEqual(h.can_ra_soat, "Chưa có vị trí trong kho.")
        nk = NhatKyHeThong.objects.filter(doi_tuong="ho_so.HoSo", doi_tuong_id=str(h.pk)).latest("id")
        self.assertIn("đề xuất của hệ thống", nk.mo_ta)
        self.assertNotContains(c.get(url_ct), "Đề xuất thời hạn bảo quản")

    def test_nguoi_khong_co_quyen_khong_thay_va_khong_nhap_duoc(self):
        h = self.chua_co_thoi_han(self.hs[2], "Hồ sơ trả lời tra soát tháng 03/2019")  # trong phạm vi xem
        c = self.client
        c.force_login(self.nguoi_dung)
        self.assertNotContains(c.get(reverse("ho_so_chi_tiet", args=[h.pk])), "Đề xuất thời hạn bảo quản")
        self.assertEqual(c.post(reverse("ho_so_nhap_de_xuat_thoi_han", args=[h.pk]), {"ma": "1105"}).status_code, 403)

    def test_ho_so_phat_hanh_the_hoi_nam_cham_dut(self):
        from apps.ho_so.de_xuat_thoi_han import de_xuat

        h = self.chua_co_thoi_han(self.hs[0], "Hồ sơ phát hành thẻ tín dụng tháng 05/2018")
        HoSo.objects.filter(pk=h.pk).update(thoi_gian_ket_thuc="05/2018", nam_ket_thuc=2018)
        h.refresh_from_db()
        d = de_xuat(h)[0]
        self.assertEqual((d["ma"], d["hien_thi"], d["nam_mac_dinh"]), ("1113T", "10 năm", 2023))
        c = self.client
        c.force_login(self.luu_tru)
        r = c.get(reverse("ho_so_chi_tiet", args=[h.pk]))
        self.assertContains(r, "Thẻ chấm dứt sử dụng năm")
        self.assertContains(r, 'value="2023"')
        url = reverse("ho_so_nhap_de_xuat_thoi_han", args=[h.pk])
        c.post(url, {"ma": "1113T", "nam_cham_dut": "2015"})  # trước năm kết thúc: không ghi
        h.refresh_from_db()
        self.assertEqual(h.thoi_han_hien_thi, "")
        c.post(url, {"ma": "1113T", "nam_cham_dut": "2021"})
        h.refresh_from_db()
        self.assertEqual((h.thoi_han_so_nam, h.thoi_han_hien_thi), (8, "8 năm"))
        self.assertIn("chấm dứt sử dụng năm 2021", h.thoi_han_can_cu)
