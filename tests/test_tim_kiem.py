"""Tìm hồ sơ qua mục lục văn bản (M02), theo ngày, theo cụm từ; trang không đăng nhập chỉ tìm mã + tiêu đề.

Yêu cầu 11/12/2026: tra thông tin khách hàng qua tiêu đề hồ sơ và mục lục văn bản. Dữ liệu thử tự đặt, tên khách
hàng là tên bịa.
"""
import datetime

from django.urls import reverse

from apps.ho_so import tim_kiem
from apps.ho_so.models import HoSo, VanBanHoSo, khoang_ngay_tim

from .test_cong_khai import NOI_BO
from .test_khai_thac import KhaiThacCoSo


class TachTuKhoaTest(KhaiThacCoSo):
    def test_tach(self):
        self.assertEqual(tim_kiem.tach_tu_khoa('Hợp đồng "Việt  Anh"'),
                         [("hop", None), ("dong", None), ("viet anh", None)])
        d = datetime.date(2012, 3, 5)
        self.assertEqual(tim_kiem.tach_tu_khoa("5-3-2012"), [("05/03/2012", (d, d))])
        self.assertEqual(tim_kiem.tach_tu_khoa("3/2012")[0][1], (datetime.date(2012, 3, 1), datetime.date(2012, 3, 31)))
        self.assertIsNone(tim_kiem.tach_tu_khoa("31/02/2012")[0][1])  # ngày không có thật: tìm như chữ
        self.assertEqual(tim_kiem.tach_tu_khoa('""'), [])

    def test_khoang_ngay(self):
        self.assertEqual(khoang_ngay_tim("01/2025", "12/2025"), (datetime.date(2025, 1, 1), datetime.date(2025, 12, 31)))
        self.assertEqual(khoang_ngay_tim("", "15/03/2012"), (datetime.date(2012, 3, 15), datetime.date(2012, 3, 15)))
        self.assertEqual(khoang_ngay_tim("", ""), (None, None))
        self.assertEqual(khoang_ngay_tim("2010", "2008"), (datetime.date(2008, 1, 1), datetime.date(2010, 12, 31)))


