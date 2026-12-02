"""Chặn xóa hồ sơ, phông, đợt nộp lưu, đợt nhập kho ở mức CSDL (kể cả khi ai đó chạy SQL trực tiếp)."""
from django.db import migrations

BANG = ["ho_so_hoso", "ho_so_phong", "ho_so_dotnopluu", "ho_so_dotnhapkho"]
SQL = r"""
CREATE OR REPLACE FUNCTION ho_so_chan_xoa() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'Bảng % không cho phép xóa', TG_TABLE_NAME;
END $$;
""" + "".join(f"CREATE TRIGGER {b}_khong_xoa BEFORE DELETE ON {b} FOR EACH ROW EXECUTE FUNCTION ho_so_chan_xoa();\n"
              for b in BANG)
NGUOC = "".join(f"DROP TRIGGER IF EXISTS {b}_khong_xoa ON {b};\n" for b in BANG) + \
    "DROP FUNCTION IF EXISTS ho_so_chan_xoa();"


class Migration(migrations.Migration):
    dependencies = [("ho_so", "0001_initial")]
    operations = [migrations.RunSQL(SQL, NGUOC)]
