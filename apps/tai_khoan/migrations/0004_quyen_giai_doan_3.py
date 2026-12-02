"""Quyền giai đoạn 3 (hồ sơ, nộp lưu, nhập kho) và gán mặc định cho vai trò.

Theo xác nhận của chi nhánh: phòng ban tự nhập danh sách nộp lưu rồi lưu trữ kiểm tra; phòng ban được xem
hồ sơ của chính mình. Việc gán quyền vẫn sửa được trên màn hình Vai trò.
"""
from django.db import migrations

QUYEN = [
    ("ho_so.xem_don_vi", "Xem hồ sơ của đơn vị trong phạm vi phân công", "Hồ sơ"),
    ("ho_so.xem_tat_ca", "Xem hồ sơ toàn chi nhánh", "Hồ sơ"),
    ("ho_so.lap_nop_luu", "Lập danh sách và gửi đợt nộp lưu (M04, M05)", "Hồ sơ"),
    ("ho_so.tiep_nhan", "Tiếp nhận nộp lưu, đánh số, bàn giao nhập kho", "Hồ sơ"),
    ("ho_so.nhap_du_lieu_cu", "Nhập sổ quản lý hồ sơ cũ", "Hồ sơ"),
    ("kho.nhap_kho", "Xác nhận nhập kho, xếp hộp", "Kho"),
]

THEM = {
    "CAN_BO_LAP_HO_SO": ["ho_so.xem_don_vi", "ho_so.lap_nop_luu"],
    "LANH_DAO_DON_VI": ["ho_so.xem_don_vi", "ho_so.lap_nop_luu"],
    "CAN_BO_LUU_TRU": ["ho_so.xem_tat_ca", "ho_so.tiep_nhan", "ho_so.nhap_du_lieu_cu"],
    "LANH_DAO_LUU_TRU": ["ho_so.xem_tat_ca", "ho_so.tiep_nhan"],
    "QUAN_LY_KHO": ["ho_so.xem_tat_ca", "kho.nhap_kho"],
    "KIEM_TRA_KIEM_SOAT": ["ho_so.xem_tat_ca"],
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
    dependencies = [("tai_khoan", "0003_quyen_giai_doan_2")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
