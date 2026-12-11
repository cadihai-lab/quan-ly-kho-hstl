"""Tầng kệ chứa hộp, cặp, bìa hoặc hồ sơ để rời (chi nhánh xác nhận 03/12/2026). Dữ liệu thử tự đặt."""
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps.ho_so import dich_vu as hs_dv
from apps.ho_so.models import DotNhapKho, HoSo
from apps.kho import dich_vu as kho
from apps.kho.models import Hop, ViTri
from apps.kiem_ke import dich_vu as kk
from apps.kiem_ke.models import DongKiemKe
from apps.nhat_ky.models import NhatKyHeThong

from .test_ho_so import CoSo
from .test_kiem_ke import KiemKeCoSo

TT = HoSo.TrangThai
KQ = DongKiemKe.KetQua


class RangBuocTest(KiemKeCoSo):
    def test_trong_kho_dung_mot_noi_dat(self):
        h = self.hs[0]
        tang = ViTri.objects.get(ma="K1-N2")
        with self.assertRaises(IntegrityError), transaction.atomic():
            HoSo.objects.filter(pk=h.pk).update(vi_tri=tang)  # vừa trong hộp vừa để rời
        with self.assertRaises(IntegrityError), transaction.atomic():
            HoSo.objects.filter(pk=h.pk).update(hop=None)  # trong kho mà không có nơi đặt
        HoSo.objects.filter(pk=h.pk).update(hop=None, vi_tri=tang)
        h.refresh_from_db()
        self.assertEqual(h.noi_dat, "Để rời · K1-N2")
        self.assertEqual(h.vi_tri_thuc, tang)

    def test_bia_in_nhan(self):
        b = kho.tao_hop(Hop(ma="B-001", loai=Hop.Loai.BIA, vi_tri=ViTri.objects.get(ma="K1-N2"), don_vi=self.th),
                        self.ql_kho)
        self.client.force_login(self.ql_kho)
        self.assertContains(self.client.get(reverse("hop_nhan"), {"id": b.pk}), "BÌA SỐ")


class DoiNoiDatTest(KiemKeCoSo):
    def test_lay_ra_de_roi_roi_bo_lai_vao_hop(self):
        h = self.hs[0]
        tang = ViTri.objects.get(ma="K1-N2")
        with self.assertRaisesMessage(ValidationError, "lý do"):
            kho.doi_noi_dat(h, tang, "", self.ql_kho)
        with self.assertRaisesMessage(ValidationError, "cấp kho"):
            kho.doi_noi_dat(h, self.kho1, "Xếp lại", self.ql_kho)
        kho.doi_noi_dat(h, tang, "Hồ sơ dày, để nguyên cục", self.ql_kho)
        h.refresh_from_db()
        self.assertEqual((h.hop_id, h.vi_tri_id), (None, tang.pk))
        self.hop.refresh_from_db()
        self.assertEqual((self.hop.tu_ho_so, self.hop.den_ho_so), ("2", "2"))
        nk = NhatKyHeThong.objects.filter(doi_tuong="ho_so.HoSo", doi_tuong_id=str(h.pk),
                                          hanh_dong=NhatKyHeThong.HanhDong.DI_CHUYEN).get()
        self.assertIn("Để rời · K1-N2", nk.mo_ta)
        kho.doi_noi_dat(h, self.hop2, "Có hộp mới", self.ql_kho)
        h.refresh_from_db()
        self.assertEqual((h.hop_id, h.vi_tri_id), (self.hop2.pk, None))
        self.hop2.refresh_from_db()
        self.assertEqual(self.hop2.tu_ho_so, "1")

    def test_khong_doi_sang_kho_khac_hay_khi_dang_kiem_ke(self):
        k2 = ViTri.objects.create(ma="K2", ten="Kho 2", loai="KHO", don_vi_quan_ly=self.th)
        t2 = ViTri.objects.create(ma="K2-N1", ten="Ngăn", loai="NGAN", vi_tri_cha=k2)
        with self.assertRaisesMessage(ValidationError, "điều chuyển"):
            kho.doi_noi_dat(self.hs[0], t2, "x", self.ql_kho)
        self.dot()
        with self.assertRaisesMessage(ValidationError, "kiểm kê"):
            kho.doi_noi_dat(self.hs[0], ViTri.objects.get(ma="K1-N2"), "x", self.ql_kho)

    def test_qua_giao_dien(self):
        h = self.hs[0]
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("ho_so_chi_tiet", args=[h.pk]))
        self.assertContains(r, "Đổi nơi đặt")
        self.assertContains(r, 'value="K1-N2"')
        self.assertNotContains(r, 'value="K1"')  # cấp kho không là nơi để rời
        self.client.post(reverse("ho_so_doi_noi_dat", args=[h.pk]), {"noi_den": "k1-n2", "ly_do": "Xếp lại"})
        h.refresh_from_db()
        self.assertEqual(h.vi_tri.ma, "K1-N2")
        self.assertContains(self.client.get(reverse("ho_so_chi_tiet", args=[h.pk])), '<span class="nd-kieu">Để rời tại</span> <strong class="nd-ma">K1-N2</strong>')
        # người không có quyền nhập kho không đổi được
        self.client.force_login(self.nguoi_dung)
        r = self.client.post(reverse("ho_so_doi_noi_dat", args=[h.pk]), {"noi_den": "H-001", "ly_do": "x"})
        self.assertEqual(r.status_code, 403)
        # lọc danh sách theo mã tầng/kho ra cả hồ sơ để rời
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("ho_so_ds"), {"hop": "K1-N2"})
        self.assertEqual(r.context["trang"].paginator.count, 1)
        r = self.client.get(reverse("ho_so_ds"), {"hop": "K1"})
        self.assertEqual(r.context["trang"].paginator.count, 2)


