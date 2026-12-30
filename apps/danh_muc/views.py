import csv

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.tai_khoan.phan_quyen import co_quyen, yeu_cau_quyen

from . import dich_vu, sua_doi
from .forms import BangDanhMucForm, LoaiHoSoForm, NhapTepForm, NhomForm, SuaDoiForm
from .models import BangDanhMuc, LoaiHoSo, NhomHoSo


class QDM:
    XEM = "danh_muc.xem"
    QUAN_LY = "danh_muc.quan_ly"
    GHI_NHAN = "danh_muc.ghi_nhan_ban_hanh"
    TU_GHI_NHAN = "danh_muc.tu_ghi_nhan"  # được ghi nhận cả bản do chính mình nhập


@yeu_cau_quyen(QDM.XEM)
def bang_ds(request):
    bang = BangDanhMuc.objects.annotate(so_dong=Count("loai_ho_so")).select_related("thay_the")
    return render(request, "danh_muc/bang_ds.html", {"ds": bang})


@yeu_cau_quyen(QDM.XEM)
def bang_chi_tiet(request, pk):
    bang = get_object_or_404(BangDanhMuc.objects.select_related("thay_the", "nguoi_ghi_nhan", "nguoi_nhap_cuoi"), pk=pk)
    qs = bang.loai_ho_so.select_related("nhom")
    tu_khoa = request.GET.get("q", "").strip()
    if tu_khoa:
        qs = qs.filter(Q(ma__icontains=tu_khoa) | Q(ten__icontains=tu_khoa))
    loc = request.GET.get("thoi_han", "")
    if loc in LoaiHoSo.LoaiThoiHan.values:
        qs = qs.filter(loai_thoi_han=loc)
    return render(request, "danh_muc/bang_chi_tiet.html", {
        "bang": bang, "ds": qs, "tu_khoa": tu_khoa, "loc": loc, "loai_thoi_han": LoaiHoSo.LoaiThoiHan.choices,
        "co_quyen_sua": co_quyen(request.user, QDM.QUAN_LY) and bang.sua_duoc,
        "co_quyen_sua_doi": co_quyen(request.user, QDM.QUAN_LY) and bang.trang_thai == bang.TrangThai.HIEU_LUC,
        "tu_ghi_nhan": dich_vu.la_nguoi_nhap(bang, request.user),
        "duoc_tu_ghi_nhan": co_quyen(request.user, QDM.TU_GHI_NHAN),
        "dau_van": dich_vu.dau_van(bang) if bang.sua_duoc else "",
        "so_sanh": sua_doi.so_sanh(bang), "chua_den_ngay": bang.hieu_luc_tu > timezone.localdate(),
        "co_quyen_ghi_nhan": co_quyen(request.user, QDM.GHI_NHAN) and bang.sua_duoc,
        "thong_ke": bang.loai_ho_so.values("loai_thoi_han").annotate(n=Count("id")).order_by("-loai_thoi_han"),
    })


@yeu_cau_quyen(QDM.QUAN_LY)
def bang_them(request):
    form = BangDanhMucForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        bang = form.save(commit=False)
        bang.nguoi_tao = request.user
        bang.save()
        messages.success(request, "Đã tạo bản nháp. Bước tiếp theo: nhập tệp danh mục.")
        return redirect("danh_muc_nhap_tep", pk=bang.pk)
    return render(request, "danh_muc/bang_form.html", {"form": form, "tieu_de": "Thêm danh mục (theo quyết định)"})


@yeu_cau_quyen(QDM.QUAN_LY)
def bang_sua(request, pk):
    bang = get_object_or_404(BangDanhMuc, pk=pk)
    if not bang.sua_duoc:
        messages.error(request, "Danh mục đã ban hành, không sửa được.")
        return redirect("danh_muc_chi_tiet", pk=pk)
    form = BangDanhMucForm(request.POST or None, request.FILES or None, instance=bang)
    if request.method == "POST" and form.is_valid():
        bang = form.save(commit=False)
        with transaction.atomic():
            BangDanhMuc.objects.select_for_update().get(pk=pk)
            bang.save(update_fields=list(form.fields))
            dich_vu.ghi_nguoi_sua(bang, request.user)
        messages.success(request, "Đã lưu.")
        return redirect("danh_muc_chi_tiet", pk=pk)
    return render(request, "danh_muc/bang_form.html", {"form": form, "tieu_de": f"Sửa {bang}"})


