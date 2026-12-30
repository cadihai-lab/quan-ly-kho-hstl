"""Lập bản sửa đổi, bổ sung danh mục bằng tay (yêu cầu 30/12/2026)."""
from datetime import date

from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.danh_muc import dich_vu as dm
from apps.danh_muc import sua_doi
from apps.danh_muc.models import BangDanhMuc, LoaiHoSo
from apps.ho_so.forms import HoSoForm
from apps.ho_so.models import HoSo
from apps.nhat_ky.models import NhatKyHeThong

from .test_danh_muc_kho import CSV_MAU, CoSo, tep_csv


class SuaDoiCoSo(CoSo):
    def setUp(self):
        self.quan_tri = self.tao("qtri", "QUAN_TRI_HE_THONG")
        self.goc = self.tao_bang("1/QĐ-CU")
        ds, _ = dm.kiem_tra_dong(dm.doc_tep(tep_csv(CSV_MAU)))
        dm.nhap_vao_bang(self.goc, ds, self.luu_tru)
        dm.ghi_nhan_ban_hanh(self.goc, self.lanh_dao)
        self.goc.refresh_from_db()

    def ban_sua(self, so="2/QĐ-SD"):
        bang = BangDanhMuc(so_quyet_dinh=so, ngay_quyet_dinh=date(2026, 12, 1), nguoi_ky="Giám đốc",
                           hieu_luc_tu=date(2026, 12, 1))
        return sua_doi.lap_ban_sua_doi(self.goc, bang, self.quan_tri)

    def ds(self, bang):
        return [(r.stt, r.ma, r.nhom.ten) for r in bang.loai_ho_so.select_related("nhom")]


