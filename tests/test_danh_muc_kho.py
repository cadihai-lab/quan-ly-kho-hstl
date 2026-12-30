"""Kiểm thử giai đoạn 2: danh mục hồ sơ, thời hạn bảo quản, kho, hộp, nhãn M08."""
import io
import json
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, connection, transaction
from django.test import TestCase
from django.urls import reverse

from apps.danh_muc import dich_vu as dm
from apps.danh_muc.models import BangDanhMuc, LoaiHoSo
from apps.kho import dich_vu as kho
from apps.kho.models import DiChuyenHop, Hop, ViTri
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.models import NguoiDung, PhanCong, VaiTro
from apps.to_chuc.models import DonVi

MK = "MatKhauThu@2026"
TEP_1876 = Path(settings.BASE_DIR) / "du_lieu" / "danh_muc_qd1876.csv"


def tep_csv(noi_dung, ten="dm.csv"):
    return SimpleUploadedFile(ten, ("﻿" + noi_dung).encode("utf-8"), content_type="text/csv")


CSV_MAU = """stt,ma,nhom,ten,thoi_han
1,101,Nhóm A,Loại một,Vĩnh viễn
2,102,Nhóm A,Loại hai,05 năm
3,201,Nhóm B,Loại ba,Đến khi văn bản hết hiệu lực thi hành
"""


