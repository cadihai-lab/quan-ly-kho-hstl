import csv

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.tai_khoan.phan_quyen import co_quyen, yeu_cau_quyen

from . import dich_vu
from .forms import BangDanhMucForm, LoaiHoSoForm, NhapTepForm
from .models import BangDanhMuc, LoaiHoSo


class QDM:
    XEM = "danh_muc.xem"
    QUAN_LY = "danh_muc.quan_ly"
    GHI_NHAN = "danh_muc.ghi_nhan_ban_hanh"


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
        bang.nguoi_nhap_cuoi = request.user
        bang.save()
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
def loai_sua(request, pk):
    loai = get_object_or_404(LoaiHoSo.objects.select_related("bang"), pk=pk)
    if not loai.bang.sua_duoc:
        messages.error(request, "Danh mục đã ban hành, không sửa được.")
        return redirect("danh_muc_chi_tiet", pk=loai.bang_id)
    form = LoaiHoSoForm(request.POST or None, instance=loai)
    if request.method == "POST" and form.is_valid():
        form.save()
        type(loai.bang).objects.filter(pk=loai.bang_id).update(nguoi_nhap_cuoi=request.user)
        messages.success(request, f"Đã sửa dòng {loai.ma}.")
        return redirect("danh_muc_chi_tiet", pk=loai.bang_id)
    return render(request, "danh_muc/loai_form.html", {"form": form, "loai": loai})


@require_POST
@yeu_cau_quyen(QDM.GHI_NHAN)
def bang_ghi_nhan(request, pk):
    bang = get_object_or_404(BangDanhMuc, pk=pk)
    if request.POST.get("da_doi_chieu") != "1":
        messages.error(request, "Cần xác nhận đã đối chiếu với quyết định bản giấy.")
        return redirect("danh_muc_chi_tiet", pk=pk)
    try:
        dich_vu.ghi_nhan_ban_hanh(bang, request.user)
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
