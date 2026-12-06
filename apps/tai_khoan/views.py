from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import LoginView
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip
from apps.nhat_ky.models import NhatKyHeThong

from .forms import DangNhapForm, MatKhauTamForm, NguoiDungForm, PhanCongForm, TaoNguoiDungForm, VaiTroQuyenForm
from .models import NguoiDung, PhanCong, VaiTro
from .phan_quyen import Q_, co_quyen, don_vi_trong_pham_vi, phan_cong_hieu_luc, tu_choi, yeu_cau_quyen


class DangNhapView(LoginView):
    template_name = "registration/dang_nhap.html"
    authentication_form = DangNhapForm
    redirect_authenticated_user = True


def trang_chu(request):
    """Đã đăng nhập: trang Tổng quan. Chưa đăng nhập: trong mạng nội bộ thì trang chung (những việc ai cũng làm được,
    người dùng yêu cầu 05/12/2026); ngoài mạng nội bộ thì về trang đăng nhập."""
    if not request.user.is_authenticated:
        from apps.khai_thac.cong_khai import trong_mang_noi_bo

        if trong_mang_noi_bo(request):
            from . import thuc_hanh as kich_ban

            return render(request, "trang_chung.html", {"kich_ban_cong_khai": {
                m: kich_ban.THUC_HANH[m] for m in ("cong_khai_phieu", "cong_khai_lap_ho_so")}})
        from django.contrib.auth.views import redirect_to_login

        return redirect_to_login(request.get_full_path())
    from .tong_quan import bieu_do, chi_so

    the_so, viec = chi_so(request.user)
    return render(request, "trang_chu.html", {"phan_cong": phan_cong_hieu_luc(request.user), "the_so": the_so,
                                               "viec": viec, "so_viec": sum(1 for v in viec if v["so"] and v["ten"] != "Tài liệu đang cho sử dụng"),
                                               "bd": bieu_do(request.user)})


