"""Sao lưu dữ liệu trên phần mềm: toàn hệ thống và từng chi nhánh (người dùng yêu cầu 29/12/2026). Dữ liệu giả."""
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import zipfile
from datetime import date
from datetime import time as dtime
from pathlib import Path
from unittest import mock, skipIf

import openpyxl
from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import connection
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.ho_so.models import DotNopLuu, HoSo
from apps.kho.models import SoBanGiaoChiaKhoa, SoRaVaoKho, ViTri
from apps.kiem_ke.models import DongKiemKe, DotKiemKe, HopKiemKe
from apps.nhat_ky.models import NhatKyHeThong
from apps.sao_luu import chi_nhanh, dich_vu
from apps.to_chuc.models import DonVi

from .test_ho_so import CoSo

MK = "MatKhauThu@2026"


class SaoLuuCoSo(CoSo):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.cr = DonVi.objects.create(ma="CR", ten="Chi nhánh Cam Ranh", loai="CHI_NHANH", don_vi_cha=cls.cn)
        cls.cr_kt = DonVi.objects.create(ma="CR-KTNQ", ten="Phòng KTNQ Cam Ranh", loai="PHONG", don_vi_cha=cls.cr)
        cls.nt = DonVi.objects.create(ma="NT", ten="Chi nhánh Nha Trang", loai="CHI_NHANH", don_vi_cha=cls.cn)
        cls.nt_kt = DonVi.objects.create(ma="NT-KTNQ", ten="Phòng KTNQ Nha Trang", loai="PHONG", don_vi_cha=cls.nt)
        cls.qt = cls.tao("quantri", "QUAN_TRI_HE_THONG")
        cls.qt_cr = cls.tao("quantricr", "QUAN_TRI_HE_THONG", cls.cr)
        cls.qt_phong = cls.tao("quantriphong", "QUAN_TRI_HE_THONG", cls.cr_kt)
        for u in (cls.qt, cls.qt_cr, cls.qt_phong):
            u.set_password(MK)
            u.save()

    def setUp(self):
        self.goc = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.goc, True)
        (self.goc / "media").mkdir()
        o = override_settings(SAO_LUU_DIR=self.goc / "sao_luu", SAO_LUU_DICH_2=None, MEDIA_ROOT=self.goc / "media")
        o.enable()
        self.addCleanup(o.disable)

    def ban_toan_bo(self, ten="20261229-173000"):
        d = self.goc / "sao_luu" / ten
        d.mkdir(parents=True)
        (d / "csdl.dump").write_bytes(b"PGDMP" * 1000)
        (d / "SHA256SUMS").write_text("x  csdl.dump\n")
        return d

    def tai(self, u, ma, mk=MK):
        self.client.force_login(u)
        return self.client.post(reverse("sao_luu_tai", args=[ma]), {"mat_khau": mk})


class QuyenTest(SaoLuuCoSo):
    def test_chi_quan_tri_vao_duoc_va_thay_menu(self):
        url = reverse("sao_luu")
        self.client.force_login(self.luu_tru)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertNotContains(self.client.get(reverse("trang_chu")), f'href="{url}"')
        self.client.force_login(self.qt)
        self.assertContains(self.client.get(url), "Sao lưu toàn hệ thống")
        self.assertContains(self.client.get(reverse("trang_chu")), f'href="{url}"')

    def test_quan_tri_mot_chi_nhanh_chi_thay_ban_cua_minh(self):
        self.ban_toan_bo()
        chi_nhanh_cr = dich_vu.chay(self.qt.pk, None, self.cr.pk)
        chi_nhanh_nt = dich_vu.chay(self.qt.pk, None, self.nt.pk)
        self.assertEqual({b.ma for b in dich_vu.ds_ban_sao(self.qt)}, {"20261229-173000", chi_nhanh_cr, chi_nhanh_nt})
        self.assertEqual([b.ma for b in dich_vu.ds_ban_sao(self.qt_cr)], [chi_nhanh_cr])
        self.assertEqual(dich_vu.ds_ban_sao(self.qt_phong), [])
        self.client.force_login(self.qt_cr)
        r = self.client.get(reverse("sao_luu"))
        self.assertNotContains(r, "Sao lưu toàn hệ thống")
        self.assertContains(r, "Cam Ranh")
        self.assertNotContains(r, "Nha Trang")
        for ma in ("20261229-173000", chi_nhanh_nt):
            self.assertEqual(self.tai(self.qt_cr, ma).status_code, 404)
        self.assertEqual(self.tai(self.qt_cr, chi_nhanh_cr).status_code, 200)

    def test_quan_tri_mot_chi_nhanh_khong_tao_duoc_ban_khac(self):
        self.client.force_login(self.qt_cr)
        with mock.patch.object(dich_vu, "bat_dau") as bd:
            for dl in ({"loai": "toan-bo"}, {"loai": "chi-nhanh", "chi_nhanh": self.nt.pk},
                       {"loai": "chi-nhanh", "chi_nhanh": "x"}, {"loai": "chi-nhanh"}):
                self.assertEqual(self.client.post(reverse("sao_luu"), dl).status_code, 403, dl)
            bd.assert_not_called()
            self.client.post(reverse("sao_luu"), {"loai": "chi-nhanh", "chi_nhanh": self.cr.pk})
            self.assertEqual(bd.call_args.args[2], self.cr)


