"""Quản trị hệ thống lập bản sửa đổi danh mục và tự ghi nhận ban hành được (người dùng chọn 30/12/2026). Các vai trò khác
vẫn theo nguyên tắc người nhập không tự ghi nhận.
Đặt ở danh_muc để không trùng số với migration của tai_khoan đang chờ gộp. Bỏ bớt được ở trang Vai trò."""
from django.db import migrations, models


def them(apps, schema_editor):
    Quyen = apps.get_model("tai_khoan", "Quyen")
    Quyen.objects.update_or_create(ma="danh_muc.tu_ghi_nhan", defaults={
        "ten": "Tự ghi nhận ban hành danh mục do chính mình nhập", "nhom": "Danh mục"})
    vt = apps.get_model("tai_khoan", "VaiTro").objects.filter(ma="QUAN_TRI_HE_THONG").first()
    if vt:
        vt.quyen.add(*Quyen.objects.filter(ma__in=["danh_muc.quan_ly", "danh_muc.ghi_nhan_ban_hanh",
                                                   "danh_muc.tu_ghi_nhan"]))
        vt.mo_ta = vt.mo_ta.replace("Xem được các trang nghiệp vụ, không lập, không duyệt.",
                                    "Xem được các trang nghiệp vụ, không lập, không duyệt; "
                                    "lập và tự ghi nhận được bản sửa đổi danh mục hồ sơ.")
        vt.save(update_fields=["mo_ta"])


class Migration(migrations.Migration):
    dependencies = [("danh_muc", "0002_khoa_sau_ban_hanh"), ("tai_khoan", "0015_quan_tri_xem_nghiep_vu")]
    operations = [
        migrations.AddField("bangdanhmuc", "nguoi_da_sua", models.JSONField(default=list, editable=False)),
        migrations.RunPython(them, migrations.RunPython.noop),
    ]
