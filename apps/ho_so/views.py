from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.kho import dich_vu as dv_kho
from apps.kho.dich_vu import vi_tri_trong_pham_vi
from apps.kho.models import Hop, ViTri
from apps.tai_khoan.bieu_do import khoang_ngay
from apps.tai_khoan.models import NguoiDung
from apps.tai_khoan.phan_quyen import (_pham_vi_cua, co_quyen, don_vi_trong_pham_vi, phan_cong_hieu_luc, tu_choi,
                                       yeu_cau_quyen)
from apps.to_chuc.models import DonVi

from . import de_xuat_thoi_han, dich_vu, thoi_han, tim_kiem
from .doc_so import doc_so
from .forms import BanQuetForm, DotNhapKhoForm, DotNopLuuForm, HoSoForm, NhapTepHoSoForm, PhongForm
from .models import ChungTuKetThuc, DotNhapKho, DotNopLuu, HoSo, Phong

TT = HoSo.TrangThai


class QH:
    XEM_DON_VI = "ho_so.xem_don_vi"
    XEM_TAT_CA = "ho_so.xem_tat_ca"
    LAP = "ho_so.lap_nop_luu"
    TIEP_NHAN = "ho_so.tiep_nhan"
    KIEM_SOAT = "ho_so.kiem_soat_nop_luu"
    DUYET = "ho_so.duyet_nop_luu"
    DE_XUAT_XOA = "ho_so.de_xuat_xoa"
    DUYET_XOA = "ho_so.duyet_xoa"
    DU_LIEU_CU = "ho_so.nhap_du_lieu_cu"
    NHAP_KHO = "kho.nhap_kho"


def _pham_vi_xem(user):
    """None = toàn chi nhánh; ngược lại tập id đơn vị được xem hồ sơ."""
    pcs = list(phan_cong_hieu_luc(user))
    # Chi nhánh xác nhận 02/12/2026: phòng ban xem thông tin hồ sơ của phòng mình (theo đơn vị của tài khoản).
    tap = {user.don_vi_id} if user.don_vi_id else set()
    for ma in (QH.XEM_TAT_CA, QH.XEM_DON_VI, QH.LAP, QH.TIEP_NHAN, QH.KIEM_SOAT, QH.DUYET, QH.DE_XUAT_XOA,
               QH.DUYET_XOA):
        pv = _pham_vi_cua(pcs, ma)
        if pv is None:
            return None
        tap |= pv
    return tap


def _co_the_xem(user):
    return bool(user.don_vi_id) or any(co_quyen(user, m) for m in (QH.XEM_TAT_CA, QH.XEM_DON_VI, QH.LAP, QH.TIEP_NHAN,
                                                                         QH.KIEM_SOAT, QH.DUYET, QH.DE_XUAT_XOA,
                                                                         QH.DUYET_XOA))


def ho_so_trong_pham_vi(user):
    pv = _pham_vi_xem(user)
    qs = HoSo.objects.exclude(trang_thai=TT.HUY_NHAP)
    return qs if pv is None else qs.filter(don_vi_id__in=pv)


def dot_trong_pham_vi(user):
    pv = _pham_vi_xem(user)
    qs = DotNopLuu.objects.exclude(trang_thai=DotNopLuu.TrangThai.DA_XOA)
    return qs if pv is None else qs.filter(don_vi_id__in=pv)


def dot_con_ho_so(qs):
    """Bỏ các đợt đã gửi mà mọi hồ sơ trong đó đã bị hủy hoặc xóa (đợt rỗng không còn việc gì để làm). Đợt đang lập
    của phòng (chưa gửi) vẫn giữ dù chưa có hồ sơ."""
    return qs.annotate(_so_con=Count("ho_so", filter=~Q(ho_so__trang_thai=TT.HUY_NHAP))).filter(
        Q(_so_con__gt=0) | Q(trang_thai=DotNopLuu.TrangThai.NHAP))


def _yeu_cau_xem(view):
    def _v(request, *a, **kw):
        from django.contrib.auth.views import redirect_to_login

        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not _co_the_xem(request.user):
            return tu_choi(request, "Thiếu quyền xem hồ sơ")
        return view(request, *a, **kw)

    _v.__name__ = view.__name__
    return _v


# ---------------- Hồ sơ ----------------

LOC_THOI_HAN = [("VINH_VIEN", "Vĩnh viễn"), ("SO_NAM", "Có thời hạn (số năm)"), ("KHAC", "Khác / chưa có")]
# Nhóm "đang quản lý": cùng phạm vi với số liệu trên Tổng quan và Thống kê (apps.bao_cao.dich_vu.DANG_QUAN_LY).
DANG_QUAN_LY = "DANG_QUAN_LY"


def loc_ho_so(qs, g, pham_vi_don_vi):
    """Áp bộ lọc tra cứu từ tham số GET. Trả về (queryset, dict giá trị đã nhận)."""
    v = {k: (g.get(k) or "").strip() for k in ("q", "trang_thai", "ra_soat", "don_vi", "chi_don_vi", "nam_tu", "nam_den",
                                              "thoi_han", "loai", "hop", "phong", "hinh_thuc", "nguon",
                                              "nhap_tu", "nhap_den", "huy_tu", "huy_den")}
    v["q"] = v["q"][:300]
    qs, _ = tim_kiem.loc(qs, v["q"])  # mã, tiêu đề, ghi chú, mục lục văn bản, ngày, "cụm từ" (apps.ho_so.tim_kiem)
    if v["trang_thai"] in TT.values:
        qs = qs.filter(trang_thai=v["trang_thai"])
    elif v["trang_thai"] == DANG_QUAN_LY:
        qs = qs.filter(trang_thai__in=(TT.DA_NOP_LUU, TT.TRONG_KHO, TT.CHO_HUY))
    if v["ra_soat"]:
        qs = qs.exclude(can_ra_soat="")
    if v["don_vi"].isdigit() and (pham_vi_don_vi is None or int(v["don_vi"]) in pham_vi_don_vi):
        dv = int(v["don_vi"])
        # chi_don_vi=1: riêng đơn vị đó (liên kết từ biểu đồ đếm theo từng đơn vị), không gồm đơn vị bên dưới.
        qs = qs.filter(don_vi_id__in={dv} if v["chi_don_vi"] else DonVi.ds_id_loc_theo_id(dv))
    if v["nam_tu"].isdigit():
        qs = qs.filter(nam_ket_thuc__gte=int(v["nam_tu"]))
    if v["nam_den"].isdigit():
        qs = qs.filter(nam_ket_thuc__lte=int(v["nam_den"]))
    if v["thoi_han"] in ("VINH_VIEN", "SO_NAM"):
        qs = qs.filter(thoi_han_loai=v["thoi_han"])
    elif v["thoi_han"] == "KHAC":  # khác hoặc chưa có thời hạn, đúng như phần xám của biểu đồ
        qs = qs.exclude(thoi_han_loai__in=("VINH_VIEN", "SO_NAM"))
    if v["loai"]:
        qs = qs.filter(loai_ho_so__ma=v["loai"])
    if v["hop"]:
        dk = Q(hop__ma__iexact=v["hop"])
        vt = ViTri.objects.filter(ma__iexact=v["hop"]).first()
        if vt is not None:  # mã vị trí: mọi hồ sơ trong hộp/cặp/bìa hoặc để rời tại vị trí đó và cấp dưới
            ids = vt.ds_id_hau_due() | {vt.pk}
            dk |= Q(hop__vi_tri_id__in=ids) | Q(vi_tri_id__in=ids)
        qs = qs.filter(dk)
    if v["phong"]:
        qs = qs.filter(phong__so__iexact=v["phong"])
    if v["hinh_thuc"] in HoSo.HinhThuc.values:
        qs = qs.filter(hinh_thuc=v["hinh_thuc"])
    if v["nguon"] in HoSo.Nguon.values:
        qs = qs.filter(nguon=v["nguon"])
    # Kỳ báo cáo (từ trang Thống kê): ngày đưa vào hệ thống, ngày hủy theo đợt xét hủy đã hoàn tất.
    if (k := khoang_ngay(v["nhap_tu"], v["nhap_den"])) is not None:
        qs = qs.filter(ngay_tao__date__range=k)
    if (k := khoang_ngay(v["huy_tu"], v["huy_den"])) is not None:
        from apps.xet_huy.models import DotXetHuy

        qs = qs.filter(dong_xet_huy__da_huy=True, dong_xet_huy__dot__huy_ngay__range=k,
                       dong_xet_huy__dot__trang_thai=DotXetHuy.TrangThai.HOAN_TAT).distinct()
    return qs, v


@_yeu_cau_xem
def ho_so_ds(request):
    from urllib.parse import urlencode

    pv = _pham_vi_xem(request.user)
    qs = ho_so_trong_pham_vi(request.user).select_related("don_vi", "phong", "hop__vi_tri", "vi_tri", "loai_ho_so")
    # Gõ hoặc quét QR đúng nguyên mã hồ sơ (không kèm bộ lọc nào khác): khớp đúng một hồ sơ thì mở thẳng hồ sơ đó.
    ma = (request.GET.get("q") or "").strip()
    if ma and " " not in ma and not any(request.GET.get(k) for k in request.GET if k not in ("q", "qr")) \
            and len(dung := list(qs.filter(ma__iexact=ma)[:2])) == 1:
        return redirect("ho_so_chi_tiet", pk=dung[0].pk)
    qs, v = loc_ho_so(qs, request.GET, pv)
    pt = tim_kiem.phan_tich(v["q"])
    qs = tim_kiem.xep_hang(qs, pt, v["q"])
    ds_don_vi = DonVi.objects.all() if pv is None else DonVi.objects.filter(pk__in=pv)
    so_loc_them = sum(1 for k in ("don_vi", "nam_tu", "nam_den", "thoi_han", "loai", "hop", "phong", "hinh_thuc",
                                  "nguon") if v[k])
    nang_cao = so_loc_them > 0
    trang = Paginator(qs, 50).get_page(request.GET.get("trang"))
    trang.object_list = tim_kiem.gan_van_ban_khop(trang.object_list, pt)
    return render(request, "ho_so/ho_so_ds.html", {
        "tu_khoa": pt.cac_chu,
        "nhan_tim": [(nhan, urlencode({k: x for k, x in dict(v, q=q_moi).items() if x}))
                     for nhan, q_moi in pt.nhan()],
        "trang": trang, "v": v, "nang_cao": nang_cao, "so_loc_them": so_loc_them,
        "ds_trang_thai": [(DANG_QUAN_LY, "Đang quản lý (đã nộp lưu, trong kho, chờ hủy)")]
        + [c for c in TT.choices if c[0] != TT.HUY_NHAP],
        "ds_don_vi": ds_don_vi.order_by("ma"), "ds_thoi_han": LOC_THOI_HAN,
        "ky_nhap": khoang_ngay(v["nhap_tu"], v["nhap_den"]), "ky_huy": khoang_ngay(v["huy_tu"], v["huy_den"]),
        "ds_hinh_thuc": HoSo.HinhThuc.choices, "ds_nguon": HoSo.Nguon.choices,
        "tham_so": urlencode({k: x for k, x in v.items() if x}),
        "sua_thoi_han": co_quyen(request.user, QH.TIEP_NHAN)})


