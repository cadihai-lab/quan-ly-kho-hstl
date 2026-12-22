from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.ho_so.models import HoSo
from apps.ho_so.views import loc_ho_so
from apps.tai_khoan.bieu_do import khoang_ngay
from apps.tai_khoan.phan_quyen import co_quyen, tu_choi

from . import dich_vu
from .forms import BienBanForm, PhieuForm, TepPdfForm
from .models import BienBanHuHong, GiaoNhan, PhieuYeuCau

TT = PhieuYeuCau.TrangThai


class QK:
    LAP_THAY = "khai_thac.lap_phieu_thay"
    GIAO_NHAN = "khai_thac.giao_nhan"
    DUYET = "khai_thac.phe_duyet"
    XEM_TAT_CA = "khai_thac.xem_tat_ca"


def _lap_duoc(u):
    """Chi nhánh xác nhận 02/12/2026: ai mượn cũng được; người có tài khoản gắn đơn vị tự lập phiếu cho mình."""
    return bool(u.don_vi_id) or co_quyen(u, QK.LAP_THAY)


def _xem_tat_ca(u):
    return any(co_quyen(u, m) for m in (QK.XEM_TAT_CA, QK.GIAO_NHAN, QK.DUYET))


def _dang_nhap(view):
    def _v(request, *a, **kw):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login

            return redirect_to_login(request.get_full_path())
        return view(request, *a, **kw)

    _v.__name__ = view.__name__
    return _v


def phieu_trong_pham_vi(u):
    if _xem_tat_ca(u):
        return PhieuYeuCau.objects.all()
    return PhieuYeuCau.objects.filter(Q(nguoi_lap=u) | Q(nguoi_su_dung=u))


def _lay(request, pk):
    return get_object_or_404(phieu_trong_pham_vi(request.user).select_related(
        "don_vi", "nguoi_lap", "nguoi_kiem_tra", "nguoi_duyet"), pk=pk)


def _ten_chi_nhanh():
    from apps.to_chuc.models import DonVi, ten_in_mau

    goc = DonVi.objects.filter(don_vi_cha__isnull=True).order_by("id").first()
    return ten_in_mau(goc.ten) if goc else ""


def _loi(request, e):
    messages.error(request, " ".join(e.messages))


@_dang_nhap
def phieu_ds(request):
    u = request.user
    if not (_lap_duoc(u) or _xem_tat_ca(u)):
        return tu_choi(request, "Thiếu quyền khai thác tài liệu")
    qs = phieu_trong_pham_vi(u).select_related("don_vi")
    loc = request.GET.get("loc", "")
    if loc == "can_xu_ly":
        dk = Q(pk__in=[])
        if co_quyen(u, QK.GIAO_NHAN):
            dk |= Q(trang_thai__in=[TT.CHO_KIEM_TRA, TT.DA_DUYET, TT.DANG_SU_DUNG])
        if co_quyen(u, QK.DUYET):
            dk |= Q(trang_thai=TT.CHO_DUYET)
        qs = qs.filter(dk)
    elif loc == "qua_han":
        qs = qs.filter(pk__in=dich_vu.qua_han().values("pk"))
    elif loc in TT.values:
        qs = qs.filter(trang_thai=loc)
    # Mở từ biểu đồ Thống kê: phiếu đã giao tài liệu trong kỳ (và có hồ sơ của đơn vị đang xem, nếu có).
    ky = khoang_ngay(request.GET.get("tu"), request.GET.get("den"))
    tham_so = {"loc": loc} if loc else {}
    if ky is not None:
        qs = qs.filter(giao_nhan__thoi_gian_giao__date__range=ky)
        tham_so.update(tu=ky[0].isoformat(), den=ky[1].isoformat())
        dv = (request.GET.get("don_vi") or "").strip()
        if dv.isdigit():
            from apps.to_chuc.models import DonVi

            qs = qs.filter(ho_so__don_vi_id__in=DonVi.ds_id_loc_theo_id(int(dv))).distinct()
            tham_so["don_vi"] = dv
    trang = Paginator(qs, 50).get_page(request.GET.get("trang"))
    return render(request, "khai_thac/phieu_ds.html", {
        "trang": trang, "loc": loc, "ds_trang_thai": TT.choices, "tham_so": urlencode(tham_so), "ky": ky,
        "loc_dv": tham_so.get("don_vi"),
        "so_qua_han": dich_vu.qua_han().filter(pk__in=phieu_trong_pham_vi(u).values("pk")).count(),
        "hom_nay": timezone.localdate(), "xem_tat_ca": _xem_tat_ca(u),
        "lap": _lap_duoc(u)})


