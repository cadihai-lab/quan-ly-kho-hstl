"""Quản trị hệ thống xem được các trang nghiệp vụ để có nút Xóa ở từng trang (người dùng yêu cầu 23/12/2026). Chỉ xem,
không lập, không duyệt; phạm vi theo đơn vị của phân công. Bỏ bớt được ở trang Vai trò."""
from django.db import migrations

XEM = ["ho_so.xem_tat_ca", "danh_muc.xem", "kho.xem", "khai_thac.xem_tat_ca", "kiem_ke.xem", "xet_huy.xem"]
CU = "Không có quyền nghiệp vụ trên hồ sơ."
MOI = "Xem được các trang nghiệp vụ, không lập, không duyệt."


def them(apps, schema_editor):
    Quyen = apps.get_model("tai_khoan", "Quyen")
    vt = apps.get_model("tai_khoan", "VaiTro").objects.filter(ma="QUAN_TRI_HE_THONG").first()
    if vt:
        vt.quyen.add(*Quyen.objects.filter(ma__in=XEM))
        vt.mo_ta = vt.mo_ta.replace(CU, MOI)
        vt.save(update_fields=["mo_ta"])


class Migration(migrations.Migration):
    dependencies = [("tai_khoan", "0014_quyen_xoa_tat_ca")]
    operations = [migrations.RunPython(them, migrations.RunPython.noop)]