@yeu_cau_quyen(QDM.QUAN_LY)
def bang_nhap_tep(request, pk):
    bang = get_object_or_404(BangDanhMuc, pk=pk)
    if not bang.sua_duoc:
        messages.error(request, "Danh mục đã ban hành, không nhập lại được.")
        return redirect("danh_muc_chi_tiet", pk=pk)
    form = NhapTepForm(request.POST or None, request.FILES or None)
    loi = []
    if request.method == "POST" and form.is_valid():
        tep = form.cleaned_data["tep"]
        try:
            ds, loi = dich_vu.kiem_tra_dong(dich_vu.doc_tep(tep))
        except ValidationError as e:
            loi = e.messages
        if not loi:
            n = dich_vu.nhap_vao_bang(bang, ds, request.user, tep.name)
            messages.success(request, f"Đã nhập {n} dòng. Hãy đối chiếu với bản giấy trước khi ghi nhận ban hành.")
            return redirect("danh_muc_chi_tiet", pk=pk)
    return render(request, "danh_muc/nhap_tep.html", {"form": form, "bang": bang, "loi": loi})


@yeu_cau_quyen(QDM.QUAN_LY)
def tep_mau(request):
    from apps.ho_so.tep_mau import tra_ve

    return tra_ve(dich_vu.tep_mau(), "mau_danh_muc_ho_so.xlsx")


@yeu_cau_quyen(QDM.QUAN_LY)
def bang_sua_doi(request, pk):
    """Có văn bản sửa đổi, bổ sung: chép danh mục đang hiệu lực sang bản nháp rồi sửa tay từng dòng."""
    goc = get_object_or_404(BangDanhMuc, pk=pk)
    if goc.trang_thai != goc.TrangThai.HIEU_LUC:
        messages.error(request, "Chỉ lập bản sửa đổi từ danh mục đang hiệu lực.")
        return redirect("danh_muc_chi_tiet", pk=pk)
    form = SuaDoiForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            bang = sua_doi.lap_ban_sua_doi(goc, form.save(commit=False), request.user)
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
            return redirect("danh_muc_chi_tiet", pk=pk)
        messages.success(request, f"Đã chép {bang.loai_ho_so.count()} dòng sang bản nháp. Hãy thêm, sửa hoặc bỏ những "
                                  "dòng văn bản mới thay đổi.")
        return redirect("danh_muc_chi_tiet", pk=bang.pk)
    return render(request, "danh_muc/bang_form.html", {
        "form": form, "goc": goc, "tieu_de": f"Lập bản sửa đổi, bổ sung QĐ {goc.so_quyet_dinh}"})


def _form_dong(request, loai, tieu_de):
    """Form thêm hoặc sửa một dòng của bản nháp."""
    if not loai.bang.sua_duoc:
        messages.error(request, "Danh mục đã ban hành, không sửa được. Hãy lập bản sửa đổi, bổ sung.")
        return redirect("danh_muc_chi_tiet", pk=loai.bang_id)
    la_moi = loai.pk is None
    form = LoaiHoSoForm(request.POST or None, instance=loai)
    if request.method == "POST" and form.is_valid():
        try:
            loai = sua_doi.luu_dong(form.save(commit=False), request.user, form.cleaned_data["nhom_moi"])
        except ValidationError as e:
            form.add_error(None, e.messages)
        else:
            messages.success(request, f"Đã {'thêm' if la_moi else 'sửa'} dòng {loai.ma}.")
            if "them_tiep" in request.POST:
                return redirect("danh_muc_loai_them", pk=loai.bang_id)
            return redirect("danh_muc_chi_tiet", pk=loai.bang_id)
    return render(request, "danh_muc/loai_form.html", {"form": form, "bang": loai.bang, "la_moi": la_moi,
                                                       "tieu_de": tieu_de})


