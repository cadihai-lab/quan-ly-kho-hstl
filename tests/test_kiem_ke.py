"""Kiểm thử giai đoạn 6: kiểm kê kho (QĐ 424 Đ10). Dữ liệu thử tự đặt."""
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection, transaction
from django.urls import reverse

from apps.ho_so.models import HoSo
from apps.khai_thac import dich_vu as kt
from apps.kho import dich_vu as kho
from apps.kho.models import Hop, ViTri
from apps.kiem_ke import dich_vu as kk
from apps.kiem_ke.models import DongKiemKe, DotKiemKe, HopKiemKe

from .test_khai_thac import KhaiThacCoSo

KQ = DongKiemKe.KetQua


class KiemKeCoSo(KhaiThacCoSo):
    def setUp(self):
        super().setUp()
        self.kho1 = ViTri.objects.get(ma="K1")
        n2 = ViTri.objects.create(ma="K1-N2", ten="Ngăn 2", loai="NGAN", vi_tri_cha=self.kho1)
        self.hop2 = kho.tao_hop(Hop(ma="H-002", vi_tri=n2, don_vi=self.th), self.ql_kho)

    def dot(self, pham_vi=None):
        return kk.tao_dot(self.ql_kho, ten="Kiểm kê thử", pham_vi=pham_vi or self.kho1)

    def dong(self, dot, ho_so):
        return DongKiemKe.objects.get(hop_kiem_ke__dot=dot, ho_so=ho_so, theo_he_thong=True)


class KiemKeTest(KiemKeCoSo):
    def test_lap_dot_chup_danh_sach(self):
        dot = self.dot()
        self.assertEqual(dot.hop.count(), 2)  # gồm cả hộp ở vị trí con
        self.assertEqual(DongKiemKe.objects.filter(hop_kiem_ke__dot=dot).count(), 2)
        with self.assertRaisesMessage(ValidationError, "chưa kết thúc"):
            self.dot()
        trong = ViTri.objects.create(ma="K2", ten="Kho trống", loai="KHO")
        with self.assertRaisesMessage(ValidationError, "không có hộp"):
            kk.tao_dot(self.ql_kho, ten="x", pham_vi=trong)

    def test_ghi_ket_qua_va_tong_hop(self):
        p = self.den_da_duyet(self.phieu())
        kt.giao(p, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=1)
        dot = self.dot()
        hk = dot.hop.get(hop=self.hop)
        d0, d1 = self.dong(dot, self.hs[0]), self.dong(dot, self.hs[1])
        self.assertTrue(d0.dang_muon)
        with self.assertRaisesMessage(ValidationError, "Chưa ghi kết quả"):
            kk.ghi_hop(hk, self.ql_kho, ket_qua={d0.pk: (KQ.THIEU, "")})
        with self.assertRaisesMessage(ValidationError, "hư hỏng"):
            kk.ghi_hop(hk, self.ql_kho, ket_qua={d0.pk: (KQ.THIEU, ""), d1.pk: (KQ.HU_HONG, "")})
        kk.ghi_hop(hk, self.ql_kho, ket_qua={d0.pk: (KQ.THIEU, ""), d1.pk: (KQ.HU_HONG, "Ẩm mốc")})
        th = kk.tong_hop(dot)
        self.assertEqual((th["thieu"], th["thieu_dang_muon"], th["hu_hong"], th["hop_da_kiem"]), (0, 1, 1, 1))
        self.assertEqual(list(kk.chenh_lech(dot)), [DongKiemKe.objects.get(pk=d1.pk)])

    def test_thua_va_khong_tim_thay_hop(self):
        dot = self.dot()
        hk2 = dot.hop.get(hop=self.hop2)
        with self.assertRaisesMessage(ValidationError, "mô tả"):
            kk.them_thua(hk2, self.ql_kho)
        kk.them_thua(hk2, self.ql_kho, ho_so=self.hs[0])  # hệ thống ghi ở H-001
        with self.assertRaisesMessage(ValidationError, "đã có"):
            kk.them_thua(hk2, self.ql_kho, ho_so=self.hs[0])
        kk.them_thua(hk2, self.ql_kho, mo_ta="Tập công văn không có bìa")
        self.assertEqual(kk.tong_hop(dot)["thua"], 2)
        hk1 = dot.hop.get(hop=self.hop)
        kk.ghi_hop(hk1, self.ql_kho, ket_qua={}, khong_tim_thay=True)
        self.assertEqual(kk.tong_hop(dot)["thieu"], 2)
        self.assertEqual(kk.tong_hop(dot)["hop_khong_thay"], 1)

    def test_ket_thuc_khong_doi_du_lieu_ho_so(self):
        dot = self.dot()
        with self.assertRaisesMessage(ValidationError, "chưa kiểm"):
            kk.ket_thuc(dot, self.ql_kho, thanh_phan="A")
        for hk in dot.hop.all():
            kk.ghi_hop(hk, self.ql_kho, ket_qua={d.pk: (KQ.THIEU, "") for d in hk.dong.all()},
                       sai_vi_tri="Giá 3" if hk.hop == self.hop2 else "")
        with self.assertRaisesMessage(ValidationError, "thành phần"):
            kk.ket_thuc(dot, self.ql_kho, thanh_phan=" ")
        dot = kk.ket_thuc(dot, self.ql_kho, thanh_phan="A - Quản lý kho\nB - Lưu trữ", ket_luan="Truy tìm 2 hồ sơ")
        self.assertEqual(dot.trang_thai, DotKiemKe.TrangThai.HOAN_TAT)
        self.assertEqual(kk.tong_hop(dot)["hop_sai_vi_tri"], 1)
        # Chỉ ghi nhận: hồ sơ vẫn ở trạng thái, hộp cũ
        self.assertEqual(set(HoSo.objects.values_list("trang_thai", "hop_id")), {("TRONG_KHO", self.hop.pk)})
        with self.assertRaisesMessage(ValidationError, "đã kết thúc"):
            kk.ghi_hop(dot.hop.first(), self.ql_kho, ket_qua={})
        # Đợt kết thúc thì lập được đợt mới
        self.dot()

    def test_dung_va_khong_xoa(self):
        dot = self.dot()
        with self.assertRaisesMessage(ValidationError, "lý do"):
            kk.dung(dot, self.ql_kho, "")
        kk.dung(dot, self.ql_kho, "Mất điện")
        with self.assertRaises(ValidationError):
            dot.delete()
        for bang in ("kiem_ke_dotkiemke", "kiem_ke_hopkiemke", "kiem_ke_dongkiemke"):
            with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as c:
                c.execute(f"DELETE FROM {bang}")