class TaiVeTest(SaoLuuCoSo):
    def test_phai_dung_mat_khau_va_ghi_nhat_ky(self):
        d = self.ban_toan_bo()
        r = self.tai(self.qt, d.name, "sai")
        self.assertContains(r, "Mật khẩu không đúng")
        self.assertFalse(NhatKyHeThong.objects.filter(hanh_dong="XUAT_DU_LIEU", doi_tuong="sao_luu").exists())
        self.assertTrue(NhatKyHeThong.objects.filter(hanh_dong="DANG_NHAP_SAI", nguoi_dung=self.qt).exists())
        r = self.tai(self.qt, d.name)
        self.assertIn("attachment", r["Content-Disposition"])
        with zipfile.ZipFile(io.BytesIO(b"".join(r.streaming_content))) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.read(f"{d.name}/csdl.dump"), b"PGDMP" * 1000)
            self.assertIn(f"{d.name}/SHA256SUMS", z.namelist())
        self.assertTrue(NhatKyHeThong.objects.filter(hanh_dong="XUAT_DU_LIEU", doi_tuong="sao_luu",
                                                     nguoi_dung=self.qt).exists())

    def test_sai_nhieu_lan_thi_khoa_ca_khi_nhap_dung(self):
        d = self.ban_toan_bo()
        for _ in range(settings.SO_LAN_SAI_TOI_DA):
            self.tai(self.qt, d.name, "sai")
        r = self.tai(self.qt, d.name)
        self.assertContains(r, "tạm khóa")

    def test_bo_trong_mat_khau_khong_xoa_so_lan_sai(self):
        d = self.ban_toan_bo()
        for mk in ("sai", "sai", ""):
            self.tai(self.qt, d.name, mk)
        self.qt.refresh_from_db()
        self.assertEqual(self.qt.so_lan_dang_nhap_sai, 2)
        self.tai(self.qt, d.name)
        self.qt.refresh_from_db()
        self.assertEqual(self.qt.so_lan_dang_nhap_sai, 0)

    def test_ma_la_hoac_do_dang_thi_404(self):
        d = self.ban_toan_bo()
        (d / "SHA256SUMS").unlink()
        (self.goc / "sao_luu" / "khac").mkdir()
        for ma in (d.name, "khac", "20261229-999999", "..", "chi_nhanh"):
            self.client.logout()
            self.assertEqual(self.client.get(f"/sao-luu/tai/{ma}/").status_code, 302)  # chưa đăng nhập
            self.assertEqual(self.tai(self.qt, ma).status_code, 404, ma)

    def test_dang_thuc_hanh_thi_khong_sao_luu_khong_tai(self):
        d = self.ban_toan_bo()
        self.client.force_login(self.qt)
        with mock.patch("apps.sao_luu.views._dang_thuc_hanh", return_value=True), \
                mock.patch.object(dich_vu, "bat_dau") as bd:
            self.client.post(reverse("sao_luu"), {"loai": "toan-bo"})
            bd.assert_not_called()
            r = self.client.post(reverse("sao_luu_tai", args=[d.name]), {"mat_khau": MK})
            self.assertRedirects(r, reverse("sao_luu"), fetch_redirect_response=False)


