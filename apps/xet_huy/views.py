import re
from functools import wraps
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.ho_so.models import HoSo, Phong
from apps.ho_so.views import loc_ho_so
from apps.tai_khoan.phan_quyen import co_quyen, pham_vi_hop_nhat, tu_choi
from apps.to_chuc.models import DonVi, ten_in_mau

from . import dich_vu
from .forms import BanGiaoForm, DaHuyForm, DotForm, HoiDongForm, QuyetDinhForm, TepForm, ThanhVienForm
from .models import DongDanhMuc, DotXetHuy, TepDot, ThanhVienHoiDong

TT = DotXetHuy.TrangThai


class QX:
    LAP = "xet_huy.lap"
    THUC_HIEN = "xet_huy.thuc_hien"
    XEM = "xet_huy.xem"


def _xem_duoc(u):
    return any(co_quyen(u, m) for m in (QX.LAP, QX.THUC_HIEN, QX.XEM))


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


xem = _yeu_cau(_xem_duoc, "Thiếu quyền xem xét hủy tài liệu")
lap = _yeu_cau(lambda u: co_quyen(u, QX.LAP), "Thiếu quyền lập hồ sơ xét hủy")
thuc_hien = _yeu_cau(lambda u: co_quyen(u, QX.THUC_HIEN), "Thiếu quyền bàn giao, tiêu hủy tài liệu")


def _pham_vi(user):
    """None: xem được mọi chi nhánh; ngược lại tập id đơn vị trong phạm vi xét hủy của người dùng."""
    return pham_vi_hop_nhat(user, (QX.LAP, QX.THUC_HIEN, QX.XEM))


def dot_trong_pham_vi(user):
    """Đợt xét hủy của chi nhánh trong phạm vi người dùng. Đợt cũ chưa gán chi nhánh chỉ hiện với người xem toàn
    chi nhánh."""
    pv = _pham_vi(user)
    qs = DotXetHuy.objects.all()
    return qs if pv is None else qs.filter(chi_nhanh_id__in=pv)


def _dot(request, pk, *select):
    qs = dot_trong_pham_vi(request.user)
    return get_object_or_404(qs.select_related(*select) if select else qs, pk=pk)


def _ten_chi_nhanh():
    goc = DonVi.objects.filter(don_vi_cha__isnull=True).order_by("id").first()
    return ten_in_mau(goc.ten) if goc else ""


def _loi(request, e):
    messages.error(request, " ".join(e.messages))


def _nam(request):
    nam = request.GET.get("nam", "")
    return int(nam) if nam.isdigit() and 1900 < int(nam) <= timezone.localdate().year else timezone.localdate().year


_DUOI_MA = re.compile(r"-\d{4}-\d{1,6}[A-Z]?$")


def _gom_nhom_thieu_thoi_han(qs):
    """Gom hồ sơ trong danh sách thành nhóm (đơn vị, loại theo ký hiệu, thời hạn hiện tại) để gán mục danh mục một lần.

    "Loại theo ký hiệu" là ký hiệu bỏ đuôi -năm-số thứ tự (ví dụ VH-KTNQ-NK-2016-0001 -> VH-KTNQ-NK): chỉ để gom
    cho dễ nhìn, hệ thống không suy ra thời hạn từ đó. Việc gán vẫn do người dùng chọn mục và ghi căn cứ.
    """
    nhom = {}
    for pk, dv_id, dv_ten, ma, th in qs.order_by().values_list(
            "pk", "don_vi_id", "don_vi__ten", "ma", "thoi_han_hien_thi"):
        loai = _DUOI_MA.sub("", ma) if ma else "(chưa có ký hiệu)"
        g = nhom.setdefault((dv_id, loai, th), {"don_vi": dv_ten, "loai": loai, "thoi_han": th, "ids": []})
        g["ids"].append(pk)
    ds = sorted(nhom.values(), key=lambda g: (g["don_vi"], g["loai"], g["thoi_han"]))
    for g in ds:
        g["so"] = len(g["ids"])
    return ds


def _trong_pv(qs, pv):
    return qs if pv is None else qs.filter(don_vi_id__in=pv)


