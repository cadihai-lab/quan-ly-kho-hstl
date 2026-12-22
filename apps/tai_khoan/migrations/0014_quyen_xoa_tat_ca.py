"""Quyền xóa mọi dữ liệu, kể cả đã được lãnh đạo phê duyệt (người dùng yêu cầu 22/12/2026). Giao cho Quản trị hệ thống;
phạm vi theo đơn vị của phân công. Sửa được ở trang Vai trò."""
from django.db import migrations

MA = "he_thong.xoa_tat_ca"
MO_TA = "Xóa được mọi dữ liệu trong phạm vi được giao, kể cả đã phê duyệt (phải ghi lý do, lưu nhật ký)."


def tao(apps, schema_editor):
    Quyen = apps.get_model("tai_khoan", "Quyen")
    VaiTro = apps.get_model("tai_khoan", "VaiTro")
    q, _ = Quyen.objects.update_or_create(ma=MA, defaults={
        "ten": "Xóa mọi dữ liệu, kể cả đã được phê duyệt", "nhom": "Hệ thống"})
    vt = VaiTro.objects.filter(ma="QUAN_TRI_HE_THONG").first()
    if vt:
        vt.quyen.add(q)
        if MO_TA not in vt.mo_ta:
            vt.mo_ta = f"{vt.mo_ta} {MO_TA}".strip()
            vt.save(update_fields=["mo_ta"])


class Migration(migrations.Migration):
    dependencies = [("tai_khoan", "0013_tai_khoan_co_cau_moi")]
    operations = [migrations.RunPython(tao, migrations.RunPython.noop)]
