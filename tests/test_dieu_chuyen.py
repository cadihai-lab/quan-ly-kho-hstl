"""Kiểm thử giai đoạn 6: điều chuyển hồ sơ giữa đơn vị (QĐ 424 Đ35–37). Dữ liệu thử tự đặt."""
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection, transaction
from django.urls import reverse

from apps.dieu_chuyen import dich_vu as dc
from apps.dieu_chuyen.models import DotDieuChuyen
from apps.ho_so.models import HoSo

from .test_khai_thac import KhaiThacCoSo

TT = DotDieuChuyen.TrangThai


class DieuChuyenTest(KhaiThacCoSo):
    def dot(self, den=None):
        return DotDieuChuyen.objects.create(truong_hop="SAP_NHAP", can_cu="QĐ thử số 1", tu_don_vi=self.th,
                                            den_don_vi=den or self.cn, nguoi_lap=self.luu_tru)

    def test_luong_dieu_chuyen(self):
        dot = self.dot()
        self.assertEqual(dc.them_ho_so(dot, self.luu_tru, list(dc.ung_vien(dot))), 2)
        with self.assertRaisesMessage(ValidationError, "đang trong đợt khác"):
            dc.them_ho_so(self.dot(), self.luu_tru, [self.hs[0]])
        dc.gui(dot, self.luu_tru)
        with self.assertRaisesMessage(ValidationError, "không tự xác nhận"):
            dc.xac_nhan(dot, self.luu_tru, dong_y=True)
        with self.assertRaisesMessage(ValidationError, "lý do"):
            dc.xac_nhan(dot, self.lanh_dao, dong_y=False)
        dc.xac_nhan(dot, self.lanh_dao, dong_y=False, ly_do="Thiếu căn cứ")
        dc.gui(dot, self.luu_tru)
        dot = dc.xac_nhan(dot, self.lanh_dao, dong_y=True)
        self.assertEqual(dot.trang_thai, TT.DA_DIEU_CHUYEN)
        self.assertEqual(set(HoSo.objects.values_list("don_vi_id", flat=True)), {self.cn.pk})
        self.assertEqual(set(dot.dong.values_list("don_vi_cu_id", flat=True)), {self.th.pk})
        with self.assertRaisesMessage(ValidationError, "không hủy được"):
            dc.huy(dot, self.luu_tru, "x")

    def test_chan_trung_ma_o_don_vi_nhan(self):
        self.dot_co_ho_so(1, don_vi=self.kt, nguoi=self.lap_kt)  # KTNQ đã có mã HS-0
        dot = self.dot(den=self.kt)
        dc.them_ho_so(dot, self.luu_tru, [self.hs[0]])
        dc.gui(dot, self.luu_tru)
        with self.assertRaisesMessage(ValidationError, "cùng mã"):
            dc.xac_nhan(dot, self.lanh_dao, dong_y=True)

    def test_khong_nhan_ho_so_don_vi_khac_va_khong_xoa(self):
        dot = DotDieuChuyen.objects.create(truong_hop="TACH", can_cu="x", tu_don_vi=self.kt, den_don_vi=self.cn,
                                           nguoi_lap=self.luu_tru)
        with self.assertRaisesMessage(ValidationError, "không thuộc đơn vị/hộp nguồn"):
            dc.them_ho_so(dot, self.luu_tru, [self.hs[0]])
        with self.assertRaises(ValidationError):
            dot.delete()
        with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as c:
            c.execute("DELETE FROM dieu_chuyen_dotdieuchuyen")

    def test_giao_dien_va_quyen(self):
        c = self.client
        c.force_login(self.luu_tru)
        r = c.post(reverse("dieu_chuyen_them"), {"loai": "DON_VI", "truong_hop": "SAP_NHAP", "can_cu": "QĐ số 2",
                                                 "tu_don_vi": self.th.pk, "den_don_vi": self.th.pk})
        self.assertFalse(DotDieuChuyen.objects.exists())  # đơn vị nhận phải khác
        c.post(reverse("dieu_chuyen_them"), {"loai": "DON_VI", "truong_hop": "SAP_NHAP", "can_cu": "QĐ số 2",
                                             "tu_don_vi": self.th.pk, "den_don_vi": self.cn.pk})
        dot = DotDieuChuyen.objects.get()
        c.post(reverse("dieu_chuyen_chi_tiet", args=[dot.pk]), {"tat_ca": "1"})
        c.post(reverse("dieu_chuyen_gui", args=[dot.pk]))
        r = c.get(reverse("dieu_chuyen_bien_ban", args=[dot.pk]))
        self.assertContains(r, "Hồ sơ thử 1")
        self.assertEqual(c.post(reverse("dieu_chuyen_xac_nhan", args=[dot.pk]), {"ket_qua": "dong_y"}).status_code,
                         403)
        c.force_login(self.lanh_dao)
        c.post(reverse("dieu_chuyen_xac_nhan", args=[dot.pk]), {"ket_qua": "dong_y"})
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, TT.DA_DIEU_CHUYEN)
        c.force_login(self.nsd)
        self.assertEqual(c.get(reverse("dieu_chuyen_ds")).status_code, 403)