# Phòng lập hồ sơ in được nhãn QR cho hồ sơ của mình ngay khi lập danh sách nộp lưu (người dùng yêu cầu 05/12/2026).
_DUOC_IN_NHAN = (QH.TIEP_NHAN, QH.NHAP_KHO, "kho.quan_ly_hop", QH.LAP)


@_yeu_cau_xem
def ho_so_nhan_qr(request):
    """Nhãn QR dán trên từng hồ sơ (nội bộ, không phải mẫu của QT 2719). QR chỉ chứa mã hồ sơ (ký hiệu thông tin).

    Chọn hồ sơ bằng ?id=... (nhiều lần) hoặc ?vi_tri=<id> (mọi hồ sơ đang trong kho tại vị trí đó và cấp dưới).
    Chỉ in được hồ sơ trong phạm vi người dùng được xem.
    """
    import segno
    from django.utils.safestring import mark_safe

    from apps.nhat_ky import dich_vu as nhat_ky
    from apps.nhat_ky.middleware import lay_ip
    from apps.nhat_ky.models import NhatKyHeThong

    if not any(co_quyen(request.user, m) for m in _DUOC_IN_NHAN):
        return tu_choi(request, "Thiếu quyền in nhãn hồ sơ")
    qs = ho_so_trong_pham_vi(request.user).select_related("don_vi", "hop__vi_tri", "vi_tri")
    vt = None
    if (vt_id := request.GET.get("vi_tri", "")).isdigit():
        vt = get_object_or_404(ViTri, pk=int(vt_id))
        ids = vt.ds_id_hau_due() | {vt.pk}
        qs = qs.filter(trang_thai__in=(TT.TRONG_KHO, TT.CHO_HUY)).filter(Q(vi_tri_id__in=ids) | Q(hop__vi_tri_id__in=ids))
    else:
        qs = qs.filter(pk__in=[int(i) for i in request.GET.getlist("id") if i.isdigit()][:600])
    ds = list(qs.order_by("ma", "id")[:1000])
    nhan = [{"hs": h, "qr": mark_safe(segno.make_qr(h.ma, error="m").svg_inline(omitsize=True, border=4))}
            for h in ds if h.ma]
    thieu_ma = [h for h in ds if not h.ma]
    if nhan:
        nhat_ky.ghi(NhatKyHeThong.HanhDong.IN_NHAN, nguoi_dung=request.user, dia_chi_ip=lay_ip(request),
                    doi_tuong="ho_so.HoSo", mo_ta=f"In nhãn QR cho {len(nhan)} hồ sơ"
                    + (f" tại {vt.ma}" if vt else ": " + ", ".join(n["hs"].ma for n in nhan))[:450])
    return render(request, "ho_so/nhan_qr.html", {"nhan": nhan, "thieu_ma": thieu_ma, "vt": vt})


@_yeu_cau_xem
def ho_so_chi_tiet(request, pk):
    if HoSo.objects.filter(pk=pk, trang_thai=TT.HUY_NHAP).exists():
        # Hồ sơ đã hủy hoặc đã xóa không còn trang riêng: báo rõ rồi về danh sách, không để trang 404.
        messages.info(request, "Hồ sơ này đã hủy hoặc đã xóa nên không còn trên hệ thống. "
                      "Thông tin vẫn được giữ trong nhật ký.")
        return redirect("ho_so_ds")
    hs = get_object_or_404(ho_so_trong_pham_vi(request.user).select_related(
        "don_vi", "phong", "hop__vi_tri", "vi_tri", "loai_ho_so__bang", "dot_nop_luu", "dot_nhap_kho"), pk=pk)
    from apps.khai_thac.models import PhieuYeuCau

    u = request.user
    lich_su = []
    if any(co_quyen(u, m) for m in ("khai_thac.xem_tat_ca", "khai_thac.giao_nhan", "khai_thac.phe_duyet")):
        lich_su = hs.phieu_khai_thac.select_related("giao_nhan").order_by("-id")
    dang_dung = hs.phieu_khai_thac.filter(trang_thai=PhieuYeuCau.TrangThai.DANG_SU_DUNG,
                                          hinh_thuc__in=["TAI_CHO", "MANG_RA"]).first()
    xet_huy = hs.dong_xet_huy.filter(con_trong_danh_muc=True).select_related("dot").order_by("-id")
    doi_noi_dat = None
    if (hs.trang_thai in (TT.TRONG_KHO, TT.CHO_HUY) and co_quyen(u, QH.NHAP_KHO) and hs.vi_tri_thuc is not None
            and vi_tri_trong_pham_vi(u, QH.NHAP_KHO).filter(pk=hs.vi_tri_thuc.pk).exists()):
        ds_hop, ds_tang = noi_dat_cho_phep(u)
        kho_id = hs.vi_tri_thuc.kho_goc.pk
        doi_noi_dat = {"hop": ds_hop.filter(vi_tri__kho_id=kho_id).select_related("vi_tri").order_by("ma"),
                       "tang": ds_tang.filter(kho_id=kho_id).order_by("ma")}
    sua_thoi_han = co_quyen(u, QH.TIEP_NHAN) and thoi_han.ly_do_khong_sua(hs) is None
    from .muc_luc_excel import ly_do_khong_them
    them_muc_luc = ly_do_khong_them(u, hs) is None
    vb_chon = request.GET.get("vb", "")
    return render(request, "ho_so/ho_so_chi_tiet.html", {"hs": hs, "sua_duoc": _sua_duoc(u, hs),
                                                         "muc_luc": list(hs.van_ban.order_by("stt", "id")),
                                                         "vb_chon": int(vb_chon) if vb_chon.isdigit() else None,
                                                         "lich_su": lich_su, "dang_dung": dang_dung,
                                                         "xet_huy": xet_huy, "doi_noi_dat": doi_noi_dat,
                                                         "de_xuat": _thong_tin_de_xuat_xoa(u, hs),
                                                         "sua_thoi_han": sua_thoi_han,
                                                         "them_muc_luc": them_muc_luc,
                                                         "de_xuat_thoi_han": de_xuat_thoi_han.de_xuat(hs)
                                                         if sua_thoi_han and de_xuat_thoi_han.can_de_xuat(hs)
                                                         else None,
                                                         "in_nhan": bool(hs.ma) and any(co_quyen(u, m)
                                                                                        for m in _DUOC_IN_NHAN)})


def _thong_tin_de_xuat_xoa(u, hs):
    """Cho trang chi tiết: đề xuất đang chờ (nếu có) và có hiện nút đề xuất xóa không."""
    if not (co_quyen(u, QH.DE_XUAT_XOA) or co_quyen(u, QH.DUYET_XOA)):
        return None
    cho = hs.de_xuat_xoa.filter(trang_thai="CHO_DUYET").select_related("nguoi_de_xuat").first()
    de_xuat_duoc = co_quyen(u, QH.DE_XUAT_XOA) and dich_vu.ly_do_khong_de_xuat_xoa(hs) is None
    return {"cho": cho, "de_xuat_duoc": de_xuat_duoc}


def _sua_duoc(user, hs):
    if hs.trang_thai == TT.NHAP:
        return co_quyen(user, QH.LAP, hs.don_vi_id)
    if hs.trang_thai in (TT.DA_NOP_LUU, TT.TRONG_KHO, TT.CHO_TIEP_NHAN):
        from apps.xet_huy.models import DotXetHuy

        # Danh mục đã trình Hội đồng thì không sửa hồ sơ trong danh mục nữa.
        if hs.dong_xet_huy.filter(con_trong_danh_muc=True, dot__trang_thai__in=[
                DotXetHuy.TrangThai.HOI_DONG, DotXetHuy.TrangThai.DA_HOP]).exists():
            return False
        return co_quyen(user, QH.TIEP_NHAN)
    return False


def ho_so_sua(request, pk):
    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    hs = get_object_or_404(HoSo, pk=pk)
    if not _sua_duoc(request.user, hs):
        return tu_choi(request, "Không có quyền sửa hồ sơ ở trạng thái này")
    form = HoSoForm(request.POST or None, instance=hs, sua_loai=hs.trang_thai == TT.NHAP,
                    du_lieu_cu=hs.nguon == HoSo.Nguon.DU_LIEU_CU,
                    dang_lap=hs.trang_thai == TT.NHAP and hs.dot_nop_luu_id is None
                    and not ChungTuKetThuc.objects.filter(ho_so=hs).exists())
    if request.method == "POST" and form.is_valid():
        hs = form.save(commit=False)
        if hs.trang_thai == TT.NHAP:
            dich_vu.chuan_bi_ho_so_moi(hs)
        hs.save()
        messages.success(request, "Đã lưu.")
        return redirect("ho_so_chi_tiet", pk=hs.pk)
    return render(request, "ho_so/form.html", {"form": form, "tieu_de": f"Sửa {hs}"})


