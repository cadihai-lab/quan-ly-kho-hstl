"""Quyền giai đoạn 6 (số hóa, kiểm kê, điều chuyển) và gán mặc định cho vai trò. Sửa được ở trang Vai trò."""
from django.db import migrations

QUYEN = [
    ("so_hoa.tai_len", "Tải bản số hóa hồ sơ giấy", "Số hóa"),
    ("so_hoa.xem_tat_ca", "Xem, tải về bản số hóa của mọi hồ sơ", "Số hóa"),
    ("so_hoa.xem_tien_do", "Xem tiến độ số hóa", "Số hóa"),
]

THEM = {
    "CAN_BO_LUU_TRU": ["so_hoa.tai_len", "so_hoa.xem_tat_ca", "so_hoa.xem_tien_do"],
    "QUAN_LY_KHO": ["so_hoa.xem_tat_ca", "so_hoa.xem_tien_do"],
    "LANH_DAO_LUU_TRU": ["so_hoa.xem_tien_do"],
    "KIEM_TRA_KIEM_SOAT": ["so_hoa.xem_tien_do"],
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
