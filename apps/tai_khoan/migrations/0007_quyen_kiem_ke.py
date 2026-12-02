"""Quyền giai đoạn 6 (kiểm kê kho) và gán mặc định cho vai trò. Sửa được ở trang Vai trò.

Phạm vi kho theo đơn vị quản lý kho (như quyền kho).
"""
from django.db import migrations

QUYEN = [
    ("kiem_ke.thuc_hien", "Lập đợt kiểm kê, ghi kết quả kiểm từng hộp, kết thúc đợt", "Kiểm kê"),
    ("kiem_ke.xem", "Xem kết quả và biên bản kiểm kê", "Kiểm kê"),
]

THEM = {
    "QUAN_LY_KHO": ["kiem_ke.thuc_hien", "kiem_ke.xem"],
    "CAN_BO_LUU_TRU": ["kiem_ke.thuc_hien", "kiem_ke.xem"],
    "LANH_DAO_LUU_TRU": ["kiem_ke.xem"],
    "KIEM_TRA_KIEM_SOAT": ["kiem_ke.xem"],
}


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
    dependencies = [("tai_khoan", "0006_quyen_giai_doan_5")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