@require_POST
@yeu_cau_quyen(QH.LAP)
def ho_so_huy_nhap(request, pk):
    hs = get_object_or_404(HoSo, pk=pk)
    if not co_quyen(request.user, QH.LAP, hs.don_vi_id):
        return tu_choi(request, "Hồ sơ thuộc đơn vị ngoài phạm vi")
    dot_id = hs.dot_nop_luu_id
    try:
        if dot_id and ChungTuKetThuc.objects.filter(ho_so=hs).exists():
            # Hồ sơ phòng đã lập trên hệ thống: chỉ bỏ khỏi đợt, trở về danh sách hồ sơ đang lập.
            dich_vu.bo_khoi_dot_nop_luu(hs, request.user)
            messages.success(request, "Đã bỏ hồ sơ khỏi đợt; hồ sơ trở về danh sách hồ sơ đang lập.")
            return redirect("dot_nop_luu_chi_tiet", pk=dot_id)
        dich_vu.huy_nhap(hs, request.user)
        messages.success(request, "Đã hủy dòng nháp (vẫn lưu lại trong nhật ký).")
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    return redirect("dot_nop_luu_chi_tiet", pk=hs.dot_nop_luu_id) if hs.dot_nop_luu_id else redirect("ho_so_ds")


# ---------------- Phông ----------------

def don_vi_goc(don_vi):
    """Đơn vị cấp trên cùng (chi nhánh) của một phòng: mỗi đơn vị như vậy là một phông."""
    dv, n = don_vi, 0
    while dv.don_vi_cha_id and n < 20:
        dv, n = dv.don_vi_cha, n + 1
    return dv


def phong_cua_don_vi(don_vi):
    """Phông đang dùng của đơn vị gần nhất (chính nó hoặc cấp trên) có phông."""
    dv, n = don_vi, 0
    while dv is not None and n < 20:
        p = Phong.objects.filter(don_vi=dv, con_su_dung=True).first()
        if p:
            return p
        dv, n = dv.don_vi_cha, n + 1
    return None


@yeu_cau_quyen(QH.TIEP_NHAN)
def phong_ds(request):
    form = PhongForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        p = form.save()
        messages.success(request, f"Đã tạo {p}.")
        tiep = request.POST.get("tiep", "")
        if tiep.startswith("/") and not tiep.startswith("//"):
            return redirect(tiep)
        return redirect("phong_ds")
    ds = Phong.objects.annotate(so_ho_so=Count("ho_so"))
    return render(request, "ho_so/phong_ds.html", {"ds": ds, "form": form})


@yeu_cau_quyen(QH.TIEP_NHAN)
def phong_sua(request, pk):
    p = get_object_or_404(Phong, pk=pk)
    form = PhongForm(request.POST or None, instance=p)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã lưu.")
        return redirect("phong_ds")
    return render(request, "ho_so/form.html", {"form": form, "tieu_de": f"Sửa {p}"})


# ---------------- Nộp lưu ----------------

@_yeu_cau_xem
def dot_nop_luu_ds(request):
    ds = dot_con_ho_so(dot_trong_pham_vi(request.user)).select_related("don_vi").annotate(
        so_ho_so=Count("ho_so", filter=~Q(ho_so__trang_thai=TT.HUY_NHAP)))
    tt = request.GET.get("trang_thai", "")
    if tt in DotNopLuu.TrangThai.values:
        ds = ds.filter(trang_thai=tt)
    # Mở từ biểu đồ Thống kê: chỉ các đợt tiếp nhận trong kỳ (và của đơn vị đang xem, nếu có).
    ky = khoang_ngay(request.GET.get("tu"), request.GET.get("den"))
    if ky is not None:
        ds = ds.filter(thoi_diem_tiep_nhan__date__range=ky)
    dv = _loc_don_vi(request)
    if dv is not None:
        ds = ds.filter(don_vi_id__in=DonVi.ds_id_loc_theo_id(dv))
    ds = list(ds)
    for d in ds:  # nút Xóa chỉ cho đợt đang lập, trống, và người có quyền lập của đơn vị đó
        d.xoa_duoc = (d.trang_thai == DotNopLuu.TrangThai.NHAP and d.so_ho_so == 0
                      and co_quyen(request.user, QH.LAP, d.don_vi_id))
    return render(request, "ho_so/dot_nop_luu_ds.html", {"ds": ds, "tt": tt, "ky": ky, "loc_dv": dv,
                                                         "ds_trang_thai": DotNopLuu.TrangThai.choices})


@require_POST
def dot_xoa(request, pk):
    """Xóa đợt trống còn đang lập. Cần quyền lập nộp lưu của đơn vị giao nộp."""
    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    dot = _lay_dot(request, pk)
    if not co_quyen(request.user, QH.LAP, dot.don_vi_id):
        return tu_choi(request, "Thiếu quyền lập nộp lưu của đơn vị này")
    try:
        dich_vu.xoa_dot_trong(dot, request.user)
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
        return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)
    messages.success(request, f"Đã xóa đợt nộp lưu số {pk}.")
    return redirect("dot_nop_luu_ds")


def _loc_don_vi(request):
    g = (request.GET.get("don_vi") or "").strip()
    return int(g) if g.isdigit() else None


@yeu_cau_quyen(QH.LAP)
def dot_nop_luu_them(request):
    form = DotNopLuuForm(request.POST or None, don_vi_cho_phep=don_vi_trong_pham_vi(request.user, QH.LAP))
    if request.method == "POST" and form.is_valid():
        dot = form.save(commit=False)
        dot.nguoi_lap = request.user
        dot.save()
        messages.success(request, "Đã tạo đợt nộp lưu. Thêm hồ sơ vào danh sách (mục lục M04).")
        return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)
    return render(request, "ho_so/form.html", {"form": form, "tieu_de": "Lập đợt nộp lưu"})


def _lay_dot(request, pk):
    return get_object_or_404(dot_trong_pham_vi(request.user).select_related("don_vi"), pk=pk)


@_yeu_cau_xem
def dot_nop_luu_chi_tiet(request, pk):
    dot = _lay_dot(request, pk)
    ds = dot.ho_so_hieu_luc().select_related("loai_ho_so", "phong").annotate(
        da_ket_thuc=Exists(ChungTuKetThuc.objects.filter(ho_so=OuterRef("pk")))).order_by("ho_so_so", "id")
    u = request.user
    tt = dot.trang_thai
    huy_quyen = dich_vu.QUYEN_HUY_THEO_BUOC.get(tt)
    return render(request, "ho_so/dot_nop_luu_chi_tiet.html", {
        "dot": dot, "ds": ds, "buoc": BUOC_DOT,
        "so_buoc": [b[0] for b in BUOC_DOT].index(tt) if tt in [b[0] for b in BUOC_DOT] else 0,
        "lap": dot.sua_duoc and co_quyen(u, QH.LAP, dot.don_vi_id),
        "tiep_nhan": tt == DotNopLuu.TrangThai.CHO_TIEP_NHAN and co_quyen(u, QH.TIEP_NHAN),
        "kiem_soat": tt == DotNopLuu.TrangThai.CHO_KIEM_SOAT and co_quyen(u, QH.KIEM_SOAT)
        and u.pk not in {dot.nguoi_tiep_nhan_id, dot.nguoi_lap_id, dot.nguoi_gui_id},
        "phe_duyet": tt == DotNopLuu.TrangThai.CHO_PHE_DUYET and co_quyen(u, QH.DUYET)
        and u.pk not in {dot.nguoi_tiep_nhan_id, dot.nguoi_kiem_soat_id, dot.nguoi_lap_id, dot.nguoi_gui_id},
        "xoa_dot": dot.sua_duoc and not ds.exists() and co_quyen(u, QH.LAP, dot.don_vi_id),
        "huy_dong": bool(huy_quyen) and co_quyen(u, huy_quyen),
        "tai_ban_quet": co_quyen(u, QH.LAP, dot.don_vi_id) or co_quyen(u, QH.TIEP_NHAN),
        "form_ban_quet": BanQuetForm(),
        "in_nhan": any(co_quyen(u, m) for m in _DUOC_IN_NHAN),
        "cho_nhap_kho": co_quyen(u, QH.TIEP_NHAN) and dot.trang_thai == DotNopLuu.TrangThai.DA_TIEP_NHAN
        and dot.ho_so.filter(trang_thai=TT.DA_NOP_LUU, dot_nhap_kho__isnull=True).count(),
    })


@yeu_cau_quyen(QH.LAP)
def dot_ho_so_them(request, pk):
    dot = _lay_dot(request, pk)
    if not co_quyen(request.user, QH.LAP, dot.don_vi_id):
        return tu_choi(request, "Đợt thuộc đơn vị ngoài phạm vi")
    form = HoSoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            dich_vu.them_ho_so_vao_dot(form.save(commit=False), dot, request.user)
        except ValidationError as e:
            if hasattr(e, "error_dict"):
                for k, v in e.error_dict.items():
                    form.add_error(k if k in form.fields else None, v)
            else:
                form.add_error(None, e)
        else:
            messages.success(request, "Đã thêm hồ sơ.")
            if "them_tiep" in request.POST:
                return redirect("dot_ho_so_them", pk=dot.pk)
            return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)
    return render(request, "ho_so/ho_so_form.html", {"form": form, "dot": dot})


@yeu_cau_quyen(QH.LAP)
def dot_nhap_tep(request, pk):
    dot = _lay_dot(request, pk)
    if not co_quyen(request.user, QH.LAP, dot.don_vi_id):
        return tu_choi(request, "Đợt thuộc đơn vị ngoài phạm vi")
    form, loi = NhapTepHoSoForm(request.POST or None, request.FILES or None), []
    if request.method == "POST" and form.is_valid():
        tep = form.cleaned_data["tep"]
        try:
            ds, loi = dich_vu.kiem_tra_dong_ho_so(dich_vu.doc_tep_ho_so(tep), don_vi=dot.don_vi)
            if not loi:
                n = dich_vu.luu_ho_so_tu_tep(ds, request.user, dot=dot, ten_tep=tep.name)
                messages.success(request, f"Đã thêm {n} hồ sơ vào đợt.")
                return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)
        except ValidationError as e:
            loi = e.messages
    return render(request, "ho_so/nhap_tep.html", {"form": form, "loi": loi, "dot": dot})


