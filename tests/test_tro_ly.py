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