@xem
def het_han(request):
    """Danh sách hồ sơ đã hết thời hạn bảo quản (hằng năm, QĐ 424 Đ33 k3) và nhóm không tự xác định được."""
    nam = _nam(request)
    nhom = request.GET.get("nhom", "")
    khac = dich_vu.khong_tu_xac_dinh()
    if nhom in khac:
        qs = khac[nhom]
    else:
        nhom = ""
        qs = dich_vu.ho_so_het_han(nam)
    pv = _pham_vi(request.user)
    if pv is not None:
        qs = qs.filter(don_vi_id__in=pv)
    qs = qs.exclude(pk__in=dich_vu.ho_so_dang_xet().values("pk"))
    don_vi, phong = request.GET.get("don_vi", ""), request.GET.get("phong", "")
    if don_vi.isdigit():
        qs = qs.filter(don_vi_id__in=DonVi.ds_id_loc_theo_id(int(don_vi)))
    if phong.isdigit():
        qs = qs.filter(phong_id=int(phong))
    qs = qs.select_related("don_vi", "phong", "hop", "vi_tri").order_by("don_vi__ma", "nam_ket_thuc", "id")
    trang = Paginator(qs, 50).get_page(request.GET.get("trang"))
    nhom_ds = _gom_nhom_thieu_thoi_han(qs) if nhom else []
    return render(request, "xet_huy/het_han.html", {
        "nhom_ds": nhom_ds, "sua_duoc": co_quyen(request.user, "ho_so.tiep_nhan"),
        "trang": trang, "nam": nam, "nhom": nhom, "don_vi": don_vi, "phong": phong,
        "so_het_han": _trong_pv(dich_vu.ho_so_het_han(nam), pv).exclude(
            pk__in=dich_vu.ho_so_dang_xet().values("pk")).count(),
        "so_khac": {k: _trong_pv(v, pv).count() for k, v in khac.items()},
        "ds_don_vi": DonVi.objects.order_by("ma") if pv is None else DonVi.objects.filter(id__in=pv).order_by("ma"),
        "ds_phong": Phong.objects.order_by("so"),
        "tham_so": urlencode({k: x for k, x in {"nam": nam, "nhom": nhom, "don_vi": don_vi, "phong": phong}.items()
                              if x}),
        "lap": co_quyen(request.user, QX.LAP), "cong_them": settings.HO_SO_HET_HAN_CONG_THEM_NAM,
        "dot_mo": dot_trong_pham_vi(request.user).filter(trang_thai=TT.LAP_DANH_MUC)})


@xem
def dot_ds(request):
    ds = dot_trong_pham_vi(request.user).select_related("phong", "chi_nhanh")
    return render(request, "xet_huy/dot_ds.html", {
        "ds": ds, "lap": co_quyen(request.user, QX.LAP),
        "qua_han": set(dich_vu.qua_han_huy().filter(pk__in=ds.values("pk")).values_list("pk", flat=True))})


@lap
def dot_them(request):
    form = DotForm(request.POST or None, nguoi_dung=request.user)
    if request.method == "POST" and form.is_valid():
        dot = form.save(commit=False)
        dot.nguoi_lap = request.user
        dot.save()
        messages.success(request, "Đã tạo đợt. Thêm hồ sơ vào danh mục.")
        return redirect("dot_xet_huy_chi_tiet", pk=dot.pk)
    return render(request, "xet_huy/form.html", {"form": form, "tieu_de": "Tạo đợt xét hủy tài liệu"})


@lap
def dot_sua(request, pk):
    dot = _dot(request, pk)
    if dot.trang_thai != TT.LAP_DANH_MUC:
        messages.error(request, "Danh mục đã trình Hội đồng, không sửa được.")
        return redirect("dot_xet_huy_chi_tiet", pk=pk)
    form = DotForm(request.POST or None, instance=dot, nguoi_dung=request.user,
                   sua_pham_vi=not dot.dong.filter(con_trong_danh_muc=True).exists())
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã lưu.")
        return redirect("dot_xet_huy_chi_tiet", pk=pk)
    return render(request, "xet_huy/form.html", {"form": form, "tieu_de": f"Sửa {dot}"})


