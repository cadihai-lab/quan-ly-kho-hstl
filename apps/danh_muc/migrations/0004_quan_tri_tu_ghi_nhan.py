"""Quản trị hệ thống tự ghi nhận ban hành được bản sửa đổi mình nhập (người dùng chọn 30/12/2026). Các vai trò khác vẫn
theo nguyên tắc người nhập không tự ghi nhận. Bỏ bớt được ở trang Vai trò."""
from django.db import migrations


def them(apps, schema_editor):
    Quyen = apps.get_model("tai_khoan", "Quyen")
    q, _ = Quyen.objects.update_or_create(ma="danh_muc.tu_ghi_nhan", defaults={
        "ten": "Tự ghi nhận ban hành danh mục do chính mình nhập", "nhom": "Danh mục"})
    vt = apps.get_model("tai_khoan", "VaiTro").objects.filter(ma="QUAN_TRI_HE_THONG").first()
    if vt:
        vt.quyen.add(q, *Quyen.objects.filter(ma="danh_muc.ghi_nhan_ban_hanh"))
        vt.mo_ta = vt.mo_ta.replace("nhập được bản sửa đổi danh mục hồ sơ.",
                                    "lập và tự ghi nhận được bản sửa đổi danh mục hồ sơ.")
        vt.save(update_fields=["mo_ta"])


class Migration(migrations.Migration):
    dependencies = [("danh_muc", "0003_quan_tri_cap_nhat_danh_muc")]
    operations = [migrations.RunPython(them, migrations.RunPython.noop)]
