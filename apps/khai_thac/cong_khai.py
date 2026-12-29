"""Tra cứu hồ sơ toàn chi nhánh (phải đăng nhập) và lập phiếu yêu cầu (không cần tài khoản).

- Chi nhánh cho tra cứu không cần tài khoản từ 04/12/2026, bỏ từ 29/12/2026: người chưa đăng nhập không xem được
  thông tin hồ sơ nào, chỉ lập phiếu và tự ghi tài liệu cần dùng.
- Chỉ máy trong mạng nội bộ (settings.MANG_NOI_BO) mới vào được.
- Tra cứu chỉ hiện mã, tiêu đề, năm, đơn vị, thời hạn: không hiện nơi đặt, ghi chú, nội dung sổ cũ.
- Phiếu tự khai danh tính, vào thẳng bước người quản lý kho kiểm tra; giới hạn số phiếu mỗi máy mỗi giờ.
"""
import ipaddress

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render

from apps.ho_so.models import HoSo
from apps.nhat_ky.middleware import lay_ip

from . import dich_vu
from .forms import PhieuCongKhaiForm

HIEN_THI = (HoSo.TrangThai.DA_NOP_LUU, HoSo.TrangThai.TRONG_KHO, HoSo.TrangThai.CHO_HUY)
TOI_DA_CHON = 50


def trong_mang_noi_bo(request):
    try:
        ip = ipaddress.ip_address(lay_ip(request) or "")
    except ValueError:
        return False
    for mang in settings.MANG_NOI_BO:
        try:
            if ip in ipaddress.ip_network(mang, strict=False):
                return True
        except ValueError:
            continue
    return False


def _chi_noi_bo(view):
    def _v(request, *a, **kw):
        if not trong_mang_noi_bo(request):
            return render(request, "khai_thac/cong_khai_ngoai_mang.html", status=403)
        return view(request, *a, **kw)

    _v.__name__ = view.__name__
    return _v


def _tim(q, nam):
    from apps.ho_so.tim_kiem import mau_dau_tu, phan_tich

    # Chỉ tìm trên mã và tiêu đề (đúng các trường được hiện), không tìm trong ghi chú hay mục lục văn bản, để không
    # dò được thông tin khách hàng ghi ở hồ sơ ngoài phạm vi của người xem (11/12/2026).
    qs = HoSo.objects.filter(trang_thai__in=HIEN_THI)
    for t in phan_tich(q, hieu_ma=False).tu:  # khớp theo đầu từ, như trang Tra cứu hồ sơ
        qs = qs.filter(tim_kiem_cong_khai__regex=mau_dau_tu(t.chu))
    if nam.isdigit():
        qs = qs.filter(nam_ket_thuc=int(nam))
    return qs.select_related("don_vi").only(
        "ma", "tieu_de", "nam_ket_thuc", "thoi_han_hien_thi", "tap_so", "tong_so_tap", "don_vi__ten").order_by("-nam_ket_thuc", "ma", "id")


@login_required
@_chi_noi_bo
def tra_cuu(request):
    q, nam = (request.GET.get("q") or "").strip()[:200], (request.GET.get("nam") or "").strip()[:4]
    ket_qua, nhieu_qua = None, False
    if len(q) >= 2 or nam.isdigit():
        gioi_han = settings.TRA_CUU_CONG_KHAI_TOI_DA
        ket_qua = list(_tim(q, nam)[:gioi_han + 1])
        nhieu_qua = len(ket_qua) > gioi_han
        ket_qua = ket_qua[:gioi_han]
    return render(request, "khai_thac/cong_khai_tra_cuu.html", {
        "q": q, "nam": nam, "ket_qua": ket_qua, "nhieu_qua": nhieu_qua, "toi_da_chon": TOI_DA_CHON})


@_chi_noi_bo
def lap_phieu(request):
    ids = [int(i) for i in request.GET.getlist("hs") if i.isdigit()][:TOI_DA_CHON]
    ban_dau = {}
    if ids and request.user.is_authenticated:  # chưa đăng nhập thì không điền sẵn, tránh dò tiêu đề theo số hồ sơ
        ds = HoSo.objects.filter(pk__in=ids, trang_thai__in=HIEN_THI).order_by("ma", "id")
        ban_dau["noi_dung"] = "\n".join(f"{h.ma or ''} - {h.tieu_de}".strip(" -") for h in ds)
        ban_dau["so_luong"] = len(ds) or None
    form = PhieuCongKhaiForm(request.POST or None, initial=ban_dau)
    if request.method == "POST" and form.is_valid():
        try:
            p = dich_vu.lap_khong_dang_nhap(form.save(commit=False), lay_ip(request))
        except ValidationError as e:
            if hasattr(e, "message_dict"):
                for k, v in e.message_dict.items():
                    form.add_error(k if k in form.fields else None, v)
            else:
                form.add_error(None, e)
        else:
            messages.success(request, f"Đã gửi Phiếu yêu cầu số {p.pk}. Cán bộ lưu trữ sẽ kiểm tra và liên hệ qua số "
                                      f"{p.so_dien_thoai}. Khi nhận tài liệu, anh/chị mang theo giấy tờ để đối chiếu "
                                      "và ký biên bản giao nhận.")
            return redirect("tra_cuu_cong_khai" if request.user.is_authenticated else "trang_chu")
    return render(request, "khai_thac/cong_khai_phieu.html", {"form": form})
