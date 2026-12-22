"""Cơ cấu 22/12/2026: Agribank CN Khánh Hòa là đơn vị chung, dưới có Hội sở và các chi nhánh loại II."""
from importlib import import_module

from django.apps import apps as django_apps
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.ho_so.lap_ho_so import ten_don_vi_tren_bia
from apps.ho_so.models import HoSo, Phong
from apps.ho_so.views import phong_cua_don_vi
from apps.tai_khoan.phan_quyen import pham_vi_hop_nhat
from apps.to_chuc.models import DonVi

from .test_ho_so import CoSo

co_cau = import_module("apps.to_chuc.migrations.0002_co_cau_agribank_khanh_hoa")
hoi_so = import_module("apps.to_chuc.migrations.0004_hoi_so")


class MigrationHoiSoTest(TestCase):
    def test_khong_co_4700_thi_bo_qua(self):
        hoi_so.ap_dung(django_apps, None)
        self.assertFalse(DonVi.objects.exists())

    def test_dung_cay_moi(self):
        goc = DonVi.objects.create(ma="4700", ten="Agribank Chi nhánh Khánh Hòa", loai="CHI_NHANH")
        pgd = DonVi.objects.create(ma="PGDNNT", ten="PGD Nam Nha Trang", loai="PGD", don_vi_cha=goc)
        co_cau.ap_dung(django_apps, None)
        them = DonVi.objects.create(ma="MOI", ten="Phòng người dùng tự thêm", don_vi_cha=goc)
        truoc = set(DonVi.objects.values_list("pk", "ma"))
        for _ in range(2):  # chạy lại không đổi gì thêm
            hoi_so.ap_dung(django_apps, None)
            hs = DonVi.objects.get(loai="HOI_SO")
            self.assertEqual((hs.ma, hs.don_vi_cha_id), ("HOISO", goc.pk))
            self.assertEqual(set(DonVi.objects.filter(don_vi_cha=hs).values_list("ma", flat=True)),
                             {"BLD", "KTNQ", "KHDN", "KHCN", "KTGS", "KHQLRR", "TH", "MOI"})
            self.assertEqual(DonVi.objects.filter(don_vi_cha=goc, loai="CHI_NHANH").count(), 10)
            self.assertEqual(DonVi.objects.filter(don_vi_cha=goc).count(), 11)
        self.assertEqual(truoc, set(DonVi.objects.exclude(pk=hs.pk).values_list("pk", "ma")))
        self.assertEqual(DonVi.objects.get(ma="BLD").ten, "Ban Giám đốc Chi nhánh Khánh Hòa")
        pgd.refresh_from_db()
        self.assertEqual(pgd.don_vi_cha.ma, "KTNQ")
        self.assertEqual(DonVi.objects.get(ma="CR").ten_loai, "Chi nhánh loại II")
        self.assertEqual(goc.ten_loai, "Chi nhánh")
        hoi_so.hoan_tac(django_apps, None)
        them.refresh_from_db()
        self.assertEqual(them.don_vi_cha_id, goc.pk)

    def test_khong_ghi_de_ten_da_sua(self):
        goc = DonVi.objects.create(ma="4700", ten="X", loai="CHI_NHANH")
        DonVi.objects.create(ma="BLD", ten="Ban GĐ", loai="KHAC", don_vi_cha=goc)
        hoi_so.ap_dung(django_apps, None)
        self.assertEqual(DonVi.objects.get(ma="BLD").ten, "Ban GĐ")


class HoiSoTest(CoSo):
    """cn (chung) > hs (Hội sở) > th, kt; cn > cr (loại II) > cr_kt."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.hs = DonVi.objects.create(ma="HOISO", ten="Hội sở", loai="HOI_SO", don_vi_cha=cls.cn)
        DonVi.objects.filter(pk__in=[cls.th.pk, cls.kt.pk]).update(don_vi_cha=cls.hs)
        cls.th.refresh_from_db()
        cls.kt.refresh_from_db()
        cls.cr = DonVi.objects.create(ma="CR", ten="Chi nhánh Cam Ranh", loai="CHI_NHANH", don_vi_cha=cls.cn)
        cls.cr_kt = DonVi.objects.create(ma="CR-KTNQ", ten="Phòng KTNQ", loai="PHONG", don_vi_cha=cls.cr)
        cls.toan = cls.tao("toanquyen", "CAN_BO_LUU_TRU")
        cls.luu_cn = cls.tao("luucn", "CAN_BO_LUU_TRU", cls.cn)
        cls.luu_hs = cls.tao("luuhs", "CAN_BO_LUU_TRU", cls.hs)

    def test_pham_vi_hoi_so_va_chi_nhanh_nhu_nhau_khong_gom_loai_ii(self):
        for u in (self.luu_cn, self.luu_hs):
            pv = pham_vi_hop_nhat(u, ["ho_so.tiep_nhan"])
            self.assertEqual(pv, {self.cn.pk, self.hs.pk, self.th.pk, self.kt.pk}, u)

    def test_mau_bieu_va_phong_giu_nguyen(self):
        self.assertEqual(self.kt.ten_tren_mau, "Chi nhánh thử")
        self.assertEqual(ten_don_vi_tren_bia(self.kt), ["Chi nhánh thử", self.kt.ten])
        self.assertEqual(self.kt.chi_nhanh(), self.cn)
        p = Phong.objects.filter(don_vi=self.cn).first() or Phong.objects.create(so="77", ten="P", don_vi=self.cn)
        self.assertEqual(phong_cua_don_vi(self.kt), p)

    def _so(self, nguoi, **g):
        self.client.force_login(nguoi)
        return self.client.get(reverse("ho_so_ds"), g).context["trang"].paginator.count

    def test_loc_gop_theo_khoi(self):
        for dv, n in ((self.th, 1), (self.kt, 2), (self.cr_kt, 3)):
            self.dot_co_ho_so(n, don_vi=dv, nguoi=self.lap_th)
        HoSo.objects.update(trang_thai="DA_NOP_LUU")
        for dv, n in ((self.cn, 6), (self.hs, 3), (self.cr, 3), (self.th, 1)):
            self.assertEqual(self._so(self.toan, don_vi=dv.pk), n, dv)
            r = self.client.get(reverse("bao_cao_thong_ke"),
                                {"tu": "2020-01-01", "den": "2030-12-31", "don_vi": dv.pk})
            self.assertEqual(r.context["sl"]["tong_dv"].get("tong", 0), n, dv)
        self.assertEqual(self._so(self.toan, don_vi=self.hs.pk, chi_don_vi=1), 0)
        self.assertEqual(self._so(self.toan, q="CR"), 3)
        # Lọc theo đơn vị chung không mở rộng quyền: người của Hội sở không thấy hồ sơ chi nhánh loại II.
        for u in (self.luu_cn, self.luu_hs):
            self.assertEqual(self._so(u, don_vi=self.cn.pk), 3)
            r = self.client.get(reverse("bao_cao_thong_ke"),
                                {"tu": "2020-01-01", "den": "2030-12-31", "don_vi": self.cn.pk})
            self.assertEqual(r.context["sl"]["tong_dv"]["tong"], 3)

    def test_rang_buoc_cay(self):
        for loai, cha in (("HOI_SO", None), ("HOI_SO", self.th), ("HOI_SO", self.cn), ("CHI_NHANH", self.hs)):
            with self.assertRaises(ValidationError, msg=(loai, cha)):
                DonVi(ma="Z", ten="Z", loai=loai, don_vi_cha=cha).full_clean()
        self.hs.full_clean()
