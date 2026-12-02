"""Trigger PostgreSQL: bảng nhật ký chỉ cho phép INSERT."""
from django.db import migrations

TAO = """
CREATE OR REPLACE FUNCTION nhat_ky_chan_sua_xoa() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'Nhật ký hệ thống chỉ cho phép thêm mới (thao tác % bị từ chối)', TG_OP
        USING ERRCODE = 'insufficient_privilege';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER nhat_ky_chan_update_delete
    BEFORE UPDATE OR DELETE ON nhat_ky_nhatkyhethong
    FOR EACH ROW EXECUTE FUNCTION nhat_ky_chan_sua_xoa();

CREATE TRIGGER nhat_ky_chan_truncate
    BEFORE TRUNCATE ON nhat_ky_nhatkyhethong
    FOR EACH STATEMENT EXECUTE FUNCTION nhat_ky_chan_sua_xoa();
"""

GO = """
DROP TRIGGER IF EXISTS nhat_ky_chan_truncate ON nhat_ky_nhatkyhethong;
DROP TRIGGER IF EXISTS nhat_ky_chan_update_delete ON nhat_ky_nhatkyhethong;
DROP FUNCTION IF EXISTS nhat_ky_chan_sua_xoa();
"""


class Migration(migrations.Migration):
    dependencies = [("nhat_ky", "0002_initial")]
    operations = [migrations.RunSQL(TAO, GO)]
