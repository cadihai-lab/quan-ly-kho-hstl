"""Kiểm thử phần làm trang nhanh hơn: nhớ phân công trong một yêu cầu, không đọc lại CSDL nhiều lần.

Chỉ dùng dữ liệu giả."""
from django.db import connection
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.nhat_ky.middleware import _yeu_cau_hien_tai
from apps.tai_khoan.models import NguoiDung, PhanCong, VaiTro
from apps.tai_khoan.phan_quyen import co_quyen, danh_sach_ma_quyen
from apps.tai_khoan.templatetags.giao_dien import so
from apps.to_chuc.models import DonVi


class NhoPhanCongTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cn = DonVi.objects.create(ma="CN", ten="Chi nhánh thử", loai="CHI_NHANH")
        cls.p1 = DonVi.objects.create(ma="P1", ten="Phòng 1", loai="PHONG", don_vi_cha=cls.cn)
        cls.u = NguoiDung(username="lt", ho_ten="Lưu trữ thử", don_vi=cls.p1, bat_buoc_doi_mat_khau=False)
        cls.u.set_password("MatKhauThu@2026")
        cls.u.save()
        PhanCong.objects.create(nguoi_dung=cls.u, vai_tro=VaiTro.objects.get(ma="CAN_BO_LUU_TRU"))

    def _trong_yeu_cau(self):
        request = RequestFactory().get("/")
        request.user = self.u
        token = _yeu_cau_hien_tai.set(request)
        self.addCleanup(_yeu_cau_hien_tai.reset, token)
        return request

    def test_mot_yeu_cau_chi_doc_phan_cong_mot_lan(self):
        self._trong_yeu_cau()
        danh_sach_ma_quyen(self.u)
        with CaptureQueriesContext(connection) as q:
            for _ in range(5):
                danh_sach_ma_quyen(self.u)
                co_quyen(self.u, "ho_so.tiep_nhan")
        self.assertEqual(len(q.captured_queries), 0)

    def test_them_phan_cong_giua_yeu_cau_thi_doc_lai(self):
        self._trong_yeu_cau()
        self.assertNotIn("he_thong.quan_ly_nguoi_dung", danh_sach_ma_quyen(self.u))
        PhanCong.objects.create(nguoi_dung=self.u, vai_tro=VaiTro.objects.get(ma="QUAN_TRI_HE_THONG"))
        self.assertIn("he_thong.quan_ly_nguoi_dung", danh_sach_ma_quyen(self.u))

    def test_doi_quyen_vai_tro_giua_yeu_cau_thi_doc_lai(self):
        self._trong_yeu_cau()
        vt = VaiTro.objects.get(ma="CAN_BO_LUU_TRU")
        ma = "he_thong.xem_nhat_ky"
        co = ma in danh_sach_ma_quyen(self.u)
        q = vt.quyen.model.objects.get(ma=ma)
        (vt.quyen.remove if co else vt.quyen.add)(q)
        self.assertEqual(ma in danh_sach_ma_quyen(self.u), not co)

    def test_ngoai_yeu_cau_web_khong_nho(self):
        self.assertNotIn("he_thong.quan_ly_nguoi_dung", danh_sach_ma_quyen(self.u))
        PhanCong.objects.create(nguoi_dung=self.u, vai_tro=VaiTro.objects.get(ma="QUAN_TRI_HE_THONG"))
        self.assertIn("he_thong.quan_ly_nguoi_dung", danh_sach_ma_quyen(self.u))

    def test_trang_tong_quan_doc_phan_cong_mot_lan(self):
        self.client.force_login(self.u)
        with CaptureQueriesContext(connection) as q:
            r = self.client.get(reverse("trang_chu"))
        self.assertEqual(r.status_code, 200)
        doc_pc = [x for x in q.captured_queries if 'FROM "tai_khoan_phancong"' in x["sql"]]
        self.assertEqual(len(doc_pc), 1)


class DinhDangSoTest(TestCase):
    def test_so_co_dau_cham_hang_nghin(self):
        self.assertEqual(so(6500), "6.500")
        self.assertEqual(so(1234567), "1.234.567")
        self.assertEqual(so(12), "12")
        self.assertEqual(so("abc"), "abc")
        self.assertEqual(so(None), None)