@yeu_cau_quyen(QDM.QUAN_LY)
def loai_them(request, pk):
    return _form_dong(request, LoaiHoSo(bang=get_object_or_404(BangDanhMuc, pk=pk)), "Thêm dòng")


@yeu_cau_quyen(QDM.QUAN_LY)
def loai_sua(request, pk):
    loai = get_object_or_404(LoaiHoSo.objects.select_related("bang"), pk=pk)
    return _form_dong(request, loai, f"Sửa dòng {loai.ma}")


@yeu_cau_quyen(QDM.QUAN_LY)
def nhom_sua(request, pk):
    nhom = get_object_or_404(NhomHoSo.objects.select_related("bang"), pk=pk)
    if not nhom.bang.sua_duoc:
        messages.error(request, "Danh mục đã ban hành, không sửa được. Hãy lập bản sửa đổi, bổ sung.")
        return redirect("danh_muc_chi_tiet", pk=nhom.bang_id)
    form = NhomForm(request.POST or None, instance=nhom)
    if request.method == "POST" and form.is_valid():
        try:
            sua_doi.doi_ten_nhom(NhomHoSo.objects.get(pk=pk), form.cleaned_data["ten"], request.user)
        except ValidationError as e:
            form.add_error(None, e.messages)
        else:
            messages.success(request, "Đã đổi tên nhóm.")
            return redirect("danh_muc_chi_tiet", pk=nhom.bang_id)
    return render(request, "danh_muc/loai_form.html", {"form": form, "bang": nhom.bang, "tieu_de": "Đổi tên nhóm"})


@require_POST
@yeu_cau_quyen(QDM.QUAN_LY)
def loai_bo(request, pk):
    loai = get_object_or_404(LoaiHoSo.objects.select_related("bang", "nhom"), pk=pk)
    try:
        sua_doi.bo_dong(loai, request.user)
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    else:
        messages.success(request, f"Đã bỏ dòng {loai.ma} khỏi bản nháp.")
    return redirect("danh_muc_chi_tiet", pk=loai.bang_id)


@require_POST
@yeu_cau_quyen(QDM.GHI_NHAN)
def bang_ghi_nhan(request, pk):
    bang = get_object_or_404(BangDanhMuc, pk=pk)
    if request.POST.get("da_doi_chieu") != "1":
        messages.error(request, "Cần xác nhận đã đối chiếu với quyết định bản giấy.")
        return redirect("danh_muc_chi_tiet", pk=pk)
    try:
        dich_vu.ghi_nhan_ban_hanh(bang, request.user, request.POST.get("dau_van", ""))
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
    else:
        messages.success(request, "Đã ghi nhận ban hành. Danh mục đã khóa, không sửa được nữa.")
    return redirect("danh_muc_chi_tiet", pk=pk)


@yeu_cau_quyen(QDM.XEM)
def bang_xuat_csv(request, pk):
    bang = get_object_or_404(BangDanhMuc, pk=pk)
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="danh_muc_{bang.pk}.csv"'
    resp.write("﻿")
    w = csv.writer(resp)
    w.writerow(["stt", "ma", "nhom", "ten", "thoi_han", "ghi_chu"])
    for r in bang.loai_ho_so.select_related("nhom"):
        w.writerow([r.stt, r.ma, r.nhom.ten, r.ten, r.thoi_han_nguyen_van, r.ghi_chu])
    return resp


@yeu_cau_quyen(QDM.XEM)
def bang_tep(request, pk):
    bang = get_object_or_404(BangDanhMuc, pk=pk)
    if not bang.tep_quyet_dinh:
        raise Http404
    return FileResponse(bang.tep_quyet_dinh.open("rb"), content_type="application/pdf",
                        filename=f"QD_{bang.pk}.pdf")
