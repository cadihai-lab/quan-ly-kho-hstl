import shutil

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, StreamingHttpResponse
from django.shortcuts import redirect, render
from django.utils.http import content_disposition_header

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.forms import DangNhapForm
from apps.tai_khoan.phan_quyen import tu_choi, yeu_cau_quyen

from . import dich_vu


def _dang_thuc_hanh(request):
    return bool(request.session.get("thuc_hanh"))


def _nhac_thuc_hanh(request):
    messages.error(request, "Đang thực hành trên dữ liệu thử. Bấm Kết thúc thực hành rồi mới sao lưu, tải về.")
    return redirect("sao_luu")


@yeu_cau_quyen(dich_vu.SAO_LUU)
def trang(request):
    toan_bo, ds_cn = dich_vu.toan_he_thong(request.user), dich_vu.ds_chi_nhanh(request.user)
    if request.method == "POST":
        if _dang_thuc_hanh(request):
            return _nhac_thuc_hanh(request)
        cn = None
        if request.POST.get("loai") != "toan-bo":
            cn = next((d for d in ds_cn if str(d.pk) == request.POST.get("chi_nhanh")), None)
        if cn is None and not (toan_bo and request.POST.get("loai") == "toan-bo"):
            return tu_choi(request, "Chỉ sao lưu được chi nhánh nằm trọn trong phạm vi được giao")
        try:
            dich_vu.bat_dau(request.user, lay_ip(request), cn)
        except ValidationError as e:
            messages.error(request, e.messages[0])
        return redirect("sao_luu")
    tt = dich_vu.trang_thai()
    duoc_xem_loi = toan_bo or tt["chi_nhanh"] in {d.pk for d in ds_cn}
    try:
        con_trong = shutil.disk_usage(dich_vu.goc()).free
    except OSError:  # chưa có thư mục sao lưu
        con_trong = None
    return render(request, "sao_luu/trang.html", {
        "toan_bo": toan_bo, "ds_chi_nhanh": ds_cn, "ds": dich_vu.ds_ban_sao(request.user), "tt": tt,
        "loi": tt["loi"] if duoc_xem_loi and not tt["dang_chay"] else "", "con_trong": con_trong,
        "thieu_noi_2": not settings.SAO_LUU_DICH_2, "tep_tren_may_ao": settings.S3_BUCKET or settings.GS_BUCKET_NAME})


@yeu_cau_quyen(dich_vu.SAO_LUU)
def tai(request, ma):
    """Tải một bản sao về máy: nhập lại mật khẩu, sai tính như đăng nhập sai (đủ số lần thì tạm khóa tài khoản)."""
    b = dich_vu.tim(request.user, ma)
    if b is None:
        raise Http404
    if _dang_thuc_hanh(request):
        return _nhac_thuc_hanh(request)
    loi = ""
    if request.method == "POST":
        form = DangNhapForm(request, data={"username": request.user.get_username(),
                                           "password": request.POST.get("mat_khau", "")})
        if form.is_valid():
            nhat_ky.ghi(NhatKyHeThong.HanhDong.XUAT_DU_LIEU, nguoi_dung=request.user, dia_chi_ip=lay_ip(request),
                        doi_tuong="sao_luu", doi_tuong_id=b.ma, mo_ta=f"Tải về bản sao lưu {b.ten}, {b.ma}")
            r = StreamingHttpResponse(dich_vu.nen(b.thu_muc), content_type="application/zip")
            r["Content-Disposition"] = content_disposition_header(True, b.ten_tep)
            r["Cache-Control"] = "no-store"
            return r
        tam_khoa = form.has_error("__all__", "tam_khoa")
        loi = form.non_field_errors()[0] if tam_khoa else "Mật khẩu không đúng."
    return render(request, "sao_luu/tai.html", {"b": b, "loi": loi})
