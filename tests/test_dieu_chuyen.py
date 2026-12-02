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
        with self.assertRaisesMessage(ValidationError, "không thuộc đơn vị giao"):
            dc.them_ho_so(dot, self.luu_tru, [self.hs[0]])
        with self.assertRaises(ValidationError):
            dot.delete()
        with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as c:
            c.execute("DELETE FROM dieu_chuyen_dotdieuchuyen")

    def test_giao_dien_va_quyen(self):
        c = self.client
        c.force_login(self.luu_tru)
        r = c.post(reverse("dieu_chuyen_them"), {"truong_hop": "SAP_NHAP", "can_cu": "QĐ số 2",
                                                 "tu_don_vi": self.th.pk, "den_don_vi": self.th.pk})
        self.assertFalse(DotDieuChuyen.objects.exists())  # đơn vị nhận phải khác
        c.post(reverse("dieu_chuyen_them"), {"truong_hop": "SAP_NHAP", "can_cu": "QĐ số 2",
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
