"""Chặn xóa bản ghi bản số hóa ở mức CSDL."""
from django.db import migrations

SQL = r"""
CREATE OR REPLACE FUNCTION so_hoa_chan_xoa() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'Bảng % không cho phép xóa', TG_TABLE_NAME;
END $$;
CREATE TRIGGER so_hoa_tepsohoa_khong_xoa BEFORE DELETE ON so_hoa_tepsohoa FOR EACH ROW
EXECUTE FUNCTION so_hoa_chan_xoa();
"""
NGUOC = "DROP TRIGGER IF EXISTS so_hoa_tepsohoa_khong_xoa ON so_hoa_tepsohoa; DROP FUNCTION IF EXISTS so_hoa_chan_xoa();"


class Migration(migrations.Migration):
    dependencies = [("so_hoa", "0001_initial")]
    operations = [migrations.RunSQL(SQL, NGUOC)]
