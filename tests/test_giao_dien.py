"""Kiểm thử khung giao diện mới và trang Tổng quan. Dữ liệu thử tự đặt."""
from django.urls import reverse
from apps.ho_so.models import HoSo

from .test_khai_thac import KhaiThacCoSo


class TongQuanTest(KhaiThacCoSo):
    def _so(self, r, ten):
        return next(t["so"] for t in r.context["the_so"] if t["ten"] == ten)

    def test_so_lieu_theo_pham_vi(self):
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("trang_chu"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual((self._so(r, "Hồ sơ đang quản lý"), self._so(r, "Trong kho")), (2, 2))
        # Người dùng phòng khác không thấy hồ sơ của phòng TH trên trang tổng quan
        self.client.force_login(self.nguoi_dung)
        r = self.client.get(reverse("trang_chu"))
        self.assertEqual(self._so(r, "Hồ sơ đang quản lý"), 0)

    def test_viec_can_xu_ly_theo_vai_tro(self):
        p = self.phieu()
        from apps.khai_thac import dich_vu as kt

        kt.gui(p, p.nguoi_lap)
        self.client.force_login(self.ql_kho)
        viec = {v["ten"]: v["so"] for v in self.client.get(reverse("trang_chu")).context["viec"]}
        self.assertEqual(viec["Phiếu yêu cầu chờ kiểm tra"], 1)
        self.assertNotIn("Phiếu yêu cầu chờ duyệt", viec)
        self.client.force_login(self.lanh_dao)
        viec = {v["ten"]: v["so"] for v in self.client.get(reverse("trang_chu")).context["viec"]}
        self.assertEqual(viec["Phiếu yêu cầu chờ duyệt"], 0)

    def test_menu_an_theo_quyen(self):
        self.client.force_login(self.nguoi_dung)
        html = self.client.get(reverse("trang_chu")).content.decode()
        self.assertIn('id="thanh-ben"', html)
        self.assertNotIn(reverse("nhat_ky_ds"), html)
        self.assertNotIn(reverse("bao_cao_thong_ke"), html)

    def test_trang_khong_dang_nhap_khong_co_khung(self):
        r = self.client.get(reverse("dang_nhap"))
        self.assertNotContains(r, 'id="thanh-ben"')
        self.assertContains(r, "trang-dang-nhap")


class NhanTangQrTest(KhaiThacCoSo):
    def test_in_nhan_qr_tang_va_quyen(self):
        from apps.kho.models import ViTri

        k = ViTri.objects.get(ma="K1")
        ViTri.objects.create(ma="K1-N2", ten="Ngăn 2", loai="NGAN", vi_tri_cha=k, con_su_dung=False)
        url = reverse("vi_tri_nhan_qr", args=[k.pk])
        self.client.force_login(self.ql_kho)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual([n["vt"].ma for n in r.context["nhan"]], ["K1-N1"])  # bỏ tầng ngừng sử dụng
        self.assertContains(r, "<svg")
        self.client.force_login(self.nguoi_dung)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_o_quet_qr_co_tren_trang_kiem_ke(self):
        self.client.force_login(self.ql_kho)
        self.assertContains(self.client.get(reverse("hop_ds")), "data-quet-qr")


class LoiCsrfTest(KhaiThacCoSo):
    def test_trang_loi_csrf_tieng_viet(self):
        from django.test import Client

        c = Client(enforce_csrf_checks=True)
        r = c.post(reverse("dang_nhap"), {"username": "x", "password": "y"})
        self.assertEqual(r.status_code, 403)
        self.assertContains(r, "Mở lại trang đăng nhập", status_code=403)

    def test_bieu_do_tong_quan(self):
        self.client.force_login(self.luu_tru)
        bd = self.client.get(reverse("trang_chu")).context["bd"]
        self.assertEqual(bd["tong"], 2)
        self.assertEqual(sum(d["so"] for d in bd["theo_dv"]), 2)
        self.assertEqual(sum(p["so"] for p in bd["thoi_han"]), 2)
        self.assertEqual(bd["thoi_han"][-1]["pt_cuoi"], 100)


class KhoThongKeGiaoDienTest(KhaiThacCoSo):
    def test_tim_ho_so_tren_so_do(self):
        self.client.force_login(self.ql_kho)
        hs = self.hs[0]
        r = self.client.get(reverse("kho_ds"), {"tim": hs.ma.lower()})
        self.assertEqual(r.context["tim_thay"], hs)
        self.assertEqual(r.context["vt_tim"], self.hop.vi_tri)
        self.assertContains(r, "Vị trí được tô đậm")
        r = self.client.get(reverse("kho_ds"), {"tim": "KHONG-CO-MA-NAY"})
        self.assertIsNone(r.context["tim_thay"])
        self.assertContains(r, "Không thấy hồ sơ")

    def test_trang_vi_tri_liet_ke_ho_so_va_ten_ngan(self):
        self.client.force_login(self.ql_kho)
        vt = self.hop.vi_tri
        self.assertEqual(vt.ten_ngan, vt.ten.split(" - ")[0])
        r = self.client.get(reverse("vi_tri_chi_tiet", args=[vt.pk]))
        self.assertContains(r, 'id="ho-so-o-day"')
        self.assertContains(r, self.hs[0].tieu_de[:30])

    def test_thong_ke_giu_du_bang_va_co_bieu_do(self):
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("bao_cao_thong_ke"))
        for chu in ("Theo đơn vị", "Hoạt động nghiệp vụ", "Theo năm kết thúc", "Chờ tiêu hủy", "Số tờ/trang",
                    "Hồ sơ tiếp nhận nộp lưu", "Đợt kiểm kê hoàn tất", "Hết hạn, chưa xét hủy", "Phiếu quá hạn trả"):
            self.assertContains(r, chu)
        self.assertEqual(r.context["bd"]["tong"], r.context["sl"]["tong_dv"]["tong"])


