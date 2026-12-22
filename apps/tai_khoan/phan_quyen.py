"""Kiểm tra quyền theo nguyên tắc tối thiểu: vai trò x phạm vi đơn vị x thời hạn.

Lưu ý: cờ is_superuser của Django KHÔNG mang quyền nghiệp vụ. Mọi quyền phải đến
từ một phân công vai trò còn hiệu lực.
"""
from functools import wraps

from django.db.models import Q
from django.shortcuts import render
from django.utils import timezone

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip, yeu_cau_hien_tai
from apps.nhat_ky.models import NhatKyHeThong
from apps.to_chuc.models import DonVi

from .models import PhanCong


class Q_:
    """Mã quyền dùng trong code. Danh sách đầy đủ và tên hiển thị nằm trong bảng Quyen."""

    QUAN_LY_DON_VI = "he_thong.quan_ly_don_vi"
    QUAN_LY_NGUOI_DUNG = "he_thong.quan_ly_nguoi_dung"
    QUAN_LY_VAI_TRO = "he_thong.quan_ly_vai_tro"
    XEM_NHAT_KY = "he_thong.xem_nhat_ky"


KHOA_BO_NHO = "_bo_nho_phan_cong"


def xoa_bo_nho_quyen(request=None):
    """Bỏ phân công đã nhớ trong yêu cầu hiện tại (gọi khi phân công, quyền của vai trò thay đổi, hoặc khi chuyển
    sang kho thử, hoặc khi cây đơn vị đổi)."""
    request = request or yeu_cau_hien_tai()
    if request is not None:
        request.__dict__.pop(KHOA_BO_NHO, None)
        request.__dict__.pop("_bo_nho_don_vi_con", None)


def _truy_van_phan_cong(nguoi_dung, ngay):
    return (
        PhanCong.objects.filter(nguoi_dung=nguoi_dung, tu_ngay__lte=ngay, thoi_diem_ket_thuc__isnull=True)
        .filter(Q(den_ngay__isnull=True) | Q(den_ngay__gte=ngay))
        .select_related("vai_tro", "don_vi_pham_vi")
        .prefetch_related("vai_tro__quyen")
    )


def phan_cong_hieu_luc(nguoi_dung, ngay=None):
    """Danh sách phân công còn hiệu lực.

    Một trang gọi hàm này nhiều lần (menu, từng ô số liệu, từng nút): trong cùng một yêu cầu web chỉ đọc CSDL một lần
    cho mỗi người dùng. Phân công hoặc quyền của vai trò thay đổi giữa chừng thì bộ nhớ tự xóa (tín hiệu trong
    apps.tai_khoan.apps)."""
    if not getattr(nguoi_dung, "is_authenticated", False) or not nguoi_dung.is_active:
        return []
    ngay = ngay or timezone.localdate()
    request = yeu_cau_hien_tai()
    if request is None:
        return list(_truy_van_phan_cong(nguoi_dung, ngay))
    bo_nho = request.__dict__.setdefault(KHOA_BO_NHO, {})
    khoa = (nguoi_dung.pk, ngay)
    if khoa not in bo_nho:
        bo_nho[khoa] = list(_truy_van_phan_cong(nguoi_dung, ngay))
    return list(bo_nho[khoa])


def _don_vi_con(dv):
    """Id các đơn vị thuộc dv, nhớ trong yêu cầu hiện tại (cây đơn vị không đổi giữa một lần tải trang)."""
    request = yeu_cau_hien_tai()
    bo_nho = request.__dict__.setdefault("_bo_nho_don_vi_con", {}) if request is not None else {}
    if dv.pk not in bo_nho:
        # Mỗi chi nhánh là một khối riêng: phạm vi chi nhánh không gồm các chi nhánh cấp dưới. Hội sở và chi nhánh chứa
        # nó là cùng một khối (cùng Ban Giám đốc, cùng phông), nên giao phạm vi nào trong hai cũng như nhau.
        cung_khoi = dv.loai in (DonVi.Loai.CHI_NHANH, DonVi.Loai.HOI_SO)
        bo_nho[dv.pk] = dv.chi_nhanh().ds_id_cua_chi_nhanh() if cung_khoi else dv.ds_id_hau_due()
    return set(bo_nho[dv.pk])


