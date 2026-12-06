"""Thực hành trên kho thử riêng: dữ liệu thử không lẫn vào kho thật, luôn trả về kho thật, xóa sạch khi kết thúc."""
from django.db import connection
from django.urls import reverse

from apps.ho_so.models import DotNopLuu, HoSo
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.models import NguoiDung
from apps.thuc_hanh import kho_thu
from apps.thuc_hanh.models import ThucHanhPhien

from .test_ho_so import CoSo


def search_path():
    with connection.cursor() as c:
        c.execute("SHOW search_path")
        return c.fetchone()[0]


class ThucHanhKhoThuTest(CoSo):
    def bat_dau(self, ma, nguoi=None):
        self.client.force_login(nguoi or self.lap_th)
        return self.client.post(reverse("thuc_hanh_bat_dau", args=[ma]))

    def test_bat_dau_dung_kho_thu_va_khong_dong_kho_that(self):
        truoc = (HoSo.objects.count(), DotNopLuu.objects.count(), NguoiDung.objects.count())
        r = self.bat_dau("luu_tru_nhap", self.luu_tru)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(search_path().replace('"', ""), "public")
        self.assertEqual((HoSo.objects.count(), DotNopLuu.objects.count(), NguoiDung.objects.count()), truoc)
        ten = kho_thu.ten_schema(self.luu_tru.pk)
        self.assertTrue(kho_thu.kho_ton_tai(ten))
        with kho_thu.trong_kho(ten):
            self.assertEqual(DotNopLuu.objects.get().trang_thai, "CHO_TIEP_NHAN")
            self.assertEqual(HoSo.objects.count(), 2)
        self.assertEqual(search_path().replace('"', ""), "public")

    def test_yeu_cau_trong_luc_thuc_hanh_vao_kho_thu_va_tra_ve_kho_that(self):
        self.bat_dau("lap_ho_so")
        r = self.client.get(reverse("ho_so_dang_lap"))
        self.assertContains(r, "ĐANG THỰC HÀNH")
        self.assertContains(r, "Kết thúc thực hành")
        # mở hồ sơ trong kho thử: có danh mục giả, lưu vào kho thử
        with kho_thu.trong_kho(kho_thu.ten_schema(self.lap_th.pk)):
            from apps.danh_muc.models import LoaiHoSo
            muc = LoaiHoSo.objects.first()
            don_vi_id = NguoiDung.objects.get(pk=self.lap_th.pk).don_vi_id
        r = self.client.post(reverse("ho_so_mo"), {"don_vi": don_vi_id, "loai_ho_so": muc.pk, "tieu_de": "Hồ sơ tập",
                                                    "ngay_mo": "2026-12-01", "hinh_thuc": "GIAY"})
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["form"].errors)
        self.assertEqual(search_path().replace('"', ""), "public")
        self.assertFalse(HoSo.objects.filter(tieu_de="Hồ sơ tập").exists())  # kho thật không có
        with kho_thu.trong_kho(kho_thu.ten_schema(self.lap_th.pk)):
            self.assertTrue(HoSo.objects.filter(tieu_de="Hồ sơ tập").exists())

    def test_ket_thuc_xoa_sach(self):
        self.bat_dau("kiem_soat", self.luu_tru)
        ten = kho_thu.ten_schema(self.luu_tru.pk)
        r = self.client.post(reverse("thuc_hanh_ket_thuc"))
        self.assertEqual(r.status_code, 302)
        self.assertFalse(kho_thu.kho_ton_tai(ten))
        self.assertFalse(ThucHanhPhien.objects.exists())
        self.assertNotContains(self.client.get(reverse("trang_chu")), "ĐANG THỰC HÀNH")
        self.assertTrue(NhatKyHeThong.objects.filter(hanh_dong="THUC_HANH").count() >= 2)

    def test_dang_xuat_xoa_kho_thu(self):
        self.bat_dau("lap_ho_so")
        ten = kho_thu.ten_schema(self.lap_th.pk)
        self.client.post(reverse("dang_xuat"))
        self.assertFalse(kho_thu.kho_ton_tai(ten))

    def test_het_han_thi_don(self):
        from datetime import timedelta

        from django.utils import timezone

        self.bat_dau("lap_ho_so")
        ThucHanhPhien.objects.update(cap_nhat=timezone.now() - timedelta(hours=13))
        self.assertEqual(kho_thu.don_het_han(), 1)
        self.assertFalse(kho_thu.kho_ton_tai(kho_thu.ten_schema(self.lap_th.pk)))

    def test_chan_tai_tep_va_ten_kho_la(self):
        self.bat_dau("lap_ho_so")
        from django.core.files.uploadedfile import SimpleUploadedFile

        r = self.client.post(reverse("ho_so_mo"), {"tep": SimpleUploadedFile("a.txt", b"x")})
        self.assertEqual(r.status_code, 400)
        with self.assertRaises(ValueError):
            kho_thu.kho_ton_tai("public; drop table x")

    def test_khong_dung_kho_cua_nguoi_khac(self):
        self.bat_dau("lap_ho_so")
        s = self.client.session
        s["thuc_hanh"] = {"ma": "lap_ho_so", "schema": "thuc_hanh_999999"}
        s.save()
        r = self.client.get(reverse("ho_so_dang_lap"))
        self.assertNotContains(r, "ĐANG THỰC HÀNH")  # tên kho không khớp người dùng: bỏ, ở lại kho thật
        self.assertEqual(search_path().replace('"', ""), "public")

    def test_moi_tinh_huong_dung_duoc(self):
        from apps.thuc_hanh.tinh_huong import TINH_HUONG

        for ma in TINH_HUONG:
            self.assertEqual(self.bat_dau(ma, self.luu_tru).status_code, 302, ma)
        self.assertEqual(self.client.post(reverse("thuc_hanh_bat_dau", args=["khong_co"])).status_code, 302)


