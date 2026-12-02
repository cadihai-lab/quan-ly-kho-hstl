"""Chặn xóa đợt và dòng điều chuyển ở mức CSDL."""
from django.db import migrations

BANG = ["dieu_chuyen_dotdieuchuyen", "dieu_chuyen_dongdieuchuyen"]
SQL = r"""
CREATE OR REPLACE FUNCTION dieu_chuyen_chan_xoa() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'Bảng % không cho phép xóa', TG_TABLE_NAME;
END $$;
""" + "".join(f"CREATE TRIGGER {b}_khong_xoa BEFORE DELETE ON {b} FOR EACH ROW "
              f"EXECUTE FUNCTION dieu_chuyen_chan_xoa();\n" for b in BANG)
NGUOC = "".join(f"DROP TRIGGER IF EXISTS {b}_khong_xoa ON {b};\n" for b in BANG) + \
    "DROP FUNCTION IF EXISTS dieu_chuyen_chan_xoa();"


class Migration(migrations.Migration):
    dependencies = [("dieu_chuyen", "0001_initial")]
    operations = [migrations.RunSQL(SQL, NGUOC)]
