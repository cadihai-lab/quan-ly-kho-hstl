"""Quyền duyệt sổ ra vào kho (M09) trên hệ thống. Mặc định giao vai trò Lãnh đạo lưu trữ; sửa được ở trang Vai trò."""
from django.db import migrations

QUYEN = [("kho.duyet_ra_vao", "Duyệt đăng ký ra vào kho (M09)", "Kho")]
THEM = {"LANH_DAO_LUU_TRU": ["kho.duyet_ra_vao"]}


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
    dependencies = [("tai_khoan", "0009_quyen_bao_cao")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
