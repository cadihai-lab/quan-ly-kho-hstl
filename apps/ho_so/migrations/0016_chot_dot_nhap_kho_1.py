"""Chốt đợt nhập kho số 1 (lập 04/12/2026, còn "Đang lập").

Đợt này gom các hồ sơ sổ cũ chưa vào kho. Migration 0014 đã đặt các hồ sơ đó lên tầng kệ theo danh mục hai kho,
nên anh Long yêu cầu ngày 09/12/2026 chốt đợt là đã nhập kho. Hồ sơ trong đợt mà vẫn chưa có nơi đặt (đã nộp lưu,
chưa có tầng kệ) được bỏ ra khỏi đợt để nhập ở đợt sau. Chỉ chạy khi đợt 1 còn đang lập và mọi hồ sơ còn lại trong
đợt đều đã trong kho; nếu không thì để nguyên cho người dùng làm trên giao diện.
"""
from django.db import migrations
from django.utils import timezone


def ap_dung(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    from apps.nhat_ky.dich_vu import (
        HASH_GOC,
        KHOA_TU_VAN_NHAT_KY,
        _lam_sach_json,
        tinh_hash,
    )

    DotNhapKho = apps.get_model("ho_so", "DotNhapKho")
    HoSo = apps.get_model("ho_so", "HoSo")
    NhatKy = apps.get_model("nhat_ky", "NhatKyHeThong")
    User = apps.get_model("tai_khoan", "NguoiDung")
    dot = DotNhapKho.objects.filter(pk=1, trang_thai="NHAP").first()
    nguoi = User.objects.filter(username="luutrucoquan1").first()
    if dot is None or nguoi is None or dot.nguoi_nhan_id != nguoi.pk:
        return
    ds = HoSo.objects.filter(dot_nhap_kho_id=dot.pk).exclude(trang_thai="HUY_NHAP")
    chua_co_noi = ds.filter(trang_thai="DA_NOP_LUU", hop__isnull=True, vi_tri__isnull=True)
    con_lai = ds.exclude(pk__in=chua_co_noi.values("pk"))
    if not con_lai.exists() or con_lai.exclude(trang_thai="TRONG_KHO").exists():
        return
    if con_lai.filter(hop__isnull=True, vi_tri__isnull=True).exists():
        return
    bo_ra = list(chua_co_noi.values_list("ma", flat=True))
    chua_co_noi.update(dot_nhap_kho=None)
    so_ho_so = con_lai.count()
    dot.trang_thai = "DA_NHAP_KHO"
    dot.thoi_diem_nhap_kho = timezone.now()
    dot.ghi_chu = (dot.ghi_chu + "\n" if dot.ghi_chu else "") + (
        f"Chốt nhập kho ngày 09/12/2026 theo danh mục kho Vĩnh Hiệp, Hòn Rớ ({so_ho_so} hồ sơ đã đặt lên tầng kệ). "
        f"Bỏ ra khỏi đợt {len(bo_ra)} hồ sơ chưa có tầng kệ: {', '.join(bo_ra)}.")
    dot.save()

    with schema_editor.connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_TU_VAN_NHAT_KY])
    truoc = NhatKy.objects.order_by("-id").values_list("hash", flat=True).first() or HASH_GOC
    d = {"thoi_gian": timezone.now(), "nguoi_dung_id": nguoi.pk, "ten_dang_nhap": nguoi.username,
         "dia_chi_ip": None, "hanh_dong": "SUA", "doi_tuong": "ho_so.DotNhapKho", "doi_tuong_id": str(dot.pk),
         "mo_ta": f"Đợt nhập kho số {dot.pk}: chốt đã nhập kho ({so_ho_so} hồ sơ), bỏ ra {len(bo_ra)} hồ sơ chưa có tầng kệ",
         "du_lieu_truoc": _lam_sach_json({"trang_thai": "NHAP"}),
         "du_lieu_sau": _lam_sach_json({"trang_thai": "DA_NHAP_KHO", "so_ho_so": so_ho_so, "bo_ra": bo_ra})}
    d["hash_truoc"] = truoc
    d["hash"] = tinh_hash(d, truoc)
    NhatKy.objects.create(**d)


class Migration(migrations.Migration):
    dependencies = [("ho_so", "0015_thoi_han_ktnq_09122026")]
    operations = [migrations.RunPython(ap_dung, migrations.RunPython.noop)]