class NghiepVuTest(SuaDoiCoSo):
    def test_chep_du_nhom_va_dong_ban_cu_khong_doi(self):
        moi = self.ban_sua()
        self.assertEqual((moi.trang_thai, moi.thay_the_id, moi.nguoi_tao), ("NHAP", self.goc.pk, self.quan_tri))
        cot = ("stt", "ma", "nhom__ten", "ten", "loai_thoi_han", "so_nam", "thoi_han_nguyen_van", "ghi_chu")
        self.assertEqual(list(moi.loai_ho_so.values_list(*cot)), list(self.goc.loai_ho_so.values_list(*cot)))
        self.assertEqual(moi.nhom.count(), 2)
        self.goc.refresh_from_db()
        self.assertEqual(self.goc.trang_thai, "HIEU_LUC")
        self.assertEqual(sua_doi.so_sanh(moi), {"them": [], "sua": [], "bo": []})

    def test_chi_lap_tu_danh_muc_dang_hieu_luc(self):
        nhap = self.ban_sua()
        with self.assertRaises(ValidationError):
            sua_doi.lap_ban_sua_doi(nhap, BangDanhMuc(so_quyet_dinh="3/QĐ", ngay_quyet_dinh=date(2026, 12, 1),
                                                      nguoi_ky="GĐ", hieu_luc_tu=date(2026, 12, 1)), self.quan_tri)

    def dong_moi(self, bang, ma, nhom=None, stt=None):
        return LoaiHoSo(bang=bang, ma=ma, ten=f"Loại {ma}", nhom=nhom, stt=stt, loai_thoi_han="SO_NAM", so_nam=10,
                        thoi_han_nguyen_van="10 năm")

    def test_them_dong_xep_cuoi_nhom_va_chen_giua(self):
        b = self.ban_sua()
        nhom_a = b.nhom.get(ten="Nhóm A")
        sua_doi.luu_dong(self.dong_moi(b, "103", nhom_a), self.quan_tri)
        self.assertEqual(self.ds(b), [(1, "101", "Nhóm A"), (2, "102", "Nhóm A"), (3, "103", "Nhóm A"),
                                      (4, "201", "Nhóm B")])
        sua_doi.luu_dong(self.dong_moi(b, "100", nhom_a, stt=1), self.quan_tri)
        self.assertEqual([x[1] for x in self.ds(b)], ["100", "101", "102", "103", "201"])
        self.assertEqual([x[0] for x in self.ds(b)], [1, 2, 3, 4, 5])
        sua_doi.luu_dong(self.dong_moi(b, "301"), self.quan_tri, ten_nhom_moi="Nhóm C")
        self.assertEqual(self.ds(b)[-1], (6, "301", "Nhóm C"))

    def test_doi_nhom_thi_xep_cuoi_nhom_moi_va_nhom_rong_mat(self):
        b = self.ban_sua()
        d = b.loai_ho_so.get(ma="201")
        d.nhom, d.stt = b.nhom.get(ten="Nhóm A"), None
        sua_doi.luu_dong(d, self.quan_tri)
        self.assertEqual([(m, n) for _, m, n in self.ds(b)], [("101", "Nhóm A"), ("102", "Nhóm A"), ("201", "Nhóm A")])
        self.assertFalse(b.nhom.filter(ten="Nhóm B").exists())

    def test_bo_dong_ghi_nhat_ky(self):
        b = self.ban_sua()
        sua_doi.bo_dong(b.loai_ho_so.get(ma="201"), self.quan_tri)
        self.assertEqual([x[1] for x in self.ds(b)], ["101", "102"])
        self.assertEqual(b.nhom.count(), 1)
        nk = NhatKyHeThong.objects.filter(hanh_dong="XOA", doi_tuong="danh_muc.LoaiHoSo").first()
        self.assertEqual(nk.du_lieu_truoc["ma"], "201")

    def test_so_sanh(self):
        b = self.ban_sua()
        sua_doi.luu_dong(self.dong_moi(b, "103", b.nhom.get(ten="Nhóm A")), self.quan_tri)
        d = b.loai_ho_so.get(ma="102")
        d.so_nam, d.thoi_han_nguyen_van = 10, "10 năm"
        sua_doi.luu_dong(d, self.quan_tri)
        sua_doi.bo_dong(b.loai_ho_so.get(ma="201"), self.quan_tri)
        kq = sua_doi.so_sanh(b)
        self.assertEqual([r.ma for r in kq["them"]], ["103"])
        self.assertEqual([r.ma for r in kq["bo"]], ["201"])
        self.assertEqual([(r.ma, ct) for r, ct in kq["sua"]], [("102", [("Thời hạn", "05 năm", "10 năm")])])
        self.assertIsNone(sua_doi.so_sanh(self.goc))

    def test_da_ban_hanh_khong_them_bo_duoc(self):
        with self.assertRaises(ValidationError):
            sua_doi.luu_dong(self.dong_moi(self.goc, "103", self.goc.nhom.first()), self.quan_tri)
        with self.assertRaises(ValidationError):
            sua_doi.bo_dong(self.goc.loai_ho_so.first(), self.quan_tri)

    def test_hai_ban_cung_goc_chi_mot_ban_ghi_nhan_duoc(self):
        a, b = self.ban_sua("2/QĐ"), self.ban_sua("3/QĐ")
        dm.ghi_nhan_ban_hanh(a, self.lanh_dao)
        with self.assertRaises(ValidationError):
            dm.ghi_nhan_ban_hanh(b, self.lanh_dao)


    def test_moi_nguoi_da_sua_deu_khong_duoc_ghi_nhan(self):
        b = self.ban_sua()
        sua_doi.bo_dong(b.loai_ho_so.get(ma="201"), self.lanh_dao)
        sua_doi.luu_dong(self.dong_moi(b, "103", b.nhom.first()), self.quan_tri)
        with self.assertRaises(ValidationError):
            dm.ghi_nhan_ban_hanh(b, self.lanh_dao)

    def test_chi_quan_tri_duoc_tu_ghi_nhan_va_nhat_ky_ghi_ro(self):
        """Người dùng chọn 30/12/2026: quản trị tự xác nhận; người khác vẫn theo nguyên tắc hai người."""
        a = self.ban_sua()
        dm.ghi_nhan_ban_hanh(a, self.quan_tri)
        a.refresh_from_db()
        self.assertEqual((a.trang_thai, a.nguoi_ghi_nhan), ("HIEU_LUC", self.quan_tri))
        nk = NhatKyHeThong.objects.filter(hanh_dong="GHI_NHAN_BAN_HANH").first()
        self.assertIn("tự ghi nhận", nk.mo_ta)
        self.assertTrue(nk.du_lieu_sau["tu_ghi_nhan"])

    def test_nguoi_khac_ghi_nhan_thi_nhat_ky_khong_ghi_tu_ghi_nhan(self):
        dm.ghi_nhan_ban_hanh(self.ban_sua(), self.lanh_dao)
        nk = NhatKyHeThong.objects.filter(hanh_dong="GHI_NHAN_BAN_HANH").first()
        self.assertNotIn("tự ghi nhận", nk.mo_ta)

    def test_ghi_nhan_dung_ban_da_xem(self):
        b = self.ban_sua()
        da_xem = dm.dau_van(b)
        sua_doi.luu_dong(self.dong_moi(b, "103", b.nhom.first()), self.quan_tri)
        with self.assertRaises(ValidationError):
            dm.ghi_nhan_ban_hanh(b, self.lanh_dao, da_xem)
        dm.ghi_nhan_ban_hanh(b, self.lanh_dao, dm.dau_van(b))

    def test_chuyen_cho_va_bo_dong_giu_stt_lien_tuc(self):
        b = self.ban_sua()
        nhom = b.nhom.get(ten="Nhóm B")
        for ma in ("202", "203"):
            sua_doi.luu_dong(self.dong_moi(b, ma, nhom), self.quan_tri)

        def chuyen(ma, stt):
            d = b.loai_ho_so.get(ma=ma)
            d.stt = stt
            sua_doi.luu_dong(d, self.quan_tri)
            return [(x[0], x[1]) for x in self.ds(b)]
        self.assertEqual(chuyen("203", 3), list(enumerate(["101", "102", "203", "201", "202"], 1)))
        self.assertEqual(chuyen("203", 9999), list(enumerate(["101", "102", "201", "202", "203"], 1)))
        self.assertEqual(chuyen("201", None), list(enumerate(["101", "102", "202", "203", "201"], 1)))
        sua_doi.bo_dong(b.loai_ho_so.get(ma="101"), self.quan_tri)
        self.assertEqual([x[0] for x in self.ds(b)], [1, 2, 3, 4])

    def test_doi_ten_nhom_giu_thu_tu(self):
        b = self.ban_sua()
        sua_doi.doi_ten_nhom(b.nhom.get(ten="Nhóm A"), "Nhóm A mới", self.quan_tri)
        self.assertEqual(self.ds(b)[0], (1, "101", "Nhóm A mới"))
        with self.assertRaises(ValidationError):
            sua_doi.doi_ten_nhom(b.nhom.get(ten="Nhóm B"), "nhóm a mới", self.quan_tri)
        with self.assertRaises(ValidationError):
            sua_doi.doi_ten_nhom(self.goc.nhom.first(), "x", self.quan_tri)