@require_POST
@yeu_cau_quyen(QH.LAP)
def dot_gui(request, pk):
    dot = _lay_dot(request, pk)
    if not co_quyen(request.user, QH.LAP, dot.don_vi_id):
        return tu_choi(request, "Đợt thuộc đơn vị ngoài phạm vi")
    try:
        dich_vu.gui_dot(dot, request.user)
        messages.success(request, "Đã gửi lưu trữ hiện hành. In M04, M05 để ký.")
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)


@require_POST
@yeu_cau_quyen(QH.TIEP_NHAN)
def dot_tra_lai(request, pk):
    dot = _lay_dot(request, pk)
    try:
        dich_vu.tra_lai_dot(dot, request.user, request.POST.get("ly_do", ""))
        messages.success(request, "Đã trả lại đơn vị để hoàn chỉnh.")
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)


# Các bước của đợt nộp lưu, hiện trên trang đợt (quy trình 3 cấp của lưu trữ, người dùng 06/12/2026).
BUOC_DOT = [("NHAP", "Phòng lập, đầu mối giao nộp gửi"), ("CHO_TIEP_NHAN", "Lưu trữ nhập"),
            ("CHO_KIEM_SOAT", "Kiểm soát"), ("CHO_PHE_DUYET", "Lãnh đạo phê duyệt"), ("DA_TIEP_NHAN", "Nhập kho")]


def _xu_ly_buoc(request, pk, ham, xong):
    dot = _lay_dot(request, pk)
    dat = request.POST.get("ket_qua") == "dat"
    try:
        ham(dot, request.user, dat, request.POST.get("ly_do", ""))
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    else:
        messages.success(request, xong if dat else "Đã trả lại cấp dưới kèm lý do.")
    return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)


@require_POST
@yeu_cau_quyen(QH.KIEM_SOAT)
def dot_kiem_soat(request, pk):
    return _xu_ly_buoc(request, pk, dich_vu.kiem_soat_dot, "Kiểm soát đạt, đã chuyển lãnh đạo phê duyệt.")


@require_POST
@yeu_cau_quyen(QH.DUYET)
def dot_phe_duyet(request, pk):
    return _xu_ly_buoc(request, pk, dich_vu.phe_duyet_dot, "Đã phê duyệt. Hồ sơ được lập đợt nhập kho.")


@require_POST
def dot_huy_ho_so(request, pk, hs):
    """Cấp lưu trữ đang giữ đợt hủy một hồ sơ chưa được phê duyệt (kèm lý do, giữ vết)."""
    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    dot = _lay_dot(request, pk)
    h = get_object_or_404(HoSo, pk=hs, dot_nop_luu=dot)
    try:
        dich_vu.huy_ho_so_trong_dot(h, request.user, request.POST.get("ly_do", ""))
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    else:
        messages.success(request, "Đã hủy hồ sơ khỏi đợt (giữ vết trong nhật ký).")
        if not dot_con_ho_so(DotNopLuu.objects.filter(pk=dot.pk)).exists():
            messages.info(request, "Đợt không còn hồ sơ nào nên đã bỏ khỏi danh sách.")
            return redirect("dot_nop_luu_ds")
    return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)


@yeu_cau_quyen(QH.TIEP_NHAN)
def dot_tiep_nhan(request, pk):
    dot = _lay_dot(request, pk)
    if dot.trang_thai != DotNopLuu.TrangThai.CHO_TIEP_NHAN:
        messages.error(request, "Đợt này không ở bước chờ lưu trữ nhập.")
        return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)
    ds = list(dot.ho_so.filter(trang_thai=TT.CHO_TIEP_NHAN).order_by("id"))
    ds_phong = Phong.objects.filter(con_su_dung=True)
    phong_dv = phong_cua_don_vi(dot.don_vi)
    chon = request.POST.get("phong") or request.GET.get("phong")
    phong = (ds_phong.filter(pk=chon).first() if chon and chon.isdigit() else None) or phong_dv or ds_phong.first()
    don_vi_phong = don_vi_goc(dot.don_vi)
    ky_hieu_gan_day = list(HoSo.objects.filter(don_vi=dot.don_vi).exclude(ma="").exclude(
        pk__in=[h.pk for h in ds]).exclude(trang_thai=TT.HUY_NHAP).order_by("-id").values_list("ma", flat=True)[:6])
    if phong is None:
        return render(request, "ho_so/tiep_nhan.html", {
            "dot": dot, "phong": None, "don_vi_phong": don_vi_phong,
            "form_phong": PhongForm(initial={"don_vi": don_vi_phong, "ten": don_vi_phong.ten})})
    if request.method == "POST":
        try:
            danh_so = {h.pk: (int(request.POST.get(f"sql_{h.pk}", "")), int(request.POST.get(f"shs_{h.pk}", "")))
                       for h in ds}
            ky_hieu = {h.pk: request.POST.get(f"ma_{h.pk}", "") for h in ds}
            dich_vu.tiep_nhan_dot(dot, request.user, phong, danh_so, ky_hieu)
        except ValueError:
            messages.error(request, "Số quản lý và hồ sơ số phải là số.")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        else:
            messages.success(request, f"Đã nhập {len(ds)} hồ sơ vào phông {phong.so}. Đợt chuyển sang bước kiểm "
                                      "soát (một cán bộ lưu trữ khác).")
            return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)
    if all(h.phong_id == phong.pk and h.so_quan_ly and h.ho_so_so for h in ds):  # nhập lại sau khi bị trả
        dong = [(h, h.so_quan_ly, h.ho_so_so, h.ma) for h in ds]
    else:
        dong = [(h, sql, shs, h.ma) for h, (sql, shs) in zip(ds, dich_vu.goi_y_so(phong, len(ds)))]
    if request.method == "POST":  # giữ số, ký hiệu người dùng đã ghi
        dong = [(h, request.POST.get(f"sql_{h.pk}", sql), request.POST.get(f"shs_{h.pk}", shs),
                 request.POST.get(f"ma_{h.pk}", ma)) for h, sql, shs, ma in dong]
    return render(request, "ho_so/tiep_nhan.html", {
        "dot": dot, "dong": dong, "phong": phong, "ds_phong": ds_phong, "phong_dv": phong_dv,
        "don_vi_phong": don_vi_phong, "ky_hieu_gan_day": ky_hieu_gan_day})


@require_POST
def dot_ban_quet(request, pk):
    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    dot = _lay_dot(request, pk)
    if not (co_quyen(request.user, QH.LAP, dot.don_vi_id) or co_quyen(request.user, QH.TIEP_NHAN)):
        return tu_choi(request, "Không có quyền tải bản quét")
    form = BanQuetForm(request.POST, request.FILES)
    if form.is_valid():
        dot.ban_quet = form.cleaned_data["ban_quet"]
        dot.save()
        messages.success(request, "Đã lưu bản quét.")
    else:
        messages.error(request, " ".join(e for v in form.errors.values() for e in v))
    return redirect("dot_nop_luu_chi_tiet", pk=dot.pk)


@_yeu_cau_xem
def dot_ban_quet_xem(request, pk):
    dot = _lay_dot(request, pk)
    if not dot.ban_quet:
        raise Http404
    return FileResponse(dot.ban_quet.open("rb"), content_type="application/pdf", filename=f"nop_luu_{dot.pk}.pdf")


def _thong_ke(ds):
    return {"tong": len(ds), "tong_chu": doc_so(len(ds)), "vinh_vien": sum(h.thoi_han_loai == "VINH_VIEN" for h in ds),
            "co_thoi_han": sum(h.thoi_han_loai != "VINH_VIEN" for h in ds),
            "tong_to": sum(h.so_to_trang or 0 for h in ds)}


@_yeu_cau_xem
def dot_in(request, pk, mau):
    dot = _lay_dot(request, pk)
    ds = list(dot.ho_so_hieu_luc().order_by("ho_so_so", "id"))
    if mau not in ("m04", "m05"):
        raise Http404
    return render(request, f"ho_so/in_{mau}.html", {"dot": dot, "ds": ds, "tk": _thong_ke(ds)})


# ---------------- Nhập kho ----------------

def _nguoi_nhap_kho():
    ids = [u.pk for u in NguoiDung.objects.filter(is_active=True) if co_quyen(u, QH.NHAP_KHO)]
    return NguoiDung.objects.filter(pk__in=ids)


def _xem_nhap_kho(user):
    # Quản trị xem để xóa, không lập, không xác nhận nhập kho.
    return any(co_quyen(user, m) for m in (QH.TIEP_NHAN, QH.NHAP_KHO, "he_thong.xoa_tat_ca"))


def _yeu_cau_nhap_kho(view):
    def _v(request, *a, **kw):
        if not request.user.is_authenticated:
            return redirect("dang_nhap")
        if not _xem_nhap_kho(request.user):
            return tu_choi(request, "Thiếu quyền nhập kho")
        return view(request, *a, **kw)

    _v.__name__ = view.__name__
    return _v


@_yeu_cau_nhap_kho
def nhap_kho_ds(request):
    # Không đếm hồ sơ đã hủy hoặc đã xóa; đợt đã nhập kho mà không còn hồ sơ nào thì bỏ khỏi danh sách.
    ds = DotNhapKho.objects.select_related("nguoi_ban_giao", "nguoi_nhan").annotate(
        so_ho_so=Count("ho_so", filter=~Q(ho_so__trang_thai=TT.HUY_NHAP))).filter(
        Q(so_ho_so__gt=0) | Q(trang_thai=DotNhapKho.TrangThai.NHAP))
    ky = khoang_ngay(request.GET.get("tu"), request.GET.get("den"))
    if ky is not None:
        ds = ds.filter(thoi_diem_nhap_kho__date__range=ky)
    dv = _loc_don_vi(request)
    if dv is not None:
        ds = ds.filter(ho_so__don_vi_id__in=DonVi.ds_id_loc_theo_id(dv)).distinct()
    return render(request, "ho_so/nhap_kho_ds.html", {"ds": ds, "ky": ky, "loc_dv": dv})


