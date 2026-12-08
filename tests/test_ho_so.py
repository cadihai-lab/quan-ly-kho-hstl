"""Kiểm thử giai đoạn 3: hồ sơ, nộp lưu (M04, M05), nhập kho (M06, M07, M10), nhập sổ cũ.

Dữ liệu thử đều tự đặt (đơn vị, tiêu đề hồ sơ giả), không dùng dữ liệu khách hàng thật.
"""
import datetime
import functools
import io
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, connection, transaction
from django.test import TestCase
from django.urls import reverse

from apps.danh_muc import dich_vu as dm
from apps.danh_muc.models import BangDanhMuc
from apps.ho_so import dich_vu as hs_dv
from apps.ho_so import so_cu
from apps.ho_so.models import DotNhapKho, DotNopLuu, HoSo, Phong
from apps.kho import dich_vu as kho
from apps.kho.models import Hop, ViTri
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.models import NguoiDung, PhanCong, VaiTro
from apps.to_chuc.models import DonVi

from .test_danh_muc_kho import CSV_MAU, MK, tep_csv

TT = HoSo.TrangThai


class CoSo(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cn = DonVi.objects.create(ma="CN", ten="Chi nhánh thử", loai="CHI_NHANH")
        cls.th = DonVi.objects.create(ma="TH", ten="Phòng Tổng hợp", loai="PHONG", don_vi_cha=cls.cn)
        cls.kt = DonVi.objects.create(ma="KTNQ", ten="Phòng Kế toán ngân quỹ", loai="PHONG", don_vi_cha=cls.cn)
        cls.lap_th = cls.tao("lapth", "CAN_BO_LAP_HO_SO", cls.th)
        cls.lap_kt = cls.tao("lapkt", "CAN_BO_LAP_HO_SO", cls.kt)
        cls.luu_tru = cls.tao("luutru", "CAN_BO_LUU_TRU")
        cls.kiem_soat = cls.tao("kiemsoat", "CAN_BO_LUU_TRU")
        cls.lanh_dao = cls.tao("lanhdao", "LANH_DAO_LUU_TRU")
        cls.ql_kho = cls.tao("qlkho", "QUAN_LY_KHO")
        cls.nsd = cls.tao("nsd", "NGUOI_SU_DUNG")
        bang = BangDanhMuc.objects.create(so_quyet_dinh="1/QĐ-THU", ngay_quyet_dinh=datetime.date(2026, 7, 20),
                                          nguoi_ky="Giám đốc", hieu_luc_tu=datetime.date(2026, 7, 20),
                                          nguoi_tao=cls.luu_tru)
        ds, loi = dm.kiem_tra_dong(dm.doc_tep(tep_csv(CSV_MAU)))
        assert not loi
        dm.nhap_vao_bang(bang, ds, cls.luu_tru)
        dm.ghi_nhan_ban_hanh(bang, cls.lanh_dao)
        from apps.danh_muc.models import LoaiHoSo

        cls.loai_vv = LoaiHoSo.objects.get(bang=bang, ma="101")
        cls.loai_5 = LoaiHoSo.objects.get(bang=bang, ma="102")
        cls.phong = Phong.objects.create(so="01", ten="Phông thử")

    @classmethod
    def tao(cls, ten, vai_tro, pham_vi=None):
        u = NguoiDung(username=ten, ho_ten=ten.upper(), don_vi=pham_vi or cls.th, bat_buoc_doi_mat_khau=False)
        u.set_password(MK)
        u.save()
        PhanCong.objects.create(nguoi_dung=u, vai_tro=VaiTro.objects.get(ma=vai_tro), don_vi_pham_vi=pham_vi)
        return u

    def dot_co_ho_so(self, n=2, don_vi=None, nguoi=None):
        dot = DotNopLuu.objects.create(don_vi=don_vi or self.th, nguoi_lap=nguoi or self.lap_th)
        for i in range(n):
            hs_dv.them_ho_so_vao_dot(HoSo(loai_ho_so=self.loai_vv if i % 2 == 0 else self.loai_5, ma=f"HS-{i}",
                                          tieu_de=f"Hồ sơ thử {i}", thoi_gian_bat_dau="01/2025",
                                          thoi_gian_ket_thuc="12/2025", so_to_trang=10 + i),
                                     dot, nguoi or self.lap_th)
        return dot

    def tiep_nhan(self, dot, nguoi=None):
        ids = list(dot.ho_so.filter(trang_thai=TT.CHO_TIEP_NHAN).order_by("id").values_list("id", flat=True))
        so = hs_dv.goi_y_so(self.phong, len(ids))
        hs_dv.tiep_nhan_dot(dot, nguoi or self.luu_tru, self.phong, dict(zip(ids, so)))
        # quy trình 3 cấp: kiểm soát rồi lãnh đạo phê duyệt (người khác nhau)
        hs_dv.kiem_soat_dot(dot, self.kiem_soat if nguoi != self.kiem_soat else self.luu_tru, True)
        hs_dv.phe_duyet_dot(dot, self.lanh_dao, True)


class NopLuuTest(CoSo):
    def test_luong_day_du_qua_giao_dien(self):
        c = self.client
        c.force_login(self.lap_th)
        r = c.post(reverse("dot_nop_luu_them"), {"don_vi": self.th.pk, "can_cu": "Kế hoạch thu nộp 2026"})
        dot = DotNopLuu.objects.get()
        self.assertRedirects(r, reverse("dot_nop_luu_chi_tiet", args=[dot.pk]))
        du_lieu = {"loai_ho_so": self.loai_vv.pk, "ma": "TH-01", "tieu_de": "Báo cáo tổng kết thử",
                   "thoi_gian_bat_dau": "01/2025", "thoi_gian_ket_thuc": "15/12/2025", "hinh_thuc": "GIAY",
                   "so_to_trang": 30}
        self.assertEqual(c.post(reverse("dot_ho_so_them", args=[dot.pk]), du_lieu).status_code, 302)
        hs = HoSo.objects.get()
        self.assertEqual((hs.thoi_han_loai, hs.thoi_han_hien_thi, hs.nam_ket_thuc), ("VINH_VIEN", "Vĩnh viễn", 2025))
        # Phòng không ghi ký hiệu: ô mã không có trên form, giá trị gửi lên bị bỏ qua.
        self.assertEqual(hs.ma, "")
        self.assertNotContains(c.get(reverse("dot_ho_so_them", args=[dot.pk])), 'name="ma"')
        c.post(reverse("dot_gui", args=[dot.pk]))
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, "CHO_TIEP_NHAN")
        r = c.get(reverse("dot_in", args=[dot.pk, "m04"]))
        # Đúng 7 cột của mẫu M04 (QT 2719), không thêm cột mã hồ sơ.
        self.assertContains(r, "Tiêu đề hồ sơ/đơn vị bảo quản")
        self.assertContains(r, "<th>(7)</th>")
        self.assertNotContains(r, "<th>(8)</th>")
        self.assertNotContains(r, "Ký hiệu thông tin")
        self.assertContains(r, "<b>GIÁM ĐỐC</b>")
        self.assertNotContains(r, "LÃNH ĐẠO BỘ PHẬN<br>LƯU TRỮ HIỆN HÀNH")
        # Dòng tên đơn vị: chi nhánh, rồi tên phòng lập hồ sơ ở dòng dưới
        self.assertContains(r, '<b class="ten-dv">CHI NHÁNH THỬ</b><b class="ten-phong">PHÒNG TỔNG HỢP</b>')
        self.assertContains(r, "Viết bằng chữ: Một hồ sơ/đơn vị bảo quản.")  # điền sẵn, không để chấm
        r = c.get(reverse("dot_in", args=[dot.pk, "m05"]))
        self.assertContains(r, "Tổng số hồ sơ/đơn vị bảo quản: 1")
        self.assertContains(r, "Bằng chữ: Một</p>")
        self.assertContains(r, "<b>GIÁM ĐỐC</b>")
        self.assertNotContains(r, "LƯU TRỮ HIỆN HÀNH</b>")
        self.assertNotContains(r, "Công cụ tra cứu")
        # người lập không có quyền tiếp nhận
        self.assertEqual(c.get(reverse("dot_tiep_nhan", args=[dot.pk])).status_code, 403)

        c.force_login(self.luu_tru)
        r = c.get(reverse("dot_tiep_nhan", args=[dot.pk]))
        self.assertContains(r, f'name="shs_{hs.pk}" value="1"')
        self.assertContains(r, f'name="ma_{hs.pk}" value=""')
        tiep = {"phong": self.phong.pk, f"sql_{hs.pk}": "7", f"shs_{hs.pk}": "25"}
        # thiếu ký hiệu: không tiếp nhận
        r = c.post(reverse("dot_tiep_nhan", args=[dot.pk]), tiep)
        self.assertContains(r, "Ghi ký hiệu thông tin")
        hs.refresh_from_db()
        self.assertEqual(hs.trang_thai, TT.CHO_TIEP_NHAN)
        # trùng ký hiệu đã có trong đơn vị: không tiếp nhận
        HoSo.objects.create(don_vi=self.th, ma="TH-01", tieu_de="Hồ sơ khác", trang_thai=TT.DA_NOP_LUU)
        r = c.post(reverse("dot_tiep_nhan", args=[dot.pk]), {**tiep, f"ma_{hs.pk}": "th-01"})
        self.assertContains(r, "Ký hiệu đã có trong đơn vị")
        r = c.post(reverse("dot_tiep_nhan", args=[dot.pk]), {**tiep, f"ma_{hs.pk}": " TH-02 "})
        hs.refresh_from_db()
        dot.refresh_from_db()
        # đã nhập: số, ký hiệu giữ chỗ; hồ sơ chưa "đã nộp lưu" đến khi lãnh đạo phê duyệt
        self.assertEqual((hs.trang_thai, hs.so_quan_ly, hs.ho_so_so, hs.ma), (TT.CHO_TIEP_NHAN, 7, 25, "TH-02"))
        self.assertEqual(dot.trang_thai, "CHO_KIEM_SOAT")
        # người nhập không tự kiểm soát
        self.assertNotContains(c.get(reverse("dot_nop_luu_chi_tiet", args=[dot.pk])), "Việc của bạn")
        c.post(reverse("dot_kiem_soat", args=[dot.pk]), {"ket_qua": "dat"})
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, "CHO_KIEM_SOAT")
        # kiểm soát trả lại phải có lý do; trả lại thì cấp nhập nhập lại, số cũ hiện sẵn
        c.force_login(self.kiem_soat)
        c.post(reverse("dot_kiem_soat", args=[dot.pk]), {"ket_qua": "tra_lai"})
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, "CHO_KIEM_SOAT")
        c.post(reverse("dot_kiem_soat", args=[dot.pk]), {"ket_qua": "tra_lai", "ly_do": "Sai ký hiệu"})
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, "CHO_TIEP_NHAN")
        c.force_login(self.luu_tru)
        r = c.get(reverse("dot_tiep_nhan", args=[dot.pk]))
        self.assertContains(r, f'name="sql_{hs.pk}" value="7"')
        c.post(reverse("dot_tiep_nhan", args=[dot.pk]), {**tiep, f"ma_{hs.pk}": "TH-03"})
        c.force_login(self.kiem_soat)
        c.post(reverse("dot_kiem_soat", args=[dot.pk]), {"ket_qua": "dat"})
        # lãnh đạo: trả lại kiểm soát rồi kiểm soát lại, sau đó phê duyệt
        c.force_login(self.lanh_dao)
        c.post(reverse("dot_phe_duyet", args=[dot.pk]), {"ket_qua": "tra_lai", "ly_do": "Xem lại"})
        dot.refresh_from_db()
        self.assertEqual((dot.trang_thai, dot.nguoi_kiem_soat_id), ("CHO_KIEM_SOAT", None))
        c.force_login(self.kiem_soat)
        c.post(reverse("dot_kiem_soat", args=[dot.pk]), {"ket_qua": "dat"})
        c.force_login(self.lanh_dao)
        self.assertContains(c.get(reverse("dot_nop_luu_chi_tiet", args=[dot.pk])), "Việc của bạn: phê duyệt")
        c.post(reverse("dot_phe_duyet", args=[dot.pk]), {"ket_qua": "dat"})
        hs.refresh_from_db()
        dot.refresh_from_db()
        self.assertEqual((hs.trang_thai, hs.so_quan_ly, hs.ho_so_so, hs.ma), (TT.DA_NOP_LUU, 7, 25, "TH-03"))
        self.assertEqual((dot.trang_thai, dot.nguoi_duyet_id), ("DA_TIEP_NHAN", self.lanh_dao.pk))
        c.force_login(self.luu_tru)
        # sau tiếp nhận: in nhãn QR, bìa M01 có ký hiệu
        r = c.get(reverse("dot_nop_luu_chi_tiet", args=[dot.pk]))
        self.assertContains(r, "In nhãn QR từng hồ sơ, từng tập")
        self.assertContains(c.get(reverse("ho_so_chi_tiet", args=[hs.pk])), "In bìa M01")
        self.assertEqual(hs_dv.goi_y_so(self.phong, 1), [(8, 26)])

    def test_tra_lai_phai_co_ly_do(self):
        dot = self.dot_co_ho_so()
        hs_dv.gui_dot(dot, self.lap_th)
        with self.assertRaises(ValidationError):
            hs_dv.tra_lai_dot(dot, self.luu_tru, " ")
        hs_dv.tra_lai_dot(dot, self.luu_tru, "Thiếu mục lục văn bản")
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, "NHAP")
        self.assertFalse(dot.ho_so.exclude(trang_thai=TT.NHAP).exists())

    def test_nguoi_lap_khong_tu_tiep_nhan(self):
        dot = self.dot_co_ho_so(nguoi=self.luu_tru)
        hs_dv.gui_dot(dot, self.luu_tru)
        with self.assertRaises(ValidationError):
            self.tiep_nhan(dot, self.luu_tru)

    def test_chan_trung_so_trong_phong(self):
        d1 = self.dot_co_ho_so(1)
        hs_dv.gui_dot(d1, self.lap_th)
        self.tiep_nhan(d1)
        d2 = self.dot_co_ho_so(1, don_vi=self.kt, nguoi=self.lap_kt)
        hs_dv.gui_dot(d2, self.lap_kt)
        h = d2.ho_so.get()
        with self.assertRaisesMessage(ValidationError, "hồ sơ số 1"):
            hs_dv.tiep_nhan_dot(d2, self.luu_tru, self.phong, {h.pk: (99, 1)})
        hs_dv.tiep_nhan_dot(d2, self.luu_tru, self.phong, {h.pk: (99, 2)})

    def test_huy_nhap_giu_lai_dong(self):
        dot = self.dot_co_ho_so(1)
        h = dot.ho_so.get()
        self.client.force_login(self.lap_th)
        self.client.post(reverse("ho_so_huy_nhap", args=[h.pk]))
        h.refresh_from_db()
        self.assertEqual(h.trang_thai, TT.HUY_NHAP)
        self.assertEqual(dot.ho_so_hieu_luc().count(), 0)
        # mã đã hủy dùng lại được
        hs_dv.them_ho_so_vao_dot(HoSo(loai_ho_so=self.loai_5, ma="HS-0", tieu_de="Lại", thoi_gian_bat_dau="2025",
                                      thoi_gian_ket_thuc="2025", so_to_trang=1), dot, self.lap_th)

    def test_nhap_tep_m04(self):
        dot = DotNopLuu.objects.create(don_vi=self.th, nguoi_lap=self.lap_th)
        self.client.force_login(self.lap_th)
        tot = ("ma,ma_loai,tieu_de,thoi_gian_bat_dau,thoi_gian_ket_thuc,so_to\n"
               "A1,101,Hồ sơ A,01/2024,12/2024,5\nA2,102,Hồ sơ B,2024,2024,7\n")
        xau = tot + "A3,999,Hồ sơ C,2024,2024,7\n"
        r = self.client.post(reverse("dot_nhap_tep", args=[dot.pk]), {"tep": tep_csv(xau)})
        self.assertContains(r, "999")
        self.assertEqual(HoSo.objects.count(), 0)
        self.client.post(reverse("dot_nhap_tep", args=[dot.pk]), {"tep": tep_csv(tot)})
        self.assertEqual(dot.ho_so.count(), 2)
        # cột mã trong tệp của phòng bị bỏ qua: lưu trữ ghi ký hiệu khi tiếp nhận
        self.assertFalse(dot.ho_so.exclude(ma="").exists())
        self.assertEqual(dot.ho_so.get(tieu_de="Hồ sơ B").thoi_han_hien_thi, "5 năm")

    def test_pham_vi_xem_theo_don_vi(self):
        dot = self.dot_co_ho_so(1)
        h = dot.ho_so.get()
        self.client.force_login(self.lap_kt)
        self.assertEqual(self.client.get(reverse("ho_so_chi_tiet", args=[h.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("dot_nop_luu_chi_tiet", args=[dot.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("ho_so_ds")), "Hồ sơ thử 0")
        self.assertEqual(self.client.post(reverse("dot_gui", args=[dot.pk])).status_code, 404)
        self.client.force_login(self.lap_th)
        self.assertContains(self.client.get(reverse("ho_so_ds")), "Hồ sơ thử 0")
        # nhân viên cùng phòng, không có vai trò hồ sơ: vẫn xem được hồ sơ của phòng mình (xác nhận 02/12/2026)
        self.client.force_login(self.nsd)
        self.assertContains(self.client.get(reverse("ho_so_ds")), "Hồ sơ thử 0")

    def test_khong_xoa_duoc(self):
        dot = self.dot_co_ho_so(1)
        h = dot.ho_so.get()
        with self.assertRaises(ValidationError):
            h.delete()
        with self.assertRaises(ValidationError):
            dot.delete()
        with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as c:
            c.execute("DELETE FROM ho_so_hoso WHERE id = %s", [h.pk])
        with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as c:
            c.execute("DELETE FROM ho_so_phong")

    def test_ban_quet_chi_nhan_pdf(self):
        dot = self.dot_co_ho_so(1)
        self.client.force_login(self.lap_th)
        self.client.post(reverse("dot_ban_quet", args=[dot.pk]),
                         {"ban_quet": SimpleUploadedFile("a.pdf", b"khong phai pdf")})
        dot.refresh_from_db()
        self.assertFalse(dot.ban_quet)


class NhapKhoTest(CoSo):
    def setUp(self):
        self.kho = ViTri.objects.create(ma="K1", ten="Kho 1", loai="KHO", don_vi_quan_ly=self.th)
        self.ngan = ViTri.objects.create(ma="K1-N1", ten="Ngăn 1", loai="NGAN", vi_tri_cha=self.kho)
        self.hop = kho.tao_hop(Hop(ma="H-001", vi_tri=self.ngan, don_vi=self.th), self.ql_kho)
        dot = self.dot_co_ho_so(3)
        hs_dv.gui_dot(dot, self.lap_th)
        self.tiep_nhan(dot)

    def test_luong_nhap_kho(self):
        c = self.client
        c.force_login(self.luu_tru)
        c.post(reverse("nhap_kho_them"), {"nguoi_nhan": self.ql_kho.pk, "tinh_trang": "Tốt"})
        dot = DotNhapKho.objects.get()
        ids = list(HoSo.objects.values_list("id", flat=True))
        c.post(reverse("nhap_kho_chi_tiet", args=[dot.pk]), {"them": "1", "ho_so": [str(i) for i in ids]})
        self.assertEqual(dot.ho_so.count(), 3)
        self.assertContains(c.get(reverse("nhap_kho_in", args=[dot.pk, "m06"])), "Người quản lý kho lưu trữ")
        r = c.get(reverse("nhap_kho_in", args=[dot.pk, "m07"]))
        self.assertContains(r, "Hồ sơ thử 2")
        self.assertContains(r, "<th>(8)</th>")
        self.assertContains(r, "(PHỤ TRÁCH KHO)")
        self.assertContains(r, '<b class="ten-dv">CHI NHÁNH THỬ</b>')
        # cán bộ lưu trữ không xác nhận thay người quản lý kho
        self.assertEqual(c.get(reverse("nhap_kho_xac_nhan", args=[dot.pk])).status_code, 403)
        c.force_login(self.ql_kho)
        # thiếu hộp cho một hồ sơ thì không nhập
        c.post(reverse("nhap_kho_xac_nhan", args=[dot.pk]), {f"noi_{ids[0]}": self.hop.ma})
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, "NHAP")
        c.post(reverse("nhap_kho_xac_nhan", args=[dot.pk]), {f"noi_{i}": self.hop.ma for i in ids})
        dot.refresh_from_db()
        self.hop.refresh_from_db()
        self.assertEqual(dot.trang_thai, "DA_NHAP_KHO")
        self.assertEqual((self.hop.tu_ho_so, self.hop.den_ho_so), ("1", "3"))
        self.assertFalse(HoSo.objects.exclude(trang_thai=TT.TRONG_KHO).exists())
        r = c.get(reverse("so_m10"))
        self.assertContains(r, "Phòng Tổng hợp")
        self.assertContains(r, "LUUTRU")

    def test_doi_nguoi_nhan_dot_dang_lap(self):
        c = self.client
        c.force_login(self.luu_tru)
        c.post(reverse("nhap_kho_them"), {"nguoi_nhan": self.ql_kho.pk, "tinh_trang": "Tốt"})
        dot = DotNhapKho.objects.get()
        url = reverse("nhap_kho_doi_nguoi_nhan", args=[dot.pk])
        r = c.get(reverse("nhap_kho_chi_tiet", args=[dot.pk]))
        self.assertContains(r, "xác nhận nhập kho được đợt này")
        # người không có quyền nhập kho thì không được chọn
        c.post(url, {"nguoi_nhan": self.lap_th.pk})
        dot.refresh_from_db()
        self.assertEqual(dot.nguoi_nhan_id, self.ql_kho.pk)
        # đổi sang người quản lý kho khác: có hiệu lực và ghi nhật ký
        ql2 = self.tao("qlkho2", "QUAN_LY_KHO")
        c.post(url, {"nguoi_nhan": ql2.pk})
        dot.refresh_from_db()
        self.assertEqual(dot.nguoi_nhan_id, ql2.pk)
        self.assertTrue(NhatKyHeThong.objects.filter(mo_ta__contains="Đổi người nhận đợt nhập kho").exists())
        # người không có quyền tiếp nhận bị từ chối
        c.force_login(self.lap_th)
        self.assertEqual(c.post(url, {"nguoi_nhan": self.ql_kho.pk}).status_code, 403)

    def test_dot_nhap_kho_het_ho_so_thi_bien_khoi_danh_sach(self):
        d_trong = DotNhapKho.objects.create(nguoi_ban_giao=self.ql_kho, nguoi_nhan=self.ql_kho,
                                            trang_thai="DA_NHAP_KHO")
        d_moi = DotNhapKho.objects.create(nguoi_ban_giao=self.ql_kho, nguoi_nhan=self.ql_kho)  # đang lập, chưa có hồ sơ
        d_huy = DotNhapKho.objects.create(nguoi_ban_giao=self.ql_kho, nguoi_nhan=self.ql_kho, trang_thai="DA_NHAP_KHO")
        h = HoSo.objects.order_by("id").first()
        h.dot_nhap_kho = d_huy
        h.trang_thai = TT.HUY_NHAP
        h.save()
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("nhap_kho_ds"))
        self.assertNotContains(r, reverse("nhap_kho_chi_tiet", args=[d_trong.pk]))
        self.assertNotContains(r, reverse("nhap_kho_chi_tiet", args=[d_huy.pk]))
        self.assertContains(r, reverse("nhap_kho_chi_tiet", args=[d_moi.pk]))

    def test_kiem_nhiem(self):
        dot = DotNhapKho.objects.create(nguoi_ban_giao=self.ql_kho, nguoi_nhan=self.ql_kho)
        self.assertTrue(dot.kiem_nhiem)


@functools.cache
def tao_so_cu():
    """Tệp giả theo bố cục sổ quản lý hồ sơ của chi nhánh: 3 dòng tiêu đề, tiêu đề cột ở dòng 7, dòng 8 đánh số.

    Tạo một lần rồi dùng lại: openpyxl ghi thời điểm lưu vào tệp, nên hai lần tạo cách nhau qua mốc giây cho
    nội dung (SHA-256) khác nhau. Trước đây điều này làm ca "nhập lại cùng tệp bị chặn" thỉnh thoảng hỏng.
    """
    from openpyxl import Workbook

    wb = Workbook()
    tieu_de = ["STT", "Ngày tháng nhập", "Tài liệu\ncủa đơn vị ", "Hộp/cặp số", "Hồ sơ số/đơn vị bảo quản",
               "Tiêu đề hồ sơ/đơn vị bảo quản", "Ngày tháng BĐ - KT ", "Thời hạn", "Ngày công việc kết thúc",
               "Số tờ", "Giá số", "Ghi chú số tập"]
    ws = wb.active
    ws.title = "KT"
    ws["A3"] = "NGÂN HÀNG THỬ"
    ws.append([])
    for _ in range(3):
        ws.append([])
    ws.append(tieu_de)
    ws.append(list(range(1, 13)))
    d = datetime.datetime
    ws.append([1, d(2021, 9, 10), "Phòng KTNQ", None, None, "Chứng từ thử tháng 1/1996", "01/01 - 30/01/1996",
               "30 năm", "30/01/1996", 100, None, 3])
    ws.append([2, d(2021, 9, 10), "Phòng KTNQ", "5", None, "Sổ thử", "T1/2023-T12/2023", "15.năm", "31/12/2023",
               "72 tờ", "11", None])
    ws.append([3, "31/03//2022", "Phòng KTNQ", None, None, "Hồ sơ mâu thuẫn năm", "05/9 - 29/9/2023", "05 năm",
               "30/09/2020", "19,", None, "#VALUE!"])
    ws.append([4, d(2021, 9, 10), "Phòng KTNQ", None, None, "Báo cáo không ghi thời hạn", "11/9/2019 đến 14/5/2020",
               None, 43965, 5, None, None])
    ws.append([None, None, "HỒ SƠ NHÓM (dòng tiêu đề nhóm)", None, None, None, None, None, None, None, None, None])
    ws2 = wb.create_sheet("Tong hop")
    for _ in range(6):
        ws2.append([])
    ws2.append(tieu_de[:7] + [None] + tieu_de[7:])
    ws2.append([1, 2, 3, 4, 5, 6, 7, None, 8, 9, 10, 11, 12])
    # thời hạn ghi lệch sang ô thứ hai của cột 'Ngày tháng BĐ - KT'
    ws2.append([1, d(2024, 7, 27), "Tổng hợp", None, None, "Hồ sơ thử nghỉ hưu năm 1990", "1990-1990",
                "Vĩnh viễn", None, None, 24, 3, None])
    ws2.append([2, d(2024, 7, 27), "Đơn vị lạ", None, None, "Hồ sơ của đơn vị bỏ qua", d(2020, 1, 2),
                d(2020, 3, 19), "03 năm", d(2020, 3, 19), 10, None, None])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class SoCuDocTest(TestCase):
    def test_doc_moc_va_khoang(self):
        self.assertEqual(so_cu.doc_khoang("01/01 - 30/01/1996"), (("01/01/1996", 1996), ("30/01/1996", 1996)))
        self.assertEqual(so_cu.doc_khoang("T1/2023-T12/2023"), (("01/2023", 2023), ("12/2023", 2023)))
        self.assertEqual(so_cu.doc_khoang("11/9/2019 đến 14/5/2020")[1], ("14/05/2020", 2020))
        self.assertEqual(so_cu.doc_khoang("14/7/2017 – 1/9/2017")[0], ("14/07/2017", 2017))
        self.assertEqual(so_cu.doc_khoang("2012-2014"), (("2012", 2012), ("2014", 2014)))
        self.assertIsNone(so_cu.doc_khoang("2/29/2021"))
        self.assertIsNone(so_cu.doc_khoang("18/11/2016 – 10/1/0017")[1][1] == 2017 or None)

    def test_doc_thoi_han(self):
        for chu, mong in [("30 năm", (30, "30 năm")), ("05 năm", (5, "5 năm")), ("15.năm", (15, "15 năm")),
                          ("15 nãm", (15, "15 năm")), ("10 năm\xa0", (10, "10 năm")), ("'''03 năm", (3, "3 năm"))]:
            loai, so_nam, hien_thi = so_cu.doc_thoi_han(chu)
            self.assertEqual((so_nam, hien_thi), mong, chu)
        self.assertEqual(so_cu.doc_thoi_han("VĨnh viễn")[0], "VINH_VIEN")
        self.assertEqual(so_cu.doc_thoi_han("03Tìăm"), ("KHAC", None, "03Tìăm"))

    def test_doc_so_to(self):
        self.assertEqual(so_cu.doc_so_to(16940), (16940, False))
        self.assertEqual(so_cu.doc_so_to("72 tờ"), (72, False))
        self.assertEqual(so_cu.doc_so_to("19,"), (19, True))
        self.assertEqual(so_cu.doc_so_to("04 tờ + 01 quyển"), (None, False))
        self.assertEqual(so_cu.doc_so_to(30566.682), (None, False))

    def test_doc_tep_va_chuyen_dong(self):
        trang = so_cu.doc_so_cu(io.BytesIO(tao_so_cu()))
        self.assertEqual(list(trang), ["KT", "Tong hop"])
        kt = trang["KT"]
        self.assertEqual(len(kt["dong"]), 4)
        self.assertEqual(kt["bo_qua"], 1)
        kq = [so_cu.chuyen_dong(d) for d in kt["dong"]]
        h, rs, _ = kq[0]
        self.assertEqual((h["thoi_gian_bat_dau"], h["thoi_gian_ket_thuc"], h["nam_ket_thuc"]),
                         ("01/01/1996", "30/01/1996", 1996))
        self.assertEqual((h["thoi_han_so_nam"], h["so_to_trang"], h["ghi_chu"]), (30, 100, "3"))
        self.assertEqual(rs, [])
        h, rs, _ = kq[1]
        self.assertEqual((h["thoi_han_hien_thi"], h["so_to_trang"], h["so_cu_vi_tri"]),
                         ("15 năm", 72, "Hộp/cặp: 5; Giá: 11"))
        h, rs, _ = kq[2]
        self.assertIsNone(h["nam_ket_thuc"])  # hai cột năm mâu thuẫn: không tự chọn
        self.assertEqual(h["thoi_gian_ket_thuc"], "")
        self.assertEqual(len(rs), 4)  # lỗi công thức, mâu thuẫn năm, số tờ "19,", ngày nhập
        h, rs, _ = kq[3]
        self.assertEqual(h["thoi_han_hien_thi"], "")
        self.assertEqual(h["so_cu_ngay_ket_thuc"], "43965 (= 14/05/2020)")
        self.assertEqual(h["nam_ket_thuc"], 2020)
        self.assertIn("Sổ cũ không ghi thời hạn bảo quản.", rs)
        h, rs, gn = so_cu.chuyen_dong(trang["Tong hop"]["dong"][0])
        self.assertEqual((h["thoi_han_loai"], h["so_cu_thoi_gian"], rs), ("VINH_VIEN", "1990-1990", []))
        self.assertEqual(len(gn), 1)
        h, rs, _ = so_cu.chuyen_dong(trang["Tong hop"]["dong"][1])
        self.assertEqual((h["so_cu_thoi_gian"], h["thoi_gian_bat_dau"], h["thoi_han_so_nam"]),
                         ("02/01/2020 - 19/03/2020", "02/01/2020", 3))

    def test_tep_khong_phai_so(self):
        with self.assertRaises(ValidationError):
            so_cu.doc_so_cu(io.BytesIO(b"abc"))


class SoCuNhapTest(CoSo):
    def tai_len(self):
        return self.client.post(reverse("du_lieu_cu"), {"tep": SimpleUploadedFile("so_thu.xlsx", tao_so_cu())})

    def test_nhap_qua_giao_dien(self):
        self.client.force_login(self.luu_tru)
        self.assertRedirects(self.tai_len(), reverse("du_lieu_cu"))
        tep_tam = Path(settings.MEDIA_ROOT) / "nhap_tam" / self.client.session["so_cu"]["tep_tam"]
        self.assertTrue(tep_tam.exists())
        r = self.client.get(reverse("du_lieu_cu"))
        self.assertContains(r, "Phòng KTNQ")
        dong = {ten: (i, chon) for i, ten, _, chon in r.context["dong_dv"]}
        self.assertEqual(dong["Phòng KTNQ"][1], str(self.kt.pk))  # gợi ý theo mã đơn vị
        self.assertEqual(dong["Tổng hợp"][1], str(self.th.pk))  # gợi ý theo tên đơn vị
        self.assertEqual(dong["Đơn vị lạ"][1], "")
        du_lieu = {"nhap": "1", "trang_KT": "1", "trang_Tong hop": "1",
                   f"dv_{dong['Phòng KTNQ'][0]}": self.kt.pk, f"dv_{dong['Tổng hợp'][0]}": self.th.pk}
        r = self.client.post(reverse("du_lieu_cu"), du_lieu)
        self.assertContains(r, "Đơn vị lạ")  # chưa chọn: không nhập gì
        self.assertEqual(HoSo.objects.count(), 0)
        du_lieu[f"dv_{dong['Đơn vị lạ'][0]}"] = "bo_qua"
        r = self.client.post(reverse("du_lieu_cu"), du_lieu)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(HoSo.objects.count(), 5)
        self.assertFalse(tep_tam.exists())
        self.assertNotIn("so_cu", self.client.session)
        self.assertEqual(HoSo.objects.filter(don_vi=self.kt).count(), 4)
        self.assertEqual(HoSo.objects.exclude(can_ra_soat="").count(), 2)
        self.assertFalse(HoSo.objects.exclude(trang_thai=TT.DA_NOP_LUU).exists())
        h = HoSo.objects.get(tieu_de="Hồ sơ mâu thuẫn năm")
        self.assertIsNone(h.nam_ket_thuc)
        self.assertEqual(h.so_cu_nguon, "so_thu.xlsx · KT · dòng 12 · STT 3")
        log = NhatKyHeThong.objects.get(hanh_dong="NHAP_DU_LIEU", du_lieu_sau__has_key="sha256")
        self.assertEqual(log.du_lieu_sau["so_ho_so"], 5)
        self.assertEqual(log.du_lieu_sau["anh_xa_don_vi"]["Đơn vị lạ"], None)
        # nhập lại cùng tệp bị chặn
        self.tai_len()
        self.assertNotIn("so_cu", self.client.session)
        self.assertEqual(HoSo.objects.count(), 5)
        # lọc cần rà soát
        self.assertContains(self.client.get(reverse("ho_so_ds") + "?ra_soat=1"), "Hồ sơ mâu thuẫn năm")

    def test_chon_muc_cho_ca_trang_tinh(self):
        """Mục chọn cho cả trang chỉ áp cho dòng thiếu thời hạn; dòng đã có thời hạn đọc được giữ nguyên."""
        self.client.force_login(self.luu_tru)
        self.tai_len()
        r = self.client.get(reverse("du_lieu_cu"))
        self.assertContains(r, "Thời hạn cho dòng thiếu thời hạn")
        du_lieu = {"nhap": "1", "trang_KT": "1", "muc_KT": str(self.loai_5.pk)}
        for i, ten, _, chon in r.context["dong_dv"]:
            du_lieu[f"dv_{i}"] = chon or "bo_qua"
        self.client.post(reverse("du_lieu_cu"), du_lieu)
        gan = HoSo.objects.get(tieu_de="Báo cáo không ghi thời hạn")  # sổ cũ để trống thời hạn
        self.assertEqual((gan.loai_ho_so_id, gan.thoi_han_loai, gan.thoi_han_so_nam), (self.loai_5.pk, "SO_NAM", 5))
        self.assertIn("chưa đối chiếu bìa", gan.can_ra_soat)  # vẫn cần rà soát
        self.assertIsNone(gan.nam_het_han)  # chưa vào danh sách hết hạn tự động
        self.assertIn(self.loai_5.ma, gan.thoi_han_can_cu)
        giu = HoSo.objects.get(tieu_de="Chứng từ thử tháng 1/1996")  # sổ cũ ghi 30 năm
        self.assertEqual((giu.loai_ho_so_id, giu.thoi_han_so_nam), (None, 30))

    def test_khong_chon_muc_thi_giu_nhu_cu(self):
        self.client.force_login(self.luu_tru)
        self.tai_len()
        r = self.client.get(reverse("du_lieu_cu"))
        du_lieu = {"nhap": "1", "trang_KT": "1", "muc_KT": ""}
        for i, ten, _, chon in r.context["dong_dv"]:
            du_lieu[f"dv_{i}"] = chon or "bo_qua"
        self.client.post(reverse("du_lieu_cu"), du_lieu)
        h = HoSo.objects.get(tieu_de="Báo cáo không ghi thời hạn")
        self.assertEqual((h.loai_ho_so_id, h.thoi_han_loai), (None, "KHAC"))

    def test_ra_soat_sua_thoi_han(self):
        self.client.force_login(self.luu_tru)
        self.tai_len()
        r = self.client.get(reverse("du_lieu_cu"))
        du_lieu = {"nhap": "1", "trang_KT": "1"}
        for i, ten, _, chon in r.context["dong_dv"]:
            du_lieu[f"dv_{i}"] = chon or "bo_qua"
        self.client.post(reverse("du_lieu_cu"), du_lieu)
        h = HoSo.objects.get(tieu_de="Báo cáo không ghi thời hạn")
        r = self.client.post(reverse("ho_so_sua", args=[h.pk]), {
            "ma": "", "tieu_de": h.tieu_de, "thoi_gian_bat_dau": "11/09/2019", "thoi_gian_ket_thuc": "14/05/2020",
            "hinh_thuc": "GIAY", "so_to_trang": 5, "thoi_han_cu": "10 năm", "can_ra_soat": ""})
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["form"].errors)
        h.refresh_from_db()
        self.assertEqual((h.thoi_han_loai, h.thoi_han_so_nam, h.can_ra_soat), ("SO_NAM", 10, ""))

    def test_huy_xoa_tep_tam_va_quyen(self):
        self.client.force_login(self.lap_th)
        self.assertEqual(self.client.get(reverse("du_lieu_cu")).status_code, 403)
        self.client.force_login(self.luu_tru)
        self.tai_len()
        tep_tam = Path(settings.MEDIA_ROOT) / "nhap_tam" / self.client.session["so_cu"]["tep_tam"]
        self.client.get(reverse("du_lieu_cu") + "?huy=1")
        self.assertFalse(tep_tam.exists())


class NhanQRDotNopLuu(CoSo):
    def test_phong_in_nhan_qr_tung_ho_so_tung_tap(self):
        dot = self.dot_co_ho_so(2)
        self.client.force_login(self.lap_th)
        r = self.client.get(reverse("dot_nop_luu_chi_tiet", args=[dot.pk]))
        # chưa tiếp nhận: chưa có nút in nhãn (ký hiệu do lưu trữ ghi khi tiếp nhận)
        self.assertNotContains(r, "In nhãn QR từng hồ sơ, từng tập")
        hs_dv.gui_dot(dot, self.lap_th)
        self.tiep_nhan(dot)
        r = self.client.get(reverse("dot_nop_luu_chi_tiet", args=[dot.pk]))
        self.assertContains(r, "In nhãn QR từng hồ sơ, từng tập")
        ids = list(dot.ho_so.values_list("pk", flat=True))
        r = self.client.get(reverse("ho_so_nhan_qr"), {"id": ids})
        self.assertEqual(sorted(n["hs"].pk for n in r.context["nhan"]), sorted(ids))
        # phòng khác không in được hồ sơ ngoài phạm vi
        self.client.force_login(self.lap_kt)
        r = self.client.get(reverse("ho_so_nhan_qr"), {"id": ids})
        self.assertEqual(r.context["nhan"], [])


class QuyTrinh3CapTest(CoSo):
    """Lưu trữ nhập → kiểm soát → lãnh đạo phê duyệt, lần lượt (người dùng 06/12/2026)."""

    def gui(self, n=2):
        dot = self.dot_co_ho_so(n)
        hs_dv.gui_dot(dot, self.lap_th)
        return dot

    def nhap(self, dot):
        ids = list(dot.ho_so.filter(trang_thai=TT.CHO_TIEP_NHAN).order_by("id").values_list("id", flat=True))
        hs_dv.tiep_nhan_dot(dot, self.luu_tru, self.phong, dict(zip(ids, hs_dv.goi_y_so(self.phong, len(ids)))))

    def test_khong_tu_kiem_soat_tu_duyet(self):
        dot = self.gui()
        self.nhap(dot)
        with self.assertRaises(ValidationError):
            hs_dv.kiem_soat_dot(dot, self.luu_tru, True)
        with self.assertRaises(ValidationError):  # chưa qua kiểm soát thì chưa duyệt
            hs_dv.phe_duyet_dot(dot, self.lanh_dao, True)
        hs_dv.kiem_soat_dot(dot, self.kiem_soat, True)
        with self.assertRaises(ValidationError):
            hs_dv.phe_duyet_dot(dot, self.kiem_soat, True)
        # chưa phê duyệt: chưa nhập kho được
        self.assertFalse(HoSo.objects.filter(dot_nop_luu=dot, trang_thai=TT.DA_NOP_LUU).exists())
        hs_dv.phe_duyet_dot(dot, self.lanh_dao, True)
        self.assertEqual(HoSo.objects.filter(dot_nop_luu=dot, trang_thai=TT.DA_NOP_LUU).count(), 2)

    def test_cap_dang_giu_huy_ho_so_kem_ly_do(self):
        from apps.nhat_ky.models import NhatKyHeThong

        dot = self.gui()
        self.nhap(dot)
        h = dot.ho_so.order_by("id").first()
        self.client.force_login(self.lanh_dao)  # không phải bước của lãnh đạo
        self.client.post(reverse("dot_huy_ho_so", args=[dot.pk, h.pk]), {"ly_do": "Nhầm"})
        h.refresh_from_db()
        self.assertEqual(h.trang_thai, TT.CHO_TIEP_NHAN)
        self.client.force_login(self.kiem_soat)
        self.client.post(reverse("dot_huy_ho_so", args=[dot.pk, h.pk]), {"ly_do": ""})
        h.refresh_from_db()
        self.assertEqual(h.trang_thai, TT.CHO_TIEP_NHAN)
        self.client.post(reverse("dot_huy_ho_so", args=[dot.pk, h.pk]), {"ly_do": "Hồ sơ trùng"})
        h.refresh_from_db()
        self.assertEqual((h.trang_thai, h.phong_id, h.ho_so_so), (TT.HUY_NHAP, None, None))
        self.assertTrue(NhatKyHeThong.objects.filter(mo_ta__contains="Hồ sơ trùng").exists())
        hs_dv.kiem_soat_dot(dot, self.kiem_soat, True)
        hs_dv.phe_duyet_dot(dot, self.lanh_dao, True)
        # đã phê duyệt: không hủy được nữa
        h2 = dot.ho_so.get(trang_thai=TT.DA_NOP_LUU)
        with self.assertRaises(ValidationError):
            hs_dv.huy_ho_so_trong_dot(h2, self.lanh_dao, "Thử")

    def test_dot_het_ho_so_thi_bien_khoi_danh_sach_va_khong_con_404(self):
        dot = self.gui()
        self.nhap(dot)
        self.client.force_login(self.kiem_soat)
        ds = list(dot.ho_so.order_by("id"))
        for h in ds[:-1]:
            self.client.post(reverse("dot_huy_ho_so", args=[dot.pk, h.pk]), {"ly_do": "Nhầm"})
        self.assertContains(self.client.get(reverse("dot_nop_luu_ds")), f"/ho-so/nop-luu/{dot.pk}/")
        r = self.client.post(reverse("dot_huy_ho_so", args=[dot.pk, ds[-1].pk]), {"ly_do": "Nhầm"}, follow=True)
        self.assertEqual(r.redirect_chain[-1][0], reverse("dot_nop_luu_ds"))
        self.assertNotContains(r, f"/ho-so/nop-luu/{dot.pk}/")
        self.assertContains(r, "không còn hồ sơ nào")
        # hồ sơ đã hủy: trang chi tiết không còn, nhưng không báo 404
        r = self.client.get(reverse("ho_so_chi_tiet", args=[ds[0].pk]), follow=True)
        self.assertEqual(r.redirect_chain[-1][0], reverse("ho_so_ds"))
        self.assertEqual(r.status_code, 200)

    def test_xoa_dot_trong_dang_lap(self):
        # đợt có hồ sơ đang xử lý: không xóa
        dot = self.dot_co_ho_so(1)
        self.client.force_login(self.lap_th)
        self.client.post(reverse("dot_xoa", args=[dot.pk]))
        self.assertEqual(DotNopLuu.objects.get(pk=dot.pk).trang_thai, DotNopLuu.TrangThai.NHAP)
        # hủy hết hồ sơ trong đợt: đợt trống, xóa được; hồ sơ đã hủy vẫn còn (giữ vết)
        h = dot.ho_so.get()
        h.trang_thai = TT.HUY_NHAP
        h.save()
        self.assertContains(self.client.get(reverse("dot_nop_luu_ds")), reverse("dot_xoa", args=[dot.pk]))
        r = self.client.post(reverse("dot_xoa", args=[dot.pk]), follow=True)
        self.assertContains(r, "Đã xóa đợt")
        self.assertEqual(DotNopLuu.objects.get(pk=dot.pk).trang_thai, DotNopLuu.TrangThai.DA_XOA)
        self.assertNotContains(self.client.get(reverse("dot_nop_luu_ds")), reverse("dot_nop_luu_chi_tiet", args=[dot.pk]))
        self.assertEqual(self.client.get(reverse("dot_nop_luu_chi_tiet", args=[dot.pk])).status_code, 404)
        h.refresh_from_db()
        self.assertEqual(h.trang_thai, TT.HUY_NHAP)  # hồ sơ đã hủy vẫn giữ vết
        # đợt đã gửi: không xóa, người ngoài đơn vị cũng không xóa được
        dot2 = self.gui(1)
        r = self.client.post(reverse("dot_xoa", args=[dot2.pk]))
        self.assertEqual(DotNopLuu.objects.get(pk=dot2.pk).trang_thai, DotNopLuu.TrangThai.CHO_TIEP_NHAN)
        with self.assertRaises(ValidationError):
            hs_dv.xoa_dot_trong(dot2, self.lap_th)

    def test_phong_theo_don_vi_va_tao_phong(self):
        Phong.objects.all().update(con_su_dung=False)
        dot = self.gui(1)
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("dot_tiep_nhan", args=[dot.pk]))
        self.assertContains(r, "Chưa có phông cho Chi nhánh thử")
        url = reverse("dot_tiep_nhan", args=[dot.pk])
        r = self.client.post(reverse("phong_ds"), {"so": "02", "ten": "Chi nhánh thử", "don_vi": self.cn.pk,
                                                   "con_su_dung": "on", "tiep": url})
        self.assertRedirects(r, url)
        r = self.client.get(url)
        self.assertContains(r, "phông của Chi nhánh thử")
        self.assertContains(r, "Cách ghi ký hiệu thông tin")


