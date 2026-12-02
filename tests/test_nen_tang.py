"""Kiểm thử giai đoạn 1: đăng nhập, phân quyền, nhật ký.

Chỉ dùng dữ liệu giả. Không dùng TransactionTestCase: bảng nhật ký chặn TRUNCATE.
"""
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.nhat_ky import dich_vu
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.models import NguoiDung, PhanCong, VaiTro
from apps.tai_khoan.phan_quyen import Q_, co_quyen
from apps.to_chuc.models import DonVi

MK = "MatKhauThu@2026"
HD = NhatKyHeThong.HanhDong


class CoSo(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cn = DonVi.objects.create(ma="CN", ten="Chi nhánh thử", loai="CHI_NHANH")
        cls.p1 = DonVi.objects.create(ma="P1", ten="Phòng 1", loai="PHONG", don_vi_cha=cls.cn)
        cls.p2 = DonVi.objects.create(ma="P2", ten="Phòng 2", loai="PHONG", don_vi_cha=cls.cn)
        cls.to1 = DonVi.objects.create(ma="T1", ten="Tổ 1", loai="TO", don_vi_cha=cls.p1)
        cls.qt = cls.tao("quantri", cls.cn)
        cls.qt_p1 = cls.tao("quantri_p1", cls.p1)
        cls.nv1 = cls.tao("nv1", cls.to1)
        cls.nv2 = cls.tao("nv2", cls.p2)
        vt_qt = VaiTro.objects.get(ma="QUAN_TRI_HE_THONG")
        PhanCong.objects.create(nguoi_dung=cls.qt, vai_tro=vt_qt)
        PhanCong.objects.create(nguoi_dung=cls.qt_p1, vai_tro=vt_qt, don_vi_pham_vi=cls.p1)

    @staticmethod
    def tao(ten, don_vi, doi_mk=False):
        u = NguoiDung(username=ten, ho_ten=ten.upper(), don_vi=don_vi, bat_buoc_doi_mat_khau=doi_mk)
        u.set_password(MK)
        u.save()
        return u

    def dang_nhap(self, ten, mk=MK):
        return self.client.post(reverse("dang_nhap"), {"username": ten, "password": mk})


class DangNhapTest(CoSo):
    def test_dang_nhap_dung_ghi_nhat_ky(self):
        r = self.dang_nhap("nv1")
        self.assertRedirects(r, reverse("trang_chu"), fetch_redirect_response=False)
        self.assertTrue(NhatKyHeThong.objects.filter(hanh_dong=HD.DANG_NHAP, ten_dang_nhap="nv1").exists())

    @override_settings(SO_LAN_SAI_TOI_DA=5, PHUT_KHOA_TAI_KHOAN=15)
    def test_sai_5_lan_bi_tam_khoa_ke_ca_mat_khau_dung(self):
        for _ in range(5):
            self.assertEqual(self.dang_nhap("nv1", "sai").status_code, 200)
        self.nv1.refresh_from_db()
        self.assertTrue(self.nv1.dang_bi_tam_khoa())
        r = self.dang_nhap("nv1")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "tạm khóa")
        self.assertEqual(NhatKyHeThong.objects.filter(hanh_dong=HD.TAM_KHOA, ten_dang_nhap="nv1").count(), 1)

    def test_het_thoi_gian_khoa_dang_nhap_lai_duoc(self):
        NguoiDung.objects.filter(pk=self.nv1.pk).update(khoa_den=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.dang_nhap("nv1").status_code, 302)

    def test_ten_khong_ton_tai_van_ghi_nhat_ky(self):
        self.dang_nhap("khong_co_ai", "x")
        self.assertTrue(NhatKyHeThong.objects.filter(hanh_dong=HD.DANG_NHAP_SAI, ten_dang_nhap="khong_co_ai").exists())

    def test_bat_buoc_doi_mat_khau(self):
        self.tao("moi", self.p1, doi_mk=True)
        self.dang_nhap("moi")
        r = self.client.get(reverse("trang_chu"))
        self.assertRedirects(r, reverse("doi_mat_khau"), fetch_redirect_response=False)
        r = self.client.post(reverse("doi_mat_khau"), {
            "old_password": MK, "new_password1": "MatKhauMoi#2026x", "new_password2": "MatKhauMoi#2026x"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.client.get(reverse("trang_chu")).status_code, 200)


class PhanQuyenTest(CoSo):
    def test_superuser_khong_co_quyen_nghiep_vu(self):
        su = self.tao("su", self.cn)
        NguoiDung.objects.filter(pk=su.pk).update(is_superuser=True, is_staff=True)
        su.refresh_from_db()
        self.assertFalse(co_quyen(su, Q_.QUAN_LY_NGUOI_DUNG))

    def test_pham_vi_don_vi_gom_cap_duoi(self):
        self.assertTrue(co_quyen(self.qt_p1, Q_.QUAN_LY_NGUOI_DUNG, self.to1))
        self.assertFalse(co_quyen(self.qt_p1, Q_.QUAN_LY_NGUOI_DUNG, self.p2))
        self.assertTrue(co_quyen(self.qt, Q_.QUAN_LY_NGUOI_DUNG, self.p2))

    def test_quan_tri_duoc_xem_nhat_ky(self):
        # Chi nhánh xác nhận 02/12/2026: Quản trị hệ thống được xem nhật ký.
        self.assertTrue(co_quyen(self.qt, Q_.XEM_NHAT_KY))

    def test_ngoai_pham_vi_bi_tu_choi_va_ghi_nhat_ky(self):
        self.client.force_login(self.qt_p1)
        r = self.client.get(reverse("nguoi_dung_chi_tiet", args=[self.nv2.pk]))
        self.assertEqual(r.status_code, 403)
        self.assertTrue(NhatKyHeThong.objects.filter(hanh_dong=HD.TU_CHOI, ten_dang_nhap="quantri_p1").exists())
        r = self.client.get(reverse("nguoi_dung_chi_tiet", args=[self.nv1.pk]))
        self.assertEqual(r.status_code, 200)

    def test_danh_sach_chi_hien_trong_pham_vi(self):
        self.client.force_login(self.qt_p1)
        r = self.client.get(reverse("nguoi_dung_ds"))
        ten = {u.username for u in r.context["trang"]}
        self.assertIn("nv1", ten)
        self.assertNotIn("nv2", ten)

    def test_nguoi_khong_quyen_bi_403(self):
        self.client.force_login(self.nv1)
        self.assertEqual(self.client.get(reverse("don_vi_ds")).status_code, 403)
        self.assertEqual(self.client.get(reverse("nhat_ky_ds")).status_code, 403)

    def test_khong_tu_giao_vai_tro(self):
        self.client.force_login(self.qt)
        vt = VaiTro.objects.get(ma="LANH_DAO_LUU_TRU")
        r = self.client.post(reverse("phan_cong_them", args=[self.qt.pk]),
                             {"vai_tro": vt.pk, "tu_ngay": timezone.localdate().isoformat()})
        self.assertEqual(r.status_code, 403)
        self.assertFalse(PhanCong.objects.filter(nguoi_dung=self.qt, vai_tro=vt).exists())

    def test_ket_thuc_phan_cong_mat_quyen_ngay(self):
        pc = PhanCong.objects.get(nguoi_dung=self.qt_p1)
        self.client.force_login(self.qt)
        self.client.post(reverse("phan_cong_ket_thuc", args=[pc.pk]))
        self.assertFalse(co_quyen(self.qt_p1, Q_.QUAN_LY_NGUOI_DUNG))

    def test_phan_cong_het_han(self):
        hom_qua = timezone.localdate() - timedelta(days=1)
        PhanCong.objects.filter(nguoi_dung=self.qt_p1).update(tu_ngay=hom_qua - timedelta(days=5), den_ngay=hom_qua)
        self.assertFalse(co_quyen(self.qt_p1, Q_.QUAN_LY_NGUOI_DUNG))

    def test_khong_tu_khoa_minh(self):
        self.client.force_login(self.qt)
        self.client.post(reverse("nguoi_dung_khoa", args=[self.qt.pk]))
        self.qt.refresh_from_db()
        self.assertTrue(self.qt.is_active)


class KhongXoaTest(CoSo):
    def test_model_khong_cho_xoa(self):
        for obj in (self.p2, self.nv1, VaiTro.objects.first(), PhanCong.objects.first()):
            with self.assertRaises(ValidationError):
                obj.delete()

    def test_don_vi_khong_tao_vong(self):
        self.cn.don_vi_cha = self.to1
        with self.assertRaises(ValidationError):
            self.cn.full_clean()


class NhatKyTest(CoSo):
    def test_model_khong_cho_sua_xoa(self):
        d = dich_vu.ghi(HD.XEM, mo_ta="thử")
        with self.assertRaises(Exception):
            d.save()
        with self.assertRaises(Exception):
            NhatKyHeThong.objects.filter(pk=d.pk).update(mo_ta="sửa")
        with self.assertRaises(Exception):
            NhatKyHeThong.objects.filter(pk=d.pk).delete()

    def test_trigger_csdl_chan_update_delete_truncate(self):
        d = dich_vu.ghi(HD.XEM, mo_ta="thử")
        for sql in ("UPDATE nhat_ky_nhatkyhethong SET mo_ta='x' WHERE id=%s",
                    "DELETE FROM nhat_ky_nhatkyhethong WHERE id=%s",
                    "TRUNCATE nhat_ky_nhatkyhethong"):
            with self.subTest(sql=sql), self.assertRaises(DatabaseError), transaction.atomic():
                with connection.cursor() as c:
                    c.execute(sql, [d.pk] if "%s" in sql else None)

    def test_chuoi_bam_hop_le_va_phat_hien_sua(self):
        dich_vu.ghi(HD.XEM, mo_ta="một")
        d = dich_vu.ghi(HD.XEM, mo_ta="hai")
        dich_vu.ghi(HD.XEM, mo_ta="ba")
        hop_le, so_dong, loi = dich_vu.kiem_tra_chuoi()
        self.assertTrue(hop_le, loi)
        # Giả lập kẻ có quyền chủ bảng tắt trigger rồi sửa: chuỗi băm phải phát hiện.
        with connection.cursor() as c:
            c.execute("SET CONSTRAINTS ALL IMMEDIATE")  # khóa ngoại của Django là DEFERRED
            c.execute("ALTER TABLE nhat_ky_nhatkyhethong DISABLE TRIGGER USER")
            c.execute("UPDATE nhat_ky_nhatkyhethong SET mo_ta='đã sửa' WHERE id=%s", [d.pk])
            c.execute("ALTER TABLE nhat_ky_nhatkyhethong ENABLE TRIGGER USER")
        hop_le, _, loi = dich_vu.kiem_tra_chuoi()
        self.assertFalse(hop_le)
        self.assertTrue(any(str(d.pk) in l for l in loi))

    def test_phat_hien_xoa_dong(self):
        dich_vu.ghi(HD.XEM, mo_ta="một")
        d = dich_vu.ghi(HD.XEM, mo_ta="hai")
        dich_vu.ghi(HD.XEM, mo_ta="ba")
        with connection.cursor() as c:
            c.execute("SET CONSTRAINTS ALL IMMEDIATE")  # khóa ngoại của Django là DEFERRED
            c.execute("ALTER TABLE nhat_ky_nhatkyhethong DISABLE TRIGGER USER")
            c.execute("DELETE FROM nhat_ky_nhatkyhethong WHERE id=%s", [d.pk])
            c.execute("ALTER TABLE nhat_ky_nhatkyhethong ENABLE TRIGGER USER")
        self.assertFalse(dich_vu.kiem_tra_chuoi()[0])

    def test_tu_dong_ghi_thay_doi_khong_co_mat_khau(self):
        self.client.force_login(self.qt)
        self.client.post(reverse("nguoi_dung_sua", args=[self.nv1.pk]), {
            "username": "nv1", "ho_ten": "Tên mới", "chuc_vu": "", "don_vi": self.to1.pk, "email": ""})
        d = NhatKyHeThong.objects.filter(hanh_dong=HD.SUA, doi_tuong="tai_khoan.NguoiDung",
                                         doi_tuong_id=str(self.nv1.pk)).latest("id")
        self.assertEqual(d.du_lieu_truoc, {"ho_ten": "NV1"})
        self.assertEqual(d.du_lieu_sau, {"ho_ten": "Tên mới"})
        self.assertEqual(d.ten_dang_nhap, "quantri")
        for dong in NhatKyHeThong.objects.all():
            self.assertNotIn("password", dong.du_lieu_sau or {})

    def test_doi_quyen_vai_tro_ghi_nhat_ky(self):
        self.client.force_login(self.qt)
        vt = VaiTro.objects.get(ma="NGUOI_SU_DUNG")
        from apps.tai_khoan.models import Quyen
        q = Quyen.objects.get(ma=Q_.XEM_NHAT_KY)
        self.client.post(reverse("vai_tro_sua", args=[vt.pk]), {"ten": vt.ten, "mo_ta": vt.mo_ta, "quyen": [q.pk]})
        d = NhatKyHeThong.objects.filter(doi_tuong="tai_khoan.VaiTro", doi_tuong_id=str(vt.pk)).latest("id")
        self.assertEqual(d.du_lieu_sau, {"quyen": [Q_.XEM_NHAT_KY]})

    def test_trang_nhat_ky_cho_kiem_soat(self):
        ks = self.tao("kiemsoat", self.cn)
        PhanCong.objects.create(nguoi_dung=ks, vai_tro=VaiTro.objects.get(ma="KIEM_TRA_KIEM_SOAT"))
        self.client.force_login(ks)
        self.assertEqual(self.client.get(reverse("nhat_ky_ds")).status_code, 200)
        r = self.client.get(reverse("nhat_ky_kiem_tra"))
        self.assertContains(r, "Toàn vẹn")


class GiaoDienTest(CoSo):
    def test_cac_trang_quan_tri_hien_thi(self):
        self.client.force_login(self.qt)
        for ten, args in [("trang_chu", []), ("don_vi_ds", []), ("don_vi_them", []), ("don_vi_sua", [self.p1.pk]),
                          ("nguoi_dung_ds", []), ("nguoi_dung_them", []), ("nguoi_dung_chi_tiet", [self.nv1.pk]),
                          ("nguoi_dung_sua", [self.nv1.pk]), ("phan_cong_them", [self.nv1.pk]),
                          ("vai_tro_ds", []), ("doi_mat_khau", [])]:
            with self.subTest(ten=ten):
                self.assertEqual(self.client.get(reverse(ten, args=args)).status_code, 200)

    def test_tao_nguoi_dung_bat_doi_mat_khau(self):
        self.client.force_login(self.qt_p1)
        r = self.client.post(reverse("nguoi_dung_them"), {
            "username": "NV_Moi", "ho_ten": "Nhân viên mới", "chuc_vu": "", "don_vi": self.to1.pk, "email": "",
            "mat_khau": "TamThoi#2026abc"})
        self.assertEqual(r.status_code, 302)
        u = NguoiDung.objects.get(username="nv_moi")
        self.assertTrue(u.bat_buoc_doi_mat_khau)

    def test_khong_tao_nguoi_dung_ngoai_pham_vi(self):
        self.client.force_login(self.qt_p1)
        r = self.client.post(reverse("nguoi_dung_them"), {
            "username": "ngoai", "ho_ten": "Ngoài", "don_vi": self.p2.pk, "mat_khau": "TamThoi#2026abc"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(NguoiDung.objects.filter(username="ngoai").exists())