@xem
def dot_chi_tiet(request, pk):
    dot = _dot(request, pk, "phong", "nguoi_lap")
    u = request.user
    dong = dot.dong.filter(con_trong_danh_muc=True).select_related("ho_so__hop", "ho_so__vi_tri", "ho_so__don_vi", "ho_so__phong")
    tep = {}
    for t in dot.tep.select_related("nguoi_tai"):
        tep.setdefault(t.loai, []).append(t)
    ds_tep = [(ma, ten, tep.get(ma, [])) for ma, ten in TepDot.Loai.choices]
    han = dich_vu.han_huy(dot)
    tep_cho_phep = [(ma, ten) for ma, ten in TepDot.Loai.choices
                    if dot.trang_thai in TEP_BUOC[ma][1] and co_quyen(u, TEP_BUOC[ma][0])]
    return render(request, "xet_huy/dot_chi_tiet.html", {
        "dot": dot, "dong": dong, "tep_cho_phep": tep_cho_phep, "so_giu_lai": sum(d.giu_lai for d in dong), "ds_tep": ds_tep,
        "thanh_vien": dot.thanh_vien.filter(con_hieu_luc=True),
        "loi_hoi_dong": dich_vu.kiem_tra_hoi_dong(dot) if dot.trang_thai == TT.HOI_DONG else [],
        "lap": co_quyen(u, QX.LAP), "thuc_hien": co_quyen(u, QX.THUC_HIEN),
        "form_hoi_dong": HoiDongForm(instance=dot) if dot.trang_thai == TT.HOI_DONG else None,
        "form_thanh_vien": ThanhVienForm(), "form_tep": TepForm(),
        "form_qd": QuyetDinhForm(initial={"ngay": timezone.localdate()}),
        "form_ban_giao": BanGiaoForm(initial={"ngay": timezone.localdate()}),
        "form_da_huy": DaHuyForm(initial={"ngay": timezone.localdate()}),
        "han_huy": han, "qua_han": han and dot.trang_thai in (TT.DA_QUYET_DINH, TT.DA_BAN_GIAO)
        and timezone.localdate() > han, "luu_den": dich_vu.luu_den_nam(dot)})


@lap
def dot_them_ho_so(request, pk):
    dot = _dot(request, pk)
    if dot.trang_thai != TT.LAP_DANH_MUC:
        messages.error(request, "Danh mục đã trình Hội đồng.")
        return redirect("dot_xet_huy_chi_tiet", pk=pk)
    if request.method == "POST":
        ids = [int(i) for i in request.POST.getlist("ho_so") if i.isdigit()]
        try:
            n = dich_vu.them_ho_so(dot, request.user, list(HoSo.objects.filter(pk__in=ids)),
                                   ly_do=request.POST.get("ly_do", ""), giai_trinh=request.POST.get("giai_trinh", ""))
        except ValidationError as e:
            _loi(request, e)
        else:
            messages.success(request, f"Đã thêm {n} hồ sơ vào danh mục.")
            return redirect("dot_xet_huy_chi_tiet", pk=pk)
    che_do = request.GET.get("che_do", "het_han")
    dang_xet = dich_vu.ho_so_dang_xet().values("pk")
    if che_do == "tim":
        qs = (HoSo.objects.filter(trang_thai__in=dich_vu.DUOC_XET).exclude(thoi_han_loai="VINH_VIEN")
              .exclude(pk__in=dang_xet))
        co_loc = any(request.GET.get(k) for k in ("q", "hop", "phong", "loai", "nam_tu", "nam_den", "ra_soat",
                                                  "thoi_han"))
        qs = loc_ho_so(qs, request.GET, None)[0] if co_loc else qs.none()
    else:
        che_do, co_loc = "het_han", True
        qs = dich_vu.ho_so_het_han(dot.nam_xet).exclude(pk__in=dang_xet)
    if dot.phong_id:
        qs = qs.filter(phong_id=dot.phong_id)
    qs = _trong_pv(qs, _pham_vi(request.user))
    if dot.chi_nhanh_id:  # chỉ hồ sơ của chính chi nhánh của đợt
        qs = qs.filter(don_vi_id__in=dot.chi_nhanh.ds_id_cua_chi_nhanh())
    qs = qs.select_related("don_vi", "phong", "hop", "vi_tri").order_by("phong__so", "ho_so_so", "id")
    return render(request, "xet_huy/them_ho_so.html", {
        "dot": dot, "ds": qs[:300], "tong": qs.count(), "che_do": che_do, "co_loc": co_loc, "g": request.GET,
        "ds_ly_do": DongDanhMuc.LyDo.choices})


