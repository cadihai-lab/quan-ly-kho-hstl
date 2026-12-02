"""Lớp bảo vệ ở CSDL: danh mục đã ban hành không sửa, không xóa được; dòng của nó cũng vậy.

Chỉ cho phép một thay đổi trên danh mục đã ban hành: HIEU_LUC -> HET_HIEU_LUC khi bị thay thế.
"""
from django.db import migrations

SQL = r"""
CREATE OR REPLACE FUNCTION danh_muc_khoa_bang() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'Không được xóa danh mục hồ sơ (id %)', OLD.id;
  END IF;
  IF OLD.trang_thai <> 'NHAP' THEN
    IF OLD.trang_thai = 'HIEU_LUC' AND NEW.trang_thai = 'HET_HIEU_LUC'
       AND (to_jsonb(NEW) - 'trang_thai') = (to_jsonb(OLD) - 'trang_thai') THEN
      RETURN NEW;
    END IF;
    RAISE EXCEPTION 'Danh mục hồ sơ đã ban hành (id %), không sửa được', OLD.id;
  END IF;
  RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION danh_muc_khoa_dong() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE tt text;
BEGIN
  IF TG_OP IN ('UPDATE', 'DELETE') THEN
    SELECT trang_thai INTO tt FROM danh_muc_bangdanhmuc WHERE id = OLD.bang_id;
    IF tt <> 'NHAP' THEN
      RAISE EXCEPTION 'Danh mục đã ban hành, không sửa hoặc xóa dòng được';
    END IF;
  END IF;
  IF TG_OP IN ('INSERT', 'UPDATE') THEN
    SELECT trang_thai INTO tt FROM danh_muc_bangdanhmuc WHERE id = NEW.bang_id;
    IF tt <> 'NHAP' THEN
      RAISE EXCEPTION 'Danh mục đã ban hành, không thêm dòng được';
    END IF;
    RETURN NEW;
  END IF;
  RETURN OLD;
END $$;

CREATE TRIGGER danh_muc_khoa_bang BEFORE UPDATE OR DELETE ON danh_muc_bangdanhmuc
  FOR EACH ROW EXECUTE FUNCTION danh_muc_khoa_bang();
CREATE TRIGGER danh_muc_khoa_loai BEFORE INSERT OR UPDATE OR DELETE ON danh_muc_loaihoso
  FOR EACH ROW EXECUTE FUNCTION danh_muc_khoa_dong();
CREATE TRIGGER danh_muc_khoa_nhom BEFORE INSERT OR UPDATE OR DELETE ON danh_muc_nhomhoso
  FOR EACH ROW EXECUTE FUNCTION danh_muc_khoa_dong();
"""

NGUOC = """
DROP TRIGGER IF EXISTS danh_muc_khoa_bang ON danh_muc_bangdanhmuc;
DROP TRIGGER IF EXISTS danh_muc_khoa_loai ON danh_muc_loaihoso;
DROP TRIGGER IF EXISTS danh_muc_khoa_nhom ON danh_muc_nhomhoso;
DROP FUNCTION IF EXISTS danh_muc_khoa_bang();
DROP FUNCTION IF EXISTS danh_muc_khoa_dong();
"""


class Migration(migrations.Migration):
    dependencies = [("danh_muc", "0001_initial")]
    operations = [migrations.RunSQL(SQL, NGUOC)]
