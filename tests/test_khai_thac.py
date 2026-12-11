"""Kiểm thử giai đoạn 4: tra cứu và khai thác tài liệu (QT 2719 Điều 12, mẫu M12–M15). Dữ liệu thử tự đặt."""
import datetime

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, connection, transaction
from django.urls import reverse
from django.utils import timezone

from apps.ho_so import dich_vu as hs_dv
from apps.ho_so.models import DotNopLuu, HoSo
from apps.khai_thac import dich_vu as kt
from apps.khai_thac.models import BienBanHuHong, GiaoNhan, PhieuYeuCau
from apps.kho import dich_vu as kho
from apps.kho.models import Hop, ViTri

from .test_ho_so import CoSo

PDF = b"%PDF-1.4\n% thu\n"
TT = PhieuYeuCau.TrangThai


def pdf(ten="to_trinh.pdf"):
    return SimpleUploadedFile(ten, PDF, content_type="application/pdf")


class KhaiThacCoSo(CoSo):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.nguoi_dung = cls.tao("nguoidung", "NGUOI_SU_DUNG", cls.kt)
        cls.nguoi_dung.don_vi = cls.kt
        cls.nguoi_dung.chuc_vu = "Chuyên viên"
        cls.nguoi_dung.save()

    def setUp(self):
        k = ViTri.objects.create(ma="K1", ten="Kho 1", loai="KHO", don_vi_quan_ly=self.th)
        n = ViTri.objects.create(ma="K1-N1", ten="Ngăn 1", loai="NGAN", vi_tri_cha=k)
        self.hop = kho.tao_hop(Hop(ma="H-001", vi_tri=n, don_vi=self.th), self.ql_kho)
        dot = self.dot_co_ho_so(2)
        hs_dv.gui_dot(dot, self.lap_th)
        self.tiep_nhan(dot)
        for h in HoSo.objects.all():
            h.hop, h.trang_thai = self.hop, HoSo.TrangThai.TRONG_KHO
            h.save()
        self.hs = list(HoSo.objects.order_by("id"))

    def phieu(self, hinh_thuc="MANG_RA", **kw):
        d = dict(nguoi_lap=self.nguoi_dung, nguoi_su_dung=self.nguoi_dung, ho_ten="NGUOIDUNG", don_vi=self.kt,
                 hinh_thuc=hinh_thuc, muc_dich="Đối chiếu số liệu", noi_dung="Hồ sơ thử 0", so_luong=1,
                 han_tra=timezone.localdate() + datetime.timedelta(days=3), da_duyet_van_ban=True)
        d.update(kw)
        return PhieuYeuCau.objects.create(**d)

    def den_da_duyet(self, p):
        kt.gui(p, p.nguoi_lap)
        kt.kiem_tra(p, self.ql_kho, dat=True)
        return kt.duyet(p, self.lanh_dao, dong_y=True)


class TraCuuTest(KhaiThacCoSo):
    def test_tim_khong_dau_va_loc(self):
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("ho_so_ds"), {"q": "hs-1", "trang_thai": "TRONG_KHO"})
        self.assertEqual(r.context["trang"].paginator.count, 1)
        r = self.client.get(reverse("ho_so_ds"), {"q": "HỒ SƠ"})
        self.assertEqual(r.context["trang"].paginator.count, 2)
        r = self.client.get(reverse("ho_so_ds"), {"thoi_han": "VINH_VIEN"})
        self.assertEqual(r.context["trang"].paginator.count, 1)
        r = self.client.get(reverse("ho_so_ds"), {"hop": "h-001", "nam_tu": "2025", "nam_den": "2025"})
        self.assertEqual(r.context["trang"].paginator.count, 2)
        r = self.client.get(reverse("ho_so_ds"), {"nam_tu": "2026"})
        self.assertEqual(r.context["trang"].paginator.count, 0)

    def test_phong_ban_xem_ho_so_cua_phong_minh(self):
        # nhân viên không có quyền hồ sơ nào nhưng thuộc phòng Tổng hợp
        self.client.force_login(self.nsd)
        r = self.client.get(reverse("ho_so_ds"))
        self.assertEqual(r.context["trang"].paginator.count, 2)
        self.assertEqual(self.client.get(reverse("ho_so_chi_tiet", args=[self.hs[0].pk])).status_code, 200)
        self.client.force_login(self.nguoi_dung)  # thuộc phòng Kế toán
        self.assertEqual(self.client.get(reverse("ho_so_ds")).context["trang"].paginator.count, 0)
        self.assertEqual(self.client.get(reverse("ho_so_chi_tiet", args=[self.hs[0].pk])).status_code, 404)

    def test_loc_don_vi_ngoai_pham_vi_bi_bo_qua(self):
        self.client.force_login(self.lap_kt)
        r = self.client.get(reverse("ho_so_ds"), {"don_vi": self.th.pk})
        self.assertEqual(r.context["trang"].paginator.count, 0)