class BieuDoTuongTacTest(KhaiThacCoSo):
    """Bấm vào biểu đồ mở danh sách có đúng số hồ sơ như con số trên biểu đồ."""

    def _dem(self, url):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200, url)
        return r.context["trang"].paginator.count

    def _kiem_tra_ho_so(self, bd):
        for d in bd["theo_dv"] + bd["theo_nam"] + bd["thoi_han"]:
            self.assertIn("trang_thai=DANG_QUAN_LY", d["url"])
            self.assertEqual(self._dem(d["url"]), d["so"], d)

    def test_tong_quan(self):
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("trang_chu"))
        bd = r.context["bd"]
        self.assertTrue(bd["theo_nam"] and bd["thoi_han"])
        self._kiem_tra_ho_so(bd)
        self.assertContains(r, 'class="bd-cot-muc bd-bam"')
        self.assertContains(r, "<svg")

    def test_thong_ke(self):
        self.client.force_login(self.luu_tru)
        bd = self.client.get(reverse("bao_cao_thong_ke")).context["bd"]
        self._kiem_tra_ho_so(bd)
        dich = ["dot_nop_luu_ds", "nhap_kho_ds", "ho_so_ds", "phieu_ds", "ho_so_ds"]
        for d, ten in zip(bd["hoat_dong"], dich):
            self.assertTrue(d["url"].startswith(reverse(ten)), d)
            r = self.client.get(d["url"])
            self.assertEqual(r.status_code, 200, d)
            self.assertContains(r, "trong kỳ")

    def test_loc_thoi_han_khac_gom_chua_co(self):
        self.client.force_login(self.luu_tru)
        hs = self.hs[0]
        HoSo.objects.filter(pk=hs.pk).update(thoi_han_loai="")
        url = reverse("ho_so_ds") + "?trang_thai=DANG_QUAN_LY&thoi_han=KHAC"
        self.assertIn(hs, list(self.client.get(url).context["trang"]))

    def test_ky_sai_bi_bo_qua(self):
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("dot_nop_luu_ds"), {"tu": "2026-13-01", "den": "x"})
        self.assertIsNone(r.context["ky"])
        self.assertNotContains(r, "Bỏ lọc kỳ")

    def test_the_so_thong_ke_bam_duoc(self):
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("bao_cao_thong_ke"))
        lk, sl = r.context["lk_the"], r.context["sl"]
        self.assertEqual(set(lk), {"quan_ly", "vinh_vien", "co_thoi_han", "het_han", "qua_han"})
        for k, so in (("quan_ly", sl["tong_dv"].get("tong", 0)), ("vinh_vien", sl["tong_dv"].get("vinh_vien", 0)),
                      ("co_thoi_han", sl["tong_dv"].get("co_thoi_han", 0))):
            self.assertContains(r, f'href="{lk[k]}"'.replace("&", "&amp;"))
            self.assertEqual(self._dem(lk[k]), so, k)
        self.assertEqual(self.client.get(lk["het_han"]).context["so_het_han"], sl["hien_tai"]["het_han_chua_xet"])
        self.assertEqual(self._dem(lk["qua_han"]), sl["hien_tai"]["qua_han_tra"])


