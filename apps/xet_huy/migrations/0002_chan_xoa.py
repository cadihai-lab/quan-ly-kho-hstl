"""Chặn xóa hồ sơ về việc hủy tài liệu ở mức CSDL (QĐ 424 Đ18 k5: lưu tối thiểu 20 năm)."""
from django.db import migrations

BANG = ["xet_huy_dotxethuy", "xet_huy_dongdanhmuc", "xet_huy_thanhvienhoidong", "xet_huy_tepdot"]
SQL = r"""
CREATE OR REPLACE FUNCTION xet_huy_chan_xoa() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'Bảng % không cho phép xóa', TG_TABLE_NAME;
END $$;
""" + "".join(f"CREATE TRIGGER {b}_khong_xoa BEFORE DELETE ON {b} FOR EACH ROW "
              f"EXECUTE FUNCTION xet_huy_chan_xoa();\n" for b in BANG)
NGUOC = "".join(f"DROP TRIGGER IF EXISTS {b}_khong_xoa ON {b};\n" for b in BANG) + \
    "DROP FUNCTION IF EXISTS xet_huy_chan_xoa();"


class Migration(migrations.Migration):
    dependencies = [("xet_huy", "0001_initial")]
    operations = [migrations.RunSQL(SQL, NGUOC)]
