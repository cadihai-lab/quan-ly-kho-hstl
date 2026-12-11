"""Tìm hồ sơ theo từ khóa: mã, tiêu đề, ghi chú, mục lục văn bản (M02), ngày, cụm từ trong ngoặc kép.

Người dùng muốn tra thông tin khách hàng qua tiêu đề hồ sơ và mục lục văn bản (11/12/2026). Quy tắc:
- Gõ có dấu hay không dấu đều được; gõ nhiều từ thì hồ sơ phải có đủ các từ (mỗi từ có thể nằm ở hồ sơ hoặc ở
  một văn bản trong mục lục của hồ sơ).
- "cụm từ" trong ngoặc kép: phải có nguyên cụm, đúng thứ tự.
- Ngày 15/03/2012 (hoặc 15-03-2012, 15.03.2012) và tháng 03/2012: khớp hồ sơ có khoảng thời gian bắt đầu - kết thúc
  chứa ngày/tháng đó, văn bản có ngày đó, hoặc chữ đó trong tiêu đề.
- Trang tra cứu không đăng nhập chỉ tìm trên mã và tiêu đề (apps.khai_thac.cong_khai), không dùng hàm ở đây.

Chỉ dùng phép so khớp chuỗi của Django trên cột đã bỏ dấu, không cần tiện ích mở rộng của PostgreSQL.
"""
import calendar
import datetime
import re

from django.db.models import Case, Count, Exists, IntegerField, OuterRef, Q, Value, When

_CUM_TU = re.compile(r'"([^"]*)"|“([^”]*)”|(\S+)')
_NGAY = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$")
_THANG = re.compile(r"^(\d{1,2})[/.-](\d{4})$")
TOI_DA_TU = 12


def khong_dau(s):
    from apps.danh_muc.dich_vu import _khong_dau

    return _khong_dau(s)


def khoang_cua(chu):
    """'15/03/2012' -> (ngày, ngày); '03/2012' -> (đầu tháng, cuối tháng); '2012' -> (01/01, 31/12). Sai -> None."""
    from .models import MAU_THOI_GIAN

    m = MAU_THOI_GIAN.match((chu or "").strip())
    if not m:
        return None
    a, b, nam = m.groups()
    try:
        nam = int(nam)
        if b is not None:
            d = datetime.date(nam, int(b), int(a))
            return d, d
        if a is not None:
            thang = int(a)
            return datetime.date(nam, thang, 1), datetime.date(nam, thang, calendar.monthrange(nam, thang)[1])
        return datetime.date(nam, 1, 1), datetime.date(nam, 12, 31)
    except ValueError:
        return None


def _ngay_cua_tu(tu):
    """Từ khóa dạng ngày hoặc tháng -> (từ đầu, đến cuối); không phải -> None."""
    if m := _NGAY.match(tu):
        return khoang_cua(f"{m.group(1)}/{m.group(2)}/{m.group(3)}")
    if m := _THANG.match(tu):
        return khoang_cua(f"{m.group(1)}/{m.group(2)}")
    return None


def tach_tu_khoa(q):
    """Trả về danh sách (chuỗi bỏ dấu, khoảng ngày hoặc None). Cụm trong ngoặc kép giữ nguyên là một từ khóa."""
    ket_qua = []
    for m in _CUM_TU.finditer(q or ""):
        goc = next(g for g in m.groups() if g is not None)
        tu = " ".join(khong_dau(goc).split())
        if not tu:
            continue
        ngay = _ngay_cua_tu(tu)
        if ngay is not None:
            # Chữ trong tiêu đề luôn ghi dạng 15/03/2012: đổi 15-03-2012 hay 15.3.2012 về dạng đó để so chữ.
            tu = (f"{ngay[0]:%d/%m/%Y}" if ngay[0] == ngay[1] else f"{ngay[0]:%m/%Y}")
        ket_qua.append((tu, ngay))
    return ket_qua[:TOI_DA_TU]