def _form_phieu(request, phieu):
    u = request.user
    lap_thay = co_quyen(u, QK.LAP_THAY)
    if not _lap_duoc(u):
        return None, tu_choi(request, "Thiếu quyền lập phiếu yêu cầu")
    if phieu is None and not lap_thay and not u.don_vi_id:
        messages.error(request, "Tài khoản chưa gắn đơn vị công tác; liên hệ quản trị.")
        return None, redirect("phieu_ds")
    form = PhieuForm(request.POST or None, request.FILES or None, instance=phieu, lap_thay=lap_thay, nguoi_dung=u)
    if request.method == "POST" and form.is_valid():
        p = form.save(commit=False)
        if phieu is None:
            p.nguoi_lap = u
        try:
            p.full_clean()
        except ValidationError as e:
            for k, v in e.message_dict.items():
                form.add_error(k if k in form.fields else None, v)
        else:
            p.save()
            messages.success(request, "Đã lưu phiếu. Kiểm tra lại rồi bấm Gửi.")
            return None, redirect("phieu_chi_tiet", pk=p.pk)
    return form, None


@_dang_nhap
def phieu_them(request):
    form, tra_ve = _form_phieu(request, None)
    if tra_ve:
        return tra_ve
    if request.method == "GET" and not form.lap_thay:
        form.initial.setdefault("chuc_vu", getattr(request.user, "chuc_vu", ""))
    return render(request, "khai_thac/phieu_form.html", {"form": form, "tieu_de": "Lập phiếu yêu cầu sử dụng tài liệu"})


@_dang_nhap
def phieu_sua(request, pk):
    p = _lay(request, pk)
    if p.nguoi_lap_id != request.user.pk or not p.sua_duoc:
        return tu_choi(request, "Chỉ người lập sửa được phiếu đang lập hoặc bị trả lại")
    form, tra_ve = _form_phieu(request, p)
    if tra_ve:
        return tra_ve
    return render(request, "khai_thac/phieu_form.html", {"form": form, "tieu_de": f"Sửa {p}"})


@_dang_nhap
def phieu_chi_tiet(request, pk):
    p = _lay(request, pk)
    u = request.user
    gn = GiaoNhan.objects.filter(phieu=p).select_related("nguoi_giao", "nguoi_nhan_lai").first()
    return render(request, "khai_thac/phieu_chi_tiet.html", {
        "p": p, "gn": gn, "ds_ho_so": p.ho_so.select_related("hop", "vi_tri", "phong", "don_vi"),
        "bien_ban": gn.bien_ban.all() if gn else [],
        "la_nguoi_lap": p.nguoi_lap_id == u.pk,
        "kiem_tra": p.trang_thai == TT.CHO_KIEM_TRA and co_quyen(u, QK.GIAO_NHAN),
        "duyet": p.trang_thai == TT.CHO_DUYET and co_quyen(u, QK.DUYET),
        "giao_nhan": co_quyen(u, QK.GIAO_NHAN),
        "qua_han": p.trang_thai == TT.DANG_SU_DUNG and p.han_tra and p.han_tra < timezone.localdate(),
        "form_tep": TepPdfForm()})


def _hanh_dong(ham):
    """POST một bước của luồng; báo lỗi nghiệp vụ, quay lại chi tiết phiếu."""

    def _v(request, pk):
        p = _lay(request, pk)
        try:
            tb = ham(request, p)
        except ValidationError as e:
            _loi(request, e)
        else:
            if isinstance(tb, str):
                messages.success(request, tb)
            elif tb is not None:
                return tb
        return redirect("phieu_chi_tiet", pk=p.pk)

    _v.__name__ = ham.__name__
    return require_POST(_dang_nhap(_v))


@_hanh_dong
def phieu_gui(request, p):
    dich_vu.gui(p, request.user)
    return "Đã gửi người quản lý kho."


@_hanh_dong
def phieu_huy(request, p):
    dich_vu.huy(p, request.user, request.POST.get("ly_do", ""))
    return "Đã hủy phiếu."


