"""Nút mũi tên "Quay lại" ở đầu trang con (ứng dụng cài trên máy không có nút Back)."""
from django.urls import get_resolver, reverse

from apps.tai_khoan.quay_lai import TRANG_GOC, _trang_cha

from .test_ho_so import CoSo
from .test_lap_ho_so import LapHoSo


def _ten_trang(resolver=None):
    for p in (resolver or get_resolver()).url_patterns:
        if hasattr(p, "url_patterns"):
            yield from _ten_trang(p)
        elif p.name:
            yield p.name


class QuayLai(CoSo):
    mo = LapHoSo.mo

    def test_moi_trang_co_trang_cha_ton_tai(self):
        ten = set(_ten_trang())
        for t in TRANG_GOC:
            self.assertIn(t, ten, f"{t} không còn trong urls")
        for t in ten - TRANG_GOC:
            cha, nhan = _trang_cha(t)
            self.assertIn(cha, ten, t)
            reverse(cha)
            self.assertTrue(nhan)

    def test_trang_lap_ho_so_co_nut_ve_lap_ho_so(self):
        hs = self.mo()
        r = self.client.get(reverse("ho_so_lap", args=[hs.pk]))
        self.assertContains(r, 'class="nut-quay-lai" href="%s" data-quay-lai' % reverse("ho_so_dang_lap"))
        self.assertContains(r, "js/quay_lai")

    def test_trang_chi_tiet_ve_tra_cuu(self):
        dot = self.dot_co_ho_so(1)
        hs = dot.ho_so.first()
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("ho_so_chi_tiet", args=[hs.pk]))
        self.assertContains(r, 'href="%s" data-quay-lai' % reverse("ho_so_ds"))
        r = self.client.get(reverse("dot_nop_luu_chi_tiet", args=[dot.pk]))
        self.assertContains(r, 'href="%s" data-quay-lai' % reverse("dot_nop_luu_ds"))

    def test_trang_goc_khong_co_nut(self):
        self.client.force_login(self.luu_tru)
        for ten in ("trang_chu", "ho_so_ds", "dot_nop_luu_ds", "kho_ds"):
            r = self.client.get(reverse(ten))
            self.assertEqual(r.status_code, 200, ten)
            self.assertNotContains(r, "data-quay-lai", msg_prefix=ten)
            self.assertContains(r, "js/quay_lai", msg_prefix=ten)  # vẫn ghi lại trang đã xem

    def test_trang_dang_nhap_khong_co_nut(self):
        self.client.logout()
        r = self.client.get(reverse("dang_nhap"))
        self.assertNotContains(r, "data-quay-lai")


class KhongLoChuThich(CoSo):
    """Chú thích {# #} của Django chỉ được nằm trên một dòng; xuống dòng là in nguyên văn ra đầu trang."""

    def test_khong_trang_nao_in_chu_thich(self):
        r = self.client.get(reverse("dang_nhap"))
        self.assertNotContains(r, "{#")
        self.assertContains(r, 'id="bt-noi-dat"')
        self.client.force_login(self.luu_tru)
        for ten in ("trang_chu", "ho_so_ds", "kho_ds"):
            r = self.client.get(reverse(ten))
            self.assertNotContains(r, "{#", msg_prefix=ten)
            self.assertNotContains(r, "#}", msg_prefix=ten)

    def test_moi_template_chu_thich_mot_dong(self):
        from pathlib import Path

        from django.conf import settings
        for tep in Path(settings.BASE_DIR, "templates").rglob("*.html"):
            for so, dong in enumerate(tep.read_text(encoding="utf-8").splitlines(), 1):
                if "{#" in dong:
                    self.assertIn("#}", dong[dong.index("{#"):], f"{tep}:{so} chú thích {{# #}} xuống dòng")
