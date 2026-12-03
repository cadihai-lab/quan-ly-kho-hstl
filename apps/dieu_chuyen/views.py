from functools import wraps

from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.danh_muc.forms import kiem_tra_tep_pdf
from apps.ho_so.models import HoSo
from apps.kho.models import Hop
from apps.tai_khoan.forms import FormBootstrap
from apps.tai_khoan.phan_quyen import co_quyen, tu_choi
from apps.to_chuc.models import DonVi

from . import dich_vu
from .models import DotDieuChuyen

TT = DotDieuChuyen.TrangThai
L = DotDieuChuyen.Loai


class QD:
    LAP = "dieu_chuyen.lap"
    XAC_NHAN = "dieu_chuyen.xac_nhan"


def _yeu_cau(kiem_tra, ly_do):
    def boc(view):
        @wraps(view)
        def _v(request, *a, **kw):
            from django.contrib.auth.views import redirect_to_login

            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not kiem_tra(request.user):
                return tu_choi(request, ly_do)
            return view(request, *a, **kw)

        return _v

    return boc


xem = _yeu_cau(lambda u: co_quyen(u, QD.LAP) or co_quyen(u, QD.XAC_NHAN), "Thiếu quyền điều chuyển hồ sơ")
lap = _yeu_cau(lambda u: co_quyen(u, QD.LAP), "Thiếu quyền lập đợt điều chuyển")
xac_nhan_q = _yeu_cau(lambda u: co_quyen(u, QD.XAC_NHAN), "Thiếu quyền xác nhận điều chuyển")


class DotForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = DotDieuChuyen
        fields = ["loai", "truong_hop", "can_cu", "tu_don_vi", "den_don_vi", "tu_hop", "den_hop", "noi_nhan",
                  "ghi_chu"]
        widgets = {"ghi_chu": forms.Textarea(attrs={"rows": 2})}
        help_texts = {"den_don_vi": "Chỉ dùng khi chuyển sang đơn vị khác.",
                      "tu_hop": "Chỉ dùng khi chuyển sang hộp ở kho khác.",
                      "noi_nhan": "Chỉ dùng khi chuyển ra kho, chi nhánh khác: ghi tên, địa chỉ nơi nhận."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tu_don_vi"].queryset = DonVi.objects.order_by("ma")
        self.fields["den_don_vi"].queryset = DonVi.objects.filter(con_hieu_luc=True).order_by("ma")
        self.fields["tu_hop"].queryset = Hop.objects.select_related("vi_tri").order_by("ma")
        self.fields["den_hop"].queryset = Hop.objects.filter(con_su_dung=True).select_related("vi_tri").order_by("ma")

    def clean(self):
        d = super().clean()
        # Bỏ các trường không thuộc loại đã chọn để không lưu nhầm
        bo = {L.DON_VI: ("tu_hop", "den_hop", "noi_nhan"), L.HOP: ("tu_don_vi", "den_don_vi", "noi_nhan"),
              L.NGOAI: ("den_don_vi", "tu_hop", "den_hop")}.get(d.get("loai"), ())
        for f in bo:
            d[f] = "" if f == "noi_nhan" else None
            setattr(self.instance, f, d[f])
        return d


def _loi(request, e):
    messages.error(request, " ".join(e.messages))


def _ten_chi_nhanh():
    goc = DonVi.objects.filter(don_vi_cha__isnull=True).order_by("id").first()
    return goc.ten if goc else ""


@xem
def dot_ds(request):
    ds = DotDieuChuyen.objects.select_related("tu_don_vi", "den_don_vi", "tu_hop", "den_hop")
    return render(request, "dieu_chuyen/dot_ds.html", {"ds": ds, "lap": co_quyen(request.user, QD.LAP)})


@lap
def dot_them(request):
    form = DotForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        dot = form.save(commit=False)
        dot.nguoi_lap = request.user
        dot.save()
        messages.success(request, "Đã lập đợt. Chọn hồ sơ điều chuyển.")
        return redirect("dieu_chuyen_chi_tiet", pk=dot.pk)
    return render(request, "dieu_chuyen/form.html", {"form": form, "tieu_de": "Lập đợt điều chuyển hồ sơ"})


@xem
def dot_chi_tiet(request, pk):
    dot = get_object_or_404(DotDieuChuyen.objects.select_related(
        "tu_don_vi", "den_don_vi", "tu_hop", "den_hop", "nguoi_lap", "nguoi_xac_nhan"), pk=pk)
    u = request.user
    if request.method == "POST":
        if not co_quyen(u, QD.LAP):
            return tu_choi(request, "Thiếu quyền lập đợt điều chuyển")
        try:
            if request.POST.get("tat_ca"):
                ds = list(dich_vu.ung_vien(dot))
            else:
                ids = [int(i) for i in request.POST.getlist("ho_so") if i.isdigit()]
                ds = list(HoSo.objects.filter(pk__in=ids))
            n = dich_vu.them_ho_so(dot, u, ds)
        except ValidationError as e:
            _loi(request, e)
        else:
            messages.success(request, f"Đã thêm {n} hồ sơ.")
        return redirect("dieu_chuyen_chi_tiet", pk=pk)
    dong = dot.dong.filter(con_trong_dot=True).select_related("ho_so__hop", "ho_so__vi_tri", "ho_so__phong", "hop_cu")
    return render(request, "dieu_chuyen/dot_chi_tiet.html", {
        "dot": dot, "dong": dong, "lap": co_quyen(u, QD.LAP),
        "xac_nhan": co_quyen(u, QD.XAC_NHAN) and u.pk != dot.nguoi_lap_id,
        "ung_vien": dich_vu.ung_vien(dot).select_related("hop", "vi_tri")[:300] if dot.trang_thai == TT.NHAP else [],
        "so_ung_vien": dich_vu.ung_vien(dot).count() if dot.trang_thai == TT.NHAP else 0})


def _hanh_dong(kiem_tra):
    def boc(ham):
        @require_POST
        @kiem_tra
        @wraps(ham)
        def _v(request, pk, **kw):
            dot = get_object_or_404(DotDieuChuyen, pk=pk)
            try:
                tb = ham(request, dot, **kw)
            except ValidationError as e:
                _loi(request, e)
            else:
                if tb:
                    messages.success(request, tb)
            return redirect("dieu_chuyen_chi_tiet", pk=pk)

        return _v

    return boc


@_hanh_dong(lap)
def dong_bo_ra(request, dot, dong_id):
    dich_vu.bo_ra(dot, dong_id)
    return "Đã bỏ hồ sơ ra khỏi đợt."


@_hanh_dong(lap)
def dot_gui(request, dot):
    dich_vu.gui(dot, request.user)
    return "Đã gửi Lãnh đạo lưu trữ xác nhận."


@_hanh_dong(xac_nhan_q)
def dot_xac_nhan(request, dot):
    dong_y = request.POST.get("ket_qua") == "dong_y"
    dich_vu.xac_nhan(dot, request.user, dong_y=dong_y, ly_do=request.POST.get("ly_do", ""))
    return f"Đã điều chuyển hồ sơ sang {dot.den}." if dong_y else "Đã trả lại người lập."


@_hanh_dong(lap)
def dot_huy(request, dot):
    dich_vu.huy(dot, request.user, request.POST.get("ly_do", ""))
    return "Đã hủy đợt."


@_hanh_dong(lap)
def tep_tai_len(request, dot):
    tep = request.FILES.get("tep")
    if not tep:
        raise ValidationError("Chọn tệp PDF.")
    try:
        kiem_tra_tep_pdf(tep)
    except forms.ValidationError as e:
        raise ValidationError(e.messages)
    dot.ban_quet = tep
    dot.save()
    return "Đã lưu bản quét."


@xem
def tep_xem(request, pk):
    dot = get_object_or_404(DotDieuChuyen, pk=pk)
    if not dot.ban_quet:
        raise Http404
    return FileResponse(dot.ban_quet.open("rb"), content_type="application/pdf", filename=f"dieu_chuyen_{pk}.pdf")


@xem
def bien_ban(request, pk):
    dot = get_object_or_404(DotDieuChuyen.objects.select_related("tu_don_vi", "den_don_vi", "tu_hop", "den_hop"), pk=pk)
    return render(request, "dieu_chuyen/bien_ban.html", {
        "dot": dot, "dong": dot.dong.filter(con_trong_dot=True).select_related("ho_so__hop", "ho_so__vi_tri", "ho_so__phong", "hop_cu"),
        "ten_don_vi": _ten_chi_nhanh()})
