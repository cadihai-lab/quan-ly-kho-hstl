"""Kiểm thử giai đoạn 5: thời hạn bảo quản và xét hủy tài liệu (QT 2719 Điều 13, mẫu M16–M21; QĐ 424 Đ9, 17, 18).

Dữ liệu thử tự đặt, không dùng dữ liệu thật.
"""
import datetime

from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection, transaction
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.ho_so import dich_vu as hs_dv
from apps.ho_so.models import HoSo
from apps.khai_thac import dich_vu as kt
from apps.xet_huy import dich_vu as xh
from apps.xet_huy.models import DongDanhMuc, DotXetHuy, TepDot, ThanhVienHoiDong

from .test_khai_thac import KhaiThacCoSo, pdf

TT = DotXetHuy.TrangThai
HS = HoSo.TrangThai
NAM = timezone.localdate().year


class XetHuyCoSo(KhaiThacCoSo):
    def setUp(self):
        super().setUp()
        dot = self.dot_co_ho_so(2, don_vi=self.kt, nguoi=self.lap_kt)
        hs_dv.gui_dot(dot, self.lap_kt)
        self.tiep_nhan(dot)
        for h in HoSo.objects.filter(trang_thai=HS.DA_NOP_LUU):
            h.hop, h.trang_thai = self.hop, HS.TRONG_KHO
            h.save()
        self.hs = list(HoSo.objects.order_by("id"))  # [0] vĩnh viễn, [1] 5 năm, [2] vĩnh viễn, [3] 5 năm
        self.het, self.chua = self.hs[1], self.hs[3]
        self.het.thoi_gian_ket_thuc = "12/2015"  # 2015 + 5 + 1 = 2021: đã hết hạn
        self.het.save()
        self.chua.thoi_gian_ket_thuc = f"12/{NAM - 2}"  # chưa hết hạn
        self.chua.save()

    def dot(self, **kw):
        d = dict(ten="Xét hủy thử", nam_xet=NAM, nguoi_lap=self.luu_tru)
        d.update(kw)
        return DotXetHuy.objects.create(**d)

    def tep(self, dot, *loai):
        for x in loai:
            TepDot.objects.create(dot=dot, loai=x, tep=pdf(f"{x}.pdf"), nguoi_tai=self.luu_tru)

    def hoi_dong(self, dot, n=5):
        dot.refresh_from_db()
        vai = ["CHU_TICH", "THU_KY"] + ["UY_VIEN"] * (n - 2)
        for i, v in enumerate(vai):
            ThanhVienHoiDong.objects.create(dot=dot, ho_ten=f"Thành viên {i}", chuc_vu="Chức vụ thử", vai_tro=v)
        dot.qd_hoi_dong_so = "Số 1/QĐ-THU ngày 01/01"
        dot.ngay_hop = timezone.now() - datetime.timedelta(days=1)
        dot.save()

    def den_da_hop(self, dot, giu_lai=()):
        xh.them_ho_so(dot, self.luu_tru, [self.het], ly_do="HET_HAN")
        xh.them_ho_so(dot, self.luu_tru, [self.chua], ly_do="TRUNG_LAP", giai_trinh="Trùng với hồ sơ số 1")
        self.tep(dot, "M16", "M17")
        xh.trinh_hoi_dong(dot, self.luu_tru)
        self.hoi_dong(dot)
        self.tep(dot, "QD_HOI_DONG", "M18")
        for d in dot.dong.filter(ho_so__in=giu_lai):
            d.giu_lai, d.y_kien_hoi_dong = True, "Còn giá trị tham khảo"
            d.save()
        dot.refresh_from_db()
        return xh.ghi_ket_qua_hop(dot, self.luu_tru)


