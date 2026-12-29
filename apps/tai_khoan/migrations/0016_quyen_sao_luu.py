"""Quyền sao lưu dữ liệu và tải bản sao về máy (người dùng yêu cầu 29/12/2026). Giao cho Quản trị hệ thống, sửa được ở
trang Vai trò. Bản toàn hệ thống chỉ dành cho phân công không giới hạn đơn vị."""
from django.db import migrations

MA = "he_thong.sao_luu"
MO_TA = "Sao lưu dữ liệu và tải bản sao về máy (phải nhập lại mật khẩu, lưu nhật ký)."


def tao(apps, schema_editor):
    q, _ = apps.get_model("tai_khoan", "Quyen").objects.update_or_create(ma=MA, defaults={
        "ten": "Sao lưu dữ liệu, tải bản sao về máy", "nhom": "Hệ thống"})
    vt = apps.get_model("tai_khoan", "VaiTro").objects.filter(ma="QUAN_TRI_HE_THONG").first()
    if vt:
        vt.quyen.add(q)
        if MO_TA not in vt.mo_ta:
            vt.mo_ta = f"{vt.mo_ta} {MO_TA}".strip()
            vt.save(update_fields=["mo_ta"])


class Migration(migrations.Migration):
    dependencies = [("tai_khoan", "0015_quan_tri_xem_nghiep_vu")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