class ChayTest(SaoLuuCoSo):
    def test_mot_luc_mot_lan_va_bo_khoa_cu(self):
        with mock.patch.object(dich_vu, "_chay_nen") as nen:
            with self.captureOnCommitCallbacks(execute=True):
                dich_vu.bat_dau(self.qt, None)
            nen.assert_called_once()
            self.assertTrue(dich_vu.trang_thai()["dang_chay"])
            with self.assertRaises(ValidationError):
                dich_vu.bat_dau(self.qt, None)
            cu = time.time() - dich_vu.KHOA_HET_HAN - 5
            os.utime(self.goc / "sao_luu" / dich_vu.TEP_KHOA, (cu, cu))
            self.assertFalse(dich_vu.trang_thai()["dang_chay"])
            dich_vu.bat_dau(self.qt, None)

    def test_kich_ban_loi_thi_bao_loi_va_tha_khoa(self):
        with mock.patch.object(dich_vu, "_lenh", return_value=[sys.executable, "-c", "import sys; sys.exit(3)"]):
            self.assertIsNone(dich_vu.chay(self.qt.pk, None))
        tt = dich_vu.trang_thai()
        self.assertFalse(tt["dang_chay"])
        self.assertTrue(tt["loi"])
        self.assertTrue(NhatKyHeThong.objects.filter(doi_tuong="sao_luu", mo_ta__contains="thất bại").exists())
        self.client.force_login(self.qt)
        self.assertContains(self.client.get(reverse("sao_luu")), "Lần sao lưu gần nhất thất bại")

    @skipIf(os.name == "nt" or not shutil.which("pg_dump") or (settings.BASE_DIR / ".env").exists(), "cần pg_dump")
    def test_chay_that_kich_ban_toan_he_thong(self):
        (self.goc / "media" / "a.pdf").write_bytes(b"%PDF thu")
        ma = dich_vu.chay(self.qt.pk, None)
        self.assertEqual(dich_vu.trang_thai()["loi"], "")
        d = self.goc / "sao_luu" / ma
        self.assertEqual((d / "csdl.dump").read_bytes()[:5], b"PGDMP")
        self.assertTrue((d / "media.tar.gz").exists())
        self.assertEqual([b.ma for b in dich_vu.ds_ban_sao(self.qt)], [ma])