class LuongKhaiThacTest(KhaiThacCoSo):
    def test_luong_day_du_qua_giao_dien(self):
        c = self.client
        c.force_login(self.nguoi_dung)
        han = (timezone.localdate() + datetime.timedelta(days=5)).isoformat()
        r = c.post(reverse("phieu_them"), {"hinh_thuc": "MANG_RA", "chuc_vu": "Chuyên viên", "muc_dich": "Thanh tra",
                                           "noi_dung": "Báo cáo năm 2025", "so_luong": 2, "han_tra": han,
                                           "da_duyet_van_ban": "on"})
        p = PhieuYeuCau.objects.get()
        self.assertRedirects(r, reverse("phieu_chi_tiet", args=[p.pk]))
        self.assertEqual((p.ho_ten, p.don_vi, p.nguoi_su_dung), ("NGUOIDUNG", self.kt, self.nguoi_dung))
        c.post(reverse("phieu_gui", args=[p.pk]))
        # người sử dụng không tự kiểm tra, duyệt
        self.assertEqual(c.post(reverse("phieu_kiem_tra", args=[p.pk]), {"ket_qua": "dat"}).status_code, 403)
        c.force_login(self.ql_kho)
        c.post(reverse("phieu_kiem_tra", args=[p.pk]), {"ket_qua": "dat"})
        c.force_login(self.lanh_dao)
        c.post(reverse("phieu_duyet", args=[p.pk]), {"ket_qua": "dong_y"})
        p.refresh_from_db()
        self.assertEqual(p.trang_thai, TT.DA_DUYET)
        c.force_login(self.ql_kho)
        r = c.get(reverse("phieu_giao", args=[p.pk]), {"q": "ho so thu"})
        self.assertEqual(len(r.context["ket_qua"]), 2)
        c.post(reverse("phieu_giao", args=[p.pk]), {"giao": "1", "ho_so": [self.hs[0].pk], "so_luong": "1"})
        p.refresh_from_db()
        self.assertEqual(p.trang_thai, TT.DANG_SU_DUNG)
        self.assertContains(c.get(reverse("ho_so_chi_tiet", args=[self.hs[0].pk])), "Đang được sử dụng")
        self.assertContains(c.get(reverse("phieu_in", args=[p.pk, "m13"])), "Thanh tra")
        self.assertContains(c.get(reverse("phieu_in", args=[p.pk, "m14"])), "Hồ sơ thử 0")
        self.assertContains(c.get(reverse("so_m12")), "NGUOIDUNG")
        # nhận lại phải xác nhận đã kiểm từng tờ
        c.post(reverse("phieu_nhan_lai", args=[p.pk]), {"nguoi_tra": "NGUOIDUNG", "tinh_trang": "Đủ, nguyên vẹn"})
        p.refresh_from_db()
        self.assertEqual(p.trang_thai, TT.DANG_SU_DUNG)
        c.post(reverse("phieu_nhan_lai", args=[p.pk]), {"nguoi_tra": "NGUOIDUNG", "tinh_trang": "Đủ, nguyên vẹn",
                                                        "da_kiem_tung_to": "1"})
        p.refresh_from_db()
        self.assertEqual(p.trang_thai, TT.HOAN_TAT)
        self.assertEqual(p.giao_nhan.nguoi_nhan_lai, self.ql_kho)

    def test_phai_xac_nhan_lanh_dao_da_duyet(self):
        self.client.force_login(self.nguoi_dung)
        r = self.client.post(reverse("phieu_them"), {"hinh_thuc": "TAI_CHO", "muc_dich": "x", "noi_dung": "y",
                                                     "so_luong": 1})
        self.assertContains(r, "Ghi thời gian sử dụng")  # đọc tại chỗ phải có hạn
        self.client.post(reverse("phieu_them"), {"hinh_thuc": "BAN_SAO", "muc_dich": "x", "noi_dung": "y",
                                                 "so_luong": 1})
        p = PhieuYeuCau.objects.get()
        self.assertFalse(p.van_ban_de_nghi)  # không bắt buộc tải lên
        with self.assertRaisesMessage(ValidationError, "lãnh đạo duyệt"):
            kt.gui(p, self.nguoi_dung)
        p.da_duyet_van_ban = True
        p.save()
        kt.gui(p, self.nguoi_dung)
        # tải bản quét nếu có thì vẫn chỉ nhận PDF
        self.client.post(reverse("phieu_them"), {"hinh_thuc": "BAN_SAO", "muc_dich": "x", "noi_dung": "y",
                                                 "so_luong": 1,
                                                 "van_ban_de_nghi": SimpleUploadedFile("a.pdf", b"khong pdf")})
        self.assertEqual(PhieuYeuCau.objects.count(), 1)

    def test_ai_cung_lap_phieu_duoc(self):
        # nhân viên thuộc đơn vị, không có vai trò khai thác nào
        self.client.force_login(self.nsd)
        self.assertEqual(self.client.get(reverse("phieu_them")).status_code, 200)
        self.client.post(reverse("phieu_them"), {"hinh_thuc": "BAN_SAO", "muc_dich": "x", "noi_dung": "y",
                                                 "so_luong": 1, "da_duyet_van_ban": "on"})
        self.assertEqual(PhieuYeuCau.objects.get().nguoi_su_dung, self.nsd)

    def test_tra_lai_va_tu_choi_phai_co_ly_do(self):
        p = self.phieu()
        kt.gui(p, self.nguoi_dung)
        with self.assertRaises(ValidationError):
            kt.kiem_tra(p, self.ql_kho, dat=False)
        kt.kiem_tra(p, self.ql_kho, dat=False, y_kien="Thiếu số văn bản")
        p.refresh_from_db()
        self.assertEqual(p.trang_thai, TT.TRA_LAI)
        kt.gui(p, self.nguoi_dung)
        kt.kiem_tra(p, self.ql_kho, dat=True)
        with self.assertRaises(ValidationError):
            kt.duyet(p, self.lanh_dao, dong_y=False)
        kt.duyet(p, self.lanh_dao, dong_y=False, y_kien="Không đúng mục đích")
        p.refresh_from_db()
        self.assertEqual(p.trang_thai, TT.TU_CHOI)

    def test_tach_biet_nguoi_lap_kiem_tra_duyet(self):
        p = self.phieu(nguoi_lap=self.ql_kho, nguoi_su_dung=None)
        kt.gui(p, self.ql_kho)
        with self.assertRaises(ValidationError):
            kt.kiem_tra(p, self.ql_kho, dat=True)
        p2 = self.phieu(nguoi_lap=self.lanh_dao, nguoi_su_dung=self.lanh_dao)
        kt.gui(p2, self.lanh_dao)
        kt.kiem_tra(p2, self.ql_kho, dat=True)
        with self.assertRaises(ValidationError):
            kt.duyet(p2, self.lanh_dao, dong_y=True)

    def test_khong_giao_ho_so_dang_dung_hoac_chua_vao_kho(self):
        p1, p2 = self.den_da_duyet(self.phieu()), self.den_da_duyet(self.phieu())
        kt.giao(p1, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=1)
        with self.assertRaisesMessage(ValidationError, "đang được sử dụng"):
            kt.giao(p2, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=1)
        HoSo.objects.filter(pk=self.hs[1].pk).update(trang_thai=HoSo.TrangThai.DA_NOP_LUU)
        with self.assertRaisesMessage(ValidationError, "chưa ở trong kho"):
            kt.giao(p2, self.ql_kho, ds_ho_so=[self.hs[1]], so_luong=1)
        # bản sao không giữ hồ sơ: hoàn tất ngay, không chặn hồ sơ đang dùng
        p3 = self.den_da_duyet(self.phieu("BAN_SAO", han_tra=None))
        kt.giao(p3, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=2)
        p3.refresh_from_db()
        self.assertEqual(p3.trang_thai, TT.HOAN_TAT)

    def test_ban_sao_xac_thuc_can_nguoi_ky(self):
        p = self.den_da_duyet(self.phieu("BAN_SAO_XAC_THUC", han_tra=None))
        with self.assertRaises(ValidationError):
            kt.giao(p, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=1)
        gn = kt.giao(p, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=1, nguoi_ky_ban_sao="Lãnh đạo thử, Phó GĐ")
        self.assertEqual(gn.nguoi_ky_ban_sao, "Lãnh đạo thử, Phó GĐ")

    def test_qua_han(self):
        p = self.den_da_duyet(self.phieu())
        kt.giao(p, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=1)
        self.assertFalse(kt.qua_han().exists())
        self.assertTrue(kt.qua_han(timezone.localdate() + datetime.timedelta(days=10)).filter(pk=p.pk).exists())
        PhieuYeuCau.objects.filter(pk=p.pk).update(han_tra=timezone.localdate() - datetime.timedelta(days=1))
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("phieu_ds"), {"loc": "qua_han"})
        self.assertEqual(r.context["trang"].paginator.count, 1)
        self.assertContains(self.client.get(reverse("phieu_chi_tiet", args=[p.pk])), "Quá hạn trả")

    def test_bien_ban_m15(self):
        p = self.den_da_duyet(self.phieu())
        kt.giao(p, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=1)
        self.client.force_login(self.ql_kho)
        r = self.client.post(reverse("bien_ban_them", args=[p.pk]), {
            "loai": "HU_HONG", "ngay": "2026-12-02", "ho_ten": "NGUOIDUNG", "trich_yeu_0": "Văn bản thử bị rách",
            "so_trang_0": "3"})
        bb = BienBanHuHong.objects.get()
        self.assertRedirects(r, reverse("bien_ban_in", args=[bb.pk]))
        self.assertEqual(bb.dong.get().so_trang, 3)
        self.assertContains(self.client.get(reverse("bien_ban_in", args=[bb.pk])), "Văn bản thử bị rách")
        with self.assertRaises(ValidationError):
            kt.lap_bien_ban(p.giao_nhan, self.ql_kho, loai="MAT", ho_ten="X", ngay=datetime.date(2026, 12, 2), dong=[])

    def test_pham_vi_xem_phieu(self):
        p = self.phieu(van_ban_de_nghi=pdf())
        self.client.force_login(self.lap_th)
        self.assertEqual(self.client.get(reverse("phieu_chi_tiet", args=[p.pk])).status_code, 404)
        self.client.force_login(self.nguoi_dung)
        self.assertEqual(self.client.get(reverse("phieu_chi_tiet", args=[p.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("so_m12")).status_code, 403)
        self.assertEqual(self.client.get(reverse("tep_xem", args=[p.pk, "de_nghi"])).status_code, 200)

    def test_lap_thay_nguoi_ngoai(self):
        self.client.force_login(self.luu_tru)
        du_lieu = {"ben_ngoai": "on", "ho_ten": "Cán bộ cơ quan thử", "chuc_vu": "Thanh tra viên",
                   "co_quan": "Cơ quan nhà nước thử", "hinh_thuc": "TAI_CHO", "muc_dich": "Thanh tra",
                   "noi_dung": "Hồ sơ thử", "so_luong": 1, "han_tra": "2026-12-31", "da_duyet_van_ban": "on"}
        r = self.client.post(reverse("phieu_them"), du_lieu)
        self.assertContains(r, "giấy giới thiệu")
        du_lieu.update(giay_gioi_thieu="Công văn số 1/THU", giay_to_tuy_than="CCCD số 000000000000")
        self.assertEqual(self.client.post(reverse("phieu_them"), du_lieu).status_code, 302)
        p = PhieuYeuCau.objects.get()
        self.assertTrue(p.ben_ngoai)
        self.assertIsNone(p.nguoi_su_dung)

    def test_khong_xoa_duoc(self):
        p = self.den_da_duyet(self.phieu())
        gn = kt.giao(p, self.ql_kho, ds_ho_so=[self.hs[0]], so_luong=1)
        for x in (p, gn):
            with self.assertRaises(ValidationError):
                x.delete()
        with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as c:
            c.execute("DELETE FROM khai_thac_giaonhan WHERE id = %s", [gn.pk])
        self.assertTrue(GiaoNhan.objects.filter(pk=gn.pk).exists())

    def test_huy_phieu(self):
        p = self.phieu()
        with self.assertRaises(ValidationError):
            kt.huy(p, self.ql_kho, "")
        kt.huy(p, self.nguoi_dung, "Không cần nữa")
        p.refresh_from_db()
        self.assertEqual(p.trang_thai, TT.DA_HUY)
        self.assertFalse(DotNopLuu.objects.filter(pk=-1).exists())
