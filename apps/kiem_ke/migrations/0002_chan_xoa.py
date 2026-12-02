"""Chặn xóa đợt và kết quả kiểm kê ở mức CSDL."""
from django.db import migrations

BANG = ["kiem_ke_dotkiemke", "kiem_ke_hopkiemke", "kiem_ke_dongkiemke"]
SQL = r"""
CREATE OR REPLACE FUNCTION kiem_ke_chan_xoa() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'Bảng % không cho phép xóa', TG_TABLE_NAME;
END $$;
""" + "".join(f"CREATE TRIGGER {b}_khong_xoa BEFORE DELETE ON {b} FOR EACH ROW "
              f"EXECUTE FUNCTION kiem_ke_chan_xoa();\n" for b in BANG)
NGUOC = "".join(f"DROP TRIGGER IF EXISTS {b}_khong_xoa ON {b};\n" for b in BANG) + \
    "DROP FUNCTION IF EXISTS kiem_ke_chan_xoa();"


class Migration(migrations.Migration):
    dependencies = [("kiem_ke", "0001_initial")]
    operations = [migrations.RunSQL(SQL, NGUOC)]