@_hanh_dong
def phieu_kiem_tra(request, p):
    if not co_quyen(request.user, QK.GIAO_NHAN):
        return tu_choi(request, "Thiếu quyền kiểm tra phiếu")
    dat = request.POST.get("ket_qua") == "dat"
    dich_vu.kiem_tra(p, request.user, dat=dat, y_kien=request.POST.get("y_kien", ""))
    return "Đã trình Lãnh đạo lưu trữ duyệt." if dat else "Đã trả lại người lập để bổ sung."


@_hanh_dong
def phieu_duyet(request, p):
    if not co_quyen(request.user, QK.DUYET):
        return tu_choi(request, "Thiếu quyền duyệt phiếu")
    dong_y = request.POST.get("ket_qua") == "dong_y"
    dich_vu.duyet(p, request.user, dong_y=dong_y, y_kien=request.POST.get("y_kien", ""))
    return "Đã duyệt." if dong_y else "Đã ghi không duyệt."


@_hanh_dong
def phieu_nhan_lai(request, p):
    if not co_quyen(request.user, QK.GIAO_NHAN):
        return tu_choi(request, "Thiếu quyền nhận lại tài liệu")
    dich_vu.nhan_lai(p, request.user, nguoi_tra=request.POST.get("nguoi_tra", ""),
                     chuc_vu_tra=request.POST.get("chuc_vu_tra", ""), tinh_trang=request.POST.get("tinh_trang", ""),
                     da_kiem_tung_to=bool(request.POST.get("da_kiem_tung_to")))
    return "Đã nhận lại tài liệu. In phần hoàn trả của M14 để ký."


@_dang_nhap
def phieu_giao(request, pk):
    p = _lay(request, pk)
    if not co_quyen(request.user, QK.GIAO_NHAN):
        return tu_choi(request, "Thiếu quyền giao tài liệu")
    if p.trang_thai != TT.DA_DUYET:
        messages.error(request, "Phiếu chưa được duyệt.")
        return redirect("phieu_chi_tiet", pk=p.pk)
    chon = {int(i) for i in request.POST.getlist("ho_so") + request.GET.getlist("chon") if str(i).isdigit()}
    if request.method == "POST" and "giao" in request.POST:
        try:
            so_luong = int(request.POST.get("so_luong") or 0)
            dich_vu.giao(p, request.user, ds_ho_so=list(HoSo.objects.filter(pk__in=chon)), so_luong=so_luong,
                         nguoi_ky_ban_sao=request.POST.get("nguoi_ky_ban_sao", ""),
                         ghi_chu=request.POST.get("ghi_chu", ""))
        except ValueError:
            messages.error(request, "Số lượng phải là số.")
        except ValidationError as e:
            _loi(request, e)
        else:
            messages.success(request, "Đã giao tài liệu và ghi sổ M12. In M14 để hai bên ký.")
            return redirect("phieu_chi_tiet", pk=p.pk)
    ket_qua = []
    co_loc = any(request.GET.get(k) for k in ("q", "hop", "phong", "loai"))
    if co_loc:
        qs = HoSo.objects.exclude(trang_thai=HoSo.TrangThai.HUY_NHAP).select_related("hop", "vi_tri", "phong", "don_vi")
        ket_qua = list(loc_ho_so(qs, request.GET, None)[0][:100])
    dang_dung = set(dich_vu.ho_so_dang_su_dung().values_list("pk", flat=True))
    return render(request, "khai_thac/giao.html", {
        "p": p, "ket_qua": ket_qua, "co_loc": co_loc, "dang_dung": dang_dung,
        "da_chon": HoSo.objects.filter(pk__in=chon).select_related("hop", "vi_tri", "phong"), "chon": chon,
        "q": request.GET.get("q", ""), "hop": request.GET.get("hop", "")})


@_dang_nhap
def bien_ban_them(request, pk):
    p = _lay(request, pk)
    if not co_quyen(request.user, QK.GIAO_NHAN):
        return tu_choi(request, "Thiếu quyền lập biên bản")
    gn = get_object_or_404(GiaoNhan, phieu=p)
    form = BienBanForm(request.POST or None, initial={"ngay": timezone.localdate(), "ho_ten": p.ho_ten,
                                                      "chuc_vu": p.chuc_vu, "don_vi_cong_tac": p.ten_don_vi})
    so_dong = 5
    if request.method == "POST" and form.is_valid():
        dong = []
        for i in range(so_dong):
            st = request.POST.get(f"so_trang_{i}", "").strip()
            dong.append({"so_ky_hieu": request.POST.get(f"so_ky_hieu_{i}", ""),
                         "trich_yeu": request.POST.get(f"trich_yeu_{i}", ""),
                         "so_trang": int(st) if st.isdigit() else None, "ghi_chu": request.POST.get(f"ghi_chu_{i}", "")})
        try:
            bb = dich_vu.lap_bien_ban(gn, request.user, dong=dong, **form.cleaned_data)
        except ValidationError as e:
            form.add_error(None, e)
        else:
            messages.success(request, "Đã lập biên bản. In M15, xin ý kiến Lãnh đạo lưu trữ.")
            return redirect("bien_ban_in", pk=bb.pk)
    return render(request, "khai_thac/bien_ban_form.html", {"form": form, "p": p, "so_dong": range(so_dong),
                                                           "post": request.POST})


