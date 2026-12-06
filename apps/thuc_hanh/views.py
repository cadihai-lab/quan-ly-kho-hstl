from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip
from apps.nhat_ky.models import NhatKyHeThong

from . import kho_thu, tinh_huong


@login_required
@require_POST
def bat_dau(request, ma):
    if ma not in tinh_huong.TINH_HUONG:
        messages.error(request, "Chưa có tình huống thực hành này.")
        return redirect("trang_chu")
    try:
        ten = kho_thu.bat_dau(request.user, ma)
    except ValueError as e:
        messages.error(request, str(e))
        return redirect("trang_chu")
    request.session["thuc_hanh"] = {"ma": ma, "schema": ten}
    nhat_ky.ghi(NhatKyHeThong.HanhDong.THUC_HANH, nguoi_dung=request.user, dia_chi_ip=lay_ip(request),
                doi_tuong="thuc_hanh", doi_tuong_id=ma, mo_ta=f"Bắt đầu thực hành tình huống {ma} trên kho thử")
    return redirect(reverse(tinh_huong.TINH_HUONG[ma]["trang"]))


@login_required
@require_POST
def ket_thuc(request):
    tt = request.session.pop("thuc_hanh", None)
    kho_thu.xoa_kho(request.user.pk)
    if tt:
        nhat_ky.ghi(NhatKyHeThong.HanhDong.THUC_HANH, nguoi_dung=request.user, dia_chi_ip=lay_ip(request),
                    doi_tuong="thuc_hanh", doi_tuong_id=tt.get("ma", ""), mo_ta="Kết thúc thực hành, đã xóa kho thử")
    messages.success(request, "Đã kết thúc thực hành. Dữ liệu thử đã được xóa, kho thật không bị thay đổi.")
    return redirect("trang_chu")