@yeu_cau_quyen(QH.TIEP_NHAN)
def nhap_kho_them(request):
    """?tu_dot=<đợt nộp lưu>: lập đợt nhập kho và đưa sẵn các hồ sơ đã tiếp nhận của đợt đó (chưa nhập kho)."""
    form = DotNhapKhoForm(request.POST or None, nguoi_nhan_hop_le=_nguoi_nhap_kho())
    tu_dot = request.GET.get("tu_dot", "")
    ds_tu_dot = list(HoSo.objects.filter(dot_nop_luu_id=int(tu_dot), trang_thai=TT.DA_NOP_LUU,
                                         dot_nhap_kho__isnull=True)) if tu_dot.isdigit() else []
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            dot = form.save(commit=False)
            dot.nguoi_ban_giao = request.user
            dot.save()
            if ds_tu_dot:
                dich_vu.them_vao_dot_nhap_kho(dot, ds_tu_dot)
        if ds_tu_dot:
            messages.success(request, f"Đã đưa {len(ds_tu_dot)} hồ sơ của đợt nộp lưu số {tu_dot} vào đợt nhập kho.")
        return redirect("nhap_kho_chi_tiet", pk=dot.pk)
    tieu_de = "Lập đợt bàn giao nhập kho" + (f" cho {len(ds_tu_dot)} hồ sơ của đợt nộp lưu số {tu_dot}"
                                              if ds_tu_dot else "")
    return render(request, "ho_so/form.html", {"form": form, "tieu_de": tieu_de})


@_yeu_cau_nhap_kho
def nhap_kho_chi_tiet(request, pk):
    dot = get_object_or_404(DotNhapKho.objects.select_related("nguoi_ban_giao", "nguoi_nhan"), pk=pk)
    dang_lap = dot.trang_thai == DotNhapKho.TrangThai.NHAP
    sua = dang_lap and co_quyen(request.user, QH.TIEP_NHAN)
    if request.method == "POST" and sua:
        try:
            if "them" in request.POST:
                ids = [int(i) for i in request.POST.getlist("ho_so") if i.isdigit()]
                dich_vu.them_vao_dot_nhap_kho(dot, list(HoSo.objects.filter(pk__in=ids)))
            elif "bo" in request.POST:
                dich_vu.bo_khoi_dot_nhap_kho(dot, get_object_or_404(HoSo, pk=request.POST["bo"]))
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        return redirect("nhap_kho_chi_tiet", pk=dot.pk)
    cho = HoSo.objects.filter(trang_thai=TT.DA_NOP_LUU, dot_nhap_kho__isnull=True).select_related(
        "don_vi", "phong").order_by("phong", "ho_so_so")[:500] if sua else []
    return render(request, "ho_so/nhap_kho_chi_tiet.html", {
        "dot": dot, "ds": dot.ho_so.select_related("don_vi", "phong", "hop", "vi_tri").order_by("phong", "ho_so_so"),
        "sua": sua, "cho": cho, "dang_lap": dang_lap,
        "ds_nguoi_nhan": _nguoi_nhap_kho().exclude(pk=dot.nguoi_nhan_id) if sua else [],
        "xac_nhan": dang_lap and dot.nguoi_nhan_id == request.user.pk and co_quyen(request.user, QH.NHAP_KHO),
        "form_ban_quet": BanQuetForm()})


@require_POST
def nhap_kho_doi_nguoi_nhan(request, pk):
    """Đợt còn đang lập: người có quyền tiếp nhận đổi người quản lý kho nhận (tránh đợt bị treo khi người nhận nghỉ)."""
    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    if not co_quyen(request.user, QH.TIEP_NHAN):
        return tu_choi(request, "Thiếu quyền tiếp nhận")
    dot = get_object_or_404(DotNhapKho, pk=pk)
    moi = _nguoi_nhap_kho().filter(pk=request.POST.get("nguoi_nhan") or 0).first()
    try:
        if moi is None:
            raise ValidationError("Chọn người có quyền nhập kho.")
        with transaction.atomic():
            dich_vu.doi_nguoi_nhan_nhap_kho(dot, request.user, moi)
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    else:
        messages.success(request, f"Đã đổi người nhận sang {moi.ho_ten or moi.username}.")
    return redirect("nhap_kho_chi_tiet", pk=dot.pk)


@yeu_cau_quyen(QH.NHAP_KHO)
def nhap_kho_xac_nhan(request, pk):
    dot = get_object_or_404(DotNhapKho, pk=pk)
    if dot.nguoi_nhan_id != request.user.pk:
        return tu_choi(request, "Chỉ người quản lý kho được ghi trong đợt mới xác nhận")
    ds = list(dot.ho_so.select_related("don_vi", "phong").order_by("phong", "ho_so_so"))
    ds_hop, ds_tang = noi_dat_cho_phep(request.user)
    if request.method == "POST":
        xep, loi = {}, []
        for h in ds:
            ma = request.POST.get(f"noi_{h.pk}", "")
            try:
                noi = dv_kho.tim_noi_dat(ma, ds_hop, ds_tang)
            except ValidationError as e:
                loi += e.messages
                continue
            if noi is not None:
                xep[h.pk] = noi
        try:
            if loi:
                raise ValidationError(sorted(set(loi))[:10])
            dich_vu.xac_nhan_nhap_kho(dot, request.user, xep)
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        else:
            messages.success(request, "Đã nhập kho. Nhãn M08 của các hộp/cặp/bìa đã cập nhật từ/đến hồ sơ số.")
            return redirect("nhap_kho_chi_tiet", pk=dot.pk)
    return render(request, "ho_so/nhap_kho_xac_nhan.html", {
        "dot": dot, "ds": ds, "ds_hop": ds_hop.select_related("vi_tri").order_by("ma"),
        "ds_tang": ds_tang.order_by("ma"), "chon": request.POST})


def noi_dat_cho_phep(nguoi_dung):
    """Hộp/cặp/bìa đang dùng và tầng kệ (vị trí cấp thấp nhất đang dùng) trong kho người dùng được nhập kho."""
    pham_vi = vi_tri_trong_pham_vi(nguoi_dung, QH.NHAP_KHO)
    ds_hop = Hop.objects.filter(con_su_dung=True, vi_tri__in=pham_vi)
    ds_tang = (ViTri.objects.filter(pk__in=pham_vi.values("pk"), con_su_dung=True).exclude(loai=ViTri.Loai.KHO)
               .exclude(vi_tri_con__con_su_dung=True).distinct())
    return ds_hop, ds_tang


@require_POST
def ho_so_doi_noi_dat(request, pk):
    """Bỏ hồ sơ vào hộp/cặp/bìa khác hoặc để rời trên tầng kệ khác, trong cùng kho; ghi lý do và nhật ký."""
    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    if not co_quyen(request.user, QH.NHAP_KHO):
        return tu_choi(request, "Thiếu quyền nhập kho")
    hs = get_object_or_404(HoSo.objects.select_related("hop__vi_tri", "vi_tri"), pk=pk)
    ds_hop, ds_tang = noi_dat_cho_phep(request.user)
    hien_tai = hs.vi_tri_thuc
    if hien_tai is None or not vi_tri_trong_pham_vi(request.user, QH.NHAP_KHO).filter(pk=hien_tai.pk).exists():
        return tu_choi(request, "Hồ sơ không nằm trong kho bạn quản lý")
    try:
        noi = dv_kho.tim_noi_dat(request.POST.get("noi_den", ""), ds_hop, ds_tang)
        if noi is None:
            raise ValidationError("Nhập số hộp/cặp/bìa hoặc mã tầng kệ cần chuyển đến.")
        dv_kho.doi_noi_dat(hs, noi, request.POST.get("ly_do", ""), request.user)
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    else:
        messages.success(request, "Đã đổi nơi đặt hồ sơ.")
    return redirect("ho_so_chi_tiet", pk=hs.pk)


@require_POST
@_yeu_cau_nhap_kho
def nhap_kho_ban_quet(request, pk):
    dot = get_object_or_404(DotNhapKho, pk=pk)
    form = BanQuetForm(request.POST, request.FILES)
    if form.is_valid():
        dot.ban_quet = form.cleaned_data["ban_quet"]
        dot.save()
        messages.success(request, "Đã lưu bản quét.")
    else:
        messages.error(request, " ".join(e for v in form.errors.values() for e in v))
    return redirect("nhap_kho_chi_tiet", pk=dot.pk)


@_yeu_cau_nhap_kho
def nhap_kho_ban_quet_xem(request, pk):
    dot = get_object_or_404(DotNhapKho, pk=pk)
    if not dot.ban_quet:
        raise Http404
    return FileResponse(dot.ban_quet.open("rb"), content_type="application/pdf", filename=f"nhap_kho_{dot.pk}.pdf")


@_yeu_cau_nhap_kho
def nhap_kho_in(request, pk, mau):
    dot = get_object_or_404(DotNhapKho.objects.select_related("nguoi_ban_giao", "nguoi_nhan"), pk=pk)
    if mau not in ("m06", "m07"):
        raise Http404
    ds = list(dot.ho_so.select_related("phong").order_by("phong", "ho_so_so"))
    ds_dv = {h.don_vi for h in dot.ho_so.select_related("don_vi")}
    don_vi = sorted(d.ten for d in ds_dv)
    ten_tren_mau = sorted({d.ten_tren_mau for d in ds_dv})
    return render(request, f"ho_so/in_{mau}.html", {"dot": dot, "ds": ds, "tk": _thong_ke(ds), "don_vi": don_vi,
                                                     "ten_tren_mau": ", ".join(ten_tren_mau)})


@_yeu_cau_nhap_kho
def so_m10(request):
    ds = DotNhapKho.objects.filter(trang_thai=DotNhapKho.TrangThai.DA_NHAP_KHO).select_related(
        "nguoi_ban_giao").annotate(so_ho_so=Count("ho_so")).order_by("thoi_diem_nhap_kho", "id")
    dong = [(i, d, sorted({h.don_vi.ten for h in d.ho_so.select_related("don_vi")})) for i, d in enumerate(ds, 1)]
    return render(request, "ho_so/so_m10.html", {"dong": dong})


# ---------------- Sổ quản lý hồ sơ cũ ----------------

def _thu_muc_tam():
    from pathlib import Path

    from django.conf import settings

    p = Path(settings.MEDIA_ROOT) / "nhap_tam"
    p.mkdir(parents=True, exist_ok=True)
    return p


