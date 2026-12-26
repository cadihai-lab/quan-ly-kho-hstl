"""Xóa bản nháp, khóa khi đã phê duyệt, quản trị xóa tất cả (người dùng yêu cầu 22/12/2026)."""
import datetime

from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection, transaction
from django.urls import reverse
from django.utils import timezone

from apps.danh_muc import dich_vu as dm
from apps.danh_muc.models import BangDanhMuc, LoaiHoSo
from apps.dieu_chuyen import dich_vu as dc
from apps.dieu_chuyen.models import DotDieuChuyen
from apps.ho_so.models import DotNhapKho, DotNopLuu, HoSo
from apps.khai_thac.models import GiaoNhan, PhieuYeuCau
from apps.kho.models import Hop, SoRaVaoKho, ViTri
from apps.kiem_ke import dich_vu as kk
from apps.kiem_ke.models import DotKiemKe
from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.models import NguoiDung
from apps.to_chuc.models import DonVi
from apps.xet_huy.models import DotXetHuy
from apps.xoa_du_lieu import dich_vu as xoa_dv

from .test_danh_muc_kho import CSV_MAU, tep_csv
from .test_xet_huy import XetHuyCoSo


class XoaCoSo(XetHuyCoSo):
    def setUp(self):
        super().setUp()
        self.qt = self.tao("quantri", "QUAN_TRI_HE_THONG")

    def url(self, loai, *o):
        return reverse("xoa_xac_nhan", args=[loai]) + "?" + "&".join(f"id={x.pk}" for x in o)

    def gui(self, u, loai, o, ly_do=""):
        self.client.force_login(u)
        return self.client.post(reverse("xoa_xac_nhan", args=[loai]), {"id": o.pk, "ly_do": ly_do})

    def bang(self, so="12345", thay_the=None):
        b = BangDanhMuc.objects.create(so_quyet_dinh=so, ngay_quyet_dinh=datetime.date(2026, 12, 12), nguoi_ky="GĐ",
                                       hieu_luc_tu=datetime.date(2026, 12, 12), nguoi_tao=self.luu_tru,
                                       thay_the=thay_the)
        ds, _ = dm.kiem_tra_dong(dm.doc_tep(tep_csv(CSV_MAU)))
        dm.nhap_vao_bang(b, ds, self.luu_tru)
        return b


class DanhMucTest(XoaCoSo):
    def test_nhap_co_nut_xoa_ban_hanh_thi_khoa(self):
        nhap, ban_hanh = self.bang(), BangDanhMuc.objects.get(trang_thai="HIEU_LUC")
        self.client.force_login(self.luu_tru)
        for trang in (reverse("danh_muc_ds"), reverse("danh_muc_chi_tiet", args=[nhap.pk])):
            self.assertContains(self.client.get(trang), self.url("danh-muc", nhap))
        self.assertNotContains(self.client.get(reverse("danh_muc_ds")), self.url("danh-muc", ban_hanh) + '"')
        self.assertContains(self.client.get(self.url("danh-muc", nhap)), "3 dòng trong danh mục bị xóa theo")
        self.assertEqual(self.gui(self.luu_tru, "danh-muc", ban_hanh, "x").status_code, 403)
        self.assertEqual(self.gui(self.nsd, "danh-muc", nhap).status_code, 403)
        self.assertRedirects(self.gui(self.luu_tru, "danh-muc", nhap), reverse("danh_muc_ds"))
        self.assertFalse(BangDanhMuc.objects.filter(pk=nhap.pk).exists())
        nk = NhatKyHeThong.objects.get(hanh_dong="XOA")
        self.assertEqual(len(nk.du_lieu_truoc["danh_muc.LoaiHoSo"]), 3)
        self.assertIn("bản nháp", nk.mo_ta)
        self.assertTrue(nhat_ky.kiem_tra_chuoi()[0])

    def test_quan_tri_xoa_ban_hanh_giu_thoi_han_ho_so(self):
        cu = BangDanhMuc.objects.get(trang_thai="HIEU_LUC")
        moi = self.bang("2/QĐ", thay_the=cu)
        dm.ghi_nhan_ban_hanh(moi, self.lanh_dao)
        moi.refresh_from_db()
        h = self.hs[0]
        HoSo.objects.filter(pk=h.pk).update(loai_ho_so=LoaiHoSo.objects.get(bang=moi, ma="101"))
        th = h.thoi_han_hien_thi
        self.assertContains(self.gui(self.qt, "danh-muc", moi), "Ghi lý do xóa")
        self.assertTrue(BangDanhMuc.objects.filter(pk=moi.pk).exists())
        self.assertEqual(self.gui(self.qt, "danh-muc", moi, "Nhập sai").status_code, 302)
        h.refresh_from_db()
        cu.refresh_from_db()
        self.assertEqual((h.loai_ho_so_id, h.thoi_han_hien_thi, cu.trang_thai), (None, th, "HIEU_LUC"))
        self.assertIn("2/QĐ", h.thoi_han_can_cu)

    def test_trigger_van_chan_ngoai_chuc_nang_xoa(self):
        self.gui(self.luu_tru, "danh-muc", self.bang())
        for sql in ("DELETE FROM danh_muc_bangdanhmuc", "DELETE FROM ho_so_hoso", "DELETE FROM kho_hop",
                    "UPDATE danh_muc_bangdanhmuc SET nguoi_ky = 'x'"):
            with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as c:
                c.execute(sql)
        with self.assertRaises(DatabaseError), transaction.atomic(), xoa_dv.cho_phep_xoa(), connection.cursor() as c:
            c.execute("DELETE FROM nhat_ky_nhatkyhethong")


