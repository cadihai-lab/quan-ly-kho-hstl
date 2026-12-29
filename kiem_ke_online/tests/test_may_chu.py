"""Kiểm thử máy chủ trang kiểm kê. Dữ liệu thử tự đặt."""
import copy
import io
import json
import re
import threading
import time
import uuid

from django.contrib.staticfiles import finders
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from openpyxl import load_workbook

from kkdt import excel, goi
from kkdt.models import Dot, SuKien

GOI = {
    "dinh_dang": "kiem-ke/du-lieu-kho", "phien_ban": 1,
    "kho": {"ma": "K1", "ten": "Kho 1", "lay_luc": "2026-12-29T08:00:00+07:00"},
    "hop": [
        {"id": 1, "ma": "H-001", "vi_tri": "K1-T1 · Kho 1", "de_roi": False, "ho_so": [
            {"id": 11, "ma": "A-1", "tieu_de": "Hồ sơ một", "so": 1, "don_vi": "Phòng A", "thoi_gian": "2020",
             "thoi_han": "20 năm", "so_to": 5, "dang_muon": False},
            {"id": 12, "ma": "A-2", "tieu_de": "Hồ sơ hai", "so": None, "don_vi": "Phòng A", "thoi_gian": "",
             "thoi_han": "", "so_to": None, "dang_muon": True}]},
        {"id": 2, "ma": "K1-T2", "vi_tri": "K1-T2 · Kho 1", "de_roi": True, "ho_so": [
            {"id": 21, "ma": "B-1", "tieu_de": "Hồ sơ ba", "so": None, "don_vi": "Phòng B", "thoi_gian": "",
             "thoi_han": "", "so_to": None, "dang_muon": False}]}],
}
MK = "mat-khau-thu-nghiem"


def sk(loai, khoa, d, luc=None, ma=None):
    return {"id": ma or str(uuid.uuid4()), "luc": luc or 1_700_000_000_000, "loai": loai, "khoa": str(khoa), "d": d}


def hs(khoa, kq, luc=None, ghi_chu="", **kw):
    return sk("HS", khoa, {"kq": kq, "ghi_chu": ghi_chu}, luc, **kw)


def hop(khoa, xong=True, luc=None, **kw):
    return sk("HOP", khoa, {"xong": xong, "khong_tim_thay": False, "sai_vi_tri": "", "tinh_trang": "", **kw}, luc)


def thua(ma_hop, luc=None, **kw):
    return sk("THUA", uuid.uuid4(), {"hop": ma_hop, "ma": "", "mo_ta": "Tập lạ", "ghi_chu": "", **kw}, luc)


def tao_dot():
    return goi.tao_dot(copy.deepcopy(GOI), "Đợt thử")


class CoSo(TestCase):
    def setUp(self):
        cache.clear()
        self.dot = tao_dot()
        self.the = self.vao().json()["the"]

    def vao(self, ma=None, ten="Trần Thử", **kw):
        return self.client.post("/api/vao/", {"ma": ma or self.dot.ma, "ten": ten}, content_type="application/json", **kw)

    def dong_bo(self, *ds, tu=0, the=None):
        return self.client.post("/api/dong-bo/", {"tu": tu, "su_kien": list(ds)}, content_type="application/json",
                                headers={"X-The": the or self.the})


class VaoDotTest(CoSo):
    def test_ma_dot_du_dai_va_khong_lay_nham_ky_tu(self):
        self.assertRegex(self.dot.ma, r"^[ABCDEFGHJKMNPQRSTUVWXYZ23456789]{10}$")
        self.assertNotEqual(tao_dot().ma, self.dot.ma)

    def test_vao_bang_ma_viet_thuong_co_khoang_trang(self):
        self.assertEqual(self.vao(f" {self.dot.ma[:5].lower()} {self.dot.ma[5:]} ").status_code, 200)

    def test_sai_ma_hoac_thieu_ten(self):
        self.assertEqual(self.vao("AAAAAAAAAA").status_code, 404)
        self.assertEqual(self.vao(ten="  ").status_code, 400)
        self.assertEqual(self.vao("\x00\ud800").status_code, 404)
        self.assertEqual(self.vao(ten="\ud800").status_code, 400)

    def test_thu_sai_nhieu_lan_thi_bi_chan(self):
        ma = [self.vao("AAAAAAAAAA").status_code for _ in range(25)]
        self.assertEqual(ma[0], 404)
        self.assertEqual(ma[-1], 429)

    def test_tai_goi_can_the(self):
        self.assertEqual(self.client.get("/api/goi/").status_code, 401)
        self.assertEqual(self.client.get("/api/goi/", headers={"X-The": "bậy"}).status_code, 401)
        r = self.client.get("/api/goi/", headers={"X-The": self.the})
        self.assertEqual(r.json()["hop"], GOI["hop"])
        self.assertIn("no-store", r["Cache-Control"])

    def test_dong_dot_thi_dien_thoai_het_quyen(self):
        Dot.objects.update(dang_mo=False)
        self.assertEqual(self.vao().status_code, 410)
        self.assertEqual(self.dong_bo(hs(11, "CO")).status_code, 410)
        self.assertEqual(self.client.get("/api/goi/", headers={"X-The": self.the}).status_code, 410)
        self.assertFalse(SuKien.objects.exists())

    def test_xoa_dot_thi_the_het_dung(self):
        self.dot.delete()
        self.assertEqual(self.dong_bo().status_code, 410)


