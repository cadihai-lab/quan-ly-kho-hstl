"""Kho thử riêng cho chế độ Thực hành (người dùng chọn phương án A, 06/12/2026).

Mỗi người thực hành có một schema PostgreSQL riêng tên thuc_hanh_<mã người dùng> trong cùng cơ sở dữ liệu:
- Sao cấu trúc mọi bảng của ứng dụng (rỗng). Khóa ngoại, trigger không sao chép nên xóa schema là mất sạch.
- Chép bản sao toàn bộ dữ liệu của chi nhánh (người dùng bị vô hiệu mật khẩu, không chép nhật ký hệ thống, không chép
  tệp đính kèm). Người dùng chọn phương án "toàn bộ dữ liệu chi nhánh" ngày 06/12/2026.
- Quyền khi thực hành chỉ là vai trò đang tập (quyền thật của người đó trong kho thử bị bỏ).
- Đợt, người "khác" và danh mục mẫu là dữ liệu giả, dựng bằng chính các hàm nghiệp vụ của ứng dụng.
- Trong lúc thực hành, mọi truy vấn của yêu cầu đi vào schema này; kho thật (public) không bị đọc hay ghi.
"""
import contextlib
import re
from datetime import timedelta

from django.db import connection, transaction
from django.utils import timezone

from .models import ThucHanhPhien

MAU_SCHEMA = re.compile(r"^thuc_hanh_\d+$")
HET_HAN = timedelta(hours=12)
# Bảng không sao: phiên đăng nhập và bảng của chính chế độ thực hành, ở lại kho thật.
KHONG_SAO = {"django_session", "thuc_hanh_thuchanhphien"}
# Bảng không chép dữ liệu: nhật ký hệ thống thật (kho thử có nhật ký riêng, trống).
KHONG_CHEP_DU_LIEU = {"nhat_ky_nhatkyhethong"}
NGUOI_GIA_TU = 9_000_000  # mã người giả, cao hơn mọi mã thật


def ten_schema(nguoi_dung_id):
    return f"thuc_hanh_{int(nguoi_dung_id)}"


def _hop_le(ten):
    if not MAU_SCHEMA.match(ten or ""):
        raise ValueError("Tên kho thử không hợp lệ")
    return ten


@contextlib.contextmanager
def trong_kho(ten):
    """Chạy các truy vấn trong kho thử; ra khỏi khối là về kho thật. Không có đường lùi sang public."""
    _hop_le(ten)
    with connection.cursor() as c:
        c.execute(f"SET search_path TO {connection.ops.quote_name(ten)}")
    try:
        yield
    finally:
        ve_kho_that()


def ve_kho_that():
    with connection.cursor() as c:
        c.execute("SET search_path TO public")


def kho_ton_tai(ten):
    _hop_le(ten)
    with connection.cursor() as c:
        c.execute("SELECT 1 FROM information_schema.schemata WHERE schema_name = %s", [ten])
        return c.fetchone() is not None


def xoa_kho(nguoi_dung_id):
    """Xóa kho thử và phiên của người đó. Gọi được nhiều lần."""
    ten = ten_schema(nguoi_dung_id)
    ve_kho_that()
    with connection.cursor() as c:
        c.execute(f"DROP SCHEMA IF EXISTS {connection.ops.quote_name(ten)} CASCADE")
    ThucHanhPhien.objects.filter(nguoi_dung_id=nguoi_dung_id).delete()


def don_het_han():
    """Xóa kho thử quá 12 giờ không dùng và kho mồ côi (không còn phiên). Trả về số kho đã xóa."""
    gioi_han = timezone.now() - HET_HAN
    ids = set(ThucHanhPhien.objects.filter(cap_nhat__lt=gioi_han).values_list("nguoi_dung_id", flat=True))
    with connection.cursor() as c:
        c.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name LIKE 'thuc\\_hanh\\_%%'")
        co = {r[0] for r in c.fetchall() if MAU_SCHEMA.match(r[0])}
    con_phien = {ten_schema(i) for i in ThucHanhPhien.objects.values_list("nguoi_dung_id", flat=True)}
    for ten in co - con_phien:
        ids.add(int(ten.rsplit("_", 1)[1]))
    for i in ids:
        xoa_kho(i)
    return len(ids)


def khi_dang_xuat(sender, request, user, **kwargs):
    if user is not None and getattr(user, "pk", None):
        xoa_kho(user.pk)


def _tao_schema_va_sao_bang(ten):
    q = connection.ops.quote_name
    ds = sorted(t for t in connection.introspection.django_table_names(only_existing=True) if t not in KHONG_SAO)
    with connection.cursor() as c:
        c.execute(f"DROP SCHEMA IF EXISTS {q(ten)} CASCADE")
        c.execute(f"CREATE SCHEMA {q(ten)}")
        for t in ds:
            c.execute(f"CREATE TABLE {q(ten)}.{q(t)} (LIKE public.{q(t)} INCLUDING DEFAULTS INCLUDING IDENTITY "
                      "INCLUDING CONSTRAINTS INCLUDING INDEXES)")
        for t in ds:
            if t not in KHONG_CHEP_DU_LIEU:
                c.execute(f"INSERT INTO {q(ten)}.{q(t)} SELECT * FROM public.{q(t)}")
        # không ai (kể cả tài khoản thật) đăng nhập được bằng kho thử; mật khẩu thật không được mang theo
        c.execute(f"UPDATE {q(ten)}.tai_khoan_nguoidung SET password = '!' || md5(random()::text), "
                  "bat_buoc_doi_mat_khau = false, so_lan_dang_nhap_sai = 0, khoa_den = NULL")


def dong_bo_chuoi():
    """Đưa bộ đếm tự tăng của mọi bảng lên trên mã lớn nhất đã chép, để dòng mới không trùng mã.
    Chạy khi search_path đã ở kho thử: chỉ đụng các bảng của schema hiện hành."""
    q = connection.ops.quote_name
    with connection.cursor() as c:
        c.execute("SELECT table_name, column_name FROM information_schema.columns "
                  "WHERE table_schema = current_schema() AND is_identity = 'YES'")
        for t, col in c.fetchall():
            c.execute("SELECT pg_get_serial_sequence(%s, %s)", [q(t), col])
            seq = c.fetchone()[0]
            if seq:
                c.execute(f"SELECT setval(%s, COALESCE((SELECT MAX({q(col)}) FROM {q(t)}), 0) + 1, false)", [seq])


def bat_dau(nguoi_dung, ma_kich_ban):
    """Dựng kho thử mới cho người dùng với tình huống ma_kich_ban. Trả về tên schema."""
    from . import tinh_huong

    if ma_kich_ban not in tinh_huong.TINH_HUONG:
        raise ValueError("Không có tình huống này")
    if nguoi_dung.don_vi_id is None:
        raise ValueError("Tài khoản chưa có đơn vị công tác nên chưa thực hành được")
    xoa_kho(nguoi_dung.pk)
    ten = ten_schema(nguoi_dung.pk)
    with transaction.atomic():
        _tao_schema_va_sao_bang(ten)
        with trong_kho(ten):
            dong_bo_chuoi()  # bộ đếm phải vượt mã đã chép trước khi thêm dòng nào
            tinh_huong.gieo(nguoi_dung.pk, ma_kich_ban)
            dong_bo_chuoi()
        now = timezone.now()
        ThucHanhPhien.objects.update_or_create(
            nguoi_dung_id=nguoi_dung.pk,
            defaults={"ma_kich_ban": ma_kich_ban, "ten_schema": ten, "cap_nhat": now})
    return ten