class NghiepVuTest(XoaCoSo):
    def test_ho_so(self):
        h = self.hs[0]
        self.assertEqual(h.trang_thai, "TRONG_KHO")
        for u in (self.lap_th, self.luu_tru, self.lanh_dao):
            self.assertEqual(self.gui(u, "ho-so", h, "x").status_code, 403)
        self.gui(self.qt, "ho-so", h, "Nhập nhầm")
        h.refresh_from_db()
        self.assertEqual((h.trang_thai, h.hop_id, h.vi_tri_id), ("HUY_NHAP", None, None))
        with self.assertRaisesMessage(ValidationError, "không còn tồn tại"):
            xoa_dv.xoa("ho-so", [h.pk], self.qt, "lần hai")

    def test_dot_nop_luu_nhap_va_da_duyet(self):
        HoSo.objects.filter(don_vi=self.th).update(ma="")  # nhường mã HS-0, HS-1 cho đợt mới
        dot = self.dot_co_ho_so(2)
        self.assertEqual(self.gui(self.lap_kt, "nop-luu", dot).status_code, 403)
        self.client.force_login(self.lap_th)
        self.assertContains(self.client.get(self.url("nop-luu", dot)), "2 hồ sơ nhập thẳng trong đợt bị xóa theo")
        self.gui(self.lap_th, "nop-luu", dot)
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, "DA_XOA")
        self.assertEqual(set(dot.ho_so.values_list("trang_thai", flat=True)), {"HUY_NHAP"})
        duyet = DotNopLuu.objects.get(trang_thai="DA_TIEP_NHAN", don_vi=self.th)
        self.assertEqual(self.gui(self.lap_th, "nop-luu", duyet, "x").status_code, 403)
        self.gui(self.qt, "nop-luu", duyet, "Lập lại")
        self.assertEqual(HoSo.objects.filter(trang_thai="TRONG_KHO", dot_nop_luu=None).count(), 2)

    def test_dot_nhap_kho(self):
        n = HoSo.objects.filter(trang_thai="TRONG_KHO").count()
        moi = DotNhapKho.objects.create(nguoi_ban_giao=self.luu_tru, nguoi_nhan=self.ql_kho)
        self.gui(self.luu_tru, "nhap-kho", moi)
        self.assertFalse(DotNhapKho.objects.filter(pk=moi.pk).exists())
        xong = DotNhapKho.objects.create(nguoi_ban_giao=self.luu_tru, nguoi_nhan=self.ql_kho, trang_thai="DA_NHAP_KHO")
        HoSo.objects.filter(pk=self.hs[0].pk).update(dot_nhap_kho=xong)
        self.assertEqual(self.gui(self.luu_tru, "nhap-kho", xong, "x").status_code, 403)
        self.gui(self.qt, "nhap-kho", xong, "Sai")
        self.assertFalse(DotNhapKho.objects.filter(pk=xong.pk).exists())
        self.assertEqual(HoSo.objects.filter(trang_thai="TRONG_KHO").count(), n)

    def test_phieu(self):
        p = self.phieu()
        self.assertEqual(self.gui(self.lap_kt, "phieu", p).status_code, 403)
        self.gui(p.nguoi_lap, "phieu", p)
        self.assertFalse(PhieuYeuCau.objects.filter(pk=p.pk).exists())
        p = self.den_da_duyet(self.phieu()) or PhieuYeuCau.objects.latest("pk")
        self.assertEqual(self.gui(p.nguoi_lap, "phieu", p, "x").status_code, 403)
        with self.assertRaisesMessage(ValidationError, "đang giao theo phiếu"):
            PhieuYeuCau.objects.get(pk=p.pk).ho_so.add(self.hs[0])
            xoa_dv.xoa("ho-so", [self.hs[0].pk], self.qt, "x")
        PhieuYeuCau.objects.filter(pk=p.pk).update(trang_thai="DANG_SU_DUNG")
        GiaoNhan.objects.create(phieu=p, nguoi_giao=self.ql_kho, thoi_gian_giao=timezone.now(), so_luong=1)
        self.assertContains(self.gui(self.qt, "phieu", p, "x"), "đang ở ngoài kho")
        PhieuYeuCau.objects.filter(pk=p.pk).update(trang_thai="HOAN_TAT")
        self.gui(self.qt, "phieu", p, "Phiếu thử")
        self.assertFalse(PhieuYeuCau.objects.filter(pk=p.pk).exists() or GiaoNhan.objects.exists())

    def test_kiem_ke_dieu_chuyen(self):
        hop = Hop.objects.filter(ho_so__in=self.hs).first()
        d = kk.tao_dot(self.luu_tru, ten="Đợt thử", loai="DINH_KY", pham_vi=hop.vi_tri.kho_goc, can_cu="",
                       thanh_phan="")
        self.assertEqual(self.gui(self.nsd, "kiem-ke", d).status_code, 403)
        self.gui(self.ql_kho, "kiem-ke", d)
        self.assertFalse(DotKiemKe.objects.exists())
        HoSo.objects.filter(pk=self.hs[0].pk).update(ma="RIENG")
        dot = DotDieuChuyen.objects.create(truong_hop="SAP_NHAP", can_cu="QĐ", tu_don_vi=self.th, den_don_vi=self.kt,
                                           nguoi_lap=self.luu_tru)
        dc.them_ho_so(dot, self.luu_tru, [self.hs[0]])
        with self.assertRaisesMessage(ValidationError, "điều chuyển chưa xong"):
            xoa_dv.xoa("ho-so", [self.hs[0].pk], self.qt, "x")
        dc.gui(dot, self.luu_tru)
        self.assertEqual(self.gui(self.luu_tru, "dieu-chuyen", dot, "x").status_code, 403)
        dc.xac_nhan(dot, self.lanh_dao, dong_y=True)
        self.gui(self.qt, "dieu-chuyen", dot, "Sai")
        self.assertFalse(DotDieuChuyen.objects.exists())
        self.assertEqual(HoSo.objects.get(pk=self.hs[0].pk).don_vi_id, self.kt.pk)

    def test_xet_huy(self):
        d = self.dot()
        self.gui(self.luu_tru, "xet-huy", d)
        self.assertFalse(DotXetHuy.objects.filter(pk=d.pk).exists())
        d = self.dot()
        d.dong.create(ho_so=self.hs[0], ly_do="HET_HAN", nguoi_them=self.luu_tru)
        DotXetHuy.objects.filter(pk=d.pk).update(trang_thai="DA_QUYET_DINH")
        HoSo.objects.filter(pk=self.hs[0].pk).update(trang_thai="CHO_HUY")
        self.assertEqual(self.gui(self.luu_tru, "xet-huy", d, "x").status_code, 403)
        self.gui(self.qt, "xet-huy", d, "Quyết định sai")
        self.assertEqual(HoSo.objects.get(pk=self.hs[0].pk).trang_thai, "TRONG_KHO")

    def test_da_dung_thi_nguoi_lap_xoa_duoc(self):
        xh = self.dot()
        DotXetHuy.objects.filter(pk=xh.pk).update(trang_thai="DUNG", ly_do_dung="Lập nhầm")
        kiem = DotKiemKe.objects.create(ten="KK", pham_vi=ViTri.objects.filter(loai="KHO").first(),
                                        nguoi_lap=self.luu_tru, trang_thai="DUNG", ly_do_dung="Lập nhầm")
        for loai, o, u, ds in (("xet-huy", xh, self.luu_tru, "dot_xet_huy_ds"),
                               ("kiem-ke", kiem, self.ql_kho, "kiem_ke_ds")):
            self.client.force_login(u)
            self.assertContains(self.client.get(reverse(ds)), self.url(loai, o))
            self.assertNotContains(self.client.get(self.url(loai, o)), "Lý do xóa")
            self.assertEqual(self.gui(self.nsd, loai, o).status_code, 403)
            self.assertRedirects(self.gui(u, loai, o), reverse(ds))
            self.assertFalse(type(o).objects.filter(pk=o.pk).exists())
        self.assertFalse(NhatKyHeThong.objects.filter(hanh_dong="XOA", mo_ta__contains="bản nháp").exists())

    def test_so_ra_vao(self):
        kho = ViTri.objects.filter(loai="KHO").first()

        def dong(**kw):
            return SoRaVaoKho.objects.create(kho=kho, ngay=datetime.date(2026, 12, 1), gio_vao=datetime.time(8),
                                             muc_dich="Thử", ho_ten="A", nguoi_ghi=self.ql_kho, **kw)

        cho, duyet = dong(), dong(trang_thai="DA_DUYET")
        self.gui(self.ql_kho, "so-ra-vao", cho)
        self.assertEqual(self.gui(self.ql_kho, "so-ra-vao", duyet, "x").status_code, 403)
        self.gui(self.qt, "so-ra-vao", duyet, "Ghi nhầm")
        self.assertFalse(SoRaVaoKho.objects.exists())