class DongBoTest(CoSo):
    def test_may_khac_nhan_duoc_thao_tac(self):
        e = hs(11, "CO")
        self.assertEqual(self.dong_bo(e).json()["seq"], 1)
        r = self.dong_bo().json()
        self.assertEqual([(x["id"], x["seq"], x["nguoi"], x["d"]["kq"]) for x in r["su_kien"]],
                         [(e["id"], 1, "Trần Thử", "CO")])
        self.assertEqual(self.dong_bo(tu=1).json()["su_kien"], [])

    def test_gui_lai_khong_nhan_doi(self):
        e = thua(1)
        self.dong_bo(e)
        self.assertEqual(self.dong_bo(e, e).json()["seq"], 1)
        self.assertEqual(SuKien.objects.count(), 1)

    def test_thao_tac_sai_bi_tu_choi_rieng_cai_dung_van_nhan(self):
        dung = hs(11, "CO")
        xau = [hs(99, "CO"), hs(11, "THUA"), hs(11, "HU_HONG"), hop(99), hop(1, tinh_trang=5), thua(99),
               thua(1, mo_ta=" "), sk("LA", 1, {}), {**hs(11, "CO"), "luc": "x"}, {**hs(11, "CO"), "luc": True},
               hs(11, "CO", ghi_chu="a\x00b"), hs(11, "CO", ghi_chu="\ud800"), {**hs(11, "CO"), "luc": 10**30}]
        r = self.dong_bo(*xau, dung)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["tu_choi"], [x["id"] for x in xau])
        self.assertEqual([x["id"] for x in r.json()["su_kien"]], [dung["id"]])

    def test_yeu_cau_hong(self):
        for d in ([], {"tu": -1, "su_kien": []}, {"tu": 0, "su_kien": 5}, {"tu": 0, "su_kien": ["x"]},
                  {"tu": 0, "su_kien": [{"id": "không phải uuid"}]}, {"tu": 0, "su_kien": [{}] * 501}):
            r = self.client.post("/api/dong-bo/", json.dumps(d), content_type="application/json",
                                 headers={"X-The": self.the})
            self.assertEqual(r.status_code, 400, d)

    def test_gio_tuong_lai_bi_keo_ve_gio_may_chu(self):
        self.dong_bo(hs(11, "CO", luc=int(time.time() * 1000) + 3_600_000))
        self.assertLessEqual(SuKien.objects.get().luc, int(time.time() * 1000) + 1000)

    def test_dong_ho_nhanh_van_giu_thu_tu_thao_tac(self):
        """Bấm Có rồi sửa thành Thiếu trên máy chạy nhanh: kéo giờ về không được làm hai thao tác ngang nhau."""
        sau = int(time.time() * 1000) + 3_600_000
        for i in range(30):  # mã ngẫu nhiên: nếu phân định bằng mã thì thế nào cũng có lần sai
            self.dong_bo(hs(11, "CO", luc=sau + 2 * i), hs(11, "THIEU", luc=sau + 2 * i + 1))
            self.assertEqual(goi.ket_qua(self.dot)[0]["ho_so"][0]["kq"], "THIEU")

    def test_tra_theo_trang_khi_nhieu(self):
        with self.settings(SU_KIEN_MOI_TRANG=2):
            r = self.dong_bo(*[thua(1) for _ in range(3)]).json()
            self.assertEqual((len(r["su_kien"]), r["seq"], r["con"]), (2, 2, True))
            r = self.dong_bo(tu=2).json()
            self.assertEqual((len(r["su_kien"]), r["con"]), (1, False))