class KiemKeGiaoDienTest(KiemKeCoSo):
    def test_luong_qua_giao_dien(self):
        c = self.client
        c.force_login(self.ql_kho)
        r = c.post(reverse("kiem_ke_them"), {"ten": "Kiểm kê cuối năm", "loai": "DINH_KY", "pham_vi": self.kho1.pk})
        dot = DotKiemKe.objects.get()
        self.assertRedirects(r, reverse("kiem_ke_chi_tiet", args=[dot.pk]))
        hk = dot.hop.get(hop=self.hop)
        # Quét mã hộp (chữ thường vẫn nhận)
        self.assertRedirects(c.get(reverse("kiem_ke_chi_tiet", args=[dot.pk]), {"hop": "h-001"}),
                             reverse("kiem_ke_hop", args=[dot.pk, hk.pk]))
        du_lieu = {f"kq_{d.pk}": "CO" for d in hk.dong.all()}
        c.post(reverse("kiem_ke_hop", args=[dot.pk, hk.pk]), du_lieu)
        self.assertTrue(HopKiemKe.objects.get(pk=hk.pk).da_kiem)
        hk2 = dot.hop.get(hop=self.hop2)
        c.post(reverse("kiem_ke_hop", args=[dot.pk, hk2.pk]), {"them_thua": "1", "tim": "HS-1"})
        self.assertEqual(hk2.dong.get().ho_so, self.hs[1])
        c.post(reverse("kiem_ke_hop", args=[dot.pk, hk2.pk]), {})
        c.post(reverse("kiem_ke_ket_thuc", args=[dot.pk]), {"thanh_phan": "A - Quản lý kho"})
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, "HOAN_TAT")
        r = c.get(reverse("kiem_ke_bien_ban", args=[dot.pk]))
        self.assertContains(r, "hệ thống ghi: Hộp số H-001")

    def test_phan_quyen(self):
        dot = self.dot()
        self.client.force_login(self.nsd)
        self.assertEqual(self.client.get(reverse("kiem_ke_ds")).status_code, 403)
        self.client.force_login(self.lanh_dao)
        self.assertEqual(self.client.get(reverse("kiem_ke_chi_tiet", args=[dot.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("kiem_ke_them")).status_code, 403)
        hk = dot.hop.first()
        self.assertEqual(self.client.post(reverse("kiem_ke_hop", args=[dot.pk, hk.pk]), {}).status_code, 403)
