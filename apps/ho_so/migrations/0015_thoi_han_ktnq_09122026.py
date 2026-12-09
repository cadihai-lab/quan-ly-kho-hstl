"""Gán thời hạn bảo quản cho hồ sơ nhập từ sổ cũ (kho Vĩnh Hiệp, Hòn Rớ) chưa có thời hạn, phần đã rõ mục.

Dữ liệu: du_lieu/thoi_han_ktnq_09122026.json, mỗi dòng [mã đơn vị, mã hồ sơ, loại thời hạn, số năm, căn cứ].
Căn cứ: Danh mục QĐ 1876/QĐ-NHNo.KH-TH (cùng mã, cùng thời hạn với Văn bản 10989/NHNo-VP và QĐ 418/QĐ-HĐTV-VP)
và hướng dẫn thời hạn lưu trữ hồ sơ kế toán của Phòng KTNQ (phần kho quỹ). Anh Long duyệt "áp phần xanh" 09/12/2026.

Chỉ sửa hồ sơ còn chưa có thời hạn (thời hạn đã có, kể cả do người dùng vừa sửa, thì giữ nguyên). Bỏ các dòng
"Chưa có thời hạn…" / "Chưa gán thời hạn…" khỏi điểm cần rà soát. Mỗi hồ sơ ghi một dòng nhật ký SUA như khi sửa
thời hạn trên giao diện, cộng một dòng tổng hợp. CSDL không có các hồ sơ này thì không làm gì.
"""
import json
from pathlib import Path

from django.db import migrations
from django.utils import timezone

TEP = Path(__file__).resolve().parent.parent / "du_lieu" / "thoi_han_ktnq_09122026.json"


def _bo_dong_thoi_han(rs):
    return "\n".join(d for d in (rs or "").split("\n")
                     if d.strip() and not d.startswith(("Chưa có thời hạn", "Chưa gán thời hạn")))


def ap_dung(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    from apps.nhat_ky.dich_vu import (
        HASH_GOC,
        KHOA_TU_VAN_NHAT_KY,
        _lam_sach_json,
        tinh_hash,
    )

    HoSo = apps.get_model("ho_so", "HoSo")
    DonVi = apps.get_model("to_chuc", "DonVi")
    NhatKy = apps.get_model("nhat_ky", "NhatKyHeThong")
    User = apps.get_model("tai_khoan", "NguoiDung")
    ds = json.loads(TEP.read_text(encoding="utf-8"))
    dv = {d.ma: d.pk for d in DonVi.objects.filter(ma__in={x[0] for x in ds})}
    if not dv or not HoSo.objects.filter(don_vi_id__in=dv.values(), ma__in=[x[1] for x in ds[:50]]).exists():
        return
    nguoi = User.objects.filter(username="luutrucoquan1").first()
    with schema_editor.connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_TU_VAN_NHAT_KY])
    hash_truoc = [NhatKy.objects.order_by("-id").values_list("hash", flat=True).first() or HASH_GOC]

    def ghi(mo_ta, doi_tuong_id="", truoc=None, sau=None, hanh_dong="SUA"):
        d = {"thoi_gian": timezone.now(), "nguoi_dung_id": nguoi.pk if nguoi else None,
             "ten_dang_nhap": nguoi.username if nguoi else "", "dia_chi_ip": None, "hanh_dong": hanh_dong,
             "doi_tuong": "ho_so.HoSo", "doi_tuong_id": str(doi_tuong_id), "mo_ta": mo_ta,
             "du_lieu_truoc": _lam_sach_json(truoc), "du_lieu_sau": _lam_sach_json(sau)}
        d["hash_truoc"] = hash_truoc[0]
        d["hash"] = tinh_hash(d, hash_truoc[0])
        NhatKy.objects.create(**d)
        hash_truoc[0] = d["hash"]

    da_gan, bo_qua = 0, []
    for ma_dv, ma, loai, so_nam, can_cu in ds:
        h = HoSo.objects.filter(don_vi_id=dv.get(ma_dv), ma=ma).exclude(trang_thai="HUY_NHAP").first()
        if h is None or h.thoi_han_loai in ("SO_NAM", "VINH_VIEN"):
            bo_qua.append(ma)
            continue
        hien_thi = "Vĩnh viễn" if loai == "VINH_VIEN" else f"{so_nam} năm"
        truoc = {"thoi_han": h.thoi_han_hien_thi, "loai_ho_so": "", "can_cu": h.thoi_han_can_cu,
                 "can_ra_soat": h.can_ra_soat}
        h.thoi_han_loai, h.thoi_han_so_nam, h.thoi_han_hien_thi = loai, so_nam, hien_thi
        h.thoi_han_can_cu = can_cu[:300]
        h.can_ra_soat = _bo_dong_thoi_han(h.can_ra_soat)
        h.save(update_fields=["thoi_han_loai", "thoi_han_so_nam", "thoi_han_hien_thi", "thoi_han_can_cu",
                              "can_ra_soat", "ngay_cap_nhat"])
        sau = {"thoi_han": hien_thi, "loai_ho_so": "", "can_cu": h.thoi_han_can_cu, "can_ra_soat": h.can_ra_soat}
        ghi(f"Sửa thời hạn hồ sơ {h.ma}: {truoc['thoi_han'] or 'chưa có'} → {hien_thi}. Căn cứ: {can_cu} "
            "(lô áp thời hạn hồ sơ sổ cũ 09/12/2026)", h.pk, truoc, sau)
        da_gan += 1
    ghi("Áp thời hạn bảo quản cho hồ sơ sổ cũ kho Vĩnh Hiệp, Hòn Rớ theo QĐ 1876 và hướng dẫn Phòng KTNQ "
        "(phần đã rõ mục, duyệt 09/12/2026)", "", None,
        {"da_gan": da_gan, "so_bo_qua": len(bo_qua), "bo_qua": bo_qua[:200]}, hanh_dong="NHAP_DU_LIEU")


class Migration(migrations.Migration):
    dependencies = [("ho_so", "0014_danh_muc_hai_kho_09122026")]
    operations = [migrations.RunPython(ap_dung, migrations.RunPython.noop)]