@yeu_cau_quyen(QH.DU_LIEU_CU)
def du_lieu_cu(request):
    """Bước 1: tải sổ Excel. Bước 2: xem trước, chọn trang tính và đơn vị. Bước 3: nhập."""
    import hashlib
    import uuid

    from apps.danh_muc.models import BangDanhMuc, LoaiHoSo

    from .so_cu import doc_so_cu

    phien = request.session.get("so_cu")
    if request.method == "POST" and "tep" in request.FILES:
        form = NhapTepHoSoForm(request.POST, request.FILES)
        if form.is_valid():
            tep = form.cleaned_data["tep"]
            if not tep.name.lower().endswith(".xlsx"):
                messages.error(request, "Sổ cũ phải là tệp .xlsx.")
                return redirect("du_lieu_cu")
            noi_dung = tep.read()
            sha = hashlib.sha256(noi_dung).hexdigest()
            if dich_vu.da_nhap_tep(sha):
                messages.error(request, "Tệp này đã được nhập trước đây (trùng nội dung).")
                return redirect("du_lieu_cu")
            duong_dan = _thu_muc_tam() / f"{uuid.uuid4().hex}.xlsx"
            duong_dan.write_bytes(noi_dung)
            if phien:
                (_thu_muc_tam() / phien["tep_tam"]).unlink(missing_ok=True)
            request.session["so_cu"] = {"tep_tam": duong_dan.name, "ten": tep.name[:150], "sha": sha}
            return redirect("du_lieu_cu")
    if request.GET.get("huy") and phien:
        (_thu_muc_tam() / phien["tep_tam"]).unlink(missing_ok=True)
        del request.session["so_cu"]
        return redirect("du_lieu_cu")
    if not phien or not (_thu_muc_tam() / phien["tep_tam"]).exists():
        request.session.pop("so_cu", None)
        return render(request, "ho_so/so_cu.html", {"form": NhapTepHoSoForm()})

    duong_dan = _thu_muc_tam() / phien["tep_tam"]
    try:
        trang = doc_so_cu(duong_dan)
    except ValidationError as e:
        duong_dan.unlink(missing_ok=True)
        request.session.pop("so_cu", None)
        messages.error(request, " ".join(e.messages))
        return redirect("du_lieu_cu")
    tom_tat = dich_vu.tom_tat_so_cu(trang)
    ds_muc = list(LoaiHoSo.objects.filter(bang__trang_thai=BangDanhMuc.TrangThai.HIEU_LUC).order_by("stt"))
    muc_theo_id = {str(m.pk): m for m in ds_muc}
    muc_chon = {t: request.POST.get(f"muc_{t}", "") for t in trang} if request.method == "POST" else {}
    ds_don_vi = list(DonVi.objects.filter(con_hieu_luc=True).order_by("ma"))
    theo_id = {str(d.pk): d for d in ds_don_vi}
    dong_dv = [(i, ten, so, request.POST.get(f"dv_{i}") if request.method == "POST"
                else str(getattr(dich_vu.goi_y_don_vi(ten), "pk", "")))
               for i, (ten, so) in enumerate(tom_tat["don_vi"])]
    if request.method == "POST" and "nhap" in request.POST:
        chon_trang = [t for t in trang if request.POST.get(f"trang_{t}")]
        anh_xa, thieu = {}, []
        for i, ten, _, chon in dong_dv:
            if chon == "bo_qua":
                anh_xa[ten] = None
            elif chon in theo_id:
                anh_xa[ten] = theo_id[chon]
            else:
                thieu.append(ten)
        if not chon_trang:
            messages.error(request, "Chọn ít nhất một trang tính.")
        elif thieu:
            messages.error(request, "Chọn đơn vị (hoặc 'Bỏ qua') cho: " + ", ".join(thieu))
        else:
            try:
                n, ra_soat, bo_qua = dich_vu.nhap_so_cu(trang, chon_trang=chon_trang, anh_xa=anh_xa,
                                                        nguoi_dung=request.user, ten_tep=phien["ten"],
                                                        sha256=phien["sha"],
                                                        muc_trang={t: muc_theo_id[muc_chon[t]]
                                                                   for t in chon_trang if muc_chon.get(t) in muc_theo_id})
            except ValidationError as e:
                messages.error(request, " ".join(e.messages))
            else:
                duong_dan.unlink(missing_ok=True)
                request.session.pop("so_cu", None)
                messages.success(request, f"Đã nhập {n} hồ sơ từ sổ cũ; {ra_soat} hồ sơ cần rà soát"
                                          + (f"; bỏ qua {bo_qua} dòng theo lựa chọn." if bo_qua else "."))
                return redirect(f"{reverse('ho_so_ds')}?ra_soat=1" if ra_soat else "ho_so_ds")
    return render(request, "ho_so/so_cu_xem_truoc.html", {
        "phien": phien, "tt": tom_tat, "dong_dv": dong_dv, "ds_don_vi": ds_don_vi,
        "ds_muc": ds_muc, "dong_muc": [(t["ten"], muc_chon.get(t["ten"], "")) for t in tom_tat["trang"]],
        "chon_trang": {t for t in trang if request.POST.get(f"trang_{t}")} if request.method == "POST" else set(trang)})


def dot_tep_mau(request):
    """Tệp mẫu danh sách hồ sơ (M04) để nhập vào đợt nộp lưu."""
    from .tep_mau import DAU_VI_DU, tao_tep, tra_ve

    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    noi_dung = tao_tep(
        ten_trang="Ho so",
        tieu_de=["Mã loại", "Tiêu đề", "Thời gian bắt đầu", "Thời gian kết thúc", "Số tờ", "Hình thức", "Tập số",
                 "Tổng số tập", "Ghi chú"],
        vi_du=[["1203", f"{DAU_VI_DU} Chứng từ kế toán ngày 02/01/2024", "02/01/2024", "02/01/2024", 150, "Giấy",
                "", "", ""],
               ["1203", f"{DAU_VI_DU} Chứng từ kế toán ngày 03/01/2024", "03/01/2024", "03/01/2024", 320, "Giấy",
                1, 2, "Tập 1/2"]],
        huong_dan=[
            ("Mã loại", "Có", "Số, ký hiệu loại hồ sơ trong danh mục ĐANG HIỆU LỰC (trang Danh mục). Thời hạn bảo "
                              "quản lấy theo danh mục, không ghi trong tệp."),
            ("Tiêu đề", "Có", "Tiêu đề hồ sơ/đơn vị bảo quản."),
            ("Thời gian bắt đầu / kết thúc", "Có", "dd/mm/yyyy (hoặc mm/yyyy, yyyy)."),
            ("Số tờ", "Có", "Số nguyên dương (số tờ, số trang)."),
            ("Hình thức", "Không", "Giấy hoặc Điện tử. Để trống = Giấy."),
            ("Tập số / Tổng số tập", "Không", "Hồ sơ nhiều tập: tập số mấy trên tổng số tập."),
            ("Ghi chú", "Không", ""),
        ],
        do_rong=[10, 55, 16, 16, 8, 10, 8, 10, 24],
        cot_chu=[0, 2, 3],
        ghi_chu_cuoi="Không ghi mã hồ sơ (ký hiệu thông tin): cán bộ lưu trữ ghi khi tiếp nhận.",
    )
    return tra_ve(noi_dung, "mau_danh_sach_ho_so_nop_luu_M04.xlsx")


def so_cu_tep_mau(request):
    """Tệp mẫu sổ quản lý hồ sơ cũ: đúng các tiêu đề cột mà chức năng Nhập sổ cũ nhận ra."""
    from .tep_mau import DAU_VI_DU, tao_tep, tra_ve

    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    if not co_quyen(request.user, QH.DU_LIEU_CU):
        return tu_choi(request, "Thiếu quyền nhập dữ liệu cũ")
    noi_dung = tao_tep(
        ten_trang="So cu",
        tieu_de=["STT", "Ngày tháng nhập", "Tài liệu của đơn vị", "Hộp/cặp số", "Hồ sơ số/đơn vị bảo quản",
                 "Tiêu đề hồ sơ/đơn vị bảo quản", "Thời gian", "Thời hạn bảo quản", "Ngày công việc kết thúc",
                 "Số tờ", "Giá số", "Ghi chú"],
        vi_du=[[1, "15/03/2016", "Phòng Kế toán và ngân quỹ", "12", "3",
                f"{DAU_VI_DU} Chứng từ kế toán tháng 01/2015", "01/01/2015 - 31/01/2015", "20 năm", "31/01/2015",
                210, "VH-D01-K01-T01", ""],
               [2, "15/03/2016", "Phòng Tổng hợp", "13", "1", f"{DAU_VI_DU} Hồ sơ hội nghị ví dụ năm 2015", "2015",
                "Vĩnh viễn", "", 45, "", ""]],
        huong_dan=[
            ("STT", "Không", "Số thứ tự trong sổ."),
            ("Ngày tháng nhập", "Không", "Ngày hồ sơ nhập kho (dd/mm/yyyy)."),
            ("Tài liệu của đơn vị", "Nên có", "Tên đơn vị như ghi trong sổ; bước xem trước sẽ chọn đơn vị trong hệ "
                                              "thống cho từng tên."),
            ("Hộp/cặp số, Hồ sơ số, Giá số", "Không", "Giữ nguyên văn để đối chiếu (không dùng làm số trong phông)."),
            ("Tiêu đề hồ sơ/đơn vị bảo quản", "Có", "Dòng không có tiêu đề bị bỏ qua."),
            ("Thời gian", "Nên có", "'dd/mm/yyyy - dd/mm/yyyy', 'mm/yyyy' hoặc năm. Sổ thật có thể dùng tên cột "
                                    "'Ngày tháng BĐ - KT'."),
            ("Thời hạn bảo quản", "Nên có", "'Vĩnh viễn' hoặc 'N năm'. Trống hoặc không đọc được thì hồ sơ gắn "
                                            "'cần rà soát' (hệ thống không tự đoán)."),
            ("Ngày công việc kết thúc", "Không", "Nếu có thì dùng làm năm kết thúc để tính thời hạn."),
            ("Số tờ", "Nên có", "Số nguyên."),
            ("Ghi chú", "Không", ""),
        ],
        do_rong=[6, 14, 26, 10, 12, 50, 26, 14, 14, 8, 16, 20],
        cot_chu=[1, 3, 4, 6, 8],
        ghi_chu_cuoi="Mỗi trang tính là một sổ hoặc một phần sổ; có thể có nhiều trang tính. Hồ sơ nhập vào trạng "
                     "thái 'Đã nộp lưu, chưa vào kho'.",
    )
    return tra_ve(noi_dung, "mau_so_quan_ly_ho_so_cu.xlsx")


