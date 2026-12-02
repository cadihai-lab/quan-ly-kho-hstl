"""Quyền điều chuyển hồ sơ giữa đơn vị (QĐ 424 Đ35–37). Sửa được ở trang Vai trò."""
from django.db import migrations

QUYEN = [
    ("dieu_chuyen.lap", "Lập đợt điều chuyển hồ sơ sang đơn vị khác", "Điều chuyển"),
    ("dieu_chuyen.xac_nhan", "Xác nhận điều chuyển hồ sơ", "Điều chuyển"),
]
THEM = {"CAN_BO_LUU_TRU": ["dieu_chuyen.lap"], "LANH_DAO_LUU_TRU": ["dieu_chuyen.xac_nhan"]}


def tao(apps, schema_editor):
    Quyen = apps.get_model("tai_khoan", "Quyen")
    VaiTro = apps.get_model("tai_khoan", "VaiTro")
    for ma, ten, nhom in QUYEN:
        Quyen.objects.update_or_create(ma=ma, defaults={"ten": ten, "nhom": nhom})
    for ma_vt, ds in THEM.items():
        vt = VaiTro.objects.filter(ma=ma_vt).first()
        if vt:
            vt.quyen.add(*Quyen.objects.filter(ma__in=ds))


class Migration(migrations.Migration):
    dependencies = [("tai_khoan", "0007_quyen_kiem_ke")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
