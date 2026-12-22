"""Mở đường xóa có kiểm soát ở mức CSDL (người dùng yêu cầu 22/12/2026: bản nháp xóa được, quản trị xóa được tất cả).

Các trigger chặn xóa vẫn còn nguyên. Chúng chỉ cho qua khi giao dịch hiện tại đã đặt kho_hstl.cho_xoa = '1', việc này
chỉ apps.xoa_du_lieu.dich_vu làm sau khi kiểm tra quyền và ghi nhật ký. Xóa bằng SQL trực tiếp hoặc từ chỗ khác trong
ứng dụng vẫn bị từ chối. Bảng nhật ký hệ thống không đổi: không ai xóa được.
"""
from django.db import migrations

CHO = "current_setting('kho_hstl.cho_xoa', true) = '1'"
DON_GIAN = ["ho_so_chan_xoa", "xet_huy_chan_xoa", "dieu_chuyen_chan_xoa", "kiem_ke_chan_xoa", "khai_thac_chan_xoa"]


def _don_gian(ten, mo):
    cho = f"  IF {CHO} THEN RETURN OLD; END IF;\n" if mo else ""
    return (f"CREATE OR REPLACE FUNCTION {ten}() RETURNS trigger LANGUAGE plpgsql AS $$\nBEGIN\n{cho}"
            "  RAISE EXCEPTION 'Bảng % không cho phép xóa', TG_TABLE_NAME;\nEND $$;\n")


def _kho(mo):
    cho = f"  IF TG_OP = 'DELETE' AND {CHO} THEN RETURN OLD; END IF;\n" if mo else ""
    return ("CREATE OR REPLACE FUNCTION kho_chan_sua_xoa() RETURNS trigger LANGUAGE plpgsql AS $$\nBEGIN\n" + cho
            + "  RAISE EXCEPTION 'Bảng % không cho phép %', TG_TABLE_NAME, TG_OP;\nEND $$;\n")


def _danh_muc(mo):
    cho_bang = (f"  IF {CHO} THEN\n    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;\n    RETURN NEW;\n  END IF;\n"
                if mo else "")
    cho_dong = f"  IF TG_OP = 'DELETE' AND {CHO} THEN RETURN OLD; END IF;\n" if mo else ""
    return f"""
CREATE OR REPLACE FUNCTION danh_muc_khoa_bang() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
{cho_bang}  IF TG_OP = 'DELETE' THEN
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
{cho_dong}  IF TG_OP IN ('UPDATE', 'DELETE') THEN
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
"""


def sql(mo):
    return "".join(_don_gian(t, mo) for t in DON_GIAN) + _kho(mo) + _danh_muc(mo)


class Migration(migrations.Migration):
    dependencies = [("ho_so", "0002_chan_xoa"), ("xet_huy", "0002_chan_xoa"), ("dieu_chuyen", "0002_chan_xoa"),
                    ("kiem_ke", "0002_chan_xoa"), ("khai_thac", "0002_chan_xoa"),
                    ("kho", "0002_chan_sua_lich_su"), ("danh_muc", "0002_khoa_sau_ban_hanh")]
    operations = [migrations.RunSQL(sql(True), sql(False))]
