"""Mỗi chi nhánh là một khối riêng: xét hủy, kiểm kê, điều chuyển chỉ thấy và làm trong phạm vi chi nhánh mình."""
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.dieu_chuyen.models import DotDieuChuyen
from apps.ho_so.models import HoSo
from apps.kho.models import ViTri
from apps.kiem_ke.models import DotKiemKe
from apps.tai_khoan.models import NguoiDung, PhanCong, VaiTro
from apps.to_chuc.models import DonVi
from apps.xet_huy import dich_vu as xh
from apps.xet_huy.models import DotXetHuy

from .test_danh_muc_kho import MK
from .test_ho_so import CoSo


def vai_tro_co(*ma_quyen):
    """Một vai trò có đủ các quyền đã nêu (không phụ thuộc tên vai trò cụ thể)."""
    for vt in VaiTro.objects.all():
        co = {q.ma for q in vt.quyen.all()}
        if set(ma_quyen) <= co:
            return vt
    raise AssertionError(f"Không có vai trò nào đủ quyền {ma_quyen}")


class PhamViQuyTrinhTest(CoSo):
    @classmethod
    def tao_nguoi(cls, ten, vai_tro, pham_vi=None):
        u = NguoiDung(username=ten, ho_ten=ten.upper(), don_vi=pham_vi or cls.th, bat_buoc_doi_mat_khau=False)
        u.set_password(MK)
        u.save()
        PhanCong.objects.create(nguoi_dung=u, vai_tro=vai_tro, don_vi_pham_vi=pham_vi)
        return u

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.cr = DonVi.objects.create(ma="CR", ten="Chi nhánh Cam Ranh", loai="CHI_NHANH", don_vi_cha=cls.cn)
        cls.cr_kt = DonVi.objects.create(ma="CR-KTNQ", ten="Phòng KTNQ Cam Ranh", loai="PHONG", don_vi_cha=cls.cr)
        cls.nt = DonVi.objects.create(ma="NT", ten="Chi nhánh Nha Trang", loai="CHI_NHANH", don_vi_cha=cls.cn)
        cls.nt_kt = DonVi.objects.create(ma="NT-KTNQ", ten="Phòng KTNQ Nha Trang", loai="PHONG", don_vi_cha=cls.nt)
        cls.vt_xh = vai_tro_co("xet_huy.lap", "xet_huy.xem")
        cls.vt_kk = vai_tro_co("kiem_ke.thuc_hien", "kiem_ke.xem")
        cls.vt_dc = vai_tro_co("dieu_chuyen.lap")
        cls.xh_cr = cls.tao_nguoi("xhcr", cls.vt_xh, cls.cr)
        cls.kk_cr = cls.tao_nguoi("kkcr", cls.vt_kk, cls.cr)
        cls.dc_cr = cls.tao_nguoi("dccr", cls.vt_dc, cls.cr)
        cls.xh_toan = cls.tao_nguoi("xhtoan", cls.vt_xh)
        cls.kk_toan = cls.tao_nguoi("kktoan", cls.vt_kk)
        cls.dc_toan = cls.tao_nguoi("dctoan", cls.vt_dc)

    def ho_so_het_han(self, don_vi, nguoi):
        dot = self.dot_co_ho_so(2, don_vi=don_vi, nguoi=nguoi)
        hs = dot.ho_so.get(thoi_han_loai="SO_NAM")  # hồ sơ thứ hai có thời hạn 5 năm
        HoSo.objects.filter(pk=hs.pk).update(trang_thai=HoSo.TrangThai.DA_NOP_LUU)
        hs = HoSo.objects.get(pk=hs.pk)
        hs.thoi_gian_ket_thuc = "12/2015"
        hs.save()
        return hs

    # ---------------- Xét hủy ----------------
    def test_xet_huy_tach_theo_chi_nhanh(self):
        hs_cr = self.ho_so_het_han(self.cr_kt, self.lap_th)
        hs_nt = self.ho_so_het_han(self.nt_kt, self.lap_th)
        c = self.client
        c.force_login(self.xh_cr)
        r = c.get(reverse("het_han"))
        ds = [h.pk for h in r.context["trang"]]
        self.assertIn(hs_cr.pk, ds)
        self.assertNotIn(hs_nt.pk, ds)
        # đợt do người chi nhánh Cam Ranh lập mặc định thuộc Cam Ranh
        c.post(reverse("dot_xet_huy_them"), {"ten": "Đợt CR", "nam_xet": 2026, "ten_phong_khoi": "Phông CR"})
        dot_cr = DotXetHuy.objects.get(ten="Đợt CR")
        self.assertEqual(dot_cr.chi_nhanh_id, self.cr.pk)
        # hồ sơ chi nhánh khác không đưa vào đợt được
        with self.assertRaises(ValidationError):
            xh.them_ho_so(dot_cr, self.xh_cr, [hs_nt], ly_do="HET_HAN")
        xh.them_ho_so(dot_cr, self.xh_cr, [hs_cr], ly_do="HET_HAN")
        # đợt của chi nhánh khác: không thấy, không mở được
        dot_nt = DotXetHuy.objects.create(ten="Đợt NT", nam_xet=2026, nguoi_lap=self.xh_toan, chi_nhanh=self.nt)
        r = c.get(reverse("dot_xet_huy_ds"))
        self.assertContains(r, "Đợt CR")
        self.assertNotContains(r, "Đợt NT")
        self.assertEqual(c.get(reverse("dot_xet_huy_chi_tiet", args=[dot_nt.pk])).status_code, 404)
        self.assertEqual(c.post(reverse("dot_xet_huy_trinh", args=[dot_nt.pk])).status_code, 404)
        # người xem toàn chi nhánh thấy cả hai
        c.force_login(self.xh_toan)
        r = c.get(reverse("dot_xet_huy_ds"))
        self.assertContains(r, "Đợt CR")
        self.assertContains(r, "Đợt NT")

    # ---------------- Kiểm kê ----------------
    def test_kiem_ke_tach_theo_chi_nhanh(self):
        kho_cr = ViTri.objects.create(ma="K-CR", ten="Kho Cam Ranh", loai="KHO", don_vi_quan_ly=self.cr)
        kho_nt = ViTri.objects.create(ma="K-NT", ten="Kho Nha Trang", loai="KHO", don_vi_quan_ly=self.nt)
        d_cr = DotKiemKe.objects.create(ten="Kiểm kê CR", pham_vi=kho_cr, nguoi_lap=self.kk_toan)
        d_nt = DotKiemKe.objects.create(ten="Kiểm kê NT", pham_vi=kho_nt, nguoi_lap=self.kk_toan)
        c = self.client
        c.force_login(self.kk_cr)
        r = c.get(reverse("kiem_ke_ds"))
        self.assertContains(r, "Kiểm kê CR")
        self.assertNotContains(r, "Kiểm kê NT")
        self.assertEqual(c.get(reverse("kiem_ke_chi_tiet", args=[d_cr.pk])).status_code, 200)
        self.assertEqual(c.get(reverse("kiem_ke_chi_tiet", args=[d_nt.pk])).status_code, 404)
        self.assertEqual(c.post(reverse("kiem_ke_dung", args=[d_nt.pk])).status_code, 404)
        c.force_login(self.kk_toan)
        self.assertContains(c.get(reverse("kiem_ke_ds")), "Kiểm kê NT")

    # ---------------- Điều chuyển ----------------
    def test_dieu_chuyen_tach_theo_chi_nhanh(self):
        d_cr = DotDieuChuyen.objects.create(loai="DON_VI", truong_hop="KHAC", can_cu="CR", tu_don_vi=self.cr_kt,
                                            den_don_vi=self.cr, nguoi_lap=self.dc_toan, ghi_chu="đợt của CR")
        d_nt = DotDieuChuyen.objects.create(loai="DON_VI", truong_hop="KHAC", can_cu="NT", tu_don_vi=self.nt_kt,
                                            den_don_vi=self.nt, nguoi_lap=self.dc_toan, ghi_chu="đợt của NT")
        c = self.client
        c.force_login(self.dc_cr)
        r = c.get(reverse("dieu_chuyen_ds"))
        self.assertContains(r, reverse("dieu_chuyen_chi_tiet", args=[d_cr.pk]))
        self.assertNotContains(r, reverse("dieu_chuyen_chi_tiet", args=[d_nt.pk]))
        self.assertEqual(c.get(reverse("dieu_chuyen_chi_tiet", args=[d_nt.pk])).status_code, 404)
        self.assertEqual(c.post(reverse("dieu_chuyen_gui", args=[d_nt.pk])).status_code, 404)
        # chỉ chọn được đơn vị có hồ sơ trong chi nhánh mình, và đơn vị nhận phải cùng chi nhánh
        r = c.get(reverse("dieu_chuyen_them"))
        self.assertContains(r, "Phòng KTNQ Cam Ranh")
        self.assertNotContains(r, 'value="%d"' % self.nt_kt.pk + ">Phòng KTNQ Nha Trang", html=False)
        so = DotDieuChuyen.objects.count()
        c.post(reverse("dieu_chuyen_them"), {"loai": "DON_VI", "truong_hop": "KHAC", "can_cu": "x",
                                             "tu_don_vi": self.cr_kt.pk, "den_don_vi": self.nt_kt.pk})
        self.assertEqual(DotDieuChuyen.objects.count(), so)  # đơn vị nhận ở chi nhánh khác: bị chặn
        c.post(reverse("dieu_chuyen_them"), {"loai": "DON_VI", "truong_hop": "KHAC", "can_cu": "x",
                                             "tu_don_vi": self.nt_kt.pk, "den_don_vi": self.nt.pk})
        self.assertEqual(DotDieuChuyen.objects.count(), so)  # đơn vị có hồ sơ ngoài phạm vi: bị chặn
        c.post(reverse("dieu_chuyen_them"), {"loai": "DON_VI", "truong_hop": "KHAC", "can_cu": "x",
                                             "tu_don_vi": self.cr_kt.pk, "den_don_vi": self.cr.pk})
        self.assertEqual(DotDieuChuyen.objects.count(), so + 1)
        c.force_login(self.dc_toan)
        r = c.get(reverse("dieu_chuyen_ds"))
        self.assertContains(r, reverse("dieu_chuyen_chi_tiet", args=[d_nt.pk]))


class PhamViChiNhanhKhongGomChiNhanhConTest(PhamViQuyTrinhTest):
    def test_pham_vi_chi_nhanh_tinh_khong_gom_chi_nhanh_loai_ii(self):
        from apps.tai_khoan.phan_quyen import pham_vi_hop_nhat
        u = self.tao_nguoi("tinh4700", self.vt_xh, self.cn)
        pv = pham_vi_hop_nhat(u, ["xet_huy.xem"])
        self.assertIn(self.th.pk, pv)
        self.assertNotIn(self.cr.pk, pv)
        self.assertNotIn(self.cr_kt.pk, pv)
        self.assertNotIn(self.nt_kt.pk, pv)