def _hanh_dong(kiem_tra):
    """POST một bước; báo lỗi nghiệp vụ và quay lại chi tiết đợt."""

    def boc(ham):
        @require_POST
        @kiem_tra
        @wraps(ham)
        def _v(request, pk, **kw):
            dot = _dot(request, pk)
            try:
                tb = ham(request, dot, **kw)
            except ValidationError as e:
                _loi(request, e)
            else:
                if tb:
                    messages.success(request, tb)
            return redirect("dot_xet_huy_chi_tiet", pk=pk)

        return _v

    return boc


@_hanh_dong(lap)
def dong_bo_ra(request, dot, dong_id):
    dich_vu.bo_ra(dot, dong_id)
    return "Đã bỏ hồ sơ ra khỏi danh mục."


@_hanh_dong(lap)
def dot_trinh(request, dot):
    dich_vu.trinh_hoi_dong(dot, request.user)
    return "Đã trình. Ghi thông tin Hội đồng và kết quả họp."


@_hanh_dong(lap)
def hoi_dong_luu(request, dot):
    if dot.trang_thai != TT.HOI_DONG:
        raise ValidationError("Đợt không ở bước Hội đồng xem xét.")
    form = HoiDongForm(request.POST, instance=dot)
    if not form.is_valid():
        raise ValidationError([f"{form.fields[k].label if k in form.fields else ''}: {' '.join(v)}"
                               for k, v in form.errors.items()])
    form.save()
    return "Đã lưu thông tin Hội đồng."


@_hanh_dong(lap)
def thanh_vien_them(request, dot):
    if dot.trang_thai != TT.HOI_DONG:
        raise ValidationError("Chỉ ghi thành viên khi Hội đồng đang xem xét.")
    form = ThanhVienForm(request.POST)
    if not form.is_valid():
        raise ValidationError("Ghi đủ họ tên, chức vụ và vai trò.")
    tv = form.save(commit=False)
    tv.dot = dot
    tv.save()
    return f"Đã thêm {tv}."


@_hanh_dong(lap)
def thanh_vien_bo(request, dot, tv_id):
    if dot.trang_thai != TT.HOI_DONG:
        raise ValidationError("Chỉ sửa thành viên khi Hội đồng đang xem xét.")
    tv = get_object_or_404(ThanhVienHoiDong, dot=dot, pk=tv_id)
    tv.con_hieu_luc = False
    tv.save()
    return f"Đã bỏ {tv.ho_ten} (vẫn lưu trong nhật ký)."


@_hanh_dong(lap)
def y_kien_luu(request, dot):
    """Ghi ý kiến Hội đồng và đề nghị giữ lại cho từng dòng (ghi chú M16, nội dung M18)."""
    if dot.trang_thai != TT.HOI_DONG:
        raise ValidationError("Chỉ ghi ý kiến khi Hội đồng đang xem xét.")
    giu = {int(i) for i in request.POST.getlist("giu_lai") if i.isdigit()}
    n = 0
    for d in dot.dong.filter(con_trong_danh_muc=True):
        y_kien = request.POST.get(f"y_kien_{d.pk}", "").strip()
        if d.giu_lai != (d.pk in giu) or d.y_kien_hoi_dong != y_kien:
            d.giu_lai, d.y_kien_hoi_dong = d.pk in giu, y_kien
            d.save()
            n += 1
    return f"Đã lưu ý kiến ({n} dòng thay đổi)."


@_hanh_dong(lap)
def ket_qua_hop(request, dot):
    dich_vu.ghi_ket_qua_hop(dot, request.user)
    return "Đã ghi kết quả họp Hội đồng."


@_hanh_dong(lap)
def tham_dinh_luu(request, dot):
    if dot.trang_thai != TT.DA_HOP:
        raise ValidationError("Chỉ ghi thẩm định sau khi Hội đồng họp, trước khi có quyết định.")
    dot.tham_dinh_so = request.POST.get("tham_dinh_so", "").strip()[:200]
    dot.save()
    return "Đã lưu văn bản thẩm định."


@_hanh_dong(lap)
def quyet_dinh(request, dot):
    form = QuyetDinhForm(request.POST)
    if not form.is_valid():
        raise ValidationError("Ghi đủ số, ngày quyết định và người ký.")
    dich_vu.ghi_quyet_dinh(dot, request.user, **form.cleaned_data)
    return "Đã ghi quyết định hủy. Hồ sơ trong danh mục đã khóa, không cho mượn."