class KetQuaTest(CoSo):
    def kq(self):
        return goi.ket_qua(self.dot)

    def test_thao_tac_co_gio_sau_thang_du_gui_truoc(self):
        self.dong_bo(hs(11, "THIEU", luc=2000))
        self.dong_bo(hs(11, "CO", luc=1000), hs(12, "THIEU"), hop(1, luc=3000))
        h = self.kq()[0]
        self.assertEqual([(x["hs"]["id"], x["kq"], x["nguoi"]) for x in h["ho_so"]],
                         [(11, "THIEU", "Trần Thử"), (12, "THIEU", "Trần Thử")])
        self.assertEqual((h["xong"], h["nguoi"], h["luc"].isoformat()), (True, "Trần Thử", "1970-01-01T00:00:03+00:00"))

    def test_bam_xong_nhung_con_ho_so_chua_kiem_thi_chua_xong(self):
        self.dong_bo(hs(11, "CO"), hop(1))
        self.assertFalse(self.kq()[0]["xong"])

    def test_khong_tim_thay_hop_thi_moi_ho_so_la_thieu(self):
        self.dong_bo(hs(11, "CO"), hop(1, khong_tim_thay=True))
        h = self.kq()[0]
        self.assertEqual((h["xong"], [x["kq"] for x in h["ho_so"]]), (True, ["THIEU", "THIEU"]))

    def test_hop_tim_lai_duoc_thi_ket_qua_ho_so_quet_sau_co_hieu_luc(self):
        self.dong_bo(hs(11, "HU_HONG", ghi_chu="Ẩm", luc=1000), hop(1, khong_tim_thay=True, luc=2000), hs(12, "CO", luc=3000))
        h = self.kq()[0]
        self.assertEqual((h["khong_tim_thay"], h["xong"], [x["kq"] for x in h["ho_so"]]), (False, True, ["HU_HONG", "CO"]))

    def test_ho_so_ghi_thieu_sau_do_khong_lam_hop_tim_lai_duoc(self):
        self.dong_bo(hop(1, khong_tim_thay=True, luc=2000), hs(12, "THIEU", luc=3000))
        self.assertTrue(self.kq()[0]["khong_tim_thay"])

    def test_hai_may_ghi_hai_muc_khac_nhau_cua_hop_thi_giu_ca_hai(self):
        self.dong_bo(sk("HOP", 1, {"sai_vi_tri": "Kệ 9"}, 1000), sk("HOP", 1, {"xong": True}, 2000), hs(11, "CO"), hs(12, "CO"))
        h = self.kq()[0]
        self.assertEqual((h["sai_vi_tri"], h["xong"]), ("Kệ 9", True))

    def test_thao_tac_hop_rong_hoac_sai_muc_bi_tu_choi(self):
        xau = [sk("HOP", 1, {}), sk("HOP", 1, {"la": 1}), sk("HOP", 1, {"xong": "co"})]
        self.assertEqual(len(self.dong_bo(*xau).json()["tu_choi"]), 3)

    def test_bo_ho_so_thua(self):
        a, b = thua(2, ma="X-1", luc=1000), thua(2, luc=1000)
        self.dong_bo(a, b, sk("XOA_THUA", b["khoa"], {}, 2000))
        self.assertEqual([(x["ma"], x["nguoi"]) for x in self.kq()[1]["thua"]], [("X-1", "Trần Thử")])


