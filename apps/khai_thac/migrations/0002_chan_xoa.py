"""Chặn xóa phiếu, sổ giao nhận, biên bản ở mức CSDL."""
from django.db import migrations

BANG = ["khai_thac_phieuyeucau", "khai_thac_giaonhan", "khai_thac_bienbanhuhong", "khai_thac_dongbienban"]
SQL = r"""
CREATE OR REPLACE FUNCTION khai_thac_chan_xoa() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'Bảng % không cho phép xóa', TG_TABLE_NAME;
END $$;
""" + "".join(f"CREATE TRIGGER {b}_khong_xoa BEFORE DELETE ON {b} FOR EACH ROW "
              f"EXECUTE FUNCTION khai_thac_chan_xoa();\n" for b in BANG)
NGUOC = "".join(f"DROP TRIGGER IF EXISTS {b}_khong_xoa ON {b};\n" for b in BANG) + \
    "DROP FUNCTION IF EXISTS khai_thac_chan_xoa();"


class Migration(migrations.Migration):
    dependencies = [("khai_thac", "0001_initial")]
    operations = [migrations.RunSQL(SQL, NGUOC)]
