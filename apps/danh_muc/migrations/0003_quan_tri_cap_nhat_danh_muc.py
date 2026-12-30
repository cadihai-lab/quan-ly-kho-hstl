"""Quản trị hệ thống nhập, sửa được bản nháp danh mục (người dùng yêu cầu 30/12/2026). Ghi nhận ban hành vẫn do người khác.
Đặt ở danh_muc để không trùng số với migration của tai_khoan đang chờ gộp. Bỏ bớt được ở trang Vai trò."""
from django.db import migrations, models


def them(apps, schema_editor):
    q = apps.get_model("tai_khoan", "Quyen").objects.filter(ma="danh_muc.quan_ly").first()
    vt = apps.get_model("tai_khoan", "VaiTro").objects.filter(ma="QUAN_TRI_HE_THONG").first()
    if q and vt:
        vt.quyen.add(q)
        vt.mo_ta = vt.mo_ta.replace("Xem được các trang nghiệp vụ, không lập, không duyệt.",
                                    "Xem được các trang nghiệp vụ, không lập, không duyệt; "
                                    "nhập được bản sửa đổi danh mục hồ sơ.")
        vt.save(update_fields=["mo_ta"])


class Migration(migrations.Migration):
    dependencies = [("danh_muc", "0002_khoa_sau_ban_hanh"), ("tai_khoan", "0015_quan_tri_xem_nghiep_vu")]
    operations = [
        migrations.AddField("bangdanhmuc", "nguoi_da_sua", models.JSONField(default=list, editable=False)),
        migrations.RunPython(them, migrations.RunPython.noop),
    ]
