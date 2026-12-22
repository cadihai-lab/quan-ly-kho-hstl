"""Hội đồng xét hủy: gắn tài khoản, thành viên cho ý kiến, tổng hợp theo đa số vào biên bản M18 (QĐ 424 Đ17).

Dữ liệu thử tự đặt, không dùng dữ liệu thật."""
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection, transaction
from django.urls import reverse

from apps.tai_khoan.models import NguoiDung
from apps.to_chuc.models import DonVi
from apps.xet_huy import dich_vu as xh
from apps.xet_huy.models import DotXetHuy, ThanhVienHoiDong, YKienGiuLai

from .test_xet_huy import XetHuyCoSo

TT = DotXetHuy.TrangThai


class HoiDongTest(XetHuyCoSo):
    def setUp(self):
        super().setUp()
        self.d = self.dot(chi_nhanh=self.cn)
        xh.them_ho_so(self.d, self.luu_tru, [self.het], ly_do="HET_HAN")
        xh.them_ho_so(self.d, self.luu_tru, [self.chua], ly_do="TRUNG_LAP", giai_trinh="Trùng với hồ sơ số 1")
        self.tep(self.d, "M16", "M17")
        self.d = xh.trinh_hoi_dong(self.d, self.luu_tru)
        self.d.qd_hoi_dong_so, self.d.ngay_hop = "1/QĐ-THU", self.d.ngay_tao
        self.d.save()
        self.dong_het = self.d.dong.get(ho_so=self.het)
        self.dong_chua = self.d.dong.get(ho_so=self.chua)
        self.ng = [self.nguoi(f"tv{i}") for i in range(5)]  # không ai có vai trò, quyền nào

    def nguoi(self, ten, don_vi=None):
        return NguoiDung.objects.create(username=ten, ho_ten=f"Người {ten}", chuc_vu="Phó phòng",
                                        don_vi=don_vi or self.kt, bat_buoc_doi_mat_khau=False)

    def lap_hoi_dong(self, n=5):
        vai = ["CHU_TICH", "THU_KY"] + ["UY_VIEN"] * (n - 2)
        self.tv = [xh.them_thanh_vien(self.d, ThanhVienHoiDong(ho_ten=u.ho_ten, chuc_vu="CV", vai_tro=v, nguoi_dung=u))
                   for u, v in zip(self.ng, vai)]

    def gui(self, i, *giu):
        xh.gui_y_kien(self.tv[i], self.ng[i], giu_lai={d.pk: f"Lý do {i}" for d in giu})

    def url(self, i):
        return reverse("hoi_dong_xet_huy_y_kien", args=[self.d.pk, self.tv[i].pk])

    def test_luong_qua_giao_dien(self):
        c = self.client
        c.force_login(self.luu_tru)
        for u, v in zip(self.ng, ["CHU_TICH", "THU_KY", "UY_VIEN", "UY_VIEN", "UY_VIEN"]):
            c.post(reverse("dot_xet_huy_thanh_vien", args=[self.d.pk]), {"nguoi_dung": u.pk, "vai_tro": v})
        self.tv = list(self.d.thanh_vien.order_by("id"))
        self.assertEqual((self.tv[0].ho_ten, self.tv[0].chuc_vu), ("Người tv0", "Phó phòng, Phòng Kế toán ngân quỹ"))
        r = c.get(reverse("dot_xet_huy_chi_tiet", args=[self.d.pk]))
        self.assertContains(r, "0/5 đã cho ý kiến")
        for i, u in enumerate(self.ng):
            c.force_login(u)
            self.assertContains(c.get(reverse("trang_chu")), "Danh mục xét hủy chờ ý kiến của bạn")
            self.assertContains(c.get(reverse("hoi_dong_xet_huy_ds")), self.url(i))
            self.assertContains(c.get(self.url(i)), self.het.tieu_de)
            du_lieu = {"y_kien_chung": "Kiểm tra kỹ trước khi hủy" if i == 0 else ""}
            if i < 3:
                du_lieu.update({"giu_lai": [self.dong_chua.pk], f"ly_do_{self.dong_chua.pk}": f"Còn dùng {i}"})
            if i == 4:
                du_lieu.update({"giu_lai": [self.dong_het.pk], f"ly_do_{self.dong_het.pk}": "Đang tranh chấp"})
            self.assertRedirects(c.post(self.url(i), du_lieu), self.url(i))
            self.assertNotContains(c.get(reverse("trang_chu")), "Danh mục xét hủy chờ ý kiến của bạn")
        # Thư ký không có quyền xét hủy vẫn tổng hợp được; ủy viên thì không
        th = reverse("hoi_dong_xet_huy_tong_hop", args=[self.d.pk])
        self.assertEqual(c.post(th).status_code, 403)
        c.force_login(self.ng[1])
        self.assertRedirects(c.post(th), self.url(1))
        self.dong_chua.refresh_from_db(), self.dong_het.refresh_from_db()
        self.assertTrue(self.dong_chua.giu_lai)  # 3/5: đa số
        self.assertFalse(self.dong_het.giu_lai)  # 1/5: thiểu số, vẫn ghi vào biên bản
        self.assertIn("1/5 thành viên đề nghị giữ lại: Người tv4: Đang tranh chấp", self.dong_het.y_kien_hoi_dong)
        r = c.get(reverse("dot_xet_huy_in", args=[self.d.pk, "m18"]))
        self.assertContains(r, "Đang tranh chấp")
        self.assertContains(r, "Ý kiến khác: Kiểm tra kỹ trước khi hủy")
        self.assertContains(r, "đồng ý hủy toàn bộ 2 hồ sơ")

    def test_quyen_cua_thanh_vien_chi_trong_dot(self):
        self.lap_hoi_dong()
        khac = self.dot(ten="Đợt khác", chi_nhanh=self.cn)
        c = self.client
        c.force_login(self.ng[2])
        for mau, ma in (("m16", 200), ("m17", 200), ("m18", 200), ("m19", 403)):
            self.assertEqual(c.get(reverse("dot_xet_huy_in", args=[self.d.pk, mau])).status_code, ma, mau)
        self.assertEqual(c.get(reverse("dot_xet_huy_in", args=[khac.pk, "m16"])).status_code, 403)
        t = self.d.tep.get(loai="M16")
        self.assertEqual(c.get(reverse("dot_xet_huy_tep_xem", args=[self.d.pk, t.pk])).status_code, 200)
        self.tep(self.d, "KHAC")
        t = self.d.tep.get(loai="KHAC")
        self.assertEqual(c.get(reverse("dot_xet_huy_tep_xem", args=[self.d.pk, t.pk])).status_code, 403)
        self.assertEqual(c.get(reverse("dot_xet_huy_chi_tiet", args=[self.d.pk])).status_code, 403)
        # không mở, không ghi thay ý kiến của thành viên khác
        self.assertEqual(c.post(self.url(0), {}).status_code, 403)
        # lưu trữ cũng không ghi thay người có tài khoản
        c.force_login(self.luu_tru)
        self.assertEqual(c.post(self.url(0), {}).status_code, 404)
        self.assertFalse(self.d.thanh_vien.filter(gui_luc__isnull=False).exists())
        # người ngoài Hội đồng
        c.force_login(self.nsd)
        self.assertEqual(c.get(self.url(0)).status_code, 403)
        self.assertNotContains(c.get(reverse("trang_chu")), "Hội đồng xét hủy")
        # bị bỏ khỏi Hội đồng, hoặc đợt kết thúc: hết quyền xem
        xh.bo_thanh_vien(self.d, self.tv[2].pk)
        c.force_login(self.ng[2])
        self.assertEqual(c.get(self.url(2)).status_code, 403)
        c.force_login(self.ng[3])
        self.assertEqual(c.get(self.url(3)).status_code, 200)
        xh.dung(self.d, self.luu_tru, "thử")
        self.assertEqual(c.get(self.url(3)).status_code, 403)
        c.logout()
        self.assertEqual(c.get(self.url(3)).status_code, 302)

    def test_giu_lai_phai_co_ly_do_va_sua_duoc(self):
        self.lap_hoi_dong()
        c = self.client
        c.force_login(self.ng[0])
        r = c.post(self.url(0), {"giu_lai": [self.dong_het.pk], "y_kien_chung": "Giữ chữ đã nhập"})
        self.assertContains(r, "Ghi lý do đề nghị giữ lại")
        self.assertContains(r, "Giữ chữ đã nhập")
        self.assertFalse(YKienGiuLai.objects.exists())
        self.gui(0, self.dong_het)
        self.gui(0)  # đổi ý: đồng ý hủy, dòng cũ vẫn còn
        self.assertFalse(YKienGiuLai.objects.get().giu_lai)
        with self.assertRaises(DatabaseError), transaction.atomic(), connection.cursor() as cur:
            cur.execute("DELETE FROM xet_huy_ykiengiulai")

    def test_ngang_nhau_thi_tam_giu_lai(self):
        self.ng.append(self.nguoi("tv5"))
        self.lap_hoi_dong(6)
        for i in range(6):
            self.gui(i, *([self.dong_het] if i < 3 else []))
        self.assertEqual(xh.tong_hop_y_kien(self.d, self.luu_tru), 1)
        self.dong_het.refresh_from_db()
        self.assertTrue(self.dong_het.giu_lai)
        self.assertIn("ngang nhau", self.dong_het.y_kien_hoi_dong)

    def test_ghi_ket_qua_hop_can_du_y_kien_tong_hop_va_m18_moi(self):
        self.lap_hoi_dong()
        self.tep(self.d, "QD_HOI_DONG", "M18")
        for i in range(4):
            self.gui(i)
        with self.assertRaisesMessage(ValidationError, "Người tv4"):
            xh.tong_hop_y_kien(self.d, self.luu_tru)
        with self.assertRaisesMessage(ValidationError, "Chưa có ý kiến của thành viên: Người tv4"):
            xh.ghi_ket_qua_hop(self.d, self.luu_tru)
        self.gui(4)
        with self.assertRaisesMessage(ValidationError, "chưa được tổng hợp"):
            xh.ghi_ket_qua_hop(self.d, self.luu_tru)
        xh.tong_hop_y_kien(self.d, self.luu_tru)
        with self.assertRaisesMessage(ValidationError, "In lại M18"):
            xh.ghi_ket_qua_hop(self.d, self.luu_tru)
        self.gui(4, self.dong_het)  # sửa ý kiến sau khi tổng hợp
        self.tep(self.d, "M18")
        with self.assertRaisesMessage(ValidationError, "chưa được tổng hợp"):
            xh.ghi_ket_qua_hop(self.d, self.luu_tru)
        xh.tong_hop_y_kien(self.d, self.luu_tru)
        self.tep(self.d, "M18")
        self.assertEqual(xh.ghi_ket_qua_hop(self.d, self.luu_tru).trang_thai, TT.DA_HOP)
        with self.assertRaisesMessage(ValidationError, "không ở bước"):
            self.gui(0)

    def test_thanh_vien_chua_co_tai_khoan(self):
        self.lap_hoi_dong(4)
        c = self.client
        c.force_login(self.luu_tru)
        them = reverse("dot_xet_huy_thanh_vien", args=[self.d.pk])
        c.post(them, {"vai_tro": "UY_VIEN", "ho_ten": "Người giấy"})  # thiếu chức vụ
        self.assertEqual(self.d.thanh_vien.count(), 4)
        c.post(them, {"vai_tro": "UY_VIEN", "ho_ten": "Người giấy", "chuc_vu": "Tin học"})
        giay = self.d.thanh_vien.get(ho_ten="Người giấy")
        url = reverse("hoi_dong_xet_huy_y_kien", args=[self.d.pk, giay.pk])
        self.assertContains(c.get(url), "phiếu ý kiến giấy")
        c.post(url, {})
        giay.refresh_from_db()
        self.assertEqual(giay.nguoi_ghi, self.luu_tru)
        for i in range(4):
            self.gui(i)
        xh.tong_hop_y_kien(self.d, self.luu_tru)
        # đổi thành phần Hội đồng: phải tổng hợp lại
        xh.bo_thanh_vien(self.d, giay.pk)
        self.d.refresh_from_db()
        self.assertIsNone(self.d.tong_hop_luc)
        # ghi tên trước, gắn tài khoản sau
        c.post(them, {"vai_tro": "UY_VIEN", "ho_ten": "Người tv4", "chuc_vu": "CV"})
        tv = self.d.thanh_vien.get(ho_ten="Người tv4")
        gan = reverse("dot_xet_huy_thanh_vien_gan", args=[self.d.pk, tv.pk])
        c.post(gan, {"nguoi_dung": self.ng[0].pk})  # đã là thành viên khác
        tv.refresh_from_db()
        self.assertIsNone(tv.nguoi_dung)
        c.post(gan, {"nguoi_dung": self.ng[4].pk})
        tv.refresh_from_db()
        self.assertEqual(tv.nguoi_dung, self.ng[4])

    def test_chi_chon_tai_khoan_cua_chi_nhanh(self):
        cr = DonVi.objects.create(ma="CR", ten="Chi nhánh khác", loai="CHI_NHANH", don_vi_cha=self.cn)
        ngoai = self.nguoi("ngoai", cr)
        self.assertNotIn(ngoai, xh.tai_khoan_chon_duoc(self.d))
        with self.assertRaisesMessage(ValidationError, "không thuộc chi nhánh"):
            xh.them_thanh_vien(self.d, ThanhVienHoiDong(ho_ten="x", chuc_vu="y", vai_tro="UY_VIEN", nguoi_dung=ngoai))