# ---------- tệp và bản in ----------

TEP = {"de_nghi": ("van_ban_de_nghi", None), "m13": ("ban_quet", None), "m14": ("ban_quet", "giao_nhan"),
       "m15": ("ban_quet", "bien_ban")}


@_dang_nhap
def tep_xem(request, pk, loai):
    p = _lay(request, pk)
    if loai not in TEP:
        raise Http404
    truong, quan_he = TEP[loai]
    doi_tuong = p
    if quan_he == "giao_nhan":
        doi_tuong = get_object_or_404(GiaoNhan, phieu=p)
    elif quan_he == "bien_ban":
        doi_tuong = get_object_or_404(BienBanHuHong, giao_nhan__phieu=p, pk=request.GET.get("id"))
    f = getattr(doi_tuong, truong)
    if not f:
        raise Http404
    return FileResponse(f.open("rb"), content_type="application/pdf", filename=f"{loai}_{p.pk}.pdf")


@require_POST
@_dang_nhap
def tep_tai_len(request, pk, loai):
    """Tải bản quét đã ký: M13 (người lập hoặc người quản lý kho), M14, M15 (người quản lý kho)."""
    p = _lay(request, pk)
    u = request.user
    form = TepPdfForm(request.POST, request.FILES)
    if loai == "m13" and (p.nguoi_lap_id == u.pk or co_quyen(u, QK.GIAO_NHAN)):
        doi_tuong = p
    elif loai == "m14" and co_quyen(u, QK.GIAO_NHAN):
        doi_tuong = get_object_or_404(GiaoNhan, phieu=p)
    elif loai == "m15" and co_quyen(u, QK.GIAO_NHAN):
        doi_tuong = get_object_or_404(BienBanHuHong, giao_nhan__phieu=p, pk=request.POST.get("id"))
    else:
        return tu_choi(request, "Không có quyền tải bản quét này")
    if form.is_valid():
        doi_tuong.ban_quet = form.cleaned_data["tep"]
        doi_tuong.save()
        messages.success(request, "Đã lưu bản quét.")
    else:
        messages.error(request, " ".join(e for v in form.errors.values() for e in v))
    return redirect("phieu_chi_tiet", pk=p.pk)


@_dang_nhap
def phieu_in(request, pk, mau):
    p = _lay(request, pk)
    if mau not in ("m13", "m14"):
        raise Http404
    gn = GiaoNhan.objects.filter(phieu=p).select_related("nguoi_giao").first()
    if mau == "m14" and gn is None:
        raise Http404
    return render(request, f"khai_thac/in_{mau}.html", {"p": p, "gn": gn, "ds_ho_so": p.ho_so.select_related(
        "phong", "hop", "vi_tri"), "ten_don_vi": _ten_chi_nhanh()})


@_dang_nhap
def bien_ban_in(request, pk):
    bb = get_object_or_404(BienBanHuHong.objects.select_related("giao_nhan__phieu"), pk=pk)
    _lay(request, bb.giao_nhan.phieu_id)  # kiểm tra phạm vi
    return render(request, "khai_thac/in_m15.html", {"bb": bb, "ten_don_vi": _ten_chi_nhanh(),
                                                     "khong_quoc_hieu": False})


@_dang_nhap
def so_m12(request):
    if not _xem_tat_ca(request.user):
        return tu_choi(request, "Thiếu quyền xem sổ theo dõi sử dụng tài liệu")
    ds = GiaoNhan.objects.select_related("phieu__don_vi", "phieu__nguoi_duyet").order_by("thoi_gian_giao", "id")
    nam = request.GET.get("nam", "")
    if nam.isdigit():
        ds = ds.filter(thoi_gian_giao__year=int(nam))
    return render(request, "khai_thac/so_m12.html", {"ds": ds, "nam": nam})
