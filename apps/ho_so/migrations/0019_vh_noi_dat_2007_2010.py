"""Sửa, bổ sung tầng kệ cho 187 hồ sơ chứng từ kế toán kho Vĩnh Hiệp năm 2007 và 2010 (tệp tổng hợp gửi 11/12/2026).

Theo tệp TONG_HOP_KET_QUA_2006-2024.xlsx (vị trí đã đối chiếu ảnh nhãn kệ ngày 09/12/2026):
- tháng 01-03/2007 nằm ở VH-D01-K03-T01..T03, tháng 04-06/2007 ở VH-D01-K02-T01..T03
  (tệp rà soát cũ ghi 04-06/2007 ở VH-D01-K03-T01..T03, còn 01-03/2007 chưa có vị trí);
- tháng 10-12/2010 nằm ở VH-D03-K04-T03..T05 (trước đây chưa có vị trí).
Dữ liệu: du_lieu/vh_noi_dat_2007_2010_11122026.json, mỗi dòng [ngày chứng từ, tầng kệ cũ, tầng kệ mới].

An toàn khi chạy: chỉ sửa hồ sơ "Chứng từ kế toán ngày <ngày>" mã VH-KTNQ-CTKT-..., không nằm trong hộp, chưa hủy,
và đang ở đúng tầng kệ cũ (hoặc chưa có tầng kệ). Hồ sơ đã được người dùng đặt chỗ khác thì giữ nguyên, ghi vào
nhật ký. Tầng kệ mới không có trong sơ đồ kho thì bỏ qua. Chạy lại không làm gì thêm.
"""
import json
from pathlib import Path

from django.db import migrations
from django.utils import timezone

TEP = Path(__file__).resolve().parent.parent / "du_lieu" / "vh_noi_dat_2007_2010_11122026.json"


def _ghi_nhat_ky(apps, schema_editor, nguoi, mo_ta, du_lieu):
    from apps.nhat_ky.dich_vu import HASH_GOC, KHOA_TU_VAN_NHAT_KY, _lam_sach_json, tinh_hash

    NhatKy = apps.get_model("nhat_ky", "NhatKyHeThong")
    with schema_editor.connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_TU_VAN_NHAT_KY])
    truoc = NhatKy.objects.order_by("-id").values_list("hash", flat=True).first() or HASH_GOC
    d = {
        "thoi_gian": timezone.now(), "nguoi_dung_id": nguoi.pk if nguoi else None,
        "ten_dang_nhap": nguoi.username if nguoi else "", "dia_chi_ip": None, "hanh_dong": "DI_CHUYEN",
        "doi_tuong": "ho_so.HoSo", "doi_tuong_id": "", "mo_ta": mo_ta,
        "du_lieu_truoc": None, "du_lieu_sau": _lam_sach_json(du_lieu),
    }
    d["hash_truoc"] = truoc
    d["hash"] = tinh_hash(d, truoc)
    NhatKy.objects.create(**d)


def _bo_ra_soat_vi_tri(rs):
    return "\n".join(d for d in (rs or "").split("\n")
                     if d.strip() and not d.startswith(("Chưa có vị trí", "Chưa xác định được tầng kệ")))


def ap_dung(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    HoSo = apps.get_model("ho_so", "HoSo")
    ViTri = apps.get_model("kho", "ViTri")
    User = apps.get_model("tai_khoan", "NguoiDung")
    du_lieu = json.loads(TEP.read_text(encoding="utf-8"))
    tang = {v.ma: v for v in ViTri.objects.filter(loai="NGAN", con_su_dung=True,
                                                   ma__in={moi for _, _, moi in du_lieu})}
    if not tang:  # CSDL mới hoặc CSDL kiểm thử: không có kho Vĩnh Hiệp
        return
    dem = {"dat_moi": 0, "doi_cho": 0, "da_dung": 0}
    bo_qua = []
    for ngay, cu, moi in du_lieu:
        ds = list(HoSo.objects.filter(ma__startswith="VH-KTNQ-CTKT-", tieu_de=f"Chứng từ kế toán ngày {ngay}")
                  .exclude(trang_thai="HUY_NHAP"))
        if len(ds) != 1:
            bo_qua.append(f"{ngay}: {len(ds)} hồ sơ khớp")
            continue
        h = ds[0]
        vt_moi = tang.get(moi)
        hien_tai = h.vi_tri.ma if h.vi_tri_id else None
        if vt_moi is None:
            bo_qua.append(f"{h.ma}: chưa có tầng kệ {moi}")
            continue
        if hien_tai == moi:
            dem["da_dung"] += 1
            continue
        if h.hop_id or hien_tai != cu or h.trang_thai not in ("DA_NOP_LUU", "TRONG_KHO"):
            bo_qua.append(f"{h.ma}: đang ở {hien_tai or h.hop_id or h.trang_thai}, giữ nguyên")
            continue
        h.vi_tri = vt_moi
        h.so_cu_vi_tri = f"Giá: {moi}"
        if h.trang_thai == "DA_NOP_LUU":
            h.trang_thai = "TRONG_KHO"
            dem["dat_moi"] += 1
        else:
            dem["doi_cho"] += 1
        h.can_ra_soat = _bo_ra_soat_vi_tri(h.can_ra_soat)
        h.save()
    if dem["dat_moi"] or dem["doi_cho"] or bo_qua:
        _ghi_nhat_ky(apps, schema_editor, User.objects.filter(username="luutrucoquan1").first(),
                     "Đặt, sửa tầng kệ hồ sơ chứng từ kế toán kho Vĩnh Hiệp tháng 01-06/2007 và 10-12/2010 theo tệp "
                     "tổng hợp gửi 11/12/2026 (vị trí đã đối chiếu ảnh nhãn kệ 09/12/2026)",
                     {**dem, "bo_qua": bo_qua[:200], "so_bo_qua": len(bo_qua),
                      "tep": "TONG_HOP_KET_QUA_2006-2024.xlsx"})


class Migration(migrations.Migration):
    dependencies = [
        ("ho_so", "0018_tim_kiem_van_ban_ngay"),
        ("kho", "0008_hon_ro_day_11_tra_lai"),
        ("nhat_ky", "0006_alter_nhatkyhethong_hanh_dong"),
        ("tai_khoan", "0013_tai_khoan_co_cau_moi"),
    ]
    operations = [migrations.RunPython(ap_dung, migrations.RunPython.noop)]