class ThucHanhDuLieuThatTest(CoSo):
    """Kho thử là bản sao toàn bộ dữ liệu chi nhánh; sửa trong kho thử không đụng dữ liệu thật."""

    def test_kho_thu_co_ban_sao_du_lieu_that_va_khong_ghi_nguoc(self):
        from apps.tai_khoan.models import PhanCong
        hs_that = HoSo.objects.create(don_vi=self.th, ma="TH-THAT-1", tieu_de="Hồ sơ thật số 1",
                                      trang_thai=HoSo.TrangThai.DA_NOP_LUU)
        mat_khau_that = NguoiDung.objects.get(pk=self.luu_tru.pk).password
        so_nguoi = NguoiDung.objects.count()
        so_phan_cong = PhanCong.objects.filter(nguoi_dung=self.luu_tru).count()
        self.assertGreaterEqual(so_phan_cong, 1)
        self.client.force_login(self.luu_tru)
        self.client.post(reverse("thuc_hanh_bat_dau", args=["luu_tru_nhap"]))
        ten = kho_thu.ten_schema(self.luu_tru.pk)
        with kho_thu.trong_kho(ten):
            self.assertTrue(HoSo.objects.filter(pk=hs_that.pk).exists())  # dữ liệu thật có mặt
            self.assertTrue(NguoiDung.objects.get(pk=self.luu_tru.pk).password.startswith("!"))
            self.assertEqual(PhanCong.objects.filter(nguoi_dung=self.luu_tru).count(), 1)  # chỉ vai trò đang tập
            moi = HoSo.objects.create(don_vi=self.th, ma="TH-THU-2", tieu_de="Hồ sơ thử",
                                      trang_thai=HoSo.TrangThai.DA_NOP_LUU)
            self.assertGreater(moi.pk, hs_that.pk)  # bộ đếm đã đồng bộ, không trùng mã
            HoSo.objects.filter(pk=hs_that.pk).update(tieu_de="Đã sửa trong kho thử")
        self.assertEqual(search_path().replace('"', ""), "public")
        hs_that.refresh_from_db()
        self.assertEqual(hs_that.tieu_de, "Hồ sơ thật số 1")
        self.assertFalse(HoSo.objects.filter(ma="TH-THU-2").exists())
        self.assertEqual(NguoiDung.objects.count(), so_nguoi)
        self.assertEqual(NguoiDung.objects.get(pk=self.luu_tru.pk).password, mat_khau_that)
        self.assertEqual(PhanCong.objects.filter(nguoi_dung=self.luu_tru).count(), so_phan_cong)
        self.client.post(reverse("thuc_hanh_ket_thuc"))
        self.assertFalse(kho_thu.kho_ton_tai(ten))