class GanThoiHanTheoNhomTest(CoSo):
    """Trang Hồ sơ hết thời hạn: gom hồ sơ thiếu thời hạn theo nhóm và chuyển sang sửa theo lô."""

    def tao_nhom(self):
        ds = []
        for i in range(1, 4):
            h = HoSo(don_vi=self.kt, ma=f"VH-KTNQ-NK-2016-000{i}", tieu_de=f"Chứng từ nhà khách {i}",
                     thoi_gian_bat_dau="01/2016", thoi_gian_ket_thuc="01/2016", thoi_han_loai="KHAC",
                     thoi_han_hien_thi="", can_ra_soat="Sổ cũ không ghi thời hạn bảo quản.",
                     nguon=HoSo.Nguon.DU_LIEU_CU, trang_thai=TT.DA_NOP_LUU)
            h.nam_ket_thuc = 2016
            h.tinh_tim_kiem()
            h.save()
            ds.append(h)
        return ds

    def test_gom_nhom_va_gan_muc(self):
        ds = self.tao_nhom()
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("het_han") + "?nhom=khac")
        self.assertEqual([(g["loai"], g["so"]) for g in r.context["nhom_ds"]], [("VH-KTNQ-NK", 3)])
        self.assertContains(r, "Gán mục danh mục")
        ids = sorted(h.pk for h in ds)
        self.assertEqual(r.context["nhom_ds"][0]["ids"], ids)
        ve = reverse("het_han") + "?nhom=khac"
        # vào trang sửa theo lô bằng POST: chưa báo lỗi trường trống
        r = self.client.post(reverse("ho_so_thoi_han_lo"), {"id": ids, "ve": ve})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["so_duoc"], 3)
        self.assertFalse(r.context["form"].errors)
        self.assertEqual(r.context["quay_lai"], ve)
        du_lieu = {"id": ids, "ve": ve, "cach": "DANH_MUC", "loai_ho_so": self.loai_5.pk,
                   "can_cu": "Mục 102 danh mục, theo bìa hồ sơ", "xong_ra_soat": "1", "xem_truoc": "1"}
        r = self.client.post(reverse("ho_so_thoi_han_lo"), du_lieu)
        self.assertContains(r, "Xem trước")
        du_lieu.update(ap_dung="1", so_xac_nhan="3")
        self.assertRedirects(self.client.post(reverse("ho_so_thoi_han_lo"), du_lieu), ve,
                             fetch_redirect_response=False)
        for h in ds:
            h.refresh_from_db()
            self.assertEqual((h.loai_ho_so_id, h.thoi_han_so_nam, h.can_ra_soat), (self.loai_5.pk, 5, ""))

    def test_khong_chuyen_huong_ra_ngoai(self):
        ds = self.tao_nhom()
        self.client.force_login(self.luu_tru)
        r = self.client.post(reverse("ho_so_thoi_han_lo"), {"id": [h.pk for h in ds], "ve": "https://xau.example/"})
        self.assertNotIn("xau.example", r.context["quay_lai"])