class ThoiHanTest(XetHuyCoSo):
    def test_tinh_nam_het_han_theo_nam_ket_thuc(self):
        self.assertEqual(self.het.nam_het_han, 2021)
        self.assertIsNone(self.hs[0].nam_het_han)  # vĩnh viễn
        self.assertEqual(list(xh.ho_so_het_han(NAM)), [self.het])
        self.assertFalse(xh.ho_so_het_han(2020).exists())
        self.assertTrue(xh.ho_so_het_han(2021).exists())

    @override_settings(HO_SO_HET_HAN_CONG_THEM_NAM=0)
    def test_tham_so_cach_tinh_doi_duoc(self):
        self.assertTrue(xh.ho_so_het_han(2020).exists())
        self.assertEqual(self.het.nam_het_han, 2020)

    def test_ho_so_khong_tu_xac_dinh_duoc(self):
        HoSo.objects.filter(pk=self.het.pk).update(can_ra_soat="Hai cột năm mâu thuẫn")
        HoSo.objects.filter(pk=self.chua.pk).update(nam_ket_thuc=None)
        self.assertFalse(xh.ho_so_het_han(NAM).exists())
        nhom = xh.khong_tu_xac_dinh()
        self.assertEqual(list(nhom["can_ra_soat"]), [HoSo.objects.get(pk=self.het.pk)])
        self.assertEqual(list(nhom["chua_ro_nam"]), [HoSo.objects.get(pk=self.chua.pk)])
        HoSo.objects.filter(pk=self.chua.pk).update(thoi_han_loai="KHAC", thoi_han_so_nam=None)
        self.assertEqual(xh.khong_tu_xac_dinh()["khac"].count(), 1)


class DanhMucTest(XetHuyCoSo):
    def test_quy_tac_them_ho_so(self):
        dot = self.dot()
        with self.assertRaisesMessage(ValidationError, "vĩnh viễn"):
            xh.them_ho_so(dot, self.luu_tru, [self.hs[0]], ly_do="TRUNG_LAP", giai_trinh="x")
        with self.assertRaisesMessage(ValidationError, "giải trình"):
            xh.them_ho_so(dot, self.luu_tru, [self.chua], ly_do="HET_HAN")
        with self.assertRaisesMessage(ValidationError, "giải trình"):
            xh.them_ho_so(dot, self.luu_tru, [self.het], ly_do="TRUNG_LAP")
        self.assertEqual(xh.them_ho_so(dot, self.luu_tru, [self.het], ly_do="HET_HAN"), 1)
        xh.them_ho_so(dot, self.luu_tru, [self.chua], ly_do="HET_HAN", giai_trinh="Văn bản đã hết hiệu lực")
        self.assertEqual([d.tu_dong for d in dot.dong.order_by("id")], [True, False])
        # Một hồ sơ không nằm trong hai đợt đang mở
        with self.assertRaisesMessage(ValidationError, "đợt xét hủy chưa kết thúc"):
            xh.them_ho_so(self.dot(), self.luu_tru, [self.het], ly_do="HET_HAN")
        # Bỏ ra rồi mới thêm lại được vào đợt khác
        xh.bo_ra(dot, dot.dong.get(ho_so=self.het).pk)
        xh.them_ho_so(self.dot(), self.luu_tru, [self.het], ly_do="HET_HAN")

    def test_loc_theo_phong_cua_dot(self):
        HoSo.objects.filter(pk=self.het.pk).update(phong=None)
        with self.assertRaisesMessage(ValidationError, "không thuộc phông"):
            xh.them_ho_so(self.dot(phong=self.phong), self.luu_tru, [self.het], ly_do="HET_HAN")