@_hanh_dong(thuc_hien)
def ban_giao(request, dot):
    form = BanGiaoForm(request.POST)
    if not form.is_valid():
        raise ValidationError("Ghi đủ ngày bàn giao, bên giao, bên nhận.")
    dich_vu.ghi_ban_giao(dot, request.user, **form.cleaned_data)
    return "Đã ghi bàn giao tài liệu để hủy."


@_hanh_dong(thuc_hien)
def da_huy(request, dot):
    form = DaHuyForm(request.POST)
    if not form.is_valid():
        raise ValidationError("Ghi đủ ngày, nơi, phương pháp hủy và thành phần tham gia.")
    dich_vu.ghi_da_huy(dot, request.user, **form.cleaned_data)
    return "Đã ghi biên bản hủy. Hồ sơ chuyển trạng thái đã tiêu hủy; hồ sơ về việc hủy được lưu lại."


@_hanh_dong(lap)
def dot_dung(request, dot):
    dich_vu.dung(dot, request.user, request.POST.get("ly_do", ""))
    return "Đã dừng đợt."


# Ai được tải từng loại tệp, ở bước nào
TEP_BUOC = {
    "M16": (QX.LAP, [TT.LAP_DANH_MUC]), "M17": (QX.LAP, [TT.LAP_DANH_MUC]),
    "QD_HOI_DONG": (QX.LAP, [TT.HOI_DONG]), "M18": (QX.LAP, [TT.HOI_DONG]),
    "DE_NGHI_THAM_DINH": (QX.LAP, [TT.DA_HOP]), "THAM_DINH": (QX.LAP, [TT.DA_HOP]), "M19": (QX.LAP, [TT.DA_HOP]),
    "M20": (QX.THUC_HIEN, [TT.DA_QUYET_DINH]), "M21": (QX.THUC_HIEN, [TT.DA_BAN_GIAO]),
    "KHAC": (QX.LAP, [TT.LAP_DANH_MUC, TT.HOI_DONG, TT.DA_HOP, TT.DA_QUYET_DINH, TT.DA_BAN_GIAO, TT.HOAN_TAT]),
}


@require_POST
@xem
def tep_tai_len(request, pk):
    dot = _dot(request, pk)
    form = TepForm(request.POST, request.FILES)
    if not form.is_valid():
        messages.error(request, " ".join(e for v in form.errors.values() for e in v))
        return redirect("dot_xet_huy_chi_tiet", pk=pk)
    loai = form.cleaned_data["loai"]
    quyen, buoc = TEP_BUOC[loai]
    if not co_quyen(request.user, quyen):
        return tu_choi(request, f"Không có quyền tải {loai}")
    if dot.trang_thai not in buoc:
        messages.error(request, "Không tải loại văn bản này ở bước hiện tại.")
        return redirect("dot_xet_huy_chi_tiet", pk=pk)
    f = form.cleaned_data["tep"]
    TepDot.objects.create(dot=dot, loai=loai, tep=f, ten_goc=f.name[:255], nguoi_tai=request.user)
    messages.success(request, "Đã lưu bản quét.")
    return redirect("dot_xet_huy_chi_tiet", pk=pk)


@xem
def tep_xem(request, pk, tep_id):
    _dot(request, pk)
    t = get_object_or_404(TepDot, dot_id=pk, pk=tep_id)
    return FileResponse(t.tep.open("rb"), content_type="application/pdf", filename=f"{t.loai}_{pk}_{t.pk}.pdf")


MAU = {"m16", "m17", "m18", "m19", "m20", "m21"}


@xem
def dot_in(request, pk, mau):
    if mau not in MAU:
        raise Http404
    dot = _dot(request, pk, "phong")
    dong = dot.dong.filter(con_trong_danh_muc=True).select_related("ho_so__hop", "ho_so__vi_tri", "ho_so__phong")
    se_huy = [d for d in dong if not d.giu_lai]
    return render(request, f"xet_huy/in_{mau}.html", {
        "dot": dot, "dong": dong, "se_huy": se_huy, "giu_lai": [d for d in dong if d.giu_lai],
        "thanh_vien": dot.thanh_vien.filter(con_hieu_luc=True), "ten_don_vi": _ten_chi_nhanh(),
        "huong": "landscape" if mau == "m16" else "portrait"})