@login_required
def doi_mat_khau(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    for f in form.fields.values():
        f.widget.attrs["class"] = "form-control"
    if request.method == "POST" and form.is_valid():
        user = form.save()
        NguoiDung.objects.filter(pk=user.pk).update(bat_buoc_doi_mat_khau=False)
        update_session_auth_hash(request, user)
        nhat_ky.ghi(NhatKyHeThong.HanhDong.DOI_MAT_KHAU, nguoi_dung=user, dia_chi_ip=lay_ip(request))
        messages.success(request, "Đã đổi mật khẩu.")
        return redirect("trang_chu")
    return render(request, "tai_khoan/doi_mat_khau.html", {"form": form})


# ---------- Quản lý người dùng ----------

def _kiem_tra_pham_vi(request, nguoi_dung):
    if not co_quyen(request.user, Q_.QUAN_LY_NGUOI_DUNG, nguoi_dung.don_vi_id):
        return tu_choi(request, "Người dùng này thuộc đơn vị ngoài phạm vi được giao")
    return None


@yeu_cau_quyen(Q_.QUAN_LY_NGUOI_DUNG)
def nguoi_dung_ds(request):
    pham_vi = don_vi_trong_pham_vi(request.user, Q_.QUAN_LY_NGUOI_DUNG)
    qs = NguoiDung.objects.filter(don_vi__in=pham_vi).select_related("don_vi")
    tu_khoa = request.GET.get("q", "").strip()
    if tu_khoa:
        qs = qs.filter(Q(username__icontains=tu_khoa) | Q(ho_ten__icontains=tu_khoa))
    trang = Paginator(qs, 50).get_page(request.GET.get("trang"))
    return render(request, "tai_khoan/nguoi_dung_ds.html", {"trang": trang, "tu_khoa": tu_khoa})


@yeu_cau_quyen(Q_.QUAN_LY_NGUOI_DUNG)
def nguoi_dung_them(request):
    pham_vi = don_vi_trong_pham_vi(request.user, Q_.QUAN_LY_NGUOI_DUNG)
    form = TaoNguoiDungForm(request.POST or None, don_vi_cho_phep=pham_vi)
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.set_password(form.cleaned_data["mat_khau"])
        user.bat_buoc_doi_mat_khau = True
        user.save()
        messages.success(request, f"Đã tạo tài khoản {user.username}.")
        return redirect("nguoi_dung_chi_tiet", pk=user.pk)
    return render(request, "tai_khoan/nguoi_dung_form.html", {"form": form, "tieu_de": "Thêm người dùng"})


@yeu_cau_quyen(Q_.QUAN_LY_NGUOI_DUNG)
def nguoi_dung_chi_tiet(request, pk):
    nd = get_object_or_404(NguoiDung.objects.select_related("don_vi"), pk=pk)
    if (r := _kiem_tra_pham_vi(request, nd)) is not None:
        return r
    phan_cong = nd.phan_cong.select_related("vai_tro", "don_vi_pham_vi")
    return render(request, "tai_khoan/nguoi_dung_chi_tiet.html", {
        "nd": nd, "phan_cong": phan_cong, "hom_nay": timezone.localdate(),
        "form_mat_khau": MatKhauTamForm(nguoi_dung=nd),
    })


@yeu_cau_quyen(Q_.QUAN_LY_NGUOI_DUNG)
def nguoi_dung_sua(request, pk):
    nd = get_object_or_404(NguoiDung, pk=pk)
    if (r := _kiem_tra_pham_vi(request, nd)) is not None:
        return r
    pham_vi = don_vi_trong_pham_vi(request.user, Q_.QUAN_LY_NGUOI_DUNG)
    form = NguoiDungForm(request.POST or None, instance=nd, don_vi_cho_phep=pham_vi)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã lưu thay đổi.")
        return redirect("nguoi_dung_chi_tiet", pk=nd.pk)
    return render(request, "tai_khoan/nguoi_dung_form.html", {"form": form, "tieu_de": f"Sửa {nd.username}"})


@require_POST
@yeu_cau_quyen(Q_.QUAN_LY_NGUOI_DUNG)
def nguoi_dung_khoa(request, pk):
    nd = get_object_or_404(NguoiDung, pk=pk)
    if (r := _kiem_tra_pham_vi(request, nd)) is not None:
        return r
    if nd.pk == request.user.pk:
        messages.error(request, "Không thể tự khóa tài khoản của mình.")
    else:
        nd.is_active = not nd.is_active
        nd.save()
        messages.success(request, "Đã khóa tài khoản." if not nd.is_active else "Đã mở khóa tài khoản.")
    return redirect("nguoi_dung_chi_tiet", pk=nd.pk)


@require_POST
@yeu_cau_quyen(Q_.QUAN_LY_NGUOI_DUNG)
def nguoi_dung_dat_lai_mat_khau(request, pk):
    nd = get_object_or_404(NguoiDung, pk=pk)
    if (r := _kiem_tra_pham_vi(request, nd)) is not None:
        return r
    form = MatKhauTamForm(request.POST, nguoi_dung=nd)
    if form.is_valid():
        nd.set_password(form.cleaned_data["mat_khau"])
        nd.bat_buoc_doi_mat_khau = True
        nd.so_lan_dang_nhap_sai = 0
        nd.khoa_den = None
        nd.save()
        nhat_ky.ghi(NhatKyHeThong.HanhDong.DAT_LAI_MAT_KHAU, nguoi_dung=request.user, dia_chi_ip=lay_ip(request),
                    doi_tuong="tai_khoan.NguoiDung", doi_tuong_id=nd.pk, mo_ta=f"Đặt lại mật khẩu cho {nd.username}")
        messages.success(request, "Đã đặt mật khẩu tạm. Người dùng phải đổi mật khẩu khi đăng nhập.")
    else:
        for loi in form.errors.values():
            messages.error(request, " ".join(loi))
    return redirect("nguoi_dung_chi_tiet", pk=nd.pk)


# ---------- Phân công vai trò ----------

@yeu_cau_quyen(Q_.QUAN_LY_VAI_TRO)
def phan_cong_them(request, pk):
    nd = get_object_or_404(NguoiDung, pk=pk)
    if nd.pk == request.user.pk:
        return tu_choi(request, "Không được tự giao vai trò cho chính mình")
    form = PhanCongForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        pc = form.save(commit=False)
        pc.nguoi_dung = nd
        pc.nguoi_tao = request.user
        pc.save()
        messages.success(request, f"Đã giao vai trò {pc.vai_tro.ten}.")
        return redirect("nguoi_dung_chi_tiet", pk=nd.pk)
    return render(request, "tai_khoan/phan_cong_form.html", {"form": form, "nd": nd})


@require_POST
@yeu_cau_quyen(Q_.QUAN_LY_VAI_TRO)
def phan_cong_ket_thuc(request, pk):
    pc = get_object_or_404(PhanCong, pk=pk)
    if pc.nguoi_dung_id == request.user.pk:
        return tu_choi(request, "Không được tự sửa phân công của chính mình")
    if pc.thoi_diem_ket_thuc is None:
        pc.thoi_diem_ket_thuc = timezone.now()
        pc.nguoi_ket_thuc = request.user
        pc.save()
        messages.success(request, "Đã kết thúc phân công. Quyền của vai trò này mất hiệu lực ngay.")
    return redirect("nguoi_dung_chi_tiet", pk=pc.nguoi_dung_id)


@yeu_cau_quyen(Q_.QUAN_LY_VAI_TRO)
def vai_tro_ds(request):
    return render(request, "tai_khoan/vai_tro_ds.html", {"vai_tro": VaiTro.objects.prefetch_related("quyen")})


@yeu_cau_quyen(Q_.QUAN_LY_VAI_TRO)
def vai_tro_sua(request, pk):
    vt = get_object_or_404(VaiTro, pk=pk)
    form = VaiTroQuyenForm(request.POST or None, instance=vt)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã lưu vai trò.")
        return redirect("vai_tro_ds")
    return render(request, "tai_khoan/vai_tro_form.html", {"form": form, "vt": vt})


def loi_csrf(request, reason=""):
    """Trang báo lỗi CSRF bằng tiếng Việt (CSRF_FAILURE_VIEW). Không lộ chi tiết kỹ thuật."""
    return render(request, "403_csrf.html", status=403)


def huong_dan_du_lieu(request):
    """Nội dung hướng dẫn theo vai trò cho nút "Hướng dẫn". Chỉ là chữ hướng dẫn, không có số liệu hồ sơ nên người
    chưa đăng nhập trong mạng nội bộ cũng đọc được; ngoài mạng nội bộ thì phải đăng nhập."""
    from django.http import JsonResponse

    from . import huong_dan

    if not request.user.is_authenticated:
        from apps.khai_thac.cong_khai import trong_mang_noi_bo

        if not trong_mang_noi_bo(request):
            return JsonResponse({"loi": "Cần đăng nhập"}, status=403)
        ds = [g for g in huong_dan.du_lieu_cho_giao_dien(request.user) if not g["can_dang_nhap"]]
    else:
        ds = huong_dan.du_lieu_cho_giao_dien(request.user)
    return JsonResponse({"ds": ds})


def thuc_hanh(request, ma):
    """Trang thực hành mô phỏng. Chỉ chữ hướng dẫn và màn hình giả, không đọc hay ghi dữ liệu hồ sơ."""
    from django.http import Http404, JsonResponse

    from . import huong_dan, thuc_hanh as kich_ban

    if not request.user.is_authenticated:
        from apps.khai_thac.cong_khai import trong_mang_noi_bo

        if not trong_mang_noi_bo(request):
            return JsonResponse({"loi": "Cần đăng nhập"}, status=403)
    kb = kich_ban.THUC_HANH.get(ma)
    if kb is None:
        raise Http404
    ten_hd = next((g["ten"] for g in huong_dan.HUONG_DAN if g["ma"] == ma), kb["ten"])
    return render(request, "thuc_hanh.html", {"kich_ban": kb, "ma": ma, "ten": ten_hd})