class TimKiemTest(KhaiThacCoSo):
    def setUp(self):
        super().setUp()
        self.ct = HoSo.objects.create(don_vi=self.kt, ma="KTNQ-CTKT-2012-0050", tieu_de="Chứng từ kế toán ngày 15/03/2012",
                                      thoi_gian_bat_dau="15/03/2012", thoi_gian_ket_thuc="15/03/2012",
                                      trang_thai=HoSo.TrangThai.TRONG_KHO, hop=self.hop, thoi_han_hien_thi="20 năm")
        self.td = HoSo.objects.create(don_vi=self.kt, ma="KTNQ-HSTD-2012-0001", tieu_de="Hồ sơ tín dụng năm 2012",
                                      thoi_gian_bat_dau="01/02/2012", thoi_gian_ket_thuc="20/04/2012",
                                      trang_thai=HoSo.TrangThai.TRONG_KHO, hop=self.hop, ghi_chu="Ghi chú nội bộ Bích Ngọc")
        VanBanHoSo.objects.create(ho_so=self.td, stt=1, so_ky_hieu="123/HĐTD", ngay=datetime.date(2012, 2, 10),
                                  trich_yeu="Hợp đồng tín dụng Công ty Việt Anh Thử", tac_gia="Giám đốc Trần Thử",
                                  to_so="7")
        VanBanHoSo.objects.create(ho_so=self.td, stt=2, trich_yeu="Biên bản định giá tài sản",
                                  ngay=datetime.date(2012, 3, 1))
        self.client.force_login(self.luu_tru)

    def tim(self, q, **kw):
        return self.client.get(reverse("ho_so_ds"), {"q": q, **kw})

    def ma_ket_qua(self, r):
        return [h.ma for h in r.context["trang"]]

    def test_tim_trong_muc_luc_van_ban_va_hien_dong_khop(self):
        r = self.tim("viet anh")
        self.assertEqual(self.ma_ket_qua(r), ["KTNQ-HSTD-2012-0001"])
        self.assertContains(r, "123/HĐTD")
        self.assertContains(r, "Hợp đồng tín dụng Công ty Việt Anh Thử")
        self.assertNotContains(r, "Biên bản định giá tài sản")  # chỉ hiện văn bản khớp
        self.assertEqual(self.ma_ket_qua(self.tim("123/hđtd")), ["KTNQ-HSTD-2012-0001"])
        self.assertEqual(self.ma_ket_qua(self.tim("tran thu")), ["KTNQ-HSTD-2012-0001"])  # tác giả
        # mỗi từ có thể nằm ở hồ sơ hoặc ở văn bản
        self.assertEqual(self.ma_ket_qua(self.tim("tín dụng định giá")), ["KTNQ-HSTD-2012-0001"])
        self.assertEqual(self.ma_ket_qua(self.tim("viet anh dinh gia khong co")), [])

    def test_ghi_ro_dong_muc_luc_va_noi_dat(self):
        vb = VanBanHoSo.objects.get(stt=1)
        r = self.tim("viet anh")
        self.assertContains(r, "Dòng số 1/2")
        self.assertContains(r, "Tờ số 7")
        self.assertContains(r, "Lấy tài liệu:")
        self.assertContains(r, "H-001")  # hộp chứa hồ sơ
        self.assertContains(r, f"?vb={vb.pk}#vb-{vb.pk}")
        # trang hồ sơ hiện cả mục lục, tô sáng dòng được chọn
        r = self.client.get(reverse("ho_so_chi_tiet", args=[self.td.pk]), {"vb": vb.pk})
        self.assertContains(r, "Mục lục văn bản (2 dòng)")
        self.assertContains(r, f'id="vb-{vb.pk}" class="vb-chon"')
        self.assertContains(r, "Biên bản định giá tài sản")

    def test_cum_tu_trong_ngoac_kep(self):
        self.assertEqual(self.ma_ket_qua(self.tim('"viet anh"')), ["KTNQ-HSTD-2012-0001"])
        self.assertEqual(self.ma_ket_qua(self.tim('"anh viet"')), [])

    def test_tim_theo_ngay_va_thang(self):
        # 15/03/2012: hồ sơ chứng từ đúng ngày và hồ sơ tín dụng có khoảng 01/02–20/04/2012 chứa ngày đó
        self.assertEqual(sorted(self.ma_ket_qua(self.tim("15/03/2012"))), ["KTNQ-CTKT-2012-0050", "KTNQ-HSTD-2012-0001"])
        self.assertEqual(self.ma_ket_qua(self.tim("5/5/2012")), [])
        self.assertEqual(sorted(self.ma_ket_qua(self.tim("03/2012"))), ["KTNQ-CTKT-2012-0050", "KTNQ-HSTD-2012-0001"])
        # ngày văn bản, kết hợp từ khóa
        r = self.tim("10.02.2012 hợp đồng")
        self.assertEqual(self.ma_ket_qua(r), ["KTNQ-HSTD-2012-0001"])
        self.assertContains(r, "10/02/2012")
        # hồ sơ cũ 01/2025–12/2025
        self.assertEqual(len(self.ma_ket_qua(self.tim("20/06/2025"))), 2)

    def test_khop_tieu_de_xep_truoc(self):
        h = HoSo.objects.create(don_vi=self.kt, ma="ZZ-1", tieu_de="Hồ sơ Công ty Việt Anh Thử",
                                trang_thai=HoSo.TrangThai.TRONG_KHO, hop=self.hop)
        ds = self.ma_ket_qua(self.tim("viet anh"))
        self.assertEqual(ds, [h.ma, "KTNQ-HSTD-2012-0001"])

    def test_pham_vi_phong(self):
        # người dùng phòng Tổng hợp không thấy hồ sơ của phòng Kế toán dù khớp mục lục văn bản
        self.client.force_login(self.nsd)
        r = self.tim("viet anh")
        self.assertEqual(self.ma_ket_qua(r), [])
        self.assertNotContains(r, "123/HĐTD")

    def test_sua_van_ban_cap_nhat_tim_kiem(self):
        vb = VanBanHoSo.objects.get(stt=1)
        vb.trich_yeu = "Khế ước nhận nợ"
        vb.save(update_fields=["trich_yeu"])
        vb.refresh_from_db()
        self.assertIn("khe uoc", vb.tim_kiem)
        self.assertEqual(self.ma_ket_qua(self.tim("viet anh")), [])

    def test_cong_khai_chi_tim_ma_va_tieu_de(self):
        self.client.logout()
        url = reverse("tra_cuu_cong_khai")
        ma = lambda r: [h.ma for h in r.context["ket_qua"]]  # noqa: E731
        self.assertEqual(ma(self.client.get(url, {"q": "tin dung 2012"}, **NOI_BO)), ["KTNQ-HSTD-2012-0001"])
        self.assertEqual(ma(self.client.get(url, {"q": "HSTD-2012"}, **NOI_BO)), ["KTNQ-HSTD-2012-0001"])
        for q in ("viet anh", "123/HĐTD", "bich ngoc", "tran thu"):  # mục lục văn bản, ghi chú: không tìm
            r = self.client.get(url, {"q": q}, **NOI_BO)
            self.assertEqual(ma(r), [], q)
            self.assertNotContains(r, "Việt Anh")

    def test_khong_lo_chu_thich_mau(self):
        # chú thích {# #} của Django chỉ hợp lệ trên một dòng; viết hỏng thì hiện ra đầu mọi trang
        r = self.tim("")
        self.assertNotContains(r, "{#")
        self.assertContains(r, 'id="bt-noi-dat"')
