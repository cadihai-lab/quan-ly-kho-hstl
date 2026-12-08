from importlib import import_module

from django.apps import apps as django_apps
from django.test import TestCase

from apps.ho_so.models import HoSo  # noqa: F401  (bảo đảm app đã nạp)
from apps.to_chuc.models import DonVi

mig = import_module("apps.to_chuc.migrations.0002_co_cau_agribank_khanh_hoa")


class CoCauKhanhHoaTest(TestCase):
    def chay(self):
        mig.ap_dung(django_apps, None)

    def test_khong_co_4700_thi_bo_qua(self):
        self.chay()
        self.assertFalse(DonVi.objects.exists())

    def test_cap_nhat_giu_don_vi_cu(self):
        tinh = DonVi.objects.create(ma="4700", ten="Agribank Chi nhánh Khánh Hòa", loai="CHI_NHANH")
        ktnq = DonVi.objects.create(ma="KTNQ", ten="Phòng Kế toán – Ngân quỹ", don_vi_cha=tinh)
        dt = DonVi.objects.create(ma="DT", ten="Phòng Điện toán", don_vi_cha=tinh)
        khnv = DonVi.objects.create(ma="KHNV", ten="Phòng Kế hoạch – Nguồn vốn", don_vi_cha=tinh)
        qlrr = DonVi.objects.create(ma="QLRR", ten="Phòng Quản lý rủi ro", don_vi_cha=tinh)
        pgd = DonVi.objects.create(ma="PGDNNT", ten="PGD Nam Nha Trang", loai="PGD", don_vi_cha=tinh)
        nt = DonVi.objects.create(ma="4701", ten="CHI NHÁNH NHA TRANG", loai="CHI_NHANH")
        self.chay()
        self.chay()  # chạy lại không tạo trùng
        khnv.refresh_from_db(); qlrr.refresh_from_db()
        self.assertEqual((khnv.ma, khnv.ten, khnv.con_hieu_luc), ("KHQLRR", "Phòng Kế hoạch và Quản lý rủi ro", True))
        self.assertEqual((qlrr.con_hieu_luc, qlrr.don_vi_cha_id), (False, khnv.pk))
        self.assertIn("nay nhập vào", qlrr.ten)
        ktnq.refresh_from_db(); dt.refresh_from_db(); pgd.refresh_from_db(); nt.refresh_from_db()
        self.assertEqual(ktnq.ten, "Phòng Kế toán và Ngân quỹ")
        self.assertEqual((dt.con_hieu_luc, dt.don_vi_cha_id), (False, ktnq.pk))
        self.assertEqual(dt.ten, "Phòng Điện toán (nay nhập vào Phòng Kế toán và Ngân quỹ)")
        self.assertEqual((pgd.ma, pgd.loai, pgd.ten, pgd.don_vi_cha_id), ("PGDNNT", "PGD", "PGD Nam Nha Trang", ktnq.pk))
        self.assertEqual((nt.don_vi_cha_id, nt.ten), (tinh.pk, "Chi nhánh Nha Trang Khánh Hòa"))
        self.assertEqual(DonVi.objects.filter(loai="CHI_NHANH", don_vi_cha=tinh).count(), 10)
        self.assertEqual(sorted(DonVi.objects.filter(don_vi_cha=nt).values_list("ma", flat=True)), ["4701-KH", "4701-KTNQ"])
        self.assertEqual(DonVi.objects.filter(don_vi_cha__don_vi_cha=tinh, don_vi_cha__loai="CHI_NHANH", loai="PHONG").count(), 2 + 3 * 4 + 2 * 5)
        self.assertEqual(DonVi.objects.get(ma="BLD").don_vi_cha_id, tinh.pk)
        self.assertEqual(pgd.ten_tren_mau, "Agribank Chi nhánh Khánh Hòa")
        self.assertEqual(DonVi.objects.get(ma="NNT-KH").ten_tren_mau, "Chi nhánh Nam Nha Trang Khánh Hòa")