class ChiNhanhTest(SaoLuuCoSo):
    def test_chi_co_du_lieu_cua_chi_nhanh(self):
        dot = self.dot_co_ho_so(2, don_vi=self.cr_kt, nguoi=self.lap_th)
        dot.ban_quet.save("quet.pdf", ContentFile(b"%PDF cam ranh"))
        dot_nt = self.dot_co_ho_so(3, don_vi=self.nt_kt, nguoi=self.lap_th)
        dot_nt.ban_quet.save("nt.pdf", ContentFile(b"%PDF nha trang"))
        HoSo.objects.filter(dot_nop_luu=dot).update(tieu_de='=HYPERLINK("x")')
        ma = dich_vu.chay(self.qt.pk, None, self.cr.pk)
        self.assertEqual(dich_vu.trang_thai()["loi"], "")
        d = self.goc / "sao_luu" / dich_vu.CHI_NHANH / ma
        dl = json.loads((d / "du_lieu.json").read_text(encoding="utf-8"))
        self.assertEqual({h["fields"]["don_vi"] for h in dl["ho_so.HoSo"]}, {self.cr_kt.pk})
        self.assertEqual(len(dl["ho_so.HoSo"]), 2)
        self.assertEqual({x["pk"] for x in dl["to_chuc.DonVi"]}, {self.cr.pk, self.cr_kt.pk})
        self.assertEqual([p.read_bytes() for p in d.glob("tep/**/*") if p.is_file()], [b"%PDF cam ranh"])
        ws = openpyxl.load_workbook(d / "du_lieu.xlsx")["Hồ sơ"]
        self.assertEqual(ws.max_row, 3)
        o = next(c for c in ws[2] if c.value == '=HYPERLINK("x")')
        self.assertEqual(o.data_type, "s")  # chữ do người dùng gõ không thành công thức
        for dong in (d / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
            bam, ten = dong.split("  ", 1)
            self.assertEqual(hashlib.sha256((d / ten).read_bytes()).hexdigest(), bam)

    def test_so_kho_va_kiem_ke_co_ho_so_chi_nhanh_khac(self):
        self.dot_co_ho_so(1, don_vi=self.nt_kt, nguoi=self.lap_th)
        khac = HoSo.objects.get(don_vi=self.nt_kt)
        HoSo.objects.filter(pk=khac.pk).update(tieu_de="Tiêu đề Nha Trang")
        kho = ViTri.objects.create(ma="KCR", ten="Kho Cam Ranh", loai="KHO", don_vi_quan_ly=self.cr)
        SoRaVaoKho.objects.create(kho=kho, ngay=date(2026, 12, 1), gio_vao=dtime(8), ho_ten="A", muc_dich="Xem",
                                  nguoi_ghi=self.luu_tru)
        SoBanGiaoChiaKhoa.objects.create(kho=kho, thoi_gian=timezone.now(), loai="HANG_NGAY", ly_do="Giao ca",
                                         nguoi_quan_ly_kho="B", nguoi_ghi=self.luu_tru)
        dot = DotKiemKe.objects.create(ten="KK", pham_vi=kho, nguoi_lap=self.luu_tru)
        DongKiemKe.objects.create(hop_kiem_ke=HopKiemKe.objects.create(dot=dot, vi_tri=kho), ho_so=khac)
        ma = dich_vu.chay(self.qt.pk, None, self.cr.pk)
        self.assertEqual(dich_vu.trang_thai()["loi"], "")
        d = self.goc / "sao_luu" / dich_vu.CHI_NHANH / ma
        wb = openpyxl.load_workbook(d / "du_lieu.xlsx")
        self.assertEqual({t: wb[t].max_row for t in ("Sổ đăng ký ra vào kho (M09)", "Sổ bàn giao chìa khóa (M11)",
                                                     "Kết quả kiểm kê hồ sơ")},
                         {"Sổ đăng ký ra vào kho (M09)": 2, "Sổ bàn giao chìa khóa (M11)": 2,
                          "Kết quả kiểm kê hồ sơ": 2})
        chu = {str(c) for ws in wb for r in ws.values for c in r}
        self.assertIn(f"Hồ sơ #{khac.pk} của chi nhánh khác", chu)
        self.assertFalse([c for c in chu if "Tiêu đề Nha Trang" in c])
        self.assertNotIn("Tiêu đề Nha Trang", (d / "du_lieu.json").read_text(encoding="utf-8"))

    def test_don_phan_do_dang_lan_truoc(self):
        do = self.goc / "sao_luu" / dich_vu.CHI_NHANH / "20261201-080000-CN1"
        do.mkdir(parents=True)
        (do / "du_lieu.json").write_text("{}")
        ma = dich_vu.chay(self.qt.pk, None, self.cr.pk)
        self.assertEqual([p.name for p in do.parent.iterdir()], [ma])

    def test_khong_co_mat_khau_va_ma_bi_mat(self):
        ma = dich_vu.chay(self.qt.pk, None, self.cn.pk)
        d = self.goc / "sao_luu" / dich_vu.CHI_NHANH / ma
        chu = (d / "du_lieu.json").read_text(encoding="utf-8")
        self.assertIn("quantri", chu)
        for x in ("password", "pbkdf2", "md5$", "ma_sua_bam"):
            self.assertNotIn(x, chu)
        self.assertNotIn("CR-KTNQ", chu)  # Hội sở không gồm chi nhánh loại II

    def test_tep_mat_van_sao_luu_va_bao(self):
        dot = self.dot_co_ho_so(1, don_vi=self.cr_kt, nguoi=self.lap_th)
        DotNopLuu.objects.filter(pk=dot.pk).update(ban_quet="khong/co.pdf")
        ma = dich_vu.chay(self.qt.pk, None, self.cr.pk)
        self.assertEqual(dich_vu.tim(self.qt, ma).tep_thieu, ["khong/co.pdf"])
        self.client.force_login(self.qt)
        self.assertContains(self.client.get(reverse("sao_luu")), "Thiếu 1 tệp đính kèm")

    def test_moi_bang_deu_da_khai_bao(self):
        moi = {m._meta.label for m in apps.get_models() if m.__module__.startswith("apps.")}
        self.assertEqual(moi, set(chi_nhanh.BANG) | set(chi_nhanh.KHONG_SAO))

    def test_chep_noi_thu_hai(self):
        with override_settings(SAO_LUU_DICH_2=self.goc / "o2"):
            ma = dich_vu.chay(self.qt.pk, None, self.cr.pk)
        self.assertTrue((self.goc / "o2" / dich_vu.CHI_NHANH / ma / "SHA256SUMS").exists())
        self.assertTrue(connection.is_usable())