class ExcelTest(CoSo):
    def bang(self):
        self.dot.refresh_from_db()
        wb = load_workbook(io.BytesIO(excel.tao(self.dot)))
        return {ws.title: [[c.value for c in r] for r in ws.iter_rows()] for ws in wb}

    def test_chenh_lech_du_thieu_hong_thua_va_cho_ghi_trong_du_lieu(self):
        self.dong_bo(hs(11, "HU_HONG", ghi_chu="Ẩm"), hs(12, "THIEU"), hop(1, sai_vi_tri="Kệ 9"),
                     thua(1, ma="b-1", mo_ta="", luc=5), thua(1, mo_ta="Tập lạ", luc=6), hs(21, "THIEU"), hop(2))
        b = self.bang()
        dong = [(r[0], r[1], r[3], r[7]) for r in b["Chênh lệch"][1:]]
        self.assertEqual(dong, [
            ("Hộp, hồ sơ nằm chỗ khác", "H-001", None, "Thực tế ở: Kệ 9"),
            ("Hư hỏng", "H-001", "A-1", "Ẩm"),
            ("Thiếu, đang cho mượn", "H-001", "A-2", None),
            ("Thừa", "H-001", "b-1", "Dữ liệu kho ghi ở K1-T2"),
            ("Thừa", "H-001", None, "Tập lạ"),
            ("Thiếu", "K1-T2", "B-1", None)])
        tong = {r[0]: r[1] for r in b["Tổng hợp"] if r[0]}
        self.assertEqual((tong["Hộp, tầng kệ đã kiểm xong"], tong["Hồ sơ theo dữ liệu kho"], tong["Thiếu"],
                          tong["Thiếu, đang cho mượn"], tong["Hư hỏng"], tong["Thừa"], tong["Chưa kiểm"], tong["Có"]),
                         ("2/2", 3, 1, 1, 1, 2, 0, 0))
        self.assertEqual(len(b["Chi tiết"]), 4)
        self.assertEqual(len(b["Hộp, tầng kệ"]), 3)

    def test_chua_kiem_thi_ghi_ro_chua_kiem(self):
        self.assertEqual([r[8] for r in self.bang()["Chi tiết"][1:]], ["Chưa kiểm"] * 3)

    def test_noi_dung_giong_cong_thuc_va_ky_tu_dieu_khien_van_la_chu(self):
        g = copy.deepcopy(GOI)
        g["hop"][0]["ho_so"][0]["tieu_de"] = "=1+1\x0b\uffff"
        self.dot = goi.tao_dot(g, "=2+2")
        ws = load_workbook(io.BytesIO(excel.tao(self.dot)))["Chi tiết"]
        o = [c for r in ws.iter_rows() for c in r if str(c.value).startswith("=1+1")]
        self.assertEqual([(c.value, c.data_type) for c in o], [("=1+1", "s")])


@override_settings(MAT_KHAU_QUAN_LY=MK)
class QuanLyTest(CoSo):
    def dang_nhap(self, mk=MK):
        return self.client.post("/quan-ly/dang-nhap/", {"mat_khau": mk})

    def tai_len(self, noi_dung, ten="Kiểm kê cuối năm"):
        return self.client.post("/quan-ly/", {"ten": ten, "tep": SimpleUploadedFile("d.json", noi_dung)}, follow=True)

    def test_phai_dang_nhap(self):
        p = f"/quan-ly/{self.dot.pk}/"
        for duong in ("/quan-ly/", p, p + "ket-qua/", p + "dong/", p + "mo/", p + "xoa/"):
            for r in (self.client.get(duong), self.client.post(duong)):
                self.assertRedirects(r, "/quan-ly/dang-nhap/", msg_prefix=duong)
        self.assertTrue(Dot.objects.filter(dang_mo=True).exists())

    def test_sai_mat_khau_bi_chan_dan(self):
        for _ in range(10):
            self.assertContains(self.dang_nhap("sai"), "Sai mật khẩu")
        self.assertEqual(self.dang_nhap().status_code, 429)

    @override_settings(MAT_KHAU_QUAN_LY="")
    def test_chua_dat_mat_khau_thi_khong_ai_vao_duoc(self):
        self.dang_nhap("")
        self.assertRedirects(self.client.get("/quan-ly/"), "/quan-ly/dang-nhap/")

    def test_tai_tep_len_mo_dot(self):
        self.dang_nhap()
        r = self.tai_len(json.dumps(GOI).encode())
        moi = Dot.objects.latest("id")
        self.assertContains(r, moi.ma)
        self.assertEqual(moi.ten, "Kiểm kê cuối năm")
        self.assertContains(r, "<svg")

    def test_tep_xau_bi_tu_choi(self):
        self.dang_nhap()

        def sua(f):
            d = copy.deepcopy(GOI)
            f(d)
            return json.dumps(d).encode()

        n = Dot.objects.count()
        for b in (b"", b"{", b"[]", b"\xff", sua(lambda d: d.update(phien_ban=2)), sua(lambda d: d.update(hop=[])),
                  sua(lambda d: d["hop"][1].update(id=1)), sua(lambda d: d["hop"][1]["ho_so"][0].update(id=11)),
                  sua(lambda d: d["hop"][0]["ho_so"][0].pop("tieu_de")), sua(lambda d: d["kho"].update(ten=3)), sua(lambda d: d.pop("kho")),
                  sua(lambda d: d["kho"].update(lay_luc="2026-99-99T00:00:00+07:00")),
                  sua(lambda d: d["kho"].update(lay_luc="hôm qua"))):
            self.assertContains(self.tai_len(b), "Không đọc được tệp")
        self.assertEqual(Dot.objects.count(), n)

    def test_trang_dot_hien_tien_do_va_thoat_html(self):
        self.dang_nhap()
        self.dot = goi.tao_dot(copy.deepcopy(GOI), "<script>alert(1)</script>")
        self.the = self.vao().json()["the"]
        self.dong_bo(hs(11, "CO"), hs(12, "THIEU"), hop(1, luc=1_700_000_000_001))
        r = self.client.get(f"/quan-ly/{self.dot.pk}/")
        self.assertContains(r, "1/2")
        self.assertContains(r, "Trần Thử")
        self.assertNotContains(r, "<script>alert")

    def test_xoa_chi_khi_da_dong_va_da_tai_ket_qua_hoac_go_lai_ma(self):
        self.dang_nhap()
        self.dong_bo(hs(11, "CO"))
        p = f"/quan-ly/{self.dot.pk}/"
        self.client.post(p + "xoa/")
        self.assertTrue(Dot.objects.filter(pk=self.dot.pk).exists())
        self.client.post(p + "dong/")
        self.client.post(p + "xoa/", {"ma": "SAI"})
        self.assertTrue(Dot.objects.filter(pk=self.dot.pk).exists())
        r = self.client.post(p + "ket-qua/")
        self.assertEqual(r.content[:2], b"PK")
        self.assertIn("attachment", r["Content-Disposition"])
        self.client.post(p + "xoa/")
        self.assertFalse(Dot.objects.filter(pk=self.dot.pk).exists())

    def test_mo_lai_dot_thi_dien_thoai_gui_tiep_duoc(self):
        self.dang_nhap()
        self.client.post(f"/quan-ly/{self.dot.pk}/dong/")
        self.assertEqual(self.dong_bo().status_code, 410)
        self.client.post(f"/quan-ly/{self.dot.pk}/mo/")
        self.assertEqual(self.dong_bo().status_code, 200)