def _dk_van_ban(tu, ngay):
    from .models import VanBanHoSo

    dk = Q(tim_kiem__contains=tu)
    if ngay is not None:
        dk |= Q(ngay__range=ngay)
    return VanBanHoSo.objects.filter(dk, ho_so=OuterRef("pk"))


def dieu_kien(tu, ngay):
    """Điều kiện Q cho một từ khóa trên hồ sơ (kể cả mục lục văn bản của hồ sơ)."""
    dk = Q(tim_kiem__contains=tu) | Q(loai_ho_so__ma=tu) | Exists(_dk_van_ban(tu, ngay))
    if tu.isdigit() and len(tu) < 9:
        dk |= Q(ho_so_so=int(tu))
    if ngay is not None:
        # Khoảng thời gian của hồ sơ giao với ngày/tháng cần tìm; thiếu một đầu thì lấy đầu còn lại.
        bd, kt = ngay
        dk |= Q(ngay_bat_dau_tim__isnull=False, ngay_bat_dau_tim__lte=kt, ngay_ket_thuc_tim__gte=bd)
    return dk


def loc(qs, q):
    """Lọc hồ sơ theo chuỗi tìm kiếm. Trả về (queryset, danh sách từ khóa đã tách)."""
    tu_khoa = tach_tu_khoa(q)
    for tu, ngay in tu_khoa:
        qs = qs.filter(dieu_kien(tu, ngay))
    return qs, tu_khoa


def xep_hang(qs, tu_khoa):
    """Hồ sơ có đủ từ khóa ngay trong mã, tiêu đề, ghi chú lên trước; hồ sơ chỉ khớp nhờ mục lục văn bản xếp sau."""
    if not tu_khoa:
        return qs
    dk = Q()
    for tu, ngay in tu_khoa:
        con = Q(tim_kiem__contains=tu)
        if ngay is not None:
            con |= Q(ngay_bat_dau_tim__isnull=False, ngay_bat_dau_tim__lte=ngay[1], ngay_ket_thuc_tim__gte=ngay[0])
        dk &= con
    return qs.annotate(_hang=Case(When(dk, then=Value(0)), default=Value(1), output_field=IntegerField())).order_by(
        "_hang", *qs.model._meta.ordering)


def gan_van_ban_khop(ds_ho_so, tu_khoa, toi_da=3):
    """Gắn cho từng hồ sơ: h.van_ban_khop (tối đa `toi_da` dòng M02 khớp ít nhất một từ khóa), h.so_van_ban_khop và
    h.so_dong_muc_luc (tổng số dòng mục lục của hồ sơ, để ghi "dòng 3/12")."""
    from .models import VanBanHoSo

    ds_ho_so = list(ds_ho_so)
    for h in ds_ho_so:
        h.van_ban_khop, h.so_van_ban_khop, h.so_dong_muc_luc = [], 0, 0
    if not tu_khoa or not ds_ho_so:
        return ds_ho_so
    dk = Q()
    for tu, ngay in tu_khoa:
        dk |= Q(tim_kiem__contains=tu)
        if ngay is not None:
            dk |= Q(ngay__range=ngay)
    theo_id = {h.pk: h for h in ds_ho_so}
    tong = dict(VanBanHoSo.objects.filter(ho_so_id__in=theo_id).values("ho_so_id").annotate(n=Count("id"))
                .values_list("ho_so_id", "n"))
    for h in ds_ho_so:
        h.so_dong_muc_luc = tong.get(h.pk, 0)
    for vb in VanBanHoSo.objects.filter(dk, ho_so_id__in=theo_id).order_by("ho_so_id", "stt", "id"):
        h = theo_id[vb.ho_so_id]
        h.so_van_ban_khop += 1
        if len(h.van_ban_khop) < toi_da:
            h.van_ban_khop.append(vb)
    return ds_ho_so