def _pham_vi_cua(phan_cong_list, ma_quyen):
    """Trả về None nếu có quyền toàn chi nhánh, ngược lại tập id đơn vị được phép."""
    tap_id = set()
    co_quyen = False
    for pc in phan_cong_list:
        if ma_quyen not in {q.ma for q in pc.vai_tro.quyen.all()}:
            continue
        co_quyen = True
        if pc.don_vi_pham_vi_id is None:
            return None
        tap_id.add(pc.don_vi_pham_vi_id)
        if pc.bao_gom_don_vi_con:
            tap_id |= _don_vi_con(pc.don_vi_pham_vi)
    return tap_id if co_quyen else set()


def pham_vi_hop_nhat(nguoi_dung, ds_ma_quyen):
    """Hợp phạm vi đơn vị của nhiều quyền: None nếu có quyền toàn chi nhánh, ngược lại tập id đơn vị (rỗng nếu
    người dùng không có quyền nào trong danh sách)."""
    pcs = list(phan_cong_hieu_luc(nguoi_dung))
    tap = set()
    for ma in ds_ma_quyen:
        pv = _pham_vi_cua(pcs, ma)
        if pv is None:
            return None
        tap |= pv
    return tap


def co_quyen(nguoi_dung, ma_quyen, don_vi=None):
    """True nếu người dùng có quyền ma_quyen; nếu truyền don_vi thì phải nằm trong phạm vi."""
    pham_vi = _pham_vi_cua(phan_cong_hieu_luc(nguoi_dung), ma_quyen)
    if pham_vi is None:
        return True
    if not pham_vi:
        return False
    if don_vi is None:
        return True
    don_vi_id = don_vi.pk if isinstance(don_vi, DonVi) else don_vi
    return don_vi_id in pham_vi


def don_vi_trong_pham_vi(nguoi_dung, ma_quyen):
    """QuerySet các đơn vị người dùng được thao tác với quyền ma_quyen."""
    pham_vi = _pham_vi_cua(phan_cong_hieu_luc(nguoi_dung), ma_quyen)
    if pham_vi is None:
        return DonVi.objects.all()
    return DonVi.objects.filter(id__in=pham_vi)


def danh_sach_ma_quyen(nguoi_dung):
    ma = set()
    for pc in phan_cong_hieu_luc(nguoi_dung):
        ma |= {q.ma for q in pc.vai_tro.quyen.all()}
    return ma


def tu_choi(request, ly_do):
    """Ghi nhật ký và trả trang 403.

    Trả response thay vì raise PermissionDenied: với ATOMIC_REQUESTS, một ngoại lệ
    sẽ hoàn tác cả dòng nhật ký vừa ghi.
    """
    nhat_ky.ghi(
        NhatKyHeThong.HanhDong.TU_CHOI,
        nguoi_dung=request.user,
        dia_chi_ip=lay_ip(request),
        doi_tuong="duong_dan",
        doi_tuong_id=request.path[:64],
        mo_ta=ly_do,
    )
    return render(request, "403.html", {"ly_do": ly_do}, status=403)


def yeu_cau_quyen(ma_quyen):
    """Decorator cho view: bắt buộc đăng nhập và có quyền; ghi nhật ký khi bị từ chối."""

    def boc(view):
        @wraps(view)
        def _view(request, *args, **kwargs):
            from django.contrib.auth.views import redirect_to_login

            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not co_quyen(request.user, ma_quyen):
                return tu_choi(request, f"Thiếu quyền {ma_quyen}")
            return view(request, *args, **kwargs)

        return _view

    return boc