def _duoc_nhap_excel(user):
    return co_quyen(user, QH.DU_LIEU_CU) and co_quyen(user, QH.NHAP_KHO)


def nhap_kho_tep_mau(request):
    from django.http import HttpResponse

    from .nhap_excel import tep_mau

    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    if not _duoc_nhap_excel(request.user):
        return tu_choi(request, "Thiếu quyền nhập hồ sơ vào kho từ tệp")
    r = HttpResponse(tep_mau(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    r["Content-Disposition"] = 'attachment; filename="mau_nhap_ho_so_vao_kho.xlsx"'
    return r


def nhap_kho_tu_tep(request):
    """Nhập nhanh hồ sơ đang nằm sẵn trên kệ từ tệp Excel: tải tệp, xem trước, bấm Nhập (tất cả hoặc không)."""
    import hashlib
    import uuid

    from . import nhap_excel

    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    if not _duoc_nhap_excel(request.user):
        return tu_choi(request, "Thiếu quyền nhập hồ sơ vào kho từ tệp (cần quyền nhập dữ liệu cũ và nhập kho)")
    khoa = "nhap_kho_excel"
    phien = request.session.get(khoa)
    if request.method == "POST" and "tep" in request.FILES:
        form = NhapTepHoSoForm(request.POST, request.FILES)
        if form.is_valid():
            tep = form.cleaned_data["tep"]
            if not tep.name.lower().endswith(".xlsx"):
                messages.error(request, "Chỉ nhận tệp Excel .xlsx.")
                return redirect("nhap_kho_tu_tep")
            noi_dung = tep.read()
            sha = hashlib.sha256(noi_dung).hexdigest()
            if dich_vu.da_nhap_tep(sha):
                messages.error(request, "Tệp này đã được nhập trước đây (trùng nội dung).")
                return redirect("nhap_kho_tu_tep")
            duong_dan = _thu_muc_tam() / f"{uuid.uuid4().hex}.xlsx"
            duong_dan.write_bytes(noi_dung)
            if phien:
                (_thu_muc_tam() / phien["tep_tam"]).unlink(missing_ok=True)
            request.session[khoa] = {"tep_tam": duong_dan.name, "ten": tep.name[:150], "sha": sha}
            return redirect("nhap_kho_tu_tep")
    if request.GET.get("huy") and phien:
        (_thu_muc_tam() / phien["tep_tam"]).unlink(missing_ok=True)
        del request.session[khoa]
        return redirect("nhap_kho_tu_tep")
    if not phien or not (_thu_muc_tam() / phien["tep_tam"]).exists():
        request.session.pop(khoa, None)
        return render(request, "ho_so/nhap_kho_tu_tep.html", {"form": NhapTepHoSoForm()})

    duong_dan = _thu_muc_tam() / phien["tep_tam"]
    try:
        ds = nhap_excel.doc_tep(duong_dan)
    except ValidationError as e:
        duong_dan.unlink(missing_ok=True)
        request.session.pop(khoa, None)
        messages.error(request, " ".join(e.messages))
        return redirect("nhap_kho_tu_tep")
    ds_hop, ds_tang = noi_dat_cho_phep(request.user)
    if request.method == "POST" and "nhap" in request.POST:
        try:
            n, ra_soat = nhap_excel.nhap(ds, ds_hop=ds_hop, ds_tang=ds_tang, nguoi_dung=request.user,
                                         ten_tep=phien["ten"], sha256=phien["sha"])
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        else:
            duong_dan.unlink(missing_ok=True)
            request.session.pop(khoa, None)
            messages.success(request, f"Đã nhập {n} hồ sơ vào kho; {ra_soat} hồ sơ cần rà soát.")
            return redirect(f"{reverse('ho_so_ds')}?ra_soat=1" if ra_soat else "ho_so_ds")
    ket_qua, loi = nhap_excel.kiem_tra(ds, ds_hop=ds_hop, ds_tang=ds_tang)
    return render(request, "ho_so/nhap_kho_tu_tep_xem.html", {
        "phien": phien, "ket_qua": ket_qua, "loi": loi, "so_dong": len(ds),
        "so_ra_soat": sum(bool(k["ra_soat"]) for k in ket_qua)})


# ---------------- Nhập mục lục văn bản (M02) từ Excel ----------------

def muc_luc_tep_mau(request):
    from .muc_luc_excel import tep_mau
    from .tep_mau import tra_ve

    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    return tra_ve(tep_mau(), "mau_nhap_muc_luc_M02.xlsx")


def muc_luc_nhap_excel(request, pk=None):
    """Nhập mục lục (M02) từ Excel: tải tệp, xem trước, báo lỗi từng dòng, bấm Nhập (tất cả hoặc không).

    pk: nhập cho một hồ sơ (từ trang hồ sơ); không có pk: mỗi dòng ghi Mã hồ sơ, một tệp nhiều hồ sơ.
    """
    import hashlib
    import uuid

    from . import muc_luc_excel as ml

    if not request.user.is_authenticated:
        return redirect("dang_nhap")
    hs = None
    if pk is not None:
        hs = get_object_or_404(ho_so_trong_pham_vi(request.user).select_related("don_vi", "dot_nop_luu"), pk=pk)
        if (ly_do := ml.ly_do_khong_them(request.user, hs)) is not None:
            return tu_choi(request, f"Không bổ sung mục lục được: {ly_do}")
        trang = reverse("ho_so_muc_luc_excel", args=[hs.pk])
    else:
        if not ml.duoc_vao_trang(request.user):
            return tu_choi(request, "Thiếu quyền nhập mục lục (cần quyền lập hồ sơ hoặc quyền của lưu trữ)")
        trang = reverse("muc_luc_nhap_excel")
    khoa = "muc_luc_excel"
    phien = request.session.get(khoa)
    if phien and phien.get("ho_so") != (hs.pk if hs else None):  # phiên của trang khác: bỏ
        (_thu_muc_tam() / phien["tep_tam"]).unlink(missing_ok=True)
        request.session.pop(khoa, None)
        phien = None
    if request.method == "POST" and "tep" in request.FILES:
        form = NhapTepHoSoForm(request.POST, request.FILES)
        if form.is_valid():
            tep = form.cleaned_data["tep"]
            if not tep.name.lower().endswith(".xlsx"):
                messages.error(request, "Chỉ nhận tệp Excel .xlsx.")
                return redirect(trang)
            noi_dung = tep.read()
            sha = hashlib.sha256(noi_dung).hexdigest()
            if dich_vu.da_nhap_tep(sha):
                messages.error(request, "Tệp này đã được nhập trước đây (trùng nội dung).")
                return redirect(trang)
            duong_dan = _thu_muc_tam() / f"{uuid.uuid4().hex}.xlsx"
            duong_dan.write_bytes(noi_dung)
            if phien:
                (_thu_muc_tam() / phien["tep_tam"]).unlink(missing_ok=True)
            request.session[khoa] = {"tep_tam": duong_dan.name, "ten": tep.name[:150], "sha": sha,
                                     "ho_so": hs.pk if hs else None}
            return redirect(trang)
    if request.GET.get("huy") and phien:
        (_thu_muc_tam() / phien["tep_tam"]).unlink(missing_ok=True)
        del request.session[khoa]
        return redirect(trang)
    if not phien or not (_thu_muc_tam() / phien["tep_tam"]).exists():
        request.session.pop(khoa, None)
        form = NhapTepHoSoForm()
        form.fields["tep"].label = "Tệp mục lục (.xlsx)"
        return render(request, "ho_so/muc_luc_excel.html", {"form": form, "hs": hs})

    duong_dan = _thu_muc_tam() / phien["tep_tam"]
    try:
        ten_trang, ds = ml.doc_tep(duong_dan)
    except ValidationError as e:
        duong_dan.unlink(missing_ok=True)
        request.session.pop(khoa, None)
        messages.error(request, " ".join(e.messages))
        return redirect(trang)
    if request.method == "POST" and "nhap" in request.POST:
        try:
            n, so_hs = ml.nhap(ds, user=request.user, ten_tep=phien["ten"], sha256=phien["sha"], ho_so=hs)
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        else:
            duong_dan.unlink(missing_ok=True)
            request.session.pop(khoa, None)
            messages.success(request, f"Đã nhập {n} văn bản vào mục lục của {so_hs} hồ sơ.")
            if hs:
                return redirect(reverse("ho_so_lap", args=[hs.pk]) if hs.trang_thai == TT.NHAP
                                else reverse("ho_so_chi_tiet", args=[hs.pk]) + "#muc-luc")
            return redirect(trang)
    ket_qua, loi = ml.kiem_tra(ds, user=request.user, ho_so=hs)
    return render(request, "ho_so/muc_luc_excel_xem.html", {
        "phien": phien, "hs": hs, "ten_trang": ten_trang, "ket_qua": ket_qua, "loi": loi, "so_dong": len(ds),
        "so_ho_so": len({k["hs"].pk for k in ket_qua}), "so_canh_bao": sum(bool(k["canh_bao"]) for k in ket_qua)})


# ---------------- Sửa thời hạn bảo quản (từng hồ sơ / theo lô) ----------------

def _yeu_cau_sua_thoi_han(view):
    def _v(request, *a, **kw):
        from django.contrib.auth.views import redirect_to_login

        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not co_quyen(request.user, QH.TIEP_NHAN):
            return tu_choi(request, "Thiếu quyền sửa thời hạn bảo quản")
        return view(request, *a, **kw)

    _v.__name__ = view.__name__
    return _v


@_yeu_cau_sua_thoi_han
def ho_so_sua_thoi_han(request, pk):
    from .forms import ThoiHanForm

    hs = get_object_or_404(ho_so_trong_pham_vi(request.user).select_related("loai_ho_so"), pk=pk)
    if (ly_do := thoi_han.ly_do_khong_sua(hs)) is not None:
        messages.error(request, f"Không sửa được thời hạn. {ly_do}")
        return redirect("ho_so_chi_tiet", pk=hs.pk)
    initial = {"can_cu": hs.thoi_han_can_cu}
    # "Sửa" từ ô đề xuất: điền sẵn đề xuất để người dùng chỉnh rồi lưu.
    goi_y = next((d for d in de_xuat_thoi_han.de_xuat(hs) if d["ma"] == request.GET.get("de_xuat")), None)
    if goi_y:
        initial = {"cach": "NHAP_TAY", "thoi_han": goi_y["loai"], "so_nam": goi_y["so_nam"], "can_cu": goi_y["can_cu"]}
    form = ThoiHanForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            so = thoi_han.ap_dung([hs.pk], nguoi_dung=request.user, **form.gia_tri())
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        else:
            messages.success(request, "Đã sửa thời hạn bảo quản." if so else "Thời hạn không thay đổi.")
            return redirect("ho_so_chi_tiet", pk=hs.pk)
    return render(request, "ho_so/thoi_han.html", {"form": form, "hs": hs})


@require_POST
@_yeu_cau_sua_thoi_han
def ho_so_nhap_de_xuat_thoi_han(request, pk):
    """Bấm "Nhập" trên đề xuất thời hạn: tính lại đề xuất phía máy chủ, ghi mục được chọn qua thoi_han.ap_dung."""
    hs = get_object_or_404(ho_so_trong_pham_vi(request.user), pk=pk)
    if (ly_do := thoi_han.ly_do_khong_sua(hs)) is not None:
        messages.error(request, f"Không sửa được thời hạn. {ly_do}")
        return redirect("ho_so_chi_tiet", pk=hs.pk)
    goi_y = next((d for d in de_xuat_thoi_han.de_xuat(hs) if d["ma"] == request.POST.get("ma")), None)
    if goi_y is None:
        messages.error(request, "Đề xuất không còn phù hợp (hồ sơ đã có thời hạn hoặc tên đã đổi). Tải lại trang.")
        return redirect("ho_so_chi_tiet", pk=hs.pk)
    if goi_y.get("the"):
        # Hồ sơ phát hành thẻ: tính theo năm thẻ chấm dứt sử dụng do người dùng ghi.
        from django.conf import settings

        nam = request.POST.get("nam_cham_dut", "").strip()
        so_nam = de_xuat_thoi_han.the_so_nam(hs, int(nam)) if nam.isdigit() else None
        if so_nam is None or int(nam) < hs.nam_ket_thuc or not (
                settings.THOI_HAN_NAM_TOI_THIEU <= so_nam <= settings.THOI_HAN_NAM_TOI_DA):
            messages.error(request, f"Năm thẻ chấm dứt sử dụng không hợp lệ (phải từ {hs.nam_ket_thuc} trở đi).")
            return redirect("ho_so_chi_tiet", pk=hs.pk)
        goi_y = dict(goi_y, so_nam=so_nam, hien_thi=f"{so_nam} năm", can_cu=de_xuat_thoi_han.can_cu_the(hs, int(nam)))
    try:
        thoi_han.ap_dung([hs.pk], loai=goi_y["loai"], so_nam=goi_y["so_nam"], can_cu=goi_y["can_cu"],
                         chi_bo_ra_soat_thoi_han=True, nguoi_dung=request.user,
                         mo_ta_lo="nhập theo đề xuất của hệ thống")
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    else:
        messages.success(request, f"Đã nhập thời hạn {goi_y['hien_thi']} ({goi_y['can_cu'][:80]}).")
    return redirect("ho_so_chi_tiet", pk=hs.pk)


def _ho_so_cua_lo(request, du_lieu):
    """Tập hồ sơ được chọn: danh sách id, hoặc mọi hồ sơ khớp bộ lọc (tham số 'loc' dạng query string)."""
    from django.http import QueryDict

    base = ho_so_trong_pham_vi(request.user)
    if du_lieu.get("tat_ca") == "1":
        loc = QueryDict(du_lieu.get("loc", ""))
        qs, _ = loc_ho_so(base, loc, _pham_vi_xem(request.user))
        return qs, loc.urlencode()
    ids = [int(i) for i in du_lieu.getlist("id") if i.isdigit()][:thoi_han.TOI_DA_MOT_LO + 1]
    return base.filter(pk__in=ids), ""


@_yeu_cau_sua_thoi_han
def ho_so_thoi_han_lo(request):
    """Bước 1 (GET từ danh sách): chọn thời hạn. Bước 2 (POST xem_truoc): xem trước. Bước 3 (POST ap_dung): ghi."""
    from collections import Counter

    from .forms import ThoiHanForm

    du_lieu = request.POST if request.method == "POST" else request.GET
    qs, loc = _ho_so_cua_lo(request, du_lieu)
    duoc, khong = thoi_han.tach_sua_duoc(qs)
    so_duoc, so_khong = duoc.count(), khong.count()
    ve = du_lieu.get("ve", "")
    if not url_has_allowed_host_and_scheme(ve, allowed_hosts={request.get_host()}) or not ve.startswith("/"):
        ve = ""
    ctx = {"ve": ve, "tat_ca": du_lieu.get("tat_ca") == "1", "loc": loc,
           "ds_id": [] if du_lieu.get("tat_ca") == "1" else list(qs.values_list("pk", flat=True)),
           "so_duoc": so_duoc, "so_khong": so_khong, "toi_da": thoi_han.TOI_DA_MOT_LO,
           "khong_mau": khong.select_related("don_vi")[:20],
           "quay_lai": ve or reverse("ho_so_ds") + (f"?{loc}" if loc else "")}
    # Lần vào đầu từ trang khác (POST chỉ mang danh sách id) chưa có dữ liệu form: không báo lỗi trường trống.
    form = ThoiHanForm(request.POST if {"xem_truoc", "ap_dung"} & set(request.POST) else None)
    if request.method == "POST" and form.is_bound and form.is_valid() and so_duoc:
        if "ap_dung" in request.POST:
            if str(so_duoc) != request.POST.get("so_xac_nhan"):
                messages.error(request, f"Số hồ sơ đã thay đổi từ lúc xem trước (nay còn {so_duoc}). Xem trước lại.")
            else:
                try:
                    so = thoi_han.ap_dung(list(duoc.values_list("pk", flat=True)), nguoi_dung=request.user,
                                          mo_ta_lo=f"sửa theo lô {so_duoc} hồ sơ", **form.gia_tri())
                except ValidationError as e:
                    messages.error(request, " ".join(e.messages))
                else:
                    messages.success(request, f"Đã sửa thời hạn {so} hồ sơ"
                                     + (f"; {so_duoc - so} hồ sơ đã đúng thời hạn này." if so < so_duoc else "."))
                    return redirect(ctx["quay_lai"])
        ctx["xem_truoc"] = {
            "moi": form.hien_thi_moi(),
            "nhom_cu": Counter(duoc.values_list("thoi_han_hien_thi", flat=True)).most_common(),
            "mau": duoc.select_related("don_vi").order_by("nam_ket_thuc", "id")[:100]}
    elif request.method == "POST" and form.is_bound and not so_duoc:
        messages.error(request, "Không có hồ sơ nào sửa được thời hạn trong lựa chọn này.")
    ctx["form"] = form
    return render(request, "ho_so/thoi_han_lo.html", ctx)


# ---------------- Đề xuất xóa hồ sơ đã duyệt hoặc đã vào kho ----------------

def _yeu_cau_xoa(view):
    def _v(request, *a, **kw):
        from django.contrib.auth.views import redirect_to_login

        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not (co_quyen(request.user, QH.DE_XUAT_XOA) or co_quyen(request.user, QH.DUYET_XOA)):
            return tu_choi(request, "Thiếu quyền đề xuất hoặc duyệt xóa hồ sơ")
        return view(request, *a, **kw)

    _v.__name__ = view.__name__
    return _v


@_yeu_cau_xoa
def de_xuat_xoa_ds(request):
    from .models import DeXuatXoa

    pv = ho_so_trong_pham_vi(request.user).values("pk")
    qs = DeXuatXoa.objects.filter(ho_so__in=pv).select_related("ho_so", "nguoi_de_xuat", "nguoi_duyet")
    return render(request, "ho_so/de_xuat_xoa_ds.html", {
        "cho": qs.filter(trang_thai=DeXuatXoa.TrangThai.CHO_DUYET),
        "da_xu_ly": qs.exclude(trang_thai=DeXuatXoa.TrangThai.CHO_DUYET)[:50],
        "duyet_duoc": co_quyen(request.user, QH.DUYET_XOA)})


@require_POST
@yeu_cau_quyen(QH.DE_XUAT_XOA)
def ho_so_de_xuat_xoa(request, pk):
    hs = get_object_or_404(ho_so_trong_pham_vi(request.user), pk=pk)
    try:
        dich_vu.de_xuat_xoa(hs, request.user, request.POST.get("ly_do", ""))
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    else:
        messages.success(request, "Đã gửi đề xuất xóa. Hồ sơ vẫn giữ nguyên cho đến khi Lãnh đạo lưu trữ duyệt.")
    return redirect("ho_so_chi_tiet", pk=hs.pk)


@require_POST
@_yeu_cau_xoa
def de_xuat_xoa_xu_ly(request, pk):
    from .models import DeXuatXoa

    dx = get_object_or_404(DeXuatXoa.objects.filter(ho_so__in=ho_so_trong_pham_vi(request.user).values("pk")), pk=pk)
    hanh_dong = request.POST.get("hanh_dong", "")
    try:
        dich_vu.xu_ly_de_xuat_xoa(dx, request.user, hanh_dong, request.POST.get("ly_do", ""))
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    else:
        messages.success(request, {"duyet": "Đã duyệt: hồ sơ đã được xóa khỏi danh sách (nhật ký vẫn giữ).",
                                   "tu_choi": "Đã ghi nhận không duyệt, hồ sơ giữ nguyên.",
                                   "rut": "Đã rút lại đề xuất."}[hanh_dong])
    return redirect(request.POST.get("ve") if (request.POST.get("ve") or "").startswith("/") and not
                    (request.POST.get("ve") or "").startswith("//") else "de_xuat_xoa_ds")