class LuongHuyTest(XetHuyCoSo):
    def test_luong_day_du_m16_den_m21(self):
        dot = self.dot()
        xh.them_ho_so(dot, self.luu_tru, [self.het], ly_do="HET_HAN")
        xh.them_ho_so(dot, self.luu_tru, [self.chua], ly_do="TRUNG_LAP", giai_trinh="Trùng với hồ sơ số 1")
        with self.assertRaisesMessage(ValidationError, "Chưa tải bản quét"):
            xh.trinh_hoi_dong(dot, self.luu_tru)
        self.tep(dot, "M16", "M17")
        xh.trinh_hoi_dong(dot, self.luu_tru)
        with self.assertRaisesMessage(ValidationError, "không thêm được"):
            xh.them_ho_so(dot, self.luu_tru, [self.het], ly_do="HET_HAN")
        # Hội đồng thiếu người
        self.hoi_dong(dot, n=4)
        self.tep(dot, "QD_HOI_DONG", "M18")
        with self.assertRaisesMessage(ValidationError, "tối thiểu 5"):
            xh.ghi_ket_qua_hop(dot, self.luu_tru)
        ThanhVienHoiDong.objects.create(dot=dot, ho_ten="Ủy viên thêm", chuc_vu="Tin học", vai_tro="UY_VIEN")
        d = dot.dong.get(ho_so=self.chua)
        d.giu_lai = True
        d.save()
        with self.assertRaisesMessage(ValidationError, "lý do Hội đồng đề nghị giữ lại"):
            xh.ghi_ket_qua_hop(dot, self.luu_tru)
        d.y_kien_hoi_dong = "Còn giá trị tham khảo"
        d.save()
        dot = xh.ghi_ket_qua_hop(dot, self.luu_tru)
        self.assertEqual(dot.trang_thai, TT.DA_HOP)
        # Trong lúc Hội đồng xem xét, hồ sơ vẫn cho mượn được (phương án chi nhánh xác nhận).
        self.assertEqual(HoSo.objects.get(pk=self.het.pk).trang_thai, HS.TRONG_KHO)
        hom_nay = timezone.localdate()
        with self.assertRaisesMessage(ValidationError, "Chưa tải bản quét"):
            xh.ghi_quyet_dinh(dot, self.luu_tru, so="5/QĐ-THU", ngay=hom_nay, nguoi_ky="Giám đốc")
        self.tep(dot, "M19")
        with self.assertRaisesMessage(ValidationError, "sau ngày hôm nay"):
            xh.ghi_quyet_dinh(dot, self.luu_tru, so="5/QĐ-THU", ngay=hom_nay + datetime.timedelta(days=1),
                              nguoi_ky="Giám đốc")
        dot = xh.ghi_quyet_dinh(dot, self.luu_tru, so="5/QĐ-THU", ngay=hom_nay, nguoi_ky="Giám đốc")
        self.assertEqual(HoSo.objects.get(pk=self.het.pk).trang_thai, HS.CHO_HUY)
        self.assertEqual(HoSo.objects.get(pk=self.chua.pk).trang_thai, HS.TRONG_KHO)  # giữ lại
        # Từ khi có quyết định: không cho mượn, không cho dừng
        p = self.den_da_duyet(self.phieu(hinh_thuc="BAN_SAO"))
        with self.assertRaisesMessage(ValidationError, "quyết định hủy"):
            kt.giao(p, self.ql_kho, ds_ho_so=[HoSo.objects.get(pk=self.het.pk)], so_luong=1)
        with self.assertRaisesMessage(ValidationError, "không dừng được"):
            xh.dung(dot, self.luu_tru, "thử")
        self.assertEqual(xh.han_huy(dot), hom_nay + datetime.timedelta(days=15))
        # M20, M21
        with self.assertRaisesMessage(ValidationError, "Chưa tải bản quét"):
            xh.ghi_ban_giao(dot, self.ql_kho, ngay=hom_nay, ben_giao="A - Cán bộ lưu trữ", ben_nhan="B - Ủy viên")
        self.tep(dot, "M20")
        dot = xh.ghi_ban_giao(dot, self.ql_kho, ngay=hom_nay, ben_giao="A - Cán bộ lưu trữ", ben_nhan="B - Ủy viên")
        self.tep(dot, "M21")
        dot = xh.ghi_da_huy(dot, self.ql_kho, ngay=hom_nay, noi="Cơ sở hủy thử", phuong_phap="Cắt nhỏ",
                            thanh_phan="A - Lưu trữ\nB - Hội đồng")
        self.assertEqual(dot.trang_thai, TT.HOAN_TAT)
        self.assertEqual(HoSo.objects.get(pk=self.het.pk).trang_thai, HS.DA_HUY)
        self.assertTrue(dot.dong.get(ho_so=self.het).da_huy)
        self.assertFalse(dot.dong.get(ho_so=self.chua).da_huy)
        self.assertEqual(xh.luu_den_nam(dot), hom_nay.year + 20)
        # Hồ sơ đã hủy vẫn còn bản ghi, không đưa lại vào danh sách hết hạn
        self.assertFalse(xh.ho_so_het_han(NAM).filter(pk=self.het.pk).exists())

    def test_tham_dinh_bat_buoc_khi_danh_dau(self):
        dot = self.den_da_hop(self.dot(thuoc_doi_tuong_tham_dinh=True))
        self.tep(dot, "M19")
        hom_nay = timezone.localdate()
        with self.assertRaisesMessage(ValidationError, "thẩm định"):
            xh.ghi_quyet_dinh(dot, self.luu_tru, so="5", ngay=hom_nay, nguoi_ky="Giám đốc")
        dot.tham_dinh_so = "Công văn số 9/SNV ngày …"
        dot.save()
        with self.assertRaisesMessage(ValidationError, "Chưa tải bản quét"):
            xh.ghi_quyet_dinh(dot, self.luu_tru, so="5", ngay=hom_nay, nguoi_ky="Giám đốc")
        self.tep(dot, "THAM_DINH")
        self.assertEqual(xh.ghi_quyet_dinh(dot, self.luu_tru, so="5", ngay=hom_nay, nguoi_ky="Giám đốc").trang_thai,
                         TT.DA_QUYET_DINH)

    def test_ho_so_dang_muon_phai_nhan_lai_truoc_quyet_dinh(self):
        dot = self.den_da_hop(self.dot())
        p = self.den_da_duyet(self.phieu())
        kt.giao(p, self.ql_kho, ds_ho_so=[self.het], so_luong=1)
        self.tep(dot, "M19")
        with self.assertRaisesMessage(ValidationError, "đang cho mượn"):
            xh.ghi_quyet_dinh(dot, self.luu_tru, so="5", ngay=timezone.localdate(), nguoi_ky="Giám đốc")

    def test_giu_lai_toan_bo_thi_khong_co_quyet_dinh(self):
        dot = self.den_da_hop(self.dot(), giu_lai=[self.het, self.chua])
        self.tep(dot, "M19")
        with self.assertRaisesMessage(ValidationError, "giữ lại toàn bộ"):
            xh.ghi_quyet_dinh(dot, self.luu_tru, so="5", ngay=timezone.localdate(), nguoi_ky="Giám đốc")
        self.assertEqual(xh.dung(dot, self.luu_tru, "Hội đồng giữ lại").trang_thai, TT.DUNG)
        # Đợt đã dừng: hồ sơ lại được đưa vào đợt khác
        xh.them_ho_so(self.dot(), self.luu_tru, [self.het], ly_do="HET_HAN")

    def test_khong_xoa_ho_so_huy(self):
        dot = self.dot()
        xh.them_ho_so(dot, self.luu_tru, [self.het], ly_do="HET_HAN")
        with self.assertRaises(ValidationError):
            dot.delete()
        for bang in ("xet_huy_dotxethuy", "xet_huy_dongdanhmuc"):
            with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as c:
                c.execute(f"DELETE FROM {bang}")


