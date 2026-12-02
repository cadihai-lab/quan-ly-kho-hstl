from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render

from apps.ho_so.models import HoSo
from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.phan_quyen import co_quyen, tu_choi

from . import dich_vu
from .dich_vu import QS
from .forms import TaiLenForm
from .models import TepSoHoa


def _dang_nhap(view):
    def _v(request, *a, **kw):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login

            return redirect_to_login(request.get_full_path())
        return view(request, *a, **kw)

    _v.__name__ = view.__name__
    return _v


@_dang_nhap
def tien_do(request):
    u = request.user
    if not (co_quyen(u, QS.XEM_TIEN_DO) or dich_vu.xem_tat_ca(u)):
        return tu_choi(request, "Thiếu quyền xem tiến độ số hóa")
    td = dich_vu.tien_do()
    dong = []
    for ma, ten in (("VINH_VIEN", "Vĩnh viễn"), ("SO_NAM", "Có thời hạn"), ("KHAC", "Thời hạn ghi dạng chữ")):
        r = td.get(ma, {"tong": 0, "da_so_hoa": 0})
        dong.append({"ten": ten, "tong": r["tong"], "da": r["da_so_hoa"],
                     "pt": round(100 * r["da_so_hoa"] / r["tong"]) if r["tong"] else 0})
    trang = Paginator(dich_vu.cho_so_hoa().select_related("don_vi", "phong", "hop"), 50).get_page(
        request.GET.get("trang"))
    return render(request, "so_hoa/tien_do.html", {"dong": dong, "trang": trang, "tham_so": "",
                                                   "tai_len": co_quyen(u, QS.TAI_LEN)})


@_dang_nhap
def ho_so_so_hoa(request, pk):
    hs = get_object_or_404(HoSo.objects.select_related("don_vi", "phong", "hop"), pk=pk)
    u = request.user
    if not dich_vu.xem_duoc(u, hs):
        return tu_choi(request, "Không có quyền xem bản số hóa của hồ sơ này")
    tai_len = co_quyen(u, QS.TAI_LEN)
    form = TaiLenForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if not tai_len:
            return tu_choi(request, "Thiếu quyền tải bản số hóa")
        if form.is_valid():
            d = form.cleaned_data
            try:
                t = dich_vu.tai_len(hs, u, d["tep"], stt=d["stt"], thay_the=d["thay_the"], trich_yeu=d["trich_yeu"],
                                    so_trang=d["so_trang"], do_phan_giai=d["do_phan_giai"], mau_sac=d["mau_sac"],
                                    ghi_chu=d["ghi_chu"])
            except ValidationError as e:
                form.add_error(None, e)
            else:
                messages.success(request, f"Đã lưu {t.ten_tep}.")
                return redirect("ho_so_so_hoa", pk=hs.pk)
    ds = hs.tep_so_hoa.select_related("nguoi_tai").order_by("stt", "-thoi_diem")
    return render(request, "so_hoa/ho_so.html", {
        "hs": hs, "ds": ds.filter(con_hieu_luc=True), "cu": ds.filter(con_hieu_luc=False), "form": form,
        "tai_len": tai_len and hs.trang_thai in dich_vu.DUOC_SO_HOA and hs.hinh_thuc == HoSo.HinhThuc.GIAY,
        "tai_ve": dich_vu.tai_ve_duoc(u)})


@_dang_nhap
def tep_xem(request, pk):
    t = get_object_or_404(TepSoHoa.objects.select_related("ho_so"), pk=pk)
    u = request.user
    if not dich_vu.xem_duoc(u, t.ho_so):
        return tu_choi(request, "Không có quyền xem bản số hóa")
    tai_ve = request.GET.get("tai_ve") == "1"
    if tai_ve and not dich_vu.tai_ve_duoc(u):
        return tu_choi(request, "Không có quyền tải bản số hóa về máy")
    nhat_ky.ghi(NhatKyHeThong.HanhDong.XEM, nguoi_dung=u, dia_chi_ip=lay_ip(request), doi_tuong="so_hoa.TepSoHoa",
                doi_tuong_id=t.pk, mo_ta=f"{'Tải về' if tai_ve else 'Xem'} bản số hóa {t.ten_tep}")
    r = FileResponse(t.tep.open("rb"), content_type="application/pdf", as_attachment=tai_ve, filename=t.ten_tep)
    r["Cache-Control"] = "no-store"
    r["X-Frame-Options"] = "SAMEORIGIN"
    return r
