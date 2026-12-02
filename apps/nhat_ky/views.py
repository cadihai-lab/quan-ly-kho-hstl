from datetime import datetime, time

from django.core.paginator import Paginator
from django.shortcuts import render
from django.utils import timezone

from apps.tai_khoan.phan_quyen import Q_, yeu_cau_quyen

from . import dich_vu
from .middleware import lay_ip
from .models import NhatKyHeThong


def _ngay(chuoi):
    try:
        return datetime.strptime(chuoi, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


@yeu_cau_quyen(Q_.XEM_NHAT_KY)
def nhat_ky_ds(request):
    qs = NhatKyHeThong.objects.select_related("nguoi_dung")
    tu, den = _ngay(request.GET.get("tu")), _ngay(request.GET.get("den"))
    tz = timezone.get_current_timezone()
    if tu:
        qs = qs.filter(thoi_gian__gte=datetime.combine(tu, time.min, tz))
    if den:
        qs = qs.filter(thoi_gian__lte=datetime.combine(den, time.max, tz))
    if hd := request.GET.get("hanh_dong"):
        qs = qs.filter(hanh_dong=hd)
    if tk := request.GET.get("ten_dang_nhap", "").strip():
        qs = qs.filter(ten_dang_nhap__icontains=tk)
    trang = Paginator(qs, 50).get_page(request.GET.get("trang"))
    tham_so = request.GET.copy()
    tham_so.pop("trang", None)
    return render(request, "nhat_ky/nhat_ky_ds.html", {
        "trang": trang, "hanh_dong": NhatKyHeThong.HanhDong.choices, "loc": request.GET,
        "tham_so": tham_so.urlencode(),
    })


@yeu_cau_quyen(Q_.XEM_NHAT_KY)
def kiem_tra(request):
    hop_le, so_dong, loi = dich_vu.kiem_tra_chuoi()
    dich_vu.ghi(NhatKyHeThong.HanhDong.KIEM_TRA_NHAT_KY, nguoi_dung=request.user, dia_chi_ip=lay_ip(request),
                mo_ta=f"{'Hợp lệ' if hop_le else 'PHÁT HIỆN SAI LỆCH'}: {so_dong} dòng, {len(loi)} lỗi")
    return render(request, "nhat_ky/kiem_tra.html", {"hop_le": hop_le, "so_dong": so_dong, "loi": loi[:200]})
