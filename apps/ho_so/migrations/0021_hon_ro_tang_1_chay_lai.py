"""Chạy lại việc nhập 900 hồ sơ tầng nhà 1 kho Hòn Rớ (0020).

Lần chạy 0020 trên CSDL thật không nhập gì: Phòng Kiểm tra, giám sát nội bộ có mã KTNB (dữ liệu ghi KTGS) nên bước
kiểm tra đủ phòng dừng lại. Dữ liệu nay đã ghi KTNB (mã hồ sơ HR-KTNB-KTGS-<năm>-<STT>). Mã đã có thì bỏ qua.
"""
import importlib

from django.db import migrations


def ap_dung(apps, schema_editor):
    importlib.import_module("apps.ho_so.migrations.0020_hon_ro_tang_1").ap_dung(apps, schema_editor)


class Migration(migrations.Migration):
    dependencies = [("ho_so", "0020_hon_ro_tang_1")]
    operations = [migrations.RunPython(ap_dung, migrations.RunPython.noop)]