class TrangTest(SuaDoiCoSo):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.quan_tri)

    def test_quan_tri_lam_tron_quy_trinh_nhap_tay(self):
        r = self.client.get(reverse("danh_muc_chi_tiet", args=[self.goc.pk]))
        self.assertContains(r, reverse("danh_muc_sua_doi", args=[self.goc.pk]))
        r = self.client.post(reverse("danh_muc_sua_doi", args=[self.goc.pk]), {
            "so_quyet_dinh": "2/QĐ-SD", "ngay_quyet_dinh": "2026-12-01", "nguoi_ky": "GĐ", "hieu_luc_tu": "2026-12-01"})
        b = BangDanhMuc.objects.get(so_quyet_dinh="2/QĐ-SD")
        self.assertRedirects(r, reverse("danh_muc_chi_tiet", args=[b.pk]))
        r = self.client.post(reverse("danh_muc_loai_them", args=[b.pk]), {
            "nhom": b.nhom.first().pk, "ma": "103", "ten": "Loại mới", "thoi_han_nguyen_van": "10 năm"})
        self.assertEqual(r.status_code, 302)
        d = b.loai_ho_so.get(ma="103")
        self.assertEqual((d.loai_thoi_han, d.so_nam, d.stt), ("SO_NAM", 10, 3))
        d2 = b.loai_ho_so.get(ma="102")
        r = self.client.post(reverse("danh_muc_loai_sua", args=[d2.pk]), {
            "nhom": d2.nhom_id, "stt": d2.stt, "ma": "102", "ten": d2.ten, "thoi_han_nguyen_van": "Vĩnh viễn"})
        self.assertEqual(r.status_code, 302)
        d2.refresh_from_db()
        self.assertEqual((d2.loai_thoi_han, d2.so_nam, d2.stt), ("VINH_VIEN", None, 2))
        self.client.post(reverse("danh_muc_loai_bo", args=[b.loai_ho_so.get(ma="201").pk]))
        r = self.client.get(reverse("danh_muc_chi_tiet", args=[b.pk]))
        self.assertContains(r, "Thay đổi so với QĐ 1/QĐ-CU")
        self.assertEqual([x.ma for x in r.context["so_sanh"]["bo"]], ["201"])
        self.assertContains(r, "bạn đang tự xác nhận")
        self.client.post(reverse("danh_muc_ghi_nhan", args=[b.pk]),
                         {"da_doi_chieu": "1", "dau_van": r.context["dau_van"]})
        b.refresh_from_db()
        self.goc.refresh_from_db()
        self.assertEqual((b.trang_thai, self.goc.trang_thai), ("HIEU_LUC", "HET_HIEU_LUC"))

    def test_loi_nhap_bao_o_o_nhap(self):
        b = self.ban_sua()
        url = reverse("danh_muc_loai_them", args=[b.pk])
        chung = {"nhom": b.nhom.first().pk, "ma": "105", "ten": "x", "thoi_han_nguyen_van": "10 năm"}
        for doi, o in [({"ma": "102"}, "ma"), ({"thoi_han_nguyen_van": "10"}, "thoi_han_nguyen_van"),
                       ({"thoi_han_nguyen_van": "80 năm"}, "thoi_han_nguyen_van"), ({"nhom": ""}, "nhom"),
                       ({"stt": "0"}, "stt"), ({"stt": "2147483647"}, "stt")]:
            with self.subTest(doi=doi):
                r = self.client.post(url, {**chung, **doi})
                self.assertEqual(r.status_code, 200)
                self.assertIn(o, r.context["form"].errors)
        self.assertEqual(b.loai_ho_so.count(), 3)
        r = self.client.post(url, {**chung, "thoi_han_nguyen_van": "Theo tuổi thọ công trình", "ghi_khac": "on"})
        self.assertEqual(b.loai_ho_so.get(ma="105").loai_thoi_han, "KHAC")
        self.client.post(url, {**chung, "ma": "106", "nhom_moi": "Nhóm Z"})  # gõ nhóm mới thì bỏ qua nhóm đang chọn
        self.assertEqual(b.loai_ho_so.get(ma="106").nhom.ten, "Nhóm Z")
        d = b.loai_ho_so.get(ma="101")
        r = self.client.post(reverse("danh_muc_loai_sua", args=[d.pk]), {
            "nhom": d.nhom_id, "stt": d.stt, "ma": "102", "ten": d.ten, "thoi_han_nguyen_van": "Vĩnh viễn"})
        self.assertIn("ma", r.context["form"].errors)

    def test_sua_ghi_chu_khong_doi_cach_phan_loai_thoi_han(self):
        b = self.ban_sua()
        d = b.loai_ho_so.get(ma="102")
        LoaiHoSo.objects.filter(pk=d.pk).update(thoi_han_nguyen_van="5 năm kể từ khi tất toán")
        r = self.client.post(reverse("danh_muc_loai_sua", args=[d.pk]), {
            "nhom": d.nhom_id, "stt": d.stt, "ma": "102", "ten": d.ten, "ghi_chu": "mới",
            "thoi_han_nguyen_van": "5 năm kể từ khi tất toán"})
        self.assertEqual(r.status_code, 302)
        d.refresh_from_db()
        self.assertEqual((d.loai_thoi_han, d.so_nam, d.ghi_chu), ("SO_NAM", 5, "mới"))
        r = self.client.post(reverse("danh_muc_nhom_sua", args=[d.nhom_id]), {"ten": "Nhóm đổi tên"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(b.nhom.filter(ten="Nhóm đổi tên").exists())

    def test_da_ban_hanh_va_khong_quyen_bi_chan(self):
        d = self.goc.loai_ho_so.first()
        self.assertEqual(self.client.get(reverse("danh_muc_loai_them", args=[self.goc.pk])).status_code, 302)
        self.assertEqual(self.client.post(reverse("danh_muc_loai_bo", args=[d.pk])).status_code, 302)
        self.assertEqual(self.goc.loai_ho_so.count(), 3)
        self.assertEqual(self.client.get(reverse("danh_muc_loai_bo", args=[d.pk])).status_code, 405)
        self.client.force_login(self.ql_kho)  # chỉ xem
        for ten, pk in [("danh_muc_sua_doi", self.goc.pk), ("danh_muc_loai_them", self.goc.pk)]:
            self.assertEqual(self.client.get(reverse(ten, args=[pk])).status_code, 403)
        self.assertNotContains(self.client.get(reverse("danh_muc_chi_tiet", args=[self.goc.pk])), "/sua-doi/")


class HoSoDangLapTest(SuaDoiCoSo):
    def test_ho_so_dang_lap_chon_san_muc_cung_so_ky_hieu(self):
        cu = self.goc.loai_ho_so.get(ma="102")
        hs = HoSo(don_vi=self.th, loai_ho_so=cu, tieu_de="x", trang_thai="NHAP", nguoi_tao=self.luu_tru)
        self.assertEqual(HoSoForm(instance=hs).initial["loai_ho_so"], cu.pk)
        b = self.ban_sua()
        dm.ghi_nhan_ban_hanh(b, self.lanh_dao)
        hs.loai_ho_so = LoaiHoSo.objects.get(pk=cu.pk)
        self.assertEqual(HoSoForm(instance=hs).initial["loai_ho_so"], b.loai_ho_so.get(ma="102").pk)
