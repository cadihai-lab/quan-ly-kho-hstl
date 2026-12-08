from importlib import import_module

from django.apps import apps as django_apps
from django.test import Client, TestCase

from apps.tai_khoan.models import NguoiDung, PhanCong
from apps.tai_khoan.phan_quyen import co_quyen

co_cau = import_module("apps.to_chuc.migrations.0002_co_cau_agribank_khanh_hoa")
tk = import_module("apps.tai_khoan.migrations.0013_tai_khoan_co_cau_moi")


class TaiKhoanCoCauTest(TestCase):
    def test_khong_co_4700_thi_bo_qua(self):
        n = NguoiDung.objects.count()
        tk.tao(django_apps, None)
        self.assertEqual(NguoiDung.objects.count(), n)

    def test_tao_60_tai_khoan_dung_pham_vi(self):
        from apps.to_chuc.models import DonVi
        DonVi.objects.create(ma="4700", ten="Agribank Chi nhánh Khánh Hòa", loai="CHI_NHANH")
        for ma in ("KTNQ", "KHDN", "KHCN", "KTGS", "KHNV", "TH"):
            DonVi.objects.create(ma=ma, ten=ma, don_vi_cha=DonVi.objects.get(ma="4700"))
        co_cau.ap_dung(django_apps, None)
        NguoiDung.objects.create(username="th", ho_ten="Có sẵn")
        tk.tao(django_apps, None)
        tk.tao(django_apps, None)
        self.assertEqual(NguoiDung.objects.filter(phan_cong__van_ban_phan_cong=tk.VAN_BAN).count(), 59)
        self.assertEqual(NguoiDung.objects.get(username="th").ho_ten, "Có sẵn")
        cr = DonVi.objects.get(ma="CR")
        u = NguoiDung.objects.get(username="cr.kiemsoat")
        self.assertTrue(u.bat_buoc_doi_mat_khau)
        self.assertTrue(co_quyen(u, "ho_so.kiem_soat_nop_luu", DonVi.objects.get(ma="CR-KH")))
        self.assertFalse(co_quyen(u, "ho_so.kiem_soat_nop_luu", DonVi.objects.get(ma="KTNQ")))
        self.assertTrue(co_quyen(NguoiDung.objects.get(username="cr.lanhdao"), "ho_so.duyet_nop_luu", cr))
        lap = NguoiDung.objects.get(username="cr.ktnq")
        self.assertTrue(co_quyen(lap, "ho_so.lap_nop_luu", DonVi.objects.get(ma="CR-KTNQ")))
        self.assertFalse(co_quyen(lap, "ho_so.lap_nop_luu", DonVi.objects.get(ma="CR-KH")))
        self.assertFalse(co_quyen(lap, "ho_so.kiem_soat_nop_luu", DonVi.objects.get(ma="CR-KTNQ")))
        self.assertEqual(PhanCong.objects.filter(van_ban_phan_cong=tk.VAN_BAN).count(), 59)
