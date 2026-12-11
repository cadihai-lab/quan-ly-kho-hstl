"""Hiển thị nơi đặt ghi rõ từng cấp (Kho / Tầng nhà / Dãy / Kệ / Tầng kệ). Dữ liệu thử tự đặt."""
from django.template import Context, Template
from django.test import SimpleTestCase, TestCase

from apps.kho.models import ViTri
from apps.tai_khoan.templatetags.giao_dien import _cap_vi_tri


class TenCapTest(SimpleTestCase):
    def test_bo_phan_thua(self):
        self.assertEqual(_cap_vi_tri("KHO", "Kho Hòn Rớ"), ("Kho", "Hòn Rớ"))
        self.assertEqual(_cap_vi_tri("PHONG", "Tầng nhà 3"), ("Tầng nhà", "3"))
        self.assertEqual(_cap_vi_tri("GIA", "Dãy kệ 12"), ("Dãy", "12"))
        self.assertEqual(_cap_vi_tri("KE", "Kệ 02 - D12"), ("Kệ", "02"))
        self.assertEqual(_cap_vi_tri("NGAN", "Tầng 04 - K02 - D12"), ("Tầng kệ", "04"))

    def test_ten_khong_theo_mau_giu_nguyen(self):
        self.assertEqual(_cap_vi_tri("KHO", "Vĩnh Hiệp"), ("Kho", "Vĩnh Hiệp"))
        self.assertEqual(_cap_vi_tri("PHONG", "Khu A"), ("Phòng", "Khu A"))


class CacCapTest(TestCase):
    def test_tu_kho_xuong_tang_ke_mot_truy_van(self):
        kho = ViTri.objects.create(ma="HR", ten="Kho Hòn Rớ", loai="KHO")
        tn = ViTri.objects.create(ma="HR-L3", ten="Tầng nhà 3", loai="PHONG", vi_tri_cha=kho)
        d = ViTri.objects.create(ma="HR-D12", ten="Dãy kệ 12", loai="GIA", vi_tri_cha=tn)
        k = ViTri.objects.create(ma="HR-D12-K02", ten="Kệ 02 - D12", loai="KE", vi_tri_cha=d)
        t = ViTri.objects.create(ma="HR-D12-K02-T04", ten="Tầng 04 - K02 - D12", loai="NGAN", vi_tri_cha=k)
        tpl = Template("{% load giao_dien %}{% cac_cap_noi_dat a as x %}{% cac_cap_noi_dat b as y %}"
                       "{% for n, g in x %}{{ n }}={{ g }};{% endfor %}|{% for n, g in y %}{{ n }}={{ g }};{% endfor %}")
        with self.assertNumQueries(1):
            ra = tpl.render(Context({"a": t, "b": d}))
        self.assertEqual(ra, "Kho=Hòn Rớ;Tầng nhà=3;Dãy=12;Kệ=02;Tầng kệ=04;|Kho=Hòn Rớ;Tầng nhà=3;Dãy=12;")