class HuongDanVaiTroTest(KhaiThacCoSo):
    """Nút Hướng dẫn: nội dung hướng dẫn theo vai trò, địa chỉ đúng, chữ chỉ vào nút còn có trong giao diện."""

    def test_du_lieu_cho_nguoi_da_dang_nhap(self):
        self.client.force_login(self.luu_tru)
        r = self.client.get(reverse("huong_dan_du_lieu"))
        self.assertEqual(r.status_code, 200)
        ds = r.json()["ds"]
        self.assertGreaterEqual(len(ds), 7)
        self.assertTrue(ds[0]["cua_ban"])  # vai trò của bạn xếp đầu
        for g in ds:
            self.assertTrue(g["buoc"], g["ma"])
            for b in g["buoc"]:
                self.assertTrue(b["url"].startswith("/"))
                self.assertTrue(b["tieu_de"] and b["noi"])
        self.assertContains(self.client.get(reverse("trang_chu")), "data-mo-huong-dan")

    def test_nguoi_chua_dang_nhap_chi_thay_phan_cong_khai(self):
        r = self.client.get(reverse("huong_dan_du_lieu"), REMOTE_ADDR="192.168.1.50")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([g["ma"] for g in r.json()["ds"]], ["khai_thac"])
        r = self.client.get(reverse("huong_dan_du_lieu"), REMOTE_ADDR="8.8.8.8")
        self.assertEqual(r.status_code, 403)

    def test_chu_chi_vao_nut_con_trong_giao_dien(self):
        """Nếu ai đổi chữ trên nút mà quên sửa hướng dẫn thì test này báo."""
        import re
        from pathlib import Path

        from apps.tai_khoan.huong_dan import HUONG_DAN

        goc = Path(__file__).resolve().parent.parent
        noi_dung = "\n".join(p.read_text(encoding="utf-8") for p in (goc / "templates").rglob("*.html"))
        for g in HUONG_DAN:
            for b in g["buoc"]:
                if b.get("chu"):
                    self.assertIn(b["chu"], noi_dung, f'{g["ma"]}: "{b["chu"]}" không còn trong giao diện')
                re.compile(b.get("khop") or "^/$")

    def test_cac_buoc_huong_dan_hop_le(self):
        """Mỗi bước: tên trang dịch được, biểu thức khớp biên dịch được, ô nhập chỉ vào có thật trong form,
        chỉ dẫn ở trang danh sách có kèm câu giải thích."""
        import re
        from pathlib import Path

        from apps.tai_khoan.huong_dan import HUONG_DAN

        goc = Path(__file__).resolve().parent.parent / "apps"
        ma_nguon = "\n".join(p.read_text(encoding="utf-8") for p in list(goc.rglob("forms.py")) + list(goc.rglob("models.py")))
        for g in HUONG_DAN:
            for i, b in enumerate(g["buoc"], 1):
                ten = f'{g["ma"]} bước {i} ({b["tieu_de"]})'
                reverse(b["trang"])
                re.compile(b.get("khop") or "^/$")
                self.assertTrue(b.get("noi"), ten)
                if b.get("trang_chon"):
                    self.assertTrue(b.get("trang_noi"), ten + ": thiếu trang_noi")
                for truong in re.findall(r"#id_(\w+)", b.get("chon", "")):
                    self.assertIn(truong, ma_nguon, f'{ten}: ô "{truong}" không có trong form nào')


class ThucHanhMoPhongTest(KhaiThacCoSo):
    """Thực hành mô phỏng: trang chỉ là chữ và màn hình giả, không ghi dữ liệu."""

    def test_trang_thuc_hanh_khong_ghi_du_lieu(self):
        from apps.nhat_ky.models import NhatKyHeThong
        from apps.tai_khoan.thuc_hanh import THUC_HANH

        self.client.force_login(self.luu_tru)
        truoc = NhatKyHeThong.objects.count()
        for ma in THUC_HANH:
            r = self.client.get(reverse("thuc_hanh", args=[ma]))
            self.assertContains(r, "ĐANG THỰC HÀNH MÔ PHỎNG")
        self.assertEqual(NhatKyHeThong.objects.count(), truoc)
        self.assertEqual(self.client.get(reverse("thuc_hanh", args=["khong_co"])).status_code, 404)

    def test_moi_buoc_co_dung_mot_nut_dung(self):
        from apps.tai_khoan.thuc_hanh import THUC_HANH

        for ma, kb in THUC_HANH.items():
            for b in kb["buoc"]:
                self.assertEqual(sum(1 for n in b["nut"] if n.get("dung")), 1, (ma, b["tieu_de"]))
                for n in b["nut"]:
                    if not n.get("dung"):
                        self.assertTrue(n.get("sai"), (ma, n["nhan"]))

    def test_huong_dan_co_duong_dan_thuc_hanh(self):
        self.client.force_login(self.luu_tru)
        ds = self.client.get(reverse("huong_dan_du_lieu")).json()["ds"]
        co = {g["ma"]: g["thuc_hanh"] for g in ds}
        self.assertEqual(co["kiem_soat"], reverse("thuc_hanh", args=["kiem_soat"]))
        self.assertEqual(co["quan_tri"], "")

    def test_trang_chung_co_tap_thu_tai_cho(self):
        r = self.client.get(reverse("trang_chu"), REMOTE_ADDR="192.168.1.50")
        self.assertContains(r, "TẬP LÀM THỬ NGAY TẠI ĐÂY")
        self.assertContains(r, 'data-th-chon="cong_khai_phieu"')
        self.assertContains(r, "th-tat-ca")