class QuanTriTest(XoaCoSo):
    def test_danh_muc_goc_chi_xoa_khi_khong_con_du_lieu(self):
        hop = Hop.objects.filter(ho_so__in=self.hs).first()
        for loai, o in (("don-vi", self.th), ("hop", hop), ("vi-tri", hop.vi_tri), ("phong", self.phong),
                        ("nguoi-dung", self.luu_tru)):
            r = self.gui(self.qt, loai, o, "x")
            self.assertContains(r, "Còn dữ liệu gắn với mục này")
            self.assertTrue(type(o).objects.filter(pk=o.pk).exists())
        dv = DonVi.objects.create(ma="TRONG", ten="Phòng trống", loai="PHONG", don_vi_cha=self.cn)
        u = self.tao("moi", "NGUOI_SU_DUNG")
        goc = hop.vi_tri.kho_goc
        vt = ViTri.objects.create(ma="V-MOI", ten="Dãy mới", loai="GIA", vi_tri_cha=goc)
        ViTri.objects.filter(pk=goc.pk).update(so_do={"khung": [0, 0, 9, 9], "o": [
            {"ma": "V-MOI", "x": 1, "y": 1, "w": 1, "h": 1}]})
        for loai, o in (("don-vi", dv), ("nguoi-dung", u), ("vi-tri", vt)):
            self.assertEqual(self.gui(self.qt, loai, o, "Tạo nhầm").status_code, 302, loai)
            self.assertFalse(type(o).objects.filter(pk=o.pk).exists())
        self.assertEqual(ViTri.objects.get(pk=goc.pk).so_do["o"], [])
        nk = NhatKyHeThong.objects.get(hanh_dong="XOA", doi_tuong="tai_khoan.NguoiDung")
        self.assertNotIn("password", str(nk.du_lieu_truoc))
        with self.assertRaises(ValidationError):
            xoa_dv.xoa("nguoi-dung", [self.qt.pk], self.qt, "x")

    def test_trang_quan_tri_va_xoa_nhieu(self):
        self.client.force_login(self.luu_tru)
        self.assertEqual(self.client.get(reverse("xoa_quan_tri")).status_code, 403)
        self.client.force_login(self.qt)
        for ma in xoa_dv.LOAI:
            r = self.client.get(reverse("xoa_quan_tri"), {"loai": ma, "q": "1"})
            self.assertEqual(r.status_code, 200, ma)
        r = self.client.get(reverse("xoa_quan_tri"), {"loai": "ho-so", "q": "ho so thu"})
        self.assertContains(r, "Hồ sơ thử 0")
        ve = reverse("xoa_quan_tri") + "?loai=ho-so"
        r = self.client.post(reverse("xoa_xac_nhan", args=["ho-so"]), {
            "id": [h.pk for h in self.hs], "ly_do": "Dữ liệu thử", "ve": ve})
        self.assertRedirects(r, ve)
        self.assertFalse(HoSo.objects.filter(pk__in=[h.pk for h in self.hs]).exclude(trang_thai="HUY_NHAP").exists())
        r = self.client.post(reverse("xoa_xac_nhan", args=["phong"]), {"id": [], "ve": "https://xau.example/"})
        self.assertRedirects(r, reverse("phong_ds"), fetch_redirect_response=False)

    def test_quan_tri_co_nut_xoa_o_moi_trang(self):
        xh = self.dot()
        DotXetHuy.objects.filter(pk=xh.pk).update(trang_thai="DUNG")
        dc_dot = DotDieuChuyen.objects.create(tu_don_vi=self.th, den_don_vi=self.kt, nguoi_lap=self.luu_tru,
                                              trang_thai="CHO_XAC_NHAN")
        nk = DotNhapKho.objects.create(nguoi_ban_giao=self.luu_tru, nguoi_nhan=self.ql_kho)
        self.client.force_login(self.qt)
        hop = Hop.objects.first()
        for ds, ct, loai, o in (("dot_xet_huy_ds", "dot_xet_huy_chi_tiet", "xet-huy", xh),
                                ("dieu_chuyen_ds", "dieu_chuyen_chi_tiet", "dieu-chuyen", dc_dot),
                                ("nhap_kho_ds", "nhap_kho_chi_tiet", "nhap-kho", nk),
                                ("danh_muc_ds", "danh_muc_chi_tiet", "danh-muc", BangDanhMuc.objects.first()),
                                ("ho_so_ds", "ho_so_chi_tiet", "ho-so", self.hs[0]),
                                ("hop_ds", "hop_chi_tiet", "hop", hop),
                                ("nguoi_dung_ds", "nguoi_dung_chi_tiet", "nguoi-dung", self.nsd)):
            for trang in (reverse(ds), reverse(ct, args=[o.pk])):
                self.assertContains(self.client.get(trang), self.url(loai, o), msg_prefix=trang)
        menu = self.client.get(reverse("trang_chu"))
        for ds in ("dot_xet_huy_ds", "dieu_chuyen_ds", "nhap_kho_ds", "kiem_ke_ds", "danh_muc_ds", "kho_ds"):
            self.assertContains(menu, f'href="{reverse(ds)}"')
        # Chỉ xem: không lập, không xác nhận
        for ten, args in (("dieu_chuyen_xac_nhan", [dc_dot.pk]), ("dieu_chuyen_gui", [dc_dot.pk])):
            self.assertEqual(self.client.post(reverse(ten, args=args), {"ket_qua": "dong_y"}).status_code, 403)
        self.assertEqual(self.client.get(reverse("nhap_kho_them")).status_code, 403)
        self.client.force_login(self.luu_tru)
        self.assertNotContains(self.client.get(reverse("ho_so_ds")), self.url("ho-so", self.hs[0]))

    def test_quan_tri_phan_cap_chi_xoa_trong_pham_vi(self):
        qt_kt = self.tao("quantrikt", "QUAN_TRI_HE_THONG", self.kt)
        self.assertEqual(self.gui(qt_kt, "ho-so", self.hs[0], "x").status_code, 403)
        self.assertEqual(self.gui(qt_kt, "danh-muc", BangDanhMuc.objects.first(), "x").status_code, 403)
        for ma in xoa_dv.LOAI:
            self.assertEqual(self.client.get(reverse("xoa_quan_tri"), {"loai": ma}).status_code, 200, ma)
        HoSo.objects.filter(pk=self.hs[0].pk).update(don_vi=self.kt)
        self.assertEqual(self.gui(qt_kt, "ho-so", self.hs[0], "x").status_code, 302)
        self.assertTrue(NguoiDung.objects.filter(pk=qt_kt.pk).exists())
