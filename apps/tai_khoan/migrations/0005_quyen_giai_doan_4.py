"""Quyền giai đoạn 4 (khai thác, sử dụng tài liệu, QT 2719 Điều 12) và gán mặc định cho vai trò.

Việc gán quyền vẫn sửa được trên màn hình Vai trò. Ủy quyền duyệt: phân công vai trò Lãnh đạo lưu trữ có thời hạn.
"""
from django.db import migrations

QUYEN = [
    ("khai_thac.lap_phieu", "Lập phiếu yêu cầu sử dụng tài liệu cho chính mình (M13)", "Khai thác"),
    ("khai_thac.lap_phieu_thay", "Lập phiếu thay người khác, kể cả người ngoài Agribank", "Khai thác"),
    ("khai_thac.giao_nhan", "Kiểm tra phiếu, giao, nhận lại tài liệu, lập M14, M15", "Khai thác"),
    ("khai_thac.phe_duyet", "Duyệt phiếu yêu cầu sử dụng tài liệu", "Khai thác"),
    ("khai_thac.xem_tat_ca", "Xem mọi phiếu và sổ theo dõi sử dụng tài liệu (M12)", "Khai thác"),
]

THEM = {
    "CAN_BO_LAP_HO_SO": ["khai_thac.lap_phieu"],
    "LANH_DAO_DON_VI": ["khai_thac.lap_phieu"],
    "NGUOI_SU_DUNG": ["khai_thac.lap_phieu"],
    "KIEM_TRA_KIEM_SOAT": ["khai_thac.lap_phieu", "khai_thac.xem_tat_ca"],
    "CAN_BO_LUU_TRU": ["khai_thac.lap_phieu", "khai_thac.lap_phieu_thay", "khai_thac.xem_tat_ca"],
    "QUAN_LY_KHO": ["khai_thac.lap_phieu_thay", "khai_thac.giao_nhan", "khai_thac.xem_tat_ca"],
    "LANH_DAO_LUU_TRU": ["khai_thac.phe_duyet", "khai_thac.xem_tat_ca"],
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
    dependencies = [("tai_khoan", "0004_quyen_giai_doan_3")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
