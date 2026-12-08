from functools import wraps

from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.ho_so.models import HoSo
from apps.kho.dich_vu import vi_tri_trong_pham_vi
from apps.tai_khoan.forms import FormBootstrap
from apps.tai_khoan.phan_quyen import co_quyen, pham_vi_hop_nhat, tu_choi
from apps.to_chuc.models import DonVi, ten_in_mau

from . import dich_vu
from .models import DongKiemKe, DotKiemKe, HopKiemKe

TT = DotKiemKe.TrangThai
KQ = DongKiemKe.KetQua


class QKK:
    THUC_HIEN = "kiem_ke.thuc_hien"
    XEM = "kiem_ke.xem"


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


xem = _yeu_cau(lambda u: co_quyen(u, QKK.XEM) or co_quyen(u, QKK.THUC_HIEN), "Thiếu quyền xem kiểm kê")
thuc_hien = _yeu_cau(lambda u: co_quyen(u, QKK.THUC_HIEN), "Thiếu quyền thực hiện kiểm kê")


def dot_trong_pham_vi(user):
    """Đợt kiểm kê thuộc kho của chi nhánh trong phạm vi người dùng (kho do đơn vị nào quản lý thì thuộc chi nhánh
    đó). Kho chưa gán đơn vị quản lý chỉ hiện với người xem toàn chi nhánh."""
    pv = pham_vi_hop_nhat(user, (QKK.XEM, QKK.THUC_HIEN))
    qs = DotKiemKe.objects.all()
    if pv is None:
        return qs
    return qs.filter(Q(pham_vi__kho__isnull=True, pham_vi__don_vi_quan_ly_id__in=pv)
                     | Q(pham_vi__kho__don_vi_quan_ly_id__in=pv))


class DotForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = DotKiemKe
        fields = ["ten", "loai", "pham_vi", "can_cu", "thanh_phan"]
        widgets = {"thanh_phan": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, nguoi_dung=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["pham_vi"].queryset = vi_tri_trong_pham_vi(nguoi_dung, QKK.THUC_HIEN).filter(
            con_su_dung=True).order_by("ma")


def _loi(request, e):
    messages.error(request, " ".join(e.messages))


@xem
def dot_ds(request):
    return render(request, "kiem_ke/dot_ds.html", {"ds": dot_trong_pham_vi(request.user).select_related("pham_vi"),
                                                   "thuc_hien": co_quyen(request.user, QKK.THUC_HIEN)})


@thuc_hien
def dot_them(request):
    form = DotForm(request.POST or None, nguoi_dung=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            dot = dich_vu.tao_dot(request.user, **form.cleaned_data)
        except ValidationError as e:
            form.add_error(None, e)
        else:
            messages.success(request, "Đã lập đợt kiểm kê, chụp lại danh sách hộp và hồ sơ theo hệ thống.")
            return redirect("kiem_ke_chi_tiet", pk=dot.pk)
    return render(request, "kiem_ke/form.html", {"form": form, "tieu_de": "Lập đợt kiểm kê"})


@xem
def dot_chi_tiet(request, pk):
    dot = get_object_or_404(dot_trong_pham_vi(request.user).select_related("pham_vi", "nguoi_lap"), pk=pk)
    ma = (request.GET.get("hop") or "").strip()
    if ma:
        hk = (dot.hop.filter(hop__ma__iexact=ma).first()
              or dot.hop.filter(hop__isnull=True, vi_tri__ma__iexact=ma).first())
        if hk:
            return redirect("kiem_ke_hop", pk=dot.pk, hk=hk.pk)
        # Mã QR dán trên từng hồ sơ: mở hộp/tầng mà hệ thống ghi hồ sơ đó và đánh dấu sẵn trên màn hình.
        dong = DongKiemKe.objects.filter(hop_kiem_ke__dot=dot, theo_he_thong=True, ho_so__ma__iexact=ma).first()
        if dong:
            from urllib.parse import urlencode

            return redirect(reverse("kiem_ke_hop", kwargs={"pk": dot.pk, "hk": dong.hop_kiem_ke_id}) + "?"
                            + urlencode({"quet": ma}))
        messages.error(request, f"{ma} không phải hộp/cặp/bìa, tầng có hồ sơ để rời hay hồ sơ trong phạm vi đợt kiểm kê"
                                " này. Nếu có thật, ghi vào nhận xét.")
    return render(request, "kiem_ke/dot_chi_tiet.html", {
        "dot": dot, "ds_hop": dot.hop.select_related("hop", "vi_tri", "nguoi_kiem"), "th": dich_vu.tong_hop(dot),
        "chenh_lech": dich_vu.chenh_lech(dot), "thuc_hien": co_quyen(request.user, QKK.THUC_HIEN)})


@thuc_hien
def hop_kiem(request, pk, hk):
    hk = get_object_or_404(HopKiemKe.objects.filter(dot__in=dot_trong_pham_vi(request.user).values("pk"))
                           .select_related("dot", "hop", "vi_tri"), dot_id=pk, pk=hk)
    dong = list(hk.dong.select_related("ho_so").order_by("-theo_he_thong", "ho_so__ho_so_so", "id"))
    if request.method == "POST" and hk.dot.trang_thai == TT.DANG_KIEM:
        try:
            if "them_thua" in request.POST:
                ho_so = None
                tim = request.POST.get("tim", "").strip()
                if tim:
                    qs = HoSo.objects.exclude(trang_thai=HoSo.TrangThai.HUY_NHAP).filter(ma__iexact=tim)
                    if not qs.exists() and tim.isdigit():
                        qs = HoSo.objects.exclude(trang_thai=HoSo.TrangThai.HUY_NHAP).filter(ho_so_so=int(tim))
                    if qs.count() != 1:
                        raise ValidationError(f"Tìm thấy {qs.count()} hồ sơ với '{tim}'. Ghi mô tả thay vì tìm.")
                    ho_so = qs.get()
                dich_vu.them_thua(hk, request.user, ho_so=ho_so, mo_ta=request.POST.get("mo_ta", ""),
                                  ghi_chu=request.POST.get("ghi_chu_thua", ""))
                messages.success(request, "Đã ghi hồ sơ thừa.")
                return redirect("kiem_ke_hop", pk=pk, hk=hk.pk)
            ket_qua = {d.pk: (request.POST.get(f"kq_{d.pk}", ""), request.POST.get(f"gc_{d.pk}", ""))
                       for d in dong if d.theo_he_thong}
            dich_vu.ghi_hop(hk, request.user, ket_qua=ket_qua, khong_tim_thay=bool(request.POST.get("khong_tim_thay")),
                            sai_vi_tri=request.POST.get("sai_vi_tri", ""), tinh_trang=request.POST.get("tinh_trang", ""))
        except ValidationError as e:
            _loi(request, e)
        else:
            messages.success(request, f"Đã ghi kết quả {hk}.")
            return redirect("kiem_ke_chi_tiet", pk=pk)
    return render(request, "kiem_ke/hop.html", {"hk": hk, "dong": dong, "dang_kiem": hk.dot.trang_thai == TT.DANG_KIEM,
                                                "post": request.POST, "ds_kq": [(KQ.CO, "Có"), (KQ.HU_HONG, "Hư hỏng"),
                                                                                (KQ.THIEU, "Thiếu")]})


@require_POST
@thuc_hien
def dot_ket_thuc(request, pk):
    dot = get_object_or_404(dot_trong_pham_vi(request.user), pk=pk)
    try:
        dich_vu.ket_thuc(dot, request.user, thanh_phan=request.POST.get("thanh_phan", ""),
                         ket_luan=request.POST.get("ket_luan", ""))
    except ValidationError as e:
        _loi(request, e)
    else:
        messages.success(request, "Đã kết thúc đợt kiểm kê. In biên bản để ký.")
    return redirect("kiem_ke_chi_tiet", pk=pk)


@require_POST
@thuc_hien
def dot_dung(request, pk):
    dot = get_object_or_404(dot_trong_pham_vi(request.user), pk=pk)
    try:
        dich_vu.dung(dot, request.user, request.POST.get("ly_do", ""))
    except ValidationError as e:
        _loi(request, e)
    else:
        messages.success(request, "Đã dừng đợt kiểm kê.")
    return redirect("kiem_ke_chi_tiet", pk=pk)


@xem
def bien_ban(request, pk):
    dot = get_object_or_404(dot_trong_pham_vi(request.user).select_related("pham_vi"), pk=pk)
    goc = DonVi.objects.filter(don_vi_cha__isnull=True).order_by("id").first()
    return render(request, "kiem_ke/bien_ban.html", {
        "dot": dot, "th": dich_vu.tong_hop(dot), "chenh_lech": dich_vu.chenh_lech(dot),
        "hop_bat_thuong": dot.hop.filter(Q(khong_tim_thay=True) | ~Q(sai_vi_tri="")).select_related("hop", "vi_tri"),
        "ten_don_vi": ten_in_mau(goc.ten) if goc else ""})
