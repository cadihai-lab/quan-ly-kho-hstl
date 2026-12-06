"""Quy trình 3 cấp của lưu trữ khi nhận hồ sơ nộp lưu (người dùng 06/12/2026): nhập (tiếp nhận) → kiểm soát → lãnh đạo
phê duyệt, lần lượt. Mặc định: kiểm soát giao Cán bộ lưu trữ (người khác người nhập, hệ thống chặn tự kiểm soát),
phê duyệt giao Lãnh đạo lưu trữ. Sửa được ở trang Vai trò."""
from django.db import migrations

QUYEN = [("ho_so.kiem_soat_nop_luu", "Kiểm soát hồ sơ nộp lưu đã nhập", "Hồ sơ"),
         ("ho_so.duyet_nop_luu", "Phê duyệt hồ sơ nộp lưu (trước khi nhập kho)", "Hồ sơ")]
THEM = {"CAN_BO_LUU_TRU": ["ho_so.kiem_soat_nop_luu"], "LANH_DAO_LUU_TRU": ["ho_so.duyet_nop_luu"]}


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
    dependencies = [("tai_khoan", "0010_quyen_so_kho")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
