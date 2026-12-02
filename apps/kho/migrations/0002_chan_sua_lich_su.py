"""Lịch sử di chuyển hộp chỉ ghi thêm; chặn xóa vị trí và hộp ở mức CSDL."""
from django.db import migrations

SQL = r"""
CREATE OR REPLACE FUNCTION kho_chan_sua_xoa() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'Bảng % không cho phép %', TG_TABLE_NAME, TG_OP;
END $$;
CREATE TRIGGER kho_lich_su_chi_ghi_them BEFORE UPDATE OR DELETE ON kho_dichuyenhop
  FOR EACH ROW EXECUTE FUNCTION kho_chan_sua_xoa();
CREATE TRIGGER kho_vi_tri_khong_xoa BEFORE DELETE ON kho_vitri
  FOR EACH ROW EXECUTE FUNCTION kho_chan_sua_xoa();
CREATE TRIGGER kho_hop_khong_xoa BEFORE DELETE ON kho_hop
  FOR EACH ROW EXECUTE FUNCTION kho_chan_sua_xoa();
"""
NGUOC = """
DROP TRIGGER IF EXISTS kho_lich_su_chi_ghi_them ON kho_dichuyenhop;
DROP TRIGGER IF EXISTS kho_vi_tri_khong_xoa ON kho_vitri;
DROP TRIGGER IF EXISTS kho_hop_khong_xoa ON kho_hop;
DROP FUNCTION IF EXISTS kho_chan_sua_xoa();
"""


class Migration(migrations.Migration):
    dependencies = [("kho", "0001_initial")]
    operations = [migrations.RunSQL(SQL, NGUOC)]
