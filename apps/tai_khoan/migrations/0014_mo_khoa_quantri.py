"""Mở khóa và đặt mật khẩu tạm cho tài khoản quantri (chi nhánh yêu cầu 08/12/2026 khi bị tạm khóa trên bản Render).

Chỉ lưu bản băm; mật khẩu tạm giao riêng cho chi nhánh, bắt buộc đổi ở lần đăng nhập đầu.
"""
from django.db import migrations

BAM = 'pbkdf2_sha256$1000000$omQki8TaqJWu0q5peAJsKS$fjzf+REVFwiidID92ikJqVVMZo2v5AvoI+5lg6TNOgk='


def mo_khoa(apps, schema_editor):
    apps.get_model("tai_khoan", "NguoiDung").objects.filter(username="quantri").update(
        password=BAM, so_lan_dang_nhap_sai=0, khoa_den=None, bat_buoc_doi_mat_khau=True, is_active=True)


class Migration(migrations.Migration):
    dependencies = [("tai_khoan", "0013_tai_khoan_co_cau_moi")]
    operations = [migrations.RunPython(mo_khoa, migrations.RunPython.noop)]
