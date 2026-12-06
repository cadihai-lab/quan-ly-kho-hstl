"""Xóa hồ sơ đã duyệt hoặc đã vào kho theo đề xuất (người dùng 06/12/2026): Cán bộ lưu trữ đề xuất kèm lý do, Lãnh đạo
lưu trữ duyệt. Mặc định giao theo vai trò; sửa được ở trang Vai trò."""
from django.db import migrations

QUYEN = [("ho_so.de_xuat_xoa", "Đề xuất xóa hồ sơ đã duyệt hoặc đã vào kho", "Hồ sơ"),
         ("ho_so.duyet_xoa", "Duyệt đề xuất xóa hồ sơ", "Hồ sơ")]
THEM = {"CAN_BO_LUU_TRU": ["ho_so.de_xuat_xoa"], "LANH_DAO_LUU_TRU": ["ho_so.duyet_xoa"]}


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
    dependencies = [("tai_khoan", "0011_quyen_kiem_soat_duyet_nop_luu")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
