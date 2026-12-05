import json
from unittest import mock

from django.core.cache import cache
from django.urls import reverse

from apps.ho_so.models import HoSo
from apps.tro_ly.nhan_dang import chuan_hoa, so_tu_chu, tach

from .test_khai_thac import KhaiThacCoSo


class NhanDangTest(KhaiThacCoSo):
    def test_chuan_hoa_va_tach(self):
        self.assertIn(" phong giao dich ", chuan_hoa("PGD Nam Nha Trang có bn hs?"))
        ch = tach("Hồ sơ VH-KTNQ-CTKT-2010-0005 ở đâu")
        self.assertEqual(ch.ma, ["VH-KTNQ-CTKT-2010-0005"])
        self.assertEqual(ch.nam, [])  # năm nằm trong mã không bị hiểu là năm hỏi
        self.assertEqual(tach("từ 2010 đến 2015").khoang_nam, (2010, 2015))
        self.assertEqual(tach("chứng từ tháng 3/2012").thang, (3, 2012))
        self.assertEqual(tach("hồ sơ chưa có thời hạn").thoi_han, "KHAC")
        self.assertEqual(tach("hồ sơ có thời hạn").thoi_han, "SO_NAM")
        self.assertEqual(tach("hs vinh vien").thoi_han, "VINH_VIEN")

    def test_so_doc_bang_chu(self):
        cap = {"hai nghin khong tram muoi ba": "2013", "hai nghin linh nam": "2005", "hai muoi nam": "20 nam",
               "muoi lam nam": "15 nam", "hai nghin hai muoi bon": "2024", "mot nghin chin tram chin muoi chin": "1999",
               "thang ba nam 2012": "thang 3 nam 2012", "can lam gi": "can lam gi", "tu nam 2010": "tu nam 2010",
               "co mot ho so": "co mot ho so", "hai muoi tu": "24"}
        for vao, ra in cap.items():
            self.assertEqual(so_tu_chu(vao), ra, vao)
        ch = tach("hồ sơ năm hai nghìn không trăm mười ba hết hạn khi nào")
        self.assertEqual(ch.nam, [2013])


