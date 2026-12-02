"""Quyền xem báo cáo thống kê toàn chi nhánh. Sửa được ở trang Vai trò."""
from django.db import migrations

QUYEN = [("bao_cao.xem", "Xem báo cáo thống kê, xuất Excel", "Báo cáo")]
THEM = {ma: ["bao_cao.xem"] for ma in ("CAN_BO_LUU_TRU", "QUAN_LY_KHO", "LANH_DAO_LUU_TRU", "KIEM_TRA_KIEM_SOAT")}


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
    dependencies = [("tai_khoan", "0008_quyen_dieu_chuyen")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