class CoSo(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cn = DonVi.objects.create(ma="CN", ten="Chi nhánh thử", loai="CHI_NHANH")
        cls.th = DonVi.objects.create(ma="TH", ten="Phòng Tổng hợp", loai="PHONG", don_vi_cha=cls.cn)
        cls.kt = DonVi.objects.create(ma="KT", ten="Phòng Kế toán", loai="PHONG", don_vi_cha=cls.cn)
        cls.luu_tru = cls.tao("luutru", "CAN_BO_LUU_TRU")
        cls.lanh_dao = cls.tao("lanhdao", "LANH_DAO_LUU_TRU")
        cls.ql_kho = cls.tao("qlkho", "QUAN_LY_KHO", pham_vi=cls.th)
        cls.ql_kho_kt = cls.tao("qlkhokt", "QUAN_LY_KHO", pham_vi=cls.kt)
        cls.nsd = cls.tao("nsd", "NGUOI_SU_DUNG")

    @classmethod
    def tao(cls, ten, vai_tro, pham_vi=None):
        u = NguoiDung(username=ten, ho_ten=ten.upper(), don_vi=cls.th, bat_buoc_doi_mat_khau=False)
        u.set_password(MK)
        u.save()
        PhanCong.objects.create(nguoi_dung=u, vai_tro=VaiTro.objects.get(ma=vai_tro), don_vi_pham_vi=pham_vi)
        return u

    def tao_bang(self, so="1/QĐ-THU", nguoi=None, thay_the=None):
        return BangDanhMuc.objects.create(so_quyet_dinh=so, ngay_quyet_dinh=date(2026, 7, 20), nguoi_ky="Giám đốc",
                                          hieu_luc_tu=date(2026, 7, 20), nguoi_tao=nguoi or self.luu_tru,
                                          thay_the=thay_the)


class PhanTichThoiHanTest(TestCase):
    def test_nhan_dang(self):
        V, N, K = LoaiHoSo.LoaiThoiHan.VINH_VIEN, LoaiHoSo.LoaiThoiHan.SO_NAM, LoaiHoSo.LoaiThoiHan.KHAC
        self.assertEqual(dm.phan_tich_thoi_han("Vĩnh viễn"), (V, None))
        self.assertEqual(dm.phan_tich_thoi_han("Vĩnh viễn."), (V, None))
        self.assertEqual(dm.phan_tich_thoi_han("05 năm"), (N, 5))
        self.assertEqual(dm.phan_tich_thoi_han("70 năm"), (N, 70))
        self.assertEqual(dm.phan_tich_thoi_han("Lưu trữ dữ liệu giám sát tối thiểu 90 ngày"), (K, None))


class NhapDanhMucTest(CoSo):
    def test_nhap_csv_hop_le(self):
        bang = self.tao_bang()
        self.client.force_login(self.luu_tru)
        r = self.client.post(reverse("danh_muc_nhap_tep", args=[bang.pk]), {"tep": tep_csv(CSV_MAU)})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(bang.loai_ho_so.count(), 3)
        self.assertEqual(bang.nhom.count(), 2)
        r3 = bang.loai_ho_so.get(ma="201")
        self.assertEqual(r3.loai_thoi_han, "KHAC")
        self.assertEqual(r3.thoi_han_nguyen_van, "Đến khi văn bản hết hiệu lực thi hành")
        self.assertTrue(NhatKyHeThong.objects.filter(hanh_dong="NHAP_DU_LIEU", doi_tuong_id=str(bang.pk)).exists())

    def test_mot_loi_thi_khong_nhap_dong_nao(self):
        bang = self.tao_bang()
        self.client.force_login(self.luu_tru)
        xau = CSV_MAU + "4,102,Nhóm B,Trùng mã,10 năm\n5,301,Nhóm B,Quá hạn,80 năm\n6,302,Nhóm B,Ngắn,1 năm\n"
        r = self.client.post(reverse("danh_muc_nhap_tep", args=[bang.pk]), {"tep": tep_csv(xau)})
        self.assertEqual(r.status_code, 200)
        loi = " ".join(r.context["loi"])
        self.assertIn("trùng", loi)
        self.assertIn("80 năm", loi)
        self.assertIn("1 năm", loi)
        self.assertEqual(bang.loai_ho_so.count(), 0)

    def test_thieu_cot(self):
        with self.assertRaises(ValidationError):
            dm.doc_tep(tep_csv("stt,ma,ten\n1,101,x\n"))

    def test_nhap_xlsx(self):
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.append(["STT", "Số và ký hiệu hồ sơ", "Nhóm", "Tên loại hồ sơ, tài liệu", "Thời hạn bảo quản"])
        ws.append([1, 101, "Nhóm A", "Loại một", "Vĩnh viễn"])
        ws.append([2, 102, "Nhóm A", "Loại hai", "20 năm"])
        buf = io.BytesIO()
        wb.save(buf)
        ds, loi = dm.kiem_tra_dong(dm.doc_tep(SimpleUploadedFile("dm.xlsx", buf.getvalue())))
        self.assertEqual(loi, [])
        self.assertEqual([d["ma"] for d in ds], ["101", "102"])
        self.assertEqual(ds[1]["so_nam"], 20)

    def test_tep_qd_1876_kem_theo_hop_le(self):
        """Tệp chép từ QĐ 1876 phải nhập được: 256 dòng, 23 nhóm, không lỗi."""
        with open(TEP_1876, "rb") as f:
            ds, loi = dm.kiem_tra_dong(dm.doc_tep(SimpleUploadedFile("qd1876.csv", f.read())))
        self.assertEqual(loi, [])
        self.assertEqual(len(ds), 256)
        self.assertEqual(len({d["nhom"] for d in ds}), 23)
        self.assertEqual(sum(d["loai"] == "VINH_VIEN" for d in ds), 52)
        self.assertEqual({d["ma"] for d in ds if d["loai"] == "KHAC"}, {"101", "1513"})

    def test_nguoi_khong_quyen_khong_nhap_duoc(self):
        bang = self.tao_bang()
        self.client.force_login(self.nsd)
        r = self.client.post(reverse("danh_muc_nhap_tep", args=[bang.pk]), {"tep": tep_csv(CSV_MAU)})
        self.assertEqual(r.status_code, 403)


class BanHanhTest(CoSo):
    def nhap(self, bang, nguoi=None):
        ds, loi = dm.kiem_tra_dong(dm.doc_tep(tep_csv(CSV_MAU)))
        dm.nhap_vao_bang(bang, ds, nguoi or self.luu_tru)

    def test_nguoi_nhap_khong_tu_ghi_nhan(self):
        bang = self.tao_bang(nguoi=self.lanh_dao)
        self.nhap(bang)
        with self.assertRaises(ValidationError):
            dm.ghi_nhan_ban_hanh(bang, self.lanh_dao)

    def test_ghi_nhan_qua_giao_dien_can_xac_nhan_doi_chieu(self):
        bang = self.tao_bang()
        self.nhap(bang)
        self.client.force_login(self.lanh_dao)
        self.client.post(reverse("danh_muc_ghi_nhan", args=[bang.pk]))
        bang.refresh_from_db()
        self.assertEqual(bang.trang_thai, "NHAP")
        self.client.post(reverse("danh_muc_ghi_nhan", args=[bang.pk]),
                         {"da_doi_chieu": "1", "dau_van": dm.dau_van(bang)})
        bang.refresh_from_db()
        self.assertEqual(bang.trang_thai, "HIEU_LUC")
        self.assertEqual(bang.nguoi_ghi_nhan, self.lanh_dao)

    def test_khoa_sau_ban_hanh_o_ung_dung_va_csdl(self):
        bang = self.tao_bang()
        self.nhap(bang)
        dm.ghi_nhan_ban_hanh(bang, self.lanh_dao)
        dong = bang.loai_ho_so.first()
        dong.ten = "sửa"
        with self.assertRaises(ValidationError):
            dong.save()
        for sql in ("UPDATE danh_muc_loaihoso SET so_nam = 3 WHERE bang_id = %s",
                    "DELETE FROM danh_muc_loaihoso WHERE bang_id = %s",
                    "UPDATE danh_muc_bangdanhmuc SET nguoi_ky = 'khác' WHERE id = %s",
                    "DELETE FROM danh_muc_bangdanhmuc WHERE id = %s"):
            with self.subTest(sql=sql), self.assertRaises(DatabaseError), transaction.atomic():
                with connection.cursor() as c:
                    c.execute(sql, [bang.pk])
        with self.assertRaises(ValidationError):
            dm.nhap_vao_bang(bang, [], self.luu_tru)
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("danh_muc_loai_sua", args=[dong.pk]))
        self.assertEqual(r.status_code, 302)

    def test_phien_ban_moi_thay_the_phien_ban_cu(self):
        cu = self.tao_bang("1/QĐ-CU")
        self.nhap(cu)
        dm.ghi_nhan_ban_hanh(cu, self.lanh_dao)
        moi = self.tao_bang("2/QĐ-MOI")
        self.nhap(moi)
        with self.assertRaises(ValidationError):  # chưa chọn thay thế
            dm.ghi_nhan_ban_hanh(moi, self.lanh_dao)
        BangDanhMuc.objects.filter(pk=moi.pk).update(thay_the=cu)
        moi.refresh_from_db()
        dm.ghi_nhan_ban_hanh(moi, self.lanh_dao)
        cu.refresh_from_db()
        self.assertEqual(cu.trang_thai, "HET_HIEU_LUC")
        self.assertEqual(cu.loai_ho_so.count(), 3)  # dòng cũ vẫn còn cho hồ sơ đã gắn
        self.assertEqual(set(dm.loai_ho_so_hieu_luc().values_list("bang_id", flat=True)), {moi.pk})

    def test_rang_buoc_so_nam(self):
        bang = self.tao_bang()
        self.nhap(bang)
        d = bang.loai_ho_so.get(ma="102")
        d.so_nam = 80
        with self.assertRaises(ValidationError):
            d.full_clean()
        with self.assertRaises(DatabaseError), transaction.atomic():
            LoaiHoSo.objects.filter(pk=d.pk).update(loai_thoi_han="VINH_VIEN")  # còn so_nam → vi phạm CHECK

    def test_trang_danh_muc_hien_thi(self):
        bang = self.tao_bang()
        self.nhap(bang)
        self.client.force_login(self.nsd)  # người sử dụng chỉ có quyền xem? -> không
        self.assertEqual(self.client.get(reverse("danh_muc_ds")).status_code, 403)
        self.client.force_login(self.luu_tru)
        for ten, args in [("danh_muc_ds", []), ("danh_muc_chi_tiet", [bang.pk]), ("danh_muc_them", []),
                          ("danh_muc_sua", [bang.pk]), ("danh_muc_nhap_tep", [bang.pk]),
                          ("danh_muc_xuat_csv", [bang.pk])]:
            with self.subTest(ten=ten):
                self.assertEqual(self.client.get(reverse(ten, args=args)).status_code, 200)
        r = self.client.get(reverse("danh_muc_chi_tiet", args=[bang.pk]), {"q": "hai"})
        self.assertEqual([x.ma for x in r.context["ds"]], ["102"])

    def test_tai_len_ban_quet_chi_nhan_pdf(self):
        self.client.force_login(self.luu_tru)
        du_lieu = {"so_quyet_dinh": "9/QĐ", "ngay_quyet_dinh": "2026-07-20", "nguoi_ky": "GĐ",
                   "hieu_luc_tu": "2026-07-20"}
        r = self.client.post(reverse("danh_muc_them"),
                             {**du_lieu, "tep_quyet_dinh": SimpleUploadedFile("a.pdf", b"khong phai pdf")})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(BangDanhMuc.objects.filter(so_quyet_dinh="9/QĐ").exists())