class GiaoDienTest(XetHuyCoSo):
    def test_luong_qua_giao_dien_va_ban_in(self):
        c = self.client
        c.force_login(self.luu_tru)
        r = c.get(reverse("het_han"))
        self.assertEqual(r.context["so_het_han"], 1)
        r = c.post(reverse("dot_xet_huy_them"), {"ten": "Đợt thử", "nam_xet": NAM, "ten_phong_khoi": "Phông thử"})
        dot = DotXetHuy.objects.get()
        self.assertRedirects(r, reverse("dot_xet_huy_chi_tiet", args=[dot.pk]))
        r = c.get(reverse("dot_xet_huy_them_ho_so", args=[dot.pk]))
        self.assertEqual(r.context["tong"], 1)
        c.post(reverse("dot_xet_huy_them_ho_so", args=[dot.pk]), {"ho_so": [self.het.pk], "ly_do": "HET_HAN"})
        # Thêm tay không giải trình: báo lỗi, không thêm
        c.post(reverse("dot_xet_huy_them_ho_so", args=[dot.pk]), {"ho_so": [self.chua.pk], "ly_do": "TRUNG_LAP"})
        self.assertEqual(dot.dong.count(), 1)
        c.post(reverse("dot_xet_huy_tep", args=[dot.pk]), {"loai": "M16", "tep": pdf()})
        c.post(reverse("dot_xet_huy_tep", args=[dot.pk]), {"loai": "M17", "tep": pdf()})
        c.post(reverse("dot_xet_huy_trinh", args=[dot.pk]))
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, TT.HOI_DONG)
        # Hồ sơ trong danh mục đã trình thì không sửa được
        self.assertEqual(c.get(reverse("ho_so_sua", args=[self.het.pk])).status_code, 403)
        for i, v in enumerate(["CHU_TICH", "THU_KY", "UY_VIEN", "UY_VIEN", "UY_VIEN"]):
            c.post(reverse("dot_xet_huy_thanh_vien", args=[dot.pk]), {"ho_ten": f"TV {i}", "chuc_vu": "CV",
                                                                      "vai_tro": v})
        c.post(reverse("dot_xet_huy_hoi_dong", args=[dot.pk]), {
            "qd_hoi_dong_so": "1/QĐ", "ngay_hop": (timezone.localtime() - datetime.timedelta(hours=2)).strftime(
                "%Y-%m-%dT%H:%M"), "noi_hop": "Phòng họp", "bieu_quyet": "5/5"})
        d = dot.dong.get()
        c.post(reverse("dot_xet_huy_y_kien", args=[dot.pk]), {f"y_kien_{d.pk}": "Đồng ý hủy"})
        self.assertEqual(DongDanhMuc.objects.get(pk=d.pk).y_kien_hoi_dong, "Đồng ý hủy")
        c.post(reverse("dot_xet_huy_tep", args=[dot.pk]), {"loai": "QD_HOI_DONG", "tep": pdf()})
        c.post(reverse("dot_xet_huy_tep", args=[dot.pk]), {"loai": "M18", "tep": pdf()})
        c.post(reverse("dot_xet_huy_ket_qua_hop", args=[dot.pk]))
        dot.refresh_from_db()
        self.assertEqual(dot.trang_thai, TT.DA_HOP)
        self.assertEqual(c.get(reverse("dot_xet_huy_chi_tiet", args=[dot.pk])).status_code, 200)
        for mau in ("m16", "m17", "m18", "m19", "m20", "m21"):
            r = c.get(reverse("dot_xet_huy_in", args=[dot.pk, mau]))
            self.assertEqual(r.status_code, 200, mau)
        self.assertContains(c.get(reverse("dot_xet_huy_in", args=[dot.pk, "m19"])), "DỰ THẢO")
        self.assertContains(c.get(reverse("ho_so_chi_tiet", args=[self.het.pk])), "Có trong danh mục xét hủy")

    def test_phan_quyen(self):
        dot = self.dot()
        self.client.force_login(self.nsd)
        self.assertEqual(self.client.get(reverse("dot_xet_huy_ds")).status_code, 403)
        self.assertEqual(self.client.get(reverse("het_han")).status_code, 403)
        self.client.force_login(self.ql_kho)
        self.assertEqual(self.client.get(reverse("dot_xet_huy_chi_tiet", args=[dot.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("dot_xet_huy_them")).status_code, 403)
        self.client.post(reverse("dot_xet_huy_them_ho_so", args=[dot.pk]), {"ho_so": [self.het.pk],
                                                                            "ly_do": "HET_HAN"})
        self.assertFalse(dot.dong.exists())
        self.client.force_login(self.lanh_dao)
        self.assertEqual(self.client.get(reverse("het_han")).status_code, 200)
        self.assertEqual(self.client.post(reverse("dot_xet_huy_trinh", args=[dot.pk])).status_code, 403)


class DoiChieuQR(XetHuyCoSo):
    def test_doi_chieu_qr_khi_ban_giao(self):
        dot = self.den_da_hop(self.dot(), giu_lai=[self.chua])
        self.tep(dot, "M19")
        xh.ghi_quyet_dinh(dot, self.luu_tru, so="5", ngay=timezone.localdate(), nguoi_ky="Giám đốc")
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("dot_xet_huy_chi_tiet", args=[dot.pk]))
        self.assertContains(r, "data-doi-chieu")
        self.assertContains(r, f'data-ma="{self.het.ma}"')
        self.assertContains(r, 'data-giu-lai="1"')
        self.assertContains(r, "doi_chieu_qr.js")
