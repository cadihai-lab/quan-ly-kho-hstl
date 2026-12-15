# Chạy trong bản sao CSDL trên máy GitHub Actions (KHÔNG chạy trên CSDL thật).
import json, os, sys
from apps.tai_khoan.models import NguoiDung, PhanCong, VaiTro
from apps.to_chuc.models import DonVi
from apps.ho_so.models import HoSo, VanBanHoSo
from apps.kho.models import ViTri
th = DonVi.objects.filter(ma="TH").first()
u = NguoiDung(username="baocao.chupanh", ho_ten="Cán bộ lưu trữ", chuc_vu="Cán bộ lưu trữ", don_vi=th, bat_buoc_doi_mat_khau=False)
u.set_password(os.environ["MK_CHUP"]); u.save()
for v in VaiTro.objects.filter(ma__in=["CAN_BO_LUU_TRU","QUAN_LY_KHO","LANH_DAO_LUU_TRU","QUAN_TRI_HE_THONG"]):
    PhanCong.objects.create(nguoi_dung=u, vai_tro=v, don_vi_pham_vi=None)
out = {}
hs = HoSo.objects.filter(ma="HR-KTNQ-HSDV-2024-0009").first()
out["hs"] = hs.pk if hs else None
vb = VanBanHoSo.objects.filter(ho_so=hs, so_ky_hieu="4700208001890").first() if hs else None
out["vb"] = vb.pk if vb else None
lap = HoSo.objects.filter(trang_thai="NHAP").order_by("-pk").first()
out["lap"] = lap.pk if lap else None
out["vh"] = getattr(ViTri.objects.filter(ma="VH").first(), "pk", None)
out["hr"] = getattr(ViTri.objects.filter(ma="HR").first(), "pk", None)
out["so_ho_so"] = HoSo.objects.count(); out["so_vb"] = VanBanHoSo.objects.count()
print(json.dumps(out))
json.dump(out, open("/tmp/ids.json", "w"))
# Danh sách tên khách hàng trong mục lục để che bớt trên ảnh
ten = set()
for t in VanBanHoSo.objects.values_list("trich_yeu", flat=True):
    if " - " in (t or ""):
        ten.add(t.rsplit(" - ", 1)[1].strip())
json.dump(sorted(ten, key=len, reverse=True), open("/tmp/ten_kh.json", "w"), ensure_ascii=False)
print("so ten", len(ten))