class TrangTest(TestCase):
    def test_trang_dien_thoai_va_tieu_de_bao_mat(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("default-src 'self'", r["Content-Security-Policy"])
        self.assertEqual(r["X-Robots-Tag"], "noindex, nofollow")
        r = self.client.get("/sw.js")
        self.assertIn("javascript", r["Content-Type"])
        self.assertEqual(self.client.get("/khoe/").status_code, 200)


    def test_ban_dung_khi_mat_song_co_ma_ban_va_moi_tep_deu_co_that(self):
        sw = self.client.get("/sw.js").content.decode()
        self.assertRegex(sw, r'"kiem-ke-vo-[0-9a-f]{12}"')
        for u in re.findall(r'"/static/([^"]+)"', sw):
            self.assertIsNotNone(finders.find(u), u)


class BaoVeBangTest(TestCase):
    def test_nguoi_ngoai_chu_bang_khong_doc_duoc_dong_nao(self):
        """Như khóa công khai của Supabase: có quyền SELECT trên bảng nhưng RLS chặn hết dòng."""
        tao_dot()
        with connection.cursor() as c:
            c.execute("CREATE ROLE kk_thu_anon; GRANT SELECT ON kkdt_dot, kkdt_sukien TO kk_thu_anon; SET ROLE kk_thu_anon")
            c.execute("SELECT count(*) FROM kkdt_dot")
            self.assertEqual(c.fetchone()[0], 0)
            c.execute("RESET ROLE")


class CungLucTest(TransactionTestCase):
    def test_nhieu_may_ghi_cung_luc_khong_sot_thao_tac(self):
        """Máy hỏi liên tục "có gì mới từ N" trong lúc 6 máy khác ghi phải nhận đủ, không sót số nào."""
        dot = tao_dot()
        nhan, tu, xong = [], 0, threading.Event()

        def ghi():
            for _ in range(10):
                goi.ghi_su_kien(dot.pk, "A", [thua(1)])
            connection.close()

        ts = [threading.Thread(target=ghi) for _ in range(6)]
        for t in ts:
            t.start()
        threading.Thread(target=lambda: ([t.join() for t in ts], xong.set())).start()
        while True:
            het = xong.is_set()
            moi = goi.su_kien_moi(dot.pk, tu)[0]
            nhan += [x["seq"] for x in moi]
            tu = nhan[-1] if nhan else 0
            if het and not moi:
                break
        self.assertEqual(nhan, list(range(1, 61)))
