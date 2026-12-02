"""Quyền giai đoạn 2 (danh mục, kho) và gán mặc định cho vai trò.

Theo xác nhận của chi nhánh ngày 02/12/2026: Quản trị hệ thống được xem nhật ký.
Việc gán quyền vẫn sửa được trên màn hình Vai trò.
"""
from django.db import migrations

QUYEN = [
    ("danh_muc.xem", "Xem danh mục hồ sơ và thời hạn bảo quản", "Danh mục"),
    ("danh_muc.quan_ly", "Nhập, sửa danh mục (bản nháp)", "Danh mục"),
    ("danh_muc.ghi_nhan_ban_hanh", "Ghi nhận danh mục đã được Giám đốc ban hành", "Danh mục"),
    ("kho.xem", "Xem kho, vị trí, hộp", "Kho"),
    ("kho.quan_ly_vi_tri", "Quản lý vị trí kho và sức chứa", "Kho"),
    ("kho.quan_ly_hop", "Quản lý hộp/cặp, di chuyển, in nhãn", "Kho"),
]

THEM = {
    "CAN_BO_LAP_HO_SO": ["danh_muc.xem"],
    "LANH_DAO_DON_VI": ["danh_muc.xem"],
    "CAN_BO_LUU_TRU": ["danh_muc.xem", "danh_muc.quan_ly", "kho.xem", "kho.quan_ly_hop"],
    "QUAN_LY_KHO": ["danh_muc.xem", "kho.xem", "kho.quan_ly_vi_tri", "kho.quan_ly_hop"],
    "LANH_DAO_LUU_TRU": ["danh_muc.xem", "danh_muc.ghi_nhan_ban_hanh", "kho.xem"],
    "NGUOI_CO_THAM_QUYEN": ["danh_muc.xem", "danh_muc.ghi_nhan_ban_hanh", "kho.xem"],
    "KIEM_TRA_KIEM_SOAT": ["danh_muc.xem", "kho.xem"],
    "QUAN_TRI_HE_THONG": ["he_thong.xem_nhat_ky"],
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
    VaiTro.objects.filter(ma="QUAN_TRI_HE_THONG").update(
        mo_ta="Quản lý tài khoản, vai trò, đơn vị; xem nhật ký hệ thống. Không có quyền nghiệp vụ trên hồ sơ.",
        nguon="Chi nhánh xác nhận 02/12/2026")


class Migration(migrations.Migration):
    dependencies = [("tai_khoan", "0002_du_lieu_vai_tro")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