class SoLieuTest(KiemKeCoSo):
    def test_so_do_va_trang_vi_tri_dem_ca_de_roi(self):
        kho.doi_noi_dat(self.hs[0], ViTri.objects.get(ma="K1-N2"), "x", self.ql_kho)
        self.kho1.so_do = {"khung": [0, 0, 100, 100], "o": [{"ma": "K1-N2", "x": 0, "y": 0, "w": 10, "h": 10}]}
        self.kho1.save()
        sl = kho.so_lieu_so_do(self.kho1)
        self.assertEqual((sl["K1-N2"]["ho_so"], sl["K1-N2"]["hop"]), (1, 1))
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("vi_tri_chi_tiet", args=[self.kho1.pk]))
        self.assertEqual((r.context["so_ho_so"], r.context["so_de_roi"]), (2, 1))
        from apps.bao_cao import dich_vu as bc

        self.assertEqual([k["so_ho_so"] for k in bc.kho() if k["kho"].pk == self.kho1.pk], [2])


class KiemKeDeRoiTest(KiemKeCoSo):
    def test_tang_de_roi_la_mot_don_vi_kiem(self):
        tang = ViTri.objects.get(ma="K1-N2")
        kho.doi_noi_dat(self.hs[0], tang, "x", self.ql_kho)
        dot = self.dot()
        self.assertEqual(dot.hop.count(), 3)  # 2 hộp + 1 tầng có hồ sơ để rời
        hk = dot.hop.get(hop__isnull=True)
        self.assertEqual((hk.vi_tri, str(hk)), (tang, "Hồ sơ để rời tại K1-N2"))
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("kiem_ke_chi_tiet", args=[dot.pk]), {"hop": "k1-n2"})
        self.assertRedirects(r, reverse("kiem_ke_hop", args=[dot.pk, hk.pk]))
        d = DongKiemKe.objects.get(hop_kiem_ke=hk)
        kk.ghi_hop(hk, self.ql_kho, ket_qua={d.pk: (KQ.CO, "")})
        self.assertContains(self.client.get(reverse("kiem_ke_bien_ban", args=[dot.pk])), "Số hộp/cặp/bìa và tầng")


class NhapKhoDeRoiTest(CoSo):
    def setUp(self):
        k = ViTri.objects.create(ma="K1", ten="Kho 1", loai="KHO", don_vi_quan_ly=self.th)
        ke = ViTri.objects.create(ma="K1-K1", ten="Kệ 1", loai="KE", vi_tri_cha=k)
        self.tang = ViTri.objects.create(ma="K1-K1-T1", ten="Tầng 1", loai="NGAN", vi_tri_cha=ke)
        self.cap = kho.tao_hop(Hop(ma="C-001", loai=Hop.Loai.CAP, vi_tri=self.tang, don_vi=self.th), self.ql_kho)
        d = self.dot_co_ho_so(2)
        hs_dv.gui_dot(d, self.lap_th)
        self.tiep_nhan(d)
        self.dot = DotNhapKho.objects.create(nguoi_ban_giao=self.luu_tru, nguoi_nhan=self.ql_kho, tinh_trang="Tốt")
        HoSo.objects.update(dot_nhap_kho=self.dot)
        self.ids = list(HoSo.objects.order_by("id").values_list("id", flat=True))

    def test_nhap_kho_vua_cap_vua_de_roi(self):
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("nhap_kho_xac_nhan", args=[self.dot.pk]))
        self.assertContains(r, 'value="K1-K1-T1"')
        self.assertNotContains(r, 'value="K1-K1"')  # kệ còn tầng con: không để rời ở cấp kệ
        r = self.client.post(reverse("nhap_kho_xac_nhan", args=[self.dot.pk]),
                             {f"noi_{self.ids[0]}": "C-001", f"noi_{self.ids[1]}": "K1-K1"}, follow=True)
        self.assertContains(r, "Không tìm thấy")
        self.client.post(reverse("nhap_kho_xac_nhan", args=[self.dot.pk]),
                         {f"noi_{self.ids[0]}": "C-001", f"noi_{self.ids[1]}": "k1-k1-t1"})
        self.dot.refresh_from_db()
        self.assertEqual(self.dot.trang_thai, "DA_NHAP_KHO")
        a, b = HoSo.objects.order_by("id")
        self.assertEqual((a.hop, a.vi_tri, b.hop, b.vi_tri), (self.cap, None, None, self.tang))
        self.assertEqual(b.trang_thai, TT.TRONG_KHO)

    def test_ma_trung_hop_va_vi_tri_bao_loi(self):
        kho.tao_hop(Hop(ma="K1-K1-T1", vi_tri=self.tang, don_vi=self.th), self.ql_kho)
        with self.assertRaisesMessage(ValidationError, "vừa là số hộp vừa là mã vị trí"):
            kho.tim_noi_dat("K1-K1-T1", Hop.objects.all(), ViTri.objects.all())
