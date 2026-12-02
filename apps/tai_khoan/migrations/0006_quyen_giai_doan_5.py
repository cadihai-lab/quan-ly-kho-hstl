"""Quyền giai đoạn 5 (xét hủy tài liệu hết thời hạn, trùng lặp; QT 2719 Điều 13) và gán mặc định cho vai trò.

Việc gán quyền vẫn sửa được trên màn hình Vai trò.
"""
from django.db import migrations

QUYEN = [
    ("xet_huy.lap", "Lập danh mục M16, thuyết minh M17; ghi Hội đồng, biên bản họp, thẩm định, quyết định hủy",
     "Xét hủy"),
    ("xet_huy.thuc_hien", "Ghi bàn giao tài liệu để hủy (M20) và biên bản hủy (M21)", "Xét hủy"),
    ("xet_huy.xem", "Xem danh sách hồ sơ hết hạn và hồ sơ xét hủy", "Xét hủy"),
]

THEM = {
    "CAN_BO_LUU_TRU": ["xet_huy.lap", "xet_huy.thuc_hien", "xet_huy.xem"],
    "QUAN_LY_KHO": ["xet_huy.thuc_hien", "xet_huy.xem"],
    "LANH_DAO_LUU_TRU": ["xet_huy.xem"],
    "KIEM_TRA_KIEM_SOAT": ["xet_huy.xem"],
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
    dependencies = [("tai_khoan", "0005_quyen_giai_doan_4")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
