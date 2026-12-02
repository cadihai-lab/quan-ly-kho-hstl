from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from apps.tai_khoan.phan_quyen import Q_, yeu_cau_quyen

from .forms import DonViForm
from .models import DonVi


def _cay(ds):
    """Sắp danh sách đơn vị theo cây, kèm độ sâu để thụt lề."""
    theo_cha = {}
    for dv in ds:
        theo_cha.setdefault(dv.don_vi_cha_id, []).append(dv)
    ket_qua = []

    def duyet(cha_id, sau):
        for dv in theo_cha.get(cha_id, []):
            ket_qua.append((dv, sau))
            duyet(dv.id, sau + 1)

    duyet(None, 0)
    return ket_qua


@yeu_cau_quyen(Q_.QUAN_LY_DON_VI)
def don_vi_ds(request):
    return render(request, "to_chuc/don_vi_ds.html", {"cay": _cay(list(DonVi.objects.all()))})


@yeu_cau_quyen(Q_.QUAN_LY_DON_VI)
def don_vi_them(request):
    form = DonViForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã thêm đơn vị.")
        return redirect("don_vi_ds")
    return render(request, "to_chuc/don_vi_form.html", {"form": form, "tieu_de": "Thêm đơn vị"})


@yeu_cau_quyen(Q_.QUAN_LY_DON_VI)
def don_vi_sua(request, pk):
    dv = get_object_or_404(DonVi, pk=pk)
    form = DonViForm(request.POST or None, instance=dv)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã lưu đơn vị.")
        return redirect("don_vi_ds")
    return render(request, "to_chuc/don_vi_form.html", {"form": form, "tieu_de": f"Sửa đơn vị {dv.ma}"})