class TroLyTest(KhaiThacCoSo):
    def setUp(self):
        super().setUp()
        cache.clear()

    def hoi(self, cau, user=None):
        self.client.force_login(user or self.luu_tru)
        r = self.client.post(reverse("tro_ly_hoi"), json.dumps({"cau": cau}), content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def test_can_dang_nhap_va_chi_post(self):
        r = self.client.post(reverse("tro_ly_hoi"), "{}", content_type="application/json")
        self.assertEqual(r.status_code, 401)
        self.client.force_login(self.luu_tru)
        self.assertEqual(self.client.get(reverse("tro_ly_hoi")).status_code, 405)

    def test_khung_chat_co_tren_trang(self):
        self.client.force_login(self.luu_tru)
        self.assertContains(self.client.get(reverse("trang_chu")), 'id="tro-ly"')

    def test_chao_va_khong_hieu(self):
        self.assertEqual(self.hoi("")["loai"], "chao")
        kq = self.hoi("thời tiết ngày mai thế nào")
        self.assertEqual(kq["loai"], "khong_hieu")
        self.assertTrue(kq["goi_y"])

    def test_dem_khop_danh_sach(self):
        dv = self.hs[0].don_vi
        kq = self.hoi(f"{dv.ten} có bao nhiêu hồ sơ")
        self.assertEqual(kq["loai"], "dem")
        url = kq["nut"][0]["url"]
        self.assertIn(f"don_vi={dv.pk}", url)
        so = self.client.get(url).context["trang"].paginator.count
        self.assertIn(f"**{so}**", kq["dong"][0])

    def test_tra_ma_ho_so_dung_pham_vi(self):
        h = self.hs[0]
        kq = self.hoi(f"hồ sơ {h.ma.lower()} ở đâu")
        self.assertEqual(kq["loai"], "ho_so")
        self.assertIn(h.ma, kq["dong"][0])
        self.assertTrue(any("Nơi đặt" in d for d in kq["dong"]))
        # Người dùng phòng khác không xem được hồ sơ này thì trợ lý cũng không cho biết.
        kq = self.hoi(f"hồ sơ {h.ma} ở đâu", self.nguoi_dung)
        self.assertNotEqual(kq["loai"], "ho_so")
        self.assertFalse(any(h.tieu_de in d for d in kq["dong"]))

    def test_het_han_theo_nam_ket_thuc(self):
        h = self.hs[0]
        HoSo.objects.filter(pk=h.pk).update(thoi_han_loai="SO_NAM", thoi_han_so_nam=20, nam_ket_thuc=2013,
                                            can_ra_soat="")
        kq = self.hoi("Hồ sơ năm 2013 hết hạn khi nào?")
        self.assertEqual(kq["loai"], "het_han")
        self.assertTrue(any("31/12/2033" in d and "2034" in d for d in kq["dong"]))

    def test_huong_dan_co_can_cu(self):
        kq = self.hoi("Cách mượn hồ sơ?")
        self.assertEqual(kq["loai"], "huong_dan")
        self.assertIn("QT 2719 Điều 12", kq["dong"][0])
        self.assertTrue(kq["nut"])

    def test_viec_can_lam(self):
        self.assertEqual(self.hoi("hôm nay tôi cần làm gì")["loai"], "viec")

    def test_kho_can_quyen(self):
        kq = self.hoi("K1-N1", self.ql_kho)
        self.assertEqual(kq["loai"], "kho")
        kq = self.hoi("K1-N1", self.nguoi_dung)
        self.assertNotEqual(kq["loai"], "kho")

    def test_gioi_han(self):
        self.client.force_login(self.luu_tru)
        url = reverse("tro_ly_hoi")
        r = self.client.post(url, json.dumps({"cau": "x" * 301}), content_type="application/json")
        self.assertEqual(r.status_code, 400)
        for _ in range(30):
            self.client.post(url, json.dumps({"cau": "chào"}), content_type="application/json")
        r = self.client.post(url, json.dumps({"cau": "chào"}), content_type="application/json")
        self.assertEqual(r.status_code, 429)


class NgheTest(KhaiThacCoSo):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.client.force_login(self.luu_tru)

    def test_chua_cai_thi_an_micro_va_bao_503(self):
        with mock.patch("apps.tro_ly.giong.san_sang", return_value=False):
            self.assertContains(self.client.get(reverse("trang_chu")), 'data-nghe="0"')
            r = self.client.post(reverse("tro_ly_nghe"), b"\x00\x00" * 16000, content_type="application/octet-stream")
        self.assertEqual(r.status_code, 503)

    def test_nhan_dang(self):
        with mock.patch("apps.tro_ly.giong.san_sang", return_value=True), \
                mock.patch("apps.tro_ly.giong.nhan_dang", return_value="hồ sơ năm hai nghìn mười ba") as nd:
            self.assertContains(self.client.get(reverse("trang_chu")), 'data-nghe="1"')
            r = self.client.post(reverse("tro_ly_nghe"), b"\x00\x00" * 16000, content_type="application/octet-stream")
            self.assertEqual(r.json()["cau"], "hồ sơ năm hai nghìn mười ba")
            nd.assert_called_once()
            # Quá dài hoặc lẻ byte thì từ chối, không gọi bộ nhận dạng.
            r = self.client.post(reverse("tro_ly_nghe"), b"\x00" * 3, content_type="application/octet-stream")
            self.assertEqual(r.status_code, 400)
            r = self.client.post(reverse("tro_ly_nghe"), b"\x00\x00" * (16000 * 16),
                                 content_type="application/octet-stream")
            self.assertEqual(r.status_code, 400)
            self.assertEqual(nd.call_count, 1)

    def test_can_dang_nhap(self):
        self.client.logout()
        r = self.client.post(reverse("tro_ly_nghe"), b"\x00\x00", content_type="application/octet-stream")
        self.assertEqual(r.status_code, 401)


class XepHoSoTest(KhaiThacCoSo):
    """Nói/gõ "xếp hồ sơ ... lên dãy kệ tầng": trợ lý hỏi lại, bấm Xác nhận mới lưu."""

    def setUp(self):
        super().setUp()
        cache.clear()
        from apps.kho.models import ViTri
        from apps.tai_khoan.models import PhanCong, VaiTro

        vh = ViTri.objects.create(ma="VH", ten="Kho Vĩnh Hiệp", loai="KHO", don_vi_quan_ly=self.th)
        d = ViTri.objects.create(ma="VH-D01", ten="Dãy 1", loai="GIA", vi_tri_cha=vh)
        k = ViTri.objects.create(ma="VH-D01-K02", ten="Kệ 2", loai="KE", vi_tri_cha=d)
        self.tang = ViTri.objects.create(ma="VH-D01-K02-T03", ten="Tầng 3", loai="NGAN", vi_tri_cha=k)
        # Cán bộ lưu trữ kiêm quản lý kho (như tài khoản luutrucoquan trên máy chủ)
        PhanCong.objects.create(nguoi_dung=self.luu_tru, vai_tro=VaiTro.objects.get(ma="QUAN_LY_KHO"))
        self.cu = HoSo.objects.create(
            ma="VH-KTNQ-CTKT-2010-0123", tieu_de="Chứng từ kế toán ngày 05/03/2010", don_vi=self.th,
            thoi_gian_bat_dau="05/03/2010", thoi_gian_ket_thuc="05/03/2010", nguon=HoSo.Nguon.DU_LIEU_CU,
            trang_thai=HoSo.TrangThai.DA_NOP_LUU, hinh_thuc=HoSo.HinhThuc.GIAY, nguoi_tao=self.luu_tru,
            can_ra_soat="Chưa có vị trí trong kho (theo danh mục).\nThiếu số tờ")

    def hoi(self, cau, user=None):
        self.client.force_login(user or self.luu_tru)
        r = self.client.post(reverse("tro_ly_hoi"), json.dumps({"cau": cau}), content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def bam(self, kq):
        ma = next(n["xac_nhan"] for n in kq["nut"] if n.get("xac_nhan"))
        r = self.client.post(reverse("tro_ly_xep"), json.dumps({"ma": ma}), content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def test_noi_bang_chu_hoi_lai_roi_moi_luu(self):
        kq = self.hoi("xếp chứng từ kế toán năm hai nghìn không trăm mười số một trăm hai mươi ba "
                      "lên dãy một kệ hai tầng ba")
        self.assertEqual(kq["loai"], "xac_nhan", kq)
        self.assertIn("VH-KTNQ-CTKT-2010-0123", kq["dong"][0])
        self.assertIn("VH-D01-K02-T03", " ".join(kq["dong"]))
        self.cu.refresh_from_db()
        self.assertIsNone(self.cu.vi_tri_id)  # chưa bấm thì chưa lưu
        kq = self.bam(kq)
        self.assertEqual(kq["loai"], "da_xep", kq)
        self.cu.refresh_from_db()
        self.assertEqual(self.cu.vi_tri, self.tang)
        self.assertEqual(self.cu.trang_thai, HoSo.TrangThai.TRONG_KHO)
        self.assertEqual(self.cu.can_ra_soat, "Thiếu số tờ")
        from apps.nhat_ky.models import NhatKyHeThong
        self.assertTrue(NhatKyHeThong.objects.filter(doi_tuong="ho_so.HoSo", doi_tuong_id=str(self.cu.pk),
                                                     hanh_dong="DI_CHUYEN").exists())

    def test_doi_noi_dat_ho_so_trong_kho_bang_ma(self):
        h = self.hs[0]
        # Sang kho khác phải lập đợt điều chuyển: báo ngay, không hiện nút Xác nhận.
        kq = self.hoi(f"đặt hồ sơ {h.ma} vào VH-D01-K02-T03")
        self.assertIn("kho khác", kq["dong"][0])
        self.assertFalse(any(n.get("xac_nhan") for n in kq["nut"]))
        kq = self.hoi(f"đặt hồ sơ {h.ma} vào k1-n1")  # lấy ra khỏi hộp, để rời trên ngăn cùng kho
        self.assertEqual(kq["loai"], "xac_nhan", kq)
        self.assertEqual(self.bam(kq)["loai"], "da_xep")
        h.refresh_from_db()
        self.assertEqual((h.hop_id, h.vi_tri.ma), (None, "K1-N1"))

    def test_khong_quyen_va_ma_cua_nguoi_khac(self):
        kq = self.hoi("xếp hồ sơ VH-KTNQ-CTKT-2010-0123 lên dãy 1 kệ 2 tầng 3", self.lanh_dao)
        self.assertNotEqual(kq["loai"], "xac_nhan")
        kq = self.hoi("xếp hồ sơ VH-KTNQ-CTKT-2010-0123 lên dãy 1 kệ 2 tầng 3")
        self.client.force_login(self.ql_kho)
        r = self.client.post(reverse("tro_ly_xep"), json.dumps({"ma": kq["nut"][0]["xac_nhan"]}),
                             content_type="application/json")
        self.assertEqual(r.json()["loai"], "loi")
        r = self.client.post(reverse("tro_ly_xep"), json.dumps({"ma": "gia-mao"}), content_type="application/json")
        self.assertEqual(r.json()["loai"], "loi")
        self.cu.refresh_from_db()
        self.assertIsNone(self.cu.vi_tri_id)

    def test_noi_khong_co_va_thieu_ke(self):
        self.assertIn("Không thấy", self.hoi("xếp hồ sơ 2010 số 123 lên dãy 9 kệ 9 tầng 9")["dong"][0])
        self.assertIn("đủ dãy", self.hoi("xếp hồ sơ 2010 số 123 lên tầng 3")["dong"][0])

    def test_ho_so_nop_luu_tren_he_thong_phai_qua_dot(self):
        h = self.hs[0]
        HoSo.objects.filter(pk=h.pk).update(hop=None, trang_thai=HoSo.TrangThai.DA_NOP_LUU)
        kq = self.hoi(f"xếp hồ sơ {h.ma} lên dãy 1 kệ 2 tầng 3")
        self.assertEqual(kq["loai"], "xep")
        self.assertIn("đợt nhập kho", kq["dong"][0])

    def test_hoi_vi_tri_bang_nam_va_so(self):
        kq = self.hoi("hồ sơ năm 2010 số 123 ở đâu")
        self.assertEqual(kq["loai"], "ho_so")
        self.assertIn("VH-KTNQ-CTKT-2010-0123", kq["dong"][0])
        # câu hỏi "để ở đâu" không bị hiểu là lệnh xếp
        self.assertEqual(self.hoi(f"hồ sơ {self.hs[0].ma} để ở đâu")["loai"], "ho_so")


class VanBanTest(KhaiThacCoSo):
    """Trích nguyên văn QĐ 424 (bản đọc từ scan), không tự viết quy định."""

    def setUp(self):
        super().setUp()
        cache.clear()

    def hoi(self, cau, user=None):
        self.client.force_login(user or self.luu_tru)
        r = self.client.post(reverse("tro_ly_hoi"), json.dumps({"cau": cau}), content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def test_doc_dieu_theo_so(self):
        kq = self.hoi("QĐ 424 điều 18")
        self.assertEqual(kq["loai"], "van_ban")
        self.assertIn("Điều 18. Hủy tài liệu", kq["dong"][0])
        self.assertTrue(any("ít nhất 20 năm" in d for d in kq["dong"]))
        self.assertIn("đối chiếu bản gốc", kq["dong"][-1])

    def test_hoi_tu_do_trich_dung_dieu(self):
        cap = {"hủy tài liệu chậm nhất mấy ngày": 18, "hội đồng xét hủy gồm những ai": 17,
               "theo QĐ 424 hồ sơ vĩnh viễn gồm những gì": 9, "sao lưu dữ liệu bao lâu một lần": 28,
               "mang tài liệu ra khỏi kho có được không": 14}
        self.assertEqual(self.hoi("giá vàng hôm nay")["loai"], "khong_hieu")
        for cau, so in cap.items():
            kq = self.hoi(cau)
            self.assertEqual(kq["loai"], "van_ban", cau)
            self.assertIn(f"Điều {so}.", kq["dong"][0], cau)

    def test_van_ban_chua_co_va_muc_luc(self):
        self.assertIn("chưa có nội dung văn bản số 10989", self.hoi("văn bản 10989 quy định gì")["dong"][0])
        self.assertIn("chưa có nội dung văn bản số 418", self.hoi("QĐ 418 nói gì")["dong"][0])
        self.assertEqual(len(self.hoi("QĐ 424")["ds"]), 39)

    def test_so_khong_bi_nham_la_van_ban(self):
        # "424" là số thứ tự hồ sơ, không phải tên văn bản
        self.assertNotEqual(self.hoi("hồ sơ năm 2010 số 424 ở đâu")["loai"], "van_ban")

    def test_huong_dan_co_lien_ket_dieu(self):
        kq = self.hoi("cách xét hủy")
        self.assertEqual(kq["loai"], "huong_dan")
        self.assertIn("#hoi:QĐ 424 điều 18", [x["url"] for x in kq["ds"]])