class DeXuatXoaTest(CoSo):
    """Hồ sơ đã duyệt hoặc đã vào kho chỉ xóa theo đề xuất của cán bộ lưu trữ, lãnh đạo duyệt."""

    def setUp(self):
        self.vitri = ViTri.objects.create(ma="K1", ten="Kho 1", loai="KHO", don_vi_quan_ly=self.th)
        self.ngan = ViTri.objects.create(ma="K1-N1", ten="Ngăn 1", loai="NGAN", vi_tri_cha=self.vitri)
        self.hop = kho.tao_hop(Hop(ma="H-001", vi_tri=self.ngan, don_vi=self.th), self.ql_kho)
        dot = self.dot_co_ho_so(2)
        hs_dv.gui_dot(dot, self.lap_th)
        self.tiep_nhan(dot)
        self.ds = list(HoSo.objects.order_by("id"))
        self.lanh_dao2 = self.tao("lanhdao2", "LANH_DAO_LUU_TRU")

    def test_de_xuat_roi_duyet_xoa_hs_da_duyet(self):
        hs = self.ds[0]
        self.assertEqual(hs.trang_thai, TT.DA_NOP_LUU)
        self.client.force_login(self.luu_tru)
        self.assertContains(self.client.get(reverse("ho_so_chi_tiet", args=[hs.pk])), "Đề xuất xóa hồ sơ này")
        # không ghi lý do thì không gửi được
        self.client.post(reverse("ho_so_de_xuat_xoa", args=[hs.pk]), {"ly_do": " "})
        self.assertFalse(hs.de_xuat_xoa.exists())
        self.client.post(reverse("ho_so_de_xuat_xoa", args=[hs.pk]), {"ly_do": "Nhập nhầm hồ sơ"})
        dx = hs.de_xuat_xoa.get()
        hs.refresh_from_db()
        self.assertEqual((dx.trang_thai, hs.trang_thai), ("CHO_DUYET", TT.DA_NOP_LUU))  # chưa xóa
        # đề xuất lần hai khi đang chờ: không tạo thêm
        self.client.post(reverse("ho_so_de_xuat_xoa", args=[hs.pk]), {"ly_do": "Lại"})
        self.assertEqual(hs.de_xuat_xoa.count(), 1)
        # người đề xuất không tự duyệt; cán bộ lưu trữ không có quyền duyệt
        self.client.post(reverse("de_xuat_xoa_xu_ly", args=[dx.pk]), {"hanh_dong": "duyet"})
        self.assertEqual(self.client.get(reverse("de_xuat_xoa_ds")).status_code, 200)
        dx.refresh_from_db()
        self.assertEqual(dx.trang_thai, "CHO_DUYET")
        # lãnh đạo duyệt
        self.client.force_login(self.lanh_dao)
        self.assertContains(self.client.get(reverse("de_xuat_xoa_ds")), "Nhập nhầm hồ sơ")
        self.client.post(reverse("de_xuat_xoa_xu_ly", args=[dx.pk]), {"hanh_dong": "duyet"})
        dx.refresh_from_db()
        hs.refresh_from_db()
        self.assertEqual((dx.trang_thai, hs.trang_thai, dx.nguoi_duyet_id), ("DA_DUYET", TT.HUY_NHAP, self.lanh_dao.pk))
        self.assertEqual(hs.so_quan_ly is not None, True)  # giữ số để đối chiếu
        self.assertNotIn(hs, [h for h in ho_so_trong_pham_vi_test(self.lanh_dao)])

    def test_nguoi_de_xuat_khong_tu_duyet(self):
        hs = self.ds[0]
        u = self.tao("ldkiem", "LANH_DAO_LUU_TRU")
        from apps.tai_khoan.models import PhanCong, VaiTro

        PhanCong.objects.create(nguoi_dung=u, vai_tro=VaiTro.objects.get(ma="CAN_BO_LUU_TRU"))
        dx = hs_dv.de_xuat_xoa(hs, u, "Sai")
        with self.assertRaises(ValidationError):
            hs_dv.xu_ly_de_xuat_xoa(dx, u, "duyet")
        hs_dv.xu_ly_de_xuat_xoa(dx, self.lanh_dao2, "duyet")
        hs.refresh_from_db()
        self.assertEqual(hs.trang_thai, TT.HUY_NHAP)

    def test_khong_duyet_giu_nguyen_va_phai_co_ly_do(self):
        hs = self.ds[0]
        dx = hs_dv.de_xuat_xoa(hs, self.luu_tru, "Sai")
        with self.assertRaises(ValidationError):
            hs_dv.xu_ly_de_xuat_xoa(dx, self.lanh_dao, "tu_choi", "")
        hs_dv.xu_ly_de_xuat_xoa(dx, self.lanh_dao, "tu_choi", "Hồ sơ đúng")
        hs.refresh_from_db()
        dx.refresh_from_db()
        self.assertEqual((hs.trang_thai, dx.trang_thai, dx.ly_do_tu_choi), (TT.DA_NOP_LUU, "TU_CHOI", "Hồ sơ đúng"))
        hs_dv.de_xuat_xoa(hs, self.luu_tru, "Đề xuất lại")  # được đề xuất lại sau khi bị từ chối

    def test_hs_trong_kho_duoc_go_khoi_hop(self):
        hs = self.ds[0]
        HoSo.objects.filter(pk=hs.pk).update(trang_thai=TT.TRONG_KHO, hop=self.hop)
        hs.refresh_from_db()
        dx = hs_dv.de_xuat_xoa(hs, self.luu_tru, "Nhập nhầm")
        hs_dv.xu_ly_de_xuat_xoa(dx, self.lanh_dao, "duyet")
        hs.refresh_from_db()
        dx.refresh_from_db()
        self.assertEqual((hs.trang_thai, hs.hop_id), (TT.HUY_NHAP, None))
        self.assertIn("H-001", dx.noi_dat_cu)

    def test_khong_de_xuat_khi_dang_dung_hoac_chua_duyet_hoac_khong_quyen(self):
        from apps.khai_thac.models import PhieuYeuCau

        hs = self.ds[0]
        # không có quyền
        with self.assertRaises(ValidationError):
            hs_dv.de_xuat_xoa(hs, self.lap_th, "Sai")
        # hồ sơ chưa duyệt: dùng cách hủy ở bước đang xử lý
        moi = HoSo.objects.create(don_vi=self.th, ma="X-1", tieu_de="Mới", loai_ho_so=self.loai_vv,
                                  trang_thai=TT.CHO_TIEP_NHAN, thoi_han_loai="VINH_VIEN", thoi_han_hien_thi="Vĩnh viễn")
        self.assertIsNotNone(hs_dv.ly_do_khong_de_xuat_xoa(moi))
        # đang có phiếu khai thác chưa xong
        p = PhieuYeuCau.objects.create(ho_ten="A", so_luong=1, nguoi_lap=self.lap_th, trang_thai=PhieuYeuCau.TrangThai.DANG_SU_DUNG,
                                       hinh_thuc="TAI_CHO")
        p.ho_so.add(hs)
        self.assertIn("phiếu khai thác", hs_dv.ly_do_khong_de_xuat_xoa(hs))
        # đã duyệt xóa thì không còn đề xuất được nữa
        PhieuYeuCau.objects.filter(pk=p.pk).update(trang_thai=PhieuYeuCau.TrangThai.HOAN_TAT)
        dx = hs_dv.de_xuat_xoa(hs, self.luu_tru, "Sai")
        hs_dv.xu_ly_de_xuat_xoa(dx, self.lanh_dao, "duyet")
        hs.refresh_from_db()
        self.assertIsNotNone(hs_dv.ly_do_khong_de_xuat_xoa(hs))

    def test_nguoi_dung_thuong_khong_vao_duoc(self):
        self.client.force_login(self.nsd)
        self.assertEqual(self.client.get(reverse("de_xuat_xoa_ds")).status_code, 403)
        self.client.force_login(self.lap_th)
        self.assertEqual(self.client.post(reverse("ho_so_de_xuat_xoa", args=[self.ds[0].pk]),
                                          {"ly_do": "x"}).status_code, 403)


def ho_so_trong_pham_vi_test(user):
    from apps.ho_so.views import ho_so_trong_pham_vi

    return ho_so_trong_pham_vi(user)