class DieuChuyenKhoTest(KhaiThacCoSo):
    """(c) chuyển hồ sơ sang hộp ở kho khác, hoặc ra kho/chi nhánh khác."""

    def setUp(self):
        super().setUp()
        from apps.kho import dich_vu as kho
        from apps.kho.models import Hop, ViTri

        k2 = ViTri.objects.create(ma="K2", ten="Kho 2", loai="KHO")
        self.hop_k2 = kho.tao_hop(Hop(ma="H-K2", vi_tri=k2, don_vi=self.th), self.ql_kho)

    def test_chuyen_sang_hop_kho_khac(self):
        dot = DotDieuChuyen.objects.create(loai="HOP", truong_hop="KHAC", can_cu="Sắp xếp kho", tu_hop=self.hop,
                                           den_hop=self.hop_k2, nguoi_lap=self.luu_tru)
        self.assertEqual(dc.ung_vien(dot).count(), 2)
        dc.them_ho_so(dot, self.luu_tru, [self.hs[0], self.hs[1]])
        dc.gui(dot, self.luu_tru)
        p = self.den_da_duyet(self.phieu())
        from apps.khai_thac import dich_vu as kt

        kt.giao(p, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=1)
        with self.assertRaisesMessage(ValidationError, "đang cho mượn"):
            dc.xac_nhan(dot, self.lanh_dao, dong_y=True)
        kt.nhan_lai(p, self.ql_kho, nguoi_tra="Người mượn thử", tinh_trang="Nguyên vẹn", da_kiem_tung_to=True)
        dc.xac_nhan(dot, self.lanh_dao, dong_y=True)
        self.assertEqual(set(HoSo.objects.values_list("hop_id", "don_vi_id")), {(self.hop_k2.pk, self.th.pk)})
        self.assertEqual(set(dot.dong.values_list("hop_cu_id", flat=True)), {self.hop.pk})

    def test_chuyen_ra_chi_nhanh_khac(self):
        dot = DotDieuChuyen.objects.create(loai="NGOAI", truong_hop="KHAC", can_cu="Văn bản thử số 3",
                                           tu_don_vi=self.th, noi_nhan="Kho lưu trữ thử", nguoi_lap=self.luu_tru)
        dc.them_ho_so(dot, self.luu_tru, [self.hs[1]])
        dc.gui(dot, self.luu_tru)
        dc.xac_nhan(dot, self.lanh_dao, dong_y=True)
        self.hs[1].refresh_from_db()
        self.assertEqual(self.hs[1].trang_thai, HoSo.TrangThai.DA_CHUYEN_DI)
        self.assertEqual(dot.dong.get().trang_thai_cu, "TRONG_KHO")
        # Không còn là ứng viên điều chuyển, không cho mượn
        dot2 = DotDieuChuyen.objects.create(loai="NGOAI", truong_hop="KHAC", can_cu="x", tu_don_vi=self.th,
                                            noi_nhan="y", nguoi_lap=self.luu_tru)
        self.assertEqual(list(dc.ung_vien(dot2)), [self.hs[0]])
        from apps.khai_thac import dich_vu as kt

        with self.assertRaisesMessage(ValidationError, "đã chuyển ra"):
            kt.giao(self.den_da_duyet(self.phieu()), self.ql_kho, ds_ho_so=[self.hs[1]], so_luong=1)

    def test_form_theo_loai(self):
        c = self.client
        c.force_login(self.luu_tru)
        url = reverse("dieu_chuyen_them")
        c.post(url, {"loai": "NGOAI", "truong_hop": "KHAC", "can_cu": "x", "tu_don_vi": self.th.pk})
        c.post(url, {"loai": "HOP", "truong_hop": "KHAC", "can_cu": "x", "tu_hop": self.hop.pk, "den_hop": self.hop.pk})
        self.assertFalse(DotDieuChuyen.objects.exists())
        c.post(url, {"loai": "HOP", "truong_hop": "KHAC", "can_cu": "x", "tu_hop": self.hop.pk,
                     "den_hop": self.hop_k2.pk, "tu_don_vi": self.th.pk, "noi_nhan": "bỏ qua"})
        dot = DotDieuChuyen.objects.get()
        self.assertEqual((dot.tu_don_vi_id, dot.noi_nhan, dot.den_hop_id), (None, "", self.hop_k2.pk))
        r = c.get(reverse("dieu_chuyen_chi_tiet", args=[dot.pk]))
        self.assertContains(r, "H-K2")
        self.assertContains(c.get(reverse("dieu_chuyen_ds")), "Sang hộp ở kho khác")
