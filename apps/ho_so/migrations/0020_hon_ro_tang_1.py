"""Nhập 900 hồ sơ các phòng đặt ở tầng nhà 1 kho Hòn Rớ (dãy 1-3, kệ lẻ L1), theo tệp tổng hợp gửi 11/12/2026.

Dữ liệu: du_lieu/hon_ro_tang1_11122026.json (lập từ các dòng "Kho Hòn Rớ – tầng 1" của TONG_HOP_KET_QUA_2006-2024.xlsx).
Phân phòng theo người dùng xác nhận 11/12/2026: tín dụng doanh nghiệp, TTQT, tỷ giá -> KHDN; tín dụng cá nhân, hồ sơ
thẻ -> KHCN; kế hoạch, báo cáo, xử lý rủi ro -> KHQLRR; kiểm tra giám sát -> KTNB (Phòng Kiểm tra, giám sát nội bộ); tổ chức cán bộ, hành chính,
công đoàn, nhà khách, xây dựng cơ bản -> TH. Tên khách hàng giữ nguyên trong tiêu đề (người dùng đồng ý 11/12/2026).
Mỗi dòng một hồ sơ, nguồn "Nhập dữ liệu cũ", đặt thẳng lên tầng kệ, trạng thái "Trong kho".
Thời hạn: chỉ chứng từ kế toán Nhà khách 20 năm (mục 1203 QĐ 1876); còn lại để trống, gắn "cần rà soát".

An toàn khi chạy: CSDL không có kho Hòn Rớ hoặc thiếu phòng thì bỏ qua. Mã đã có trong phòng thì bỏ qua (không tạo
trùng). Tầng kệ không có trong sơ đồ thì vẫn nhập, để "chưa vào kho" và ghi điểm cần rà soát.
"""
import json
import re
from pathlib import Path

from django.db import migrations
from django.utils import timezone

TEP = Path(__file__).resolve().parent.parent / "du_lieu" / "hon_ro_tang1_11122026.json"


def _ghi_nhat_ky(apps, schema_editor, nguoi, mo_ta, du_lieu):
    from apps.nhat_ky.dich_vu import HASH_GOC, KHOA_TU_VAN_NHAT_KY, _lam_sach_json, tinh_hash

    NhatKy = apps.get_model("nhat_ky", "NhatKyHeThong")
    with schema_editor.connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_TU_VAN_NHAT_KY])
    truoc = NhatKy.objects.order_by("-id").values_list("hash", flat=True).first() or HASH_GOC
    d = {
        "thoi_gian": timezone.now(), "nguoi_dung_id": nguoi.pk if nguoi else None,
        "ten_dang_nhap": nguoi.username if nguoi else "", "dia_chi_ip": None, "hanh_dong": "NHAP_DU_LIEU",
        "doi_tuong": "ho_so.HoSo", "doi_tuong_id": "", "mo_ta": mo_ta,
        "du_lieu_truoc": None, "du_lieu_sau": _lam_sach_json(du_lieu),
    }
    d["hash_truoc"] = truoc
    d["hash"] = tinh_hash(d, truoc)
    NhatKy.objects.create(**d)


def ap_dung(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    from apps.danh_muc.dich_vu import _khong_dau
    from apps.ho_so.models import khoang_ngay_tim, nam_cua

    HoSo = apps.get_model("ho_so", "HoSo")
    Phong = apps.get_model("ho_so", "Phong")
    ViTri = apps.get_model("kho", "ViTri")
    DonVi = apps.get_model("to_chuc", "DonVi")
    User = apps.get_model("tai_khoan", "NguoiDung")
    if not ViTri.objects.filter(ma="HR", loai="KHO").exists():
        return
    du_lieu = json.loads(TEP.read_text(encoding="utf-8"))
    don_vi = {d.ma: d for d in DonVi.objects.filter(ma__in={o["dv"] for o in du_lieu})}
    if len(don_vi) < len({o["dv"] for o in du_lieu}):
        return
    vi_tri = {v.ma: v for v in ViTri.objects.filter(loai="NGAN", con_su_dung=True, ma__startswith="HR-")}
    goc = DonVi.objects.filter(ma="4700").first()
    phong = Phong.objects.filter(don_vi_id=goc.pk).first() if goc else None
    nguoi = User.objects.filter(username="luutrucoquan1").first()
    da_co = {(d, m.upper()) for d, m in HoSo.objects.exclude(trang_thai="HUY_NHAP").values_list("don_vi_id", "ma")}

    moi, bo_qua, khong_tang = [], [], []
    for o in du_lieu:
        dv = don_vi[o["dv"]]
        if (dv.pk, o["ma"].upper()) in da_co:
            bo_qua.append(o["ma"])
            continue
        vt = vi_tri.get(o["vi_tri"])
        m = re.fullmatch(r"(\d+) năm", o["thoi_han"])
        rs = [] if m else ["Chưa có thời hạn bảo quản."]
        if vt is None:
            rs.append(f"Chưa có tầng kệ {o['vi_tri']} trong sơ đồ kho.")
            khong_tang.append(o["ma"])
        h = HoSo(don_vi=dv, ma=o["ma"], tieu_de=o["tieu_de"], thoi_gian_bat_dau=o["bd"], thoi_gian_ket_thuc=o["kt"],
                 nam_ket_thuc=nam_cua(o["kt"]), ghi_chu=o["ghi_chu"],
                 thoi_han_loai="SO_NAM" if m else "KHAC", thoi_han_so_nam=int(m.group(1)) if m else None,
                 thoi_han_hien_thi=o["thoi_han"], phong=phong,
                 trang_thai="TRONG_KHO" if vt else "DA_NOP_LUU", nguon="DU_LIEU_CU", hinh_thuc="GIAY",
                 vi_tri=vt, so_cu_vi_tri=f"Giá: {o['vi_tri']}", so_cu_nguon=f"TONG_HOP_KET_QUA_2006-2024.xlsx · {o['ma']}",
                 can_ra_soat="\n".join(rs), nguoi_tao=nguoi)
        h.tim_kiem = " ".join(_khong_dau(x) for x in (h.ma, h.tieu_de, h.ghi_chu) if x)
        h.tim_kiem_cong_khai = " ".join(_khong_dau(x) for x in (h.ma, h.tieu_de) if x)
        h.ngay_bat_dau_tim, h.ngay_ket_thuc_tim = khoang_ngay_tim(h.thoi_gian_bat_dau, h.thoi_gian_ket_thuc)
        moi.append(h)
        da_co.add((dv.pk, o["ma"].upper()))
    if not moi:
        return
    HoSo.objects.bulk_create(moi, batch_size=500)
    dem = {}
    for h in moi:
        dem[h.don_vi_id] = dem.get(h.don_vi_id, 0) + 1
    _ghi_nhat_ky(apps, schema_editor, nguoi,
                 f"Nhập {len(moi)} hồ sơ các phòng ở tầng nhà 1 kho Hòn Rớ theo tệp tổng hợp gửi 11/12/2026",
                 {"them_moi": len(moi), "theo_phong": {d.ma: dem.get(d.pk, 0) for d in don_vi.values()},
                  "chua_co_tang_ke": khong_tang[:100], "bo_qua_da_co": bo_qua[:200], "so_bo_qua": len(bo_qua),
                  "tep": "TONG_HOP_KET_QUA_2006-2024.xlsx"})


class Migration(migrations.Migration):
    dependencies = [("ho_so", "0019_vh_noi_dat_2007_2010")]
    operations = [migrations.RunPython(ap_dung, migrations.RunPython.noop)]