class KhoTest(CoSo):
    def setUp(self):
        self.kho = ViTri(ma="K1", ten="Kho 1", loai="KHO", don_vi_quan_ly=self.th, ten_phong="Phông thử")
        self.kho.full_clean()
        self.kho.save()
        self.gia = ViTri.objects.create(ma="K1-G1", ten="Giá 1", loai="GIA", vi_tri_cha=self.kho, suc_chua_hop=2)
        self.ngan1 = ViTri.objects.create(ma="K1-G1-N1", ten="Ngăn 1", loai="NGAN", vi_tri_cha=self.gia)
        self.ngan2 = ViTri.objects.create(ma="K1-G1-N2", ten="Ngăn 2", loai="NGAN", vi_tri_cha=self.gia)
        self.kho2 = ViTri.objects.create(ma="K2", ten="Kho 2", loai="KHO", don_vi_quan_ly=self.kt)
        self.ngan_k2 = ViTri.objects.create(ma="K2-N1", ten="Ngăn K2", loai="NGAN", vi_tri_cha=self.kho2)

    def hop(self, ma, vi_tri):
        return kho.tao_hop(Hop(ma=ma, vi_tri=vi_tri, don_vi=self.th), self.ql_kho)

    def test_kho_goc_tu_tinh(self):
        self.assertEqual(self.ngan1.kho_id, self.kho.pk)
        self.assertIsNone(self.kho.kho_id)

    def test_cay_khong_vong_va_kho_la_goc(self):
        self.gia.vi_tri_cha = self.ngan1
        with self.assertRaises(ValidationError):
            self.gia.full_clean()
        v = ViTri(ma="X", ten="X", loai="GIA")
        with self.assertRaises(ValidationError):
            v.full_clean()
        v = ViTri(ma="k1", ten="Trùng", loai="KHO", don_vi_quan_ly=self.th)
        with self.assertRaises(ValidationError):  # trùng mã không phân biệt hoa thường
            v.full_clean()

    def test_suc_chua_tinh_ca_cap_duoi(self):
        self.hop("H1", self.ngan1)
        self.hop("H2", self.ngan2)
        with self.assertRaises(ValidationError):
            self.hop("H3", self.ngan1)
        self.assertEqual(self.gia.so_hop(), 2)

    def test_di_chuyen_trong_cung_gia_khi_gia_day(self):
        h1 = self.hop("H1", self.ngan1)
        self.hop("H2", self.ngan1)
        kho.di_chuyen_hop(h1, self.ngan2, "Sắp xếp lại", self.ql_kho)  # cùng giá: không tăng số hộp của giá
        h1.refresh_from_db()
        self.assertEqual(h1.vi_tri, self.ngan2)
        self.assertEqual(h1.lich_su.count(), 2)
        self.assertTrue(NhatKyHeThong.objects.filter(hanh_dong="DI_CHUYEN", doi_tuong_id=str(h1.pk)).exists())

    def test_di_chuyen_vao_gia_day_bi_chan_va_can_ly_do(self):
        self.hop("H1", self.ngan1)
        self.hop("H2", self.ngan1)
        h3 = self.hop("H3", self.ngan_k2)
        with self.assertRaises(ValidationError):
            kho.di_chuyen_hop(h3, self.ngan2, "Chuyển", self.ql_kho)
        with self.assertRaises(ValidationError):
            kho.di_chuyen_hop(h3, self.kho2, "  ", self.ql_kho)

    def test_lich_su_khong_sua_xoa_duoc(self):
        h1 = self.hop("H1", self.ngan1)
        d = h1.lich_su.first()
        with self.assertRaises(ValidationError):
            d.save()
        for sql in ("UPDATE kho_dichuyenhop SET ly_do='x' WHERE id=%s", "DELETE FROM kho_dichuyenhop WHERE id=%s",
                    "DELETE FROM kho_hop WHERE id=%s"):
            with self.subTest(sql=sql), self.assertRaises(DatabaseError), transaction.atomic():
                with connection.cursor() as c:
                    c.execute(sql, [d.pk if "dichuyen" in sql else h1.pk])
        with self.assertRaises(ValidationError):
            h1.delete()

    def test_the_kho_dem_ke_va_tang_dang_dung(self):
        ke = ViTri.objects.create(ma="K1-G1-K1", ten="Kệ 1", loai="KE", vi_tri_cha=self.gia)
        ViTri.objects.create(ma="K1-G1-K1-T1", ten="T1", loai="NGAN", vi_tri_cha=ke)
        ViTri.objects.create(ma="K1-G1-K1-T2", ten="T2", loai="NGAN", vi_tri_cha=ke, con_su_dung=False)
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("kho_ds"))
        k = next(k for k in r.context["ds_kho"] if k["kho"].pk == self.kho.pk)
        self.assertEqual((k["so_ke"], k["so_tang"]), (1, 3))  # ngăn 1, ngăn 2, T1; T2 ngừng sử dụng không đếm
        self.assertContains(r, "<span>kệ</span>", html=False)

    def test_pham_vi_kho_theo_don_vi_quan_ly(self):
        self.client.force_login(self.ql_kho)  # phạm vi Phòng Tổng hợp
        r = self.client.get(reverse("kho_ds"))
        ma = {k["kho"].ma for k in r.context["ds_kho"]}
        # Bảng dãy, kệ, tầng của từng kho tải riêng khi mở (?cay=<id kho>), chỉ cho kho trong phạm vi.
        for k in r.context["ds_kho"]:
            rc = self.client.get(reverse("kho_ds"), {"cay": k["kho"].pk}, headers={"X-Cay-Kho": "1"})
            self.assertTemplateUsed(rc, "kho/_cay_kho.html")
            ma |= {v.ma for v, *_ in rc.context["cay"]}
        self.assertIn("K1", ma)
        self.assertNotIn("K2", ma)
        self.assertEqual(self.client.get(reverse("kho_ds"), {"cay": self.kho2.pk}).status_code, 404)
        self.assertContains(self.client.get(reverse("kho_ds"), {"cay": self.kho.pk}), "Về sơ đồ kho")
        self.assertEqual(self.client.get(reverse("vi_tri_chi_tiet", args=[self.kho2.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("vi_tri_chi_tiet", args=[self.kho.pk])).status_code, 200)

    def test_quet_qr_mo_thang_hop(self):
        h1 = self.hop("H1", self.ngan1)
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("hop_ds"), {"q": "h1"})
        self.assertRedirects(r, reverse("hop_chi_tiet", args=[h1.pk]))

    def test_nhan_m08(self):
        h1 = self.hop("H1", self.ngan1)
        h_kt = kho.tao_hop(Hop(ma="HKT", vi_tri=self.ngan_k2, don_vi=self.kt), self.ql_kho_kt)
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("hop_nhan"), {"id": [h1.pk, h_kt.pk]})
        self.assertContains(r, "HỘP SỐ")
        self.assertContains(r, "Phông thử")
        self.assertContains(r, "<svg")
        self.assertEqual(len(r.context["nhan"]), 1)  # hộp kho ngoài phạm vi bị loại
        self.assertTrue(NhatKyHeThong.objects.filter(hanh_dong="IN_NHAN").exists())

    def test_giao_dien_kho(self):
        h1 = self.hop("H1", self.ngan1)
        self.client.force_login(self.ql_kho)
        for ten, args in [("kho_ds", []), ("vi_tri_them", []), ("vi_tri_sua", [self.gia.pk]), ("hop_ds", []),
                          ("hop_them", []), ("hop_chi_tiet", [h1.pk]), ("hop_sua", [h1.pk])]:
            with self.subTest(ten=ten):
                self.assertEqual(self.client.get(reverse(ten, args=args)).status_code, 200)
        r = self.client.post(reverse("hop_them"), {"loai": "HOP", "ma": "h9", "vi_tri": self.ngan2.pk,
                                                   "don_vi": self.th.pk})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Hop.objects.filter(ma="H9").exists())
        r = self.client.post(reverse("hop_di_chuyen", args=[h1.pk]), {"den_vi_tri": self.ngan2.pk, "ly_do": "x"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(DiChuyenHop.objects.filter(hop=h1).count(), 2)

    def test_khong_ngung_vi_tri_con_hop(self):
        self.hop("H1", self.ngan1)
        self.client.force_login(self.ql_kho)
        r = self.client.post(reverse("vi_tri_sua", args=[self.ngan1.pk]), {
            "loai": "NGAN", "ma": "K1-G1-N1", "ten": "Ngăn 1", "vi_tri_cha": self.gia.pk})
        self.assertEqual(r.status_code, 200)
        self.ngan1.refresh_from_db()
        self.assertTrue(self.ngan1.con_su_dung)


class SoDoKhoTest(KhoTest):
    def so_do(self, **kw):
        d = {"khung": [0, 0, 500, 300], "net": [{"d": "M0 0 H500 V300 H0 Z", "day": 4}],
             "chu": [{"x": 10, "y": 20, "noi_dung": "Cửa"}],
             "o": [{"ma": "k1-g1", "x": 50, "y": 50, "w": 40, "h": 100, "nhan": "G1"}], "o_trong": []}
        d.update(kw)
        return d

    def test_kiem_tra_so_do(self):
        self.assertEqual(kho.kiem_tra_so_do(self.kho, self.so_do()), [])
        self.assertTrue(kho.kiem_tra_so_do(self.gia, self.so_do()))  # chỉ gắn ở cấp Kho
        loi = kho.kiem_tra_so_do(self.kho, self.so_do(net=[{"d": "M0 0\"/><script>x</script>"}]))
        self.assertIn("Nét 1", loi[0])
        loi = kho.kiem_tra_so_do(self.kho, self.so_do(o=[{"ma": "K2-N1", "x": 1, "y": 1, "w": 1, "h": 1}]))
        self.assertIn("không phải vị trí của kho", loi[0])  # vị trí của kho khác
        self.assertTrue(kho.kiem_tra_so_do(self.kho, self.so_do(khung=[0, 0, 0, 10])))
        self.assertTrue(kho.kiem_tra_so_do(self.kho, self.so_do(la=1)))

    def test_luu_va_hien_tren_trang(self):
        self.client.force_login(self.ql_kho)
        self.assertNotContains(self.client.get(reverse("vi_tri_chi_tiet", args=[self.kho.pk])), 'data-so-do=')
        with self.assertRaises(ValidationError):
            kho.luu_so_do(self.kho, self.so_do(khung=None), self.ql_kho)
        kho.luu_so_do(self.kho, self.so_do(), self.ql_kho)
        self.kho.refresh_from_db()
        self.assertEqual(self.kho.so_do["o"][0]["ma"], "K1-G1")
        self.hop("H1", self.ngan1)
        s = kho.so_lieu_so_do(self.kho, self.ngan2)
        self.assertEqual((s["K1-G1"]["hop"], s["K1-G1"]["tang"], s["K1-G1"]["chon"]), (1, 2, True))
        self.assertFalse(kho.so_lieu_so_do(self.kho, self.kho)["K1-G1"]["chon"])
        self.client.force_login(self.ql_kho)
        r = self.client.get(reverse("vi_tri_chi_tiet", args=[self.ngan1.pk]))
        self.assertContains(r, 'id="so-do-du-lieu"')
        # trang Kho: sơ đồ của từng kho ở đầu trang
        r = self.client.get(reverse("kho_ds"))
        self.assertContains(r, f'data-so-do="so-do-{self.kho.pk}"')
        self.assertContains(r, f'id="so-do-{self.kho.pk}"')


class SoDoHonRoTest(TestCase):
    def test_so_do_hon_ro_hop_le_khi_du_ke(self):
        import importlib
        from django.apps import apps
        from apps.kho import dich_vu
        mg = importlib.import_module("apps.kho.migrations.0006_so_do_hon_ro")
        du_lieu = json.loads((Path(mg.__file__).resolve().parent.parent / "du_lieu" / "so_do_hon_ro.json").read_text("utf-8"))
        kho = ViTri.objects.create(ma="HR", ten="Kho Hòn Rớ", loai="KHO")
        cha = ViTri.objects.create(ma="HR-P", ten="P", loai="PHONG", vi_tri_cha=kho)
        mg.nap(apps, None)
        kho.refresh_from_db()
        self.assertIsNone(kho.so_do)  # thiếu kệ: không nạp
        for o in du_lieu["o"]:
            ViTri.objects.create(ma=o["ma"], ten=o["ma"], loai="KE", vi_tri_cha=cha)
        mg.nap(apps, None)
        kho.refresh_from_db()
        self.assertEqual(len(kho.so_do["o"]), 55)
        self.assertEqual(dich_vu.kiem_tra_so_do(kho, kho.so_do), [])

    def test_hon_ro_day_11_dao_thu_tu_va_bot_tang(self):
        import copy
        import importlib
        from django.apps import apps
        from apps.kho import dich_vu
        mg6 = importlib.import_module("apps.kho.migrations.0006_so_do_hon_ro")
        mg7 = importlib.import_module("apps.kho.migrations.0007_hon_ro_day_11")
        du_lieu = json.loads((Path(mg6.__file__).resolve().parent.parent / "du_lieu" / "so_do_hon_ro.json").read_text("utf-8"))
        cu = copy.deepcopy(du_lieu)  # bố trí cũ đang có trên bản chạy thật: K05 bên trái
        for o in cu["o"]:
            if o["ma"] in mg7.X_CU:
                o["x"] = mg7.X_CU[o["ma"]]
        kho = ViTri.objects.create(ma="HR", ten="Kho Hòn Rớ", loai="KHO", so_do=cu)
        cha = ViTri.objects.create(ma="HR-P", ten="P", loai="PHONG", vi_tri_cha=kho)
        ke = {}
        for o in du_lieu["o"]:
            ke[o["ma"]] = ViTri.objects.create(ma=o["ma"], ten=o["ma"], loai="KE", vi_tri_cha=cha)
        for ma in ("HR-D11-K01", "HR-D11-K05", "HR-D11-K02"):
            for t in range(1, 7 if ma != "HR-D11-K02" else 6):
                ViTri.objects.create(ma=f"{ma}-T{t:02d}", ten="t", loai="NGAN", vi_tri_cha=ke[ma])
        mg7.cap_nhat(apps, None)
        kho.refresh_from_db()
        x = {o["ma"]: o["x"] for o in kho.so_do["o"]}
        self.assertLess(x["HR-D11-K01"], x["HR-D11-K02"])
        self.assertLess(x["HR-D11-K04"], x["HR-D11-K05"])
        self.assertFalse(ViTri.objects.get(ma="HR-D11-K01-T06").con_su_dung)
        self.assertFalse(ViTri.objects.get(ma="HR-D11-K05-T06").con_su_dung)
        s = dich_vu.so_lieu_so_do(kho)
        self.assertEqual((s["HR-D11-K01"]["tang"], s["HR-D11-K05"]["tang"], s["HR-D11-K02"]["tang"]), (5, 5, 5))
        mg7.cap_nhat(apps, None)  # chạy lại: không đổi gì
        kho.refresh_from_db()
        self.assertEqual({o["ma"]: o["x"] for o in kho.so_do["o"]}, x)
        # 0008: người dùng xác nhận lại K05 bên trái, K01 bên phải; số tầng giữ nguyên
        mg8 = importlib.import_module("apps.kho.migrations.0008_hon_ro_day_11_tra_lai")
        mg8.tra_lai(apps, None)
        kho.refresh_from_db()
        x = {o["ma"]: o["x"] for o in kho.so_do["o"]}
        self.assertGreater(x["HR-D11-K01"], x["HR-D11-K05"])
        self.assertEqual({o["ma"]: o["x"] for o in du_lieu["o"] if o["ma"] in mg8.X_DUNG}, mg8.X_DUNG)
        self.assertEqual(dich_vu.so_lieu_so_do(kho)["HR-D11-K05"]["tang"], 5)


class VeSoDoTest(KhoTest):
    """Trang tự vẽ sơ đồ: quyền, tạo dãy/kệ/tầng từ bản vẽ, đổi số tầng, chống ghi đè."""

    def setUp(self):
        super().setUp()
        self.url = reverse("ve_so_do", args=[self.kho.pk])
        self.client.force_login(self.ql_kho)

    def goi(self, **kw):
        self.kho.refresh_from_db()
        d = {"phien_ban": self.kho.ngay_cap_nhat.isoformat(),
             "so_do": {"khung": [0, 0, 500, 300], "net": [], "chu": [], "o_trong": [],
                       "o": [{"ma": "K1-G1", "x": 50, "y": 50, "w": 40, "h": 100, "nhan": "G1"}]}}
        d.update(kw)
        return d

    def gui(self, d):
        return self.client.post(self.url, json.dumps(d), content_type="application/json")

    def them(self):
        d = self.goi(them_phong=[{"ma": "K1-L2", "ten": "Tầng nhà 2"}],
                     them_day=[{"ma": "K1-D05", "ten": "Dãy kệ 05", "cha": "K1-L2"}],
                     them_ke=[{"ma": f"K1-D05-K0{i}", "ten": f"Kệ 0{i} - D05", "cha": "K1-D05", "tang": 3} for i in (1, 2)])
        d["so_do"]["o"] += [{"ma": f"K1-D05-K0{i}", "x": 100 * i, "y": 50, "w": 90, "h": 40, "nhan": f"K0{i}"} for i in (1, 2)]
        return d

    def test_quyen(self):
        self.assertContains(self.client.get(self.url), 'id="vsd-ban"')
        self.assertContains(self.client.get(reverse("kho_ds")), self.url)
        for u in (self.nsd, self.ql_kho_kt):  # không có quyền; có quyền nhưng ngoài phạm vi
            self.client.force_login(u)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.assertEqual(self.gui(self.goi()).status_code, 403)
            self.assertNotIn(self.url, self.client.get(reverse("kho_ds")).content.decode())
        self.kho.refresh_from_db()
        self.assertIsNone(self.kho.so_do)

    def test_ve_them_day_tao_vi_tri(self):
        r = self.gui(self.them())
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["them"], {"day": 1, "ke": 2, "tang": 6})
        t = ViTri.objects.get(ma="K1-D05-K02-T03")
        self.assertEqual((t.ten, t.loai, t.kho_id), ("Tầng 03 - K02 - D05", "NGAN", self.kho.pk))
        self.assertEqual([v.ma for v in t.ds_to_tien()], ["K1-D05-K02", "K1-D05", "K1-L2", "K1"])
        self.kho.refresh_from_db()
        self.assertEqual(len(self.kho.so_do["o"]), 3)
        ke = next(k for k in self.client.get(self.url).context["du_lieu"]["ke"] if k["ma"] == "K1-D05-K01")
        self.assertEqual([t["ma"][-3:] for t in ke["ds_tang"]], ["T01", "T02", "T03"])  # từ trên xuống dưới
        self.assertTrue(NhatKyHeThong.objects.filter(mo_ta__contains="Vẽ sơ đồ mặt bằng (thêm 1 dãy, 2 kệ, 6 tầng kệ)").exists())

    def test_co_loi_thi_khong_luu_gi(self):
        n = ViTri.objects.count()
        for sua in ({"ma": "K2-D05-K01"}, {"tang": 0}, {"tang": 99}, {"tang": "3"}, {"cha": "K2"}, {"ma": "K1-D05-K02"}, {"ten": ""}):
            d = self.them()
            d["them_ke"][0].update(sua)
            self.assertEqual(self.gui(d).status_code, 400, sua)
        d = self.them()
        d["so_do"]["net"] = [{"d": "M0 0\"/><script>"}]  # bản vẽ sai sau khi đã tạo vị trí: hoàn tác hết
        self.assertEqual(self.gui(d).status_code, 400)
        for sai in ("x", [], {"phien_ban": 1}, self.goi(so_do=None), self.goi(them_ke={"a": 1}), self.goi(doi_tang=[1])):
            self.assertIn(self.gui(sai).status_code, (400, 409), sai)
        self.assertEqual(ViTri.objects.count(), n)
        self.kho.refresh_from_db()
        self.assertIsNone(self.kho.so_do)

    def test_ban_cu_khong_ghi_de(self):
        cu = self.goi()
        self.assertEqual(self.gui(self.goi()).status_code, 200)
        r = self.gui(cu)
        self.assertEqual((r.status_code, r.json()["cu"]), (409, True))

    def test_doi_so_tang(self):
        self.assertEqual(self.gui(self.them()).status_code, 200)
        tang = lambda: list(ViTri.objects.filter(ma__startswith="K1-D05-K01-T", con_su_dung=True)  # noqa: E731
                            .order_by("ma").values_list("ma", flat=True))
        self.assertEqual(self.gui(self.goi(doi_tang={"K1-D05-K01": 5})).status_code, 200)
        self.assertEqual(tang()[-1], "K1-D05-K01-T05")
        self.hop("H9", ViTri.objects.get(ma="K1-D05-K01-T04"))
        r = self.gui(self.goi(doi_tang={"K1-D05-K01": 3}))  # tầng 4 còn hộp: không bớt, tầng 5 cũng giữ nguyên
        self.assertEqual(r.status_code, 400)
        self.assertIn("K1-D05-K01-T04", r.json()["loi"][0])
        self.assertEqual(len(tang()), 5)
        self.assertEqual(self.gui(self.goi(doi_tang={"K1-D05-K01": 4})).status_code, 200)
        self.assertEqual(len(tang()), 4)
        self.assertEqual(self.gui(self.goi(doi_tang={"K1-D05-K01": 5})).status_code, 200)  # dùng lại tầng 5 cũ
        self.assertEqual(ViTri.objects.filter(ma__startswith="K1-D05-K01-T").count(), 5)
