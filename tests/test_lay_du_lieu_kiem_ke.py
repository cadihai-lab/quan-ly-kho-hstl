"""Kiểm thử kịch bản lấy dữ liệu kho cho chương trình kiểm kê riêng (kiem_ke_online/). Dữ liệu thử tự đặt."""
import importlib.util
import json
import tempfile
from pathlib import Path

from django.conf import settings
from django.db import DatabaseError, transaction

from apps.ho_so.models import HoSo
from apps.kho import dich_vu as kho
from apps.kho.models import Hop, ViTri

from .test_khai_thac import KhaiThacCoSo

_spec = importlib.util.spec_from_file_location("lay_du_lieu_kho",
                                               Path(settings.BASE_DIR) / "kiem_ke_online" / "lay_du_lieu_kho.py")
ld = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ld)


class LayDuLieuTest(KhaiThacCoSo):
    def setUp(self):
        super().setUp()
        self.k = ViTri.objects.get(ma="K1")

    def test_ho_so_trong_hop(self):
        d = json.loads(json.dumps(ld.du_lieu_kho(self.k)))
        self.assertEqual((d["dinh_dang"], d["phien_ban"], d["kho"]["ma"], d["kho"]["ten"]),
                         ("kiem-ke/du-lieu-kho", 1, "K1", "Kho 1"))
        self.assertEqual([(h["ma"], h["de_roi"], len(h["ho_so"])) for h in d["hop"]], [("H-001", False, 2)])
        self.assertIn("K1-N1", d["hop"][0]["vi_tri"])
        hs, x = self.hs[0], d["hop"][0]["ho_so"][0]
        self.assertEqual((x["id"], x["ma"], x["tieu_de"], x["don_vi"], x["thoi_han"], x["dang_muon"]),
                         (hs.pk, hs.ma, hs.tieu_de, hs.don_vi.ten, hs.thoi_han_hien_thi, False))

    def test_ho_so_de_roi_va_khong_mang_ghi_chu(self):
        HoSo.objects.filter(pk=self.hs[0].pk).update(hop=None, vi_tri=self.hop.vi_tri, ghi_chu="GHI CHÚ NỘI BỘ")
        d = ld.du_lieu_kho(self.k)
        self.assertEqual(sorted((h["ma"], h["de_roi"], len(h["ho_so"])) for h in d["hop"]),
                         [("H-001", False, 1), ("K1-N1", True, 1)])
        self.assertEqual(len({h["id"] for h in d["hop"]}), 2)
        self.assertNotIn("GHI CHÚ NỘI BỘ", json.dumps(d, ensure_ascii=False))

    def test_bo_kho_khac_va_ho_so_khong_con_trong_kho(self):
        k2 = ViTri.objects.create(ma="K2", ten="Kho 2", loai="KHO", don_vi_quan_ly=self.th)
        n2 = ViTri.objects.create(ma="K2-N1", ten="Ngăn 1", loai="NGAN", vi_tri_cha=k2)
        h2 = kho.tao_hop(Hop(ma="H-K2", vi_tri=n2, don_vi=self.th), self.ql_kho)
        HoSo.objects.filter(pk=self.hs[0].pk).update(hop=h2)
        HoSo.objects.filter(pk=self.hs[1].pk).update(trang_thai="DA_HUY")
        self.assertEqual([(h["ma"], h["ho_so"]) for h in ld.du_lieu_kho(self.k)["hop"]], [("H-001", [])])
        self.assertEqual([len(h["ho_so"]) for h in ld.du_lieu_kho(k2)["hop"]], [1])

    def test_ghi_moi_kho_mot_tep(self):
        ViTri.objects.create(ma="K2", ten="Kho trống", loai="KHO")
        with tempfile.TemporaryDirectory() as t:
            kq = ld.xuat(Path(t))
            self.assertEqual([(p.name.startswith("kiem-ke-K1-"), hop, hs) for p, hop, hs in kq], [(True, 1, 2)])
            self.assertEqual(json.loads(kq[0][0].read_text(encoding="utf-8"))["kho"]["ma"], "K1")

    def test_hai_kho_ma_gan_giong_khong_de_tep_cua_nhau(self):
        for ma in ("A/1", "A_1"):
            k = ViTri.objects.create(ma=ma, ten=ma, loai="KHO")
            kho.tao_hop(Hop(ma=f"H {ma}", vi_tri=ViTri.objects.create(ma=f"{ma}-N", ten="N", loai="NGAN", vi_tri_cha=k),
                            don_vi=self.th), self.ql_kho)
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual([len(ld.xuat(Path(t))), len(list(Path(t).iterdir()))], [3, 3])

    def test_chi_doc_khong_ghi_duoc(self):
        with self.assertRaises(DatabaseError), transaction.atomic():
            ld.chi_doc()
            HoSo.objects.filter(pk=self.hs[0].pk).update(tieu_de="x")
