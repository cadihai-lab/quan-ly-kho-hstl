"""Kiểm thử giai đoạn 7: thống kê chung. Dữ liệu thử tự đặt."""
from io import BytesIO

from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from apps.bao_cao import dich_vu as bc
from apps.dieu_chuyen import dich_vu as dc
from apps.dieu_chuyen.models import DotDieuChuyen
from apps.ho_so.models import HoSo
from apps.khai_thac import dich_vu as kt
from apps.nhat_ky.models import NhatKyHeThong

from .test_khai_thac import KhaiThacCoSo


class BaoCaoTest(KhaiThacCoSo):
    def hom_nay(self):
        return timezone.localdate()

    def test_ton_theo_don_vi_va_nam(self):
        dong, tong = bc.theo_don_vi()
        self.assertEqual(len(dong), 1)
        self.assertEqual((dong[0]["ten"], tong["tong"], tong["vinh_vien"], tong["co_thoi_han"]),
                         (self.th.ten, 2, 1, 1))
        # Hồ sơ đã chuyển ra ngoài không còn tính là đang quản lý
        HoSo.objects.filter(pk=self.hs[1].pk).update(trang_thai=HoSo.TrangThai.DA_CHUYEN_DI)
        self.assertEqual(bc.theo_don_vi()[1]["tong"], 1)
        self.assertEqual(bc.theo_don_vi(self.kt), ([], {}))
        nam, tong_nam = bc.theo_nam()
        self.assertEqual(tong_nam["tong"], 1)

    def test_kho_va_trong_ky(self):
        k = bc.kho()
        self.assertEqual([(x["kho"].ma, x["so_hop"], x["so_ho_so"]) for x in k], [("K1", 1, 2)])
        p = self.den_da_duyet(self.phieu())
        kt.giao(p, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=1)
        dot = DotDieuChuyen.objects.create(truong_hop="SAP_NHAP", can_cu="QĐ thử", tu_don_vi=self.th,
                                           den_don_vi=self.kt, nguoi_lap=self.luu_tru)
        dc.them_ho_so(dot, self.luu_tru, [self.hs[1]])
        dc.gui(dot, self.luu_tru)
        dc.xac_nhan(dot, self.lanh_dao, dong_y=True)
        ky = bc.trong_ky(self.hom_nay(), self.hom_nay())
        self.assertEqual(ky["khai_thac_phieu"], 1)
        self.assertEqual(sum(x["so_luong"] for x in ky["khai_thac"]), 1)
        self.assertEqual([x["so_ho_so"] for x in ky["dieu_chuyen"] if x["so_dot"]], [1])
        # Lọc theo đơn vị: hồ sơ điều chuyển tính cho đơn vị cũ
        self.assertEqual(sum(x["so_ho_so"] for x in bc.trong_ky(self.hom_nay(), self.hom_nay(), self.th)
                             ["dieu_chuyen"]), 1)
        self.assertEqual(sum(x["so_ho_so"] for x in bc.trong_ky(self.hom_nay(), self.hom_nay(), self.kt)
                             ["dieu_chuyen"]), 0)
        # Kỳ khác không có hoạt động
        truoc = self.hom_nay().replace(year=self.hom_nay().year - 1)
        self.assertEqual(bc.trong_ky(truoc, truoc)["khai_thac_phieu"], 0)

    def test_giao_dien_excel_va_quyen(self):
        c = self.client
        c.force_login(self.nsd)
        self.assertEqual(c.get(reverse("bao_cao_thong_ke")).status_code, 403)
        c.force_login(self.lanh_dao)
        r = c.get(reverse("bao_cao_thong_ke"))
        self.assertContains(r, self.th.ten)
        r = c.get(reverse("bao_cao_thong_ke"), {"tu": "2026-12-31", "den": "2026-01-01"})
        self.assertContains(r, "Từ ngày phải trước")
        n = NhatKyHeThong.objects.count()
        r = c.get(reverse("bao_cao_thong_ke"), {"tu": "2026-01-01", "den": "2026-12-31", "xuat": "excel"})
        self.assertEqual(r["Content-Type"][:30], "application/vnd.openxmlformats")
        wb = load_workbook(BytesIO(r.content))
        self.assertEqual(wb.sheetnames, ["Theo đơn vị", "Theo năm", "Kho", "Trong kỳ"])
        self.assertEqual(wb["Theo đơn vị"]["C5"].value, 2)
        self.assertEqual(NhatKyHeThong.objects.count(), n + 1)
        self.assertEqual(NhatKyHeThong.objects.order_by("-id").first().hanh_dong, "XUAT_DU_LIEU")
