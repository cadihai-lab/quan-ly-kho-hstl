"""Bộ lọc hiển thị dùng chung cho giao diện (không chứa nghiệp vụ)."""
from django import template

register = template.Library()

# Màu nhãn theo trạng thái: xanh = đã ổn định, vàng = đang chờ xử lý, xanh dương = đang diễn ra,
# đỏ = cần chú ý, xám = đã kết thúc hoặc nháp.
_MAU = {
    "TRONG_KHO": "tt-xanh", "HOAN_TAT": "tt-xanh", "DA_NHAP_KHO": "tt-xanh", "DA_TIEP_NHAN": "tt-xanh",
    "CHO_TIEP_NHAN": "tt-vang", "CHO_KIEM_SOAT": "tt-vang", "CHO_PHE_DUYET": "tt-vang", "DA_NOP_LUU": "tt-vang", "CHO_KIEM_TRA": "tt-vang", "CHO_DUYET": "tt-vang",
    "TRA_LAI": "tt-vang",
    "DA_DUYET": "tt-xanh-duong", "DANG_SU_DUNG": "tt-xanh-duong",
    "CHO_HUY": "tt-do", "TU_CHOI": "tt-do",
}


@register.filter
def lop_trang_thai(ma):
    """Lớp CSS cho nhãn trạng thái; trạng thái chưa khai báo dùng màu xám."""
    return _MAU.get(ma, "")


# Nhãn ngắn cho trạng thái hồ sơ trong bảng danh sách (nhãn đầy đủ của model quá dài, xuống 2-3 dòng).
# Nhãn đầy đủ vẫn hiện khi rê chuột (title) và ở trang chi tiết.
_NHAN_NGAN_HO_SO = {
    "NHAP": "Đang lập", "CHO_TIEP_NHAN": "Chờ tiếp nhận", "DA_NOP_LUU": "Chưa vào kho", "TRONG_KHO": "Trong kho",
    "CHO_HUY": "Chờ tiêu hủy", "DA_HUY": "Đã tiêu hủy", "DA_CHUYEN_DI": "Đã chuyển đi", "HUY_NHAP": "Đã xóa",
}


@register.filter
def nhan_ngan_ho_so(ma):
    return _NHAN_NGAN_HO_SO.get(ma, ma)


@register.filter
def ty_le(gia_tri, toi_da):
    """Phần trăm (0-100, số nguyên) của gia_tri so với toi_da, dùng cho độ dài thanh biểu đồ."""
    try:
        gia_tri, toi_da = float(gia_tri or 0), float(toi_da or 0)
    except (TypeError, ValueError):
        return 0
    if toi_da <= 0:
        return 0
    return max(0, min(100, round(gia_tri * 100 / toi_da)))


@register.filter
def so(gia_tri):
    """Số nguyên có dấu chấm ngăn hàng nghìn theo cách viết tiếng Việt (6500 -> 6.500). Giá trị khác giữ nguyên."""
    if isinstance(gia_tri, bool) or not isinstance(gia_tri, int):
        return gia_tri
    return f"{gia_tri:,}".replace(",", ".")


# ---- Nơi đặt hồ sơ, ghi rõ từng cấp (Kho / Tầng nhà / Dãy / Kệ / Tầng kệ) ----
# Tên vị trí do người dùng nhập ("Dãy kệ 12", "Kệ 02 - D12", "Tầng 04 - K02 - D12"); ở đây chỉ bỏ phần
# " - D12" thừa và chữ đầu trùng với tên cấp, để hiện "Dãy 12", "Kệ 02", "Tầng kệ 04".
# Tên không theo mẫu thì giữ nguyên.
import re as _re

_TIEN_TO = {
    "KHO": ("Kho", r"kho\s+"),
    "GIA": ("Dãy", r"(dãy\s+kệ|dãy|giá)\s+"),
    "KE": ("Kệ", r"kệ\s+"),
    "NGAN": ("Tầng kệ", r"(tầng\s+kệ|tầng|ngăn)\s+"),
}


def _cap_vi_tri(loai, ten):
    ten_ngan = (ten or "").split(" - ")[0].strip() or (ten or "")
    if loai == "PHONG":
        m = _re.match(r"(tầng\s+nhà|phòng)\s+(.+)$", ten_ngan, _re.I)
        if m:
            return ("Tầng nhà" if m.group(1).lower().startswith("tầng") else "Phòng"), m.group(2)
        return "Phòng", ten_ngan
    nhan, mau = _TIEN_TO.get(loai, ("", ""))
    m = _re.match(mau + r"(.+)$", ten_ngan, _re.I) if mau else None
    return nhan, (m.group(m.lastindex) if m else ten_ngan)


@register.simple_tag(takes_context=True)
def cac_cap_noi_dat(context, vi_tri):
    """Danh sách [(tên cấp, giá trị)] từ Kho xuống vị trí. Cả cây vị trí đọc một lần cho mỗi trang (vài trăm dòng)."""
    if vi_tri is None:
        return []
    cay = context.render_context.get("_cay_vi_tri")
    if cay is None:
        from apps.kho.models import ViTri
        cay = {i: (cha, loai, ten) for i, cha, loai, ten in
               ViTri.objects.values_list("id", "vi_tri_cha_id", "loai", "ten")}
        context.render_context["_cay_vi_tri"] = cay
    ds, nut, da_qua = [], vi_tri.pk, set()
    while nut in cay and nut not in da_qua:
        da_qua.add(nut)
        cha, loai, ten = cay[nut]
        ds.append(_cap_vi_tri(loai, ten))
        nut = cha
    return list(reversed(ds))


@register.filter
def to_dam(van_ban, cac_chu):
    """Tô đậm (<mark>) các từ khóa tìm kiếm trong văn bản, so không dấu, theo đầu từ (apps.ho_so.tim_kiem)."""
    from apps.ho_so.tim_kiem import to_dam as _to_dam

    return _to_dam(van_ban, cac_chu or [])


@register.simple_tag(takes_context=True)
def nut_xoa(context, doi_tuong, ve="", lop=""):
    """Nút Xóa: hiện với bản nháp (người có quyền lập) hoặc với quản trị được xóa tất cả. Không được phép thì để trống.
    ve: trang quay về sau khi xóa (mặc định là danh sách của loại dữ liệu đó)."""
    from urllib.parse import urlencode

    from django.urls import reverse
    from django.utils.html import format_html

    from apps.xoa_du_lieu import dich_vu

    request = context.get("request")
    ma = dich_vu.THEO_MODEL.get(type(doi_tuong))
    if request is None or ma is None:
        return ""
    lx = dich_vu.LOAI[ma]
    if (lx.bo_qua is not None and doi_tuong.trang_thai in ("HUY_NHAP", "DA_XOA")
            or not dich_vu.duoc_xoa(request.user, lx, doi_tuong)):
        return ""
    ts = {"id": doi_tuong.pk, **({"ve": ve} if ve else {})}
    return format_html('<a class="btn btn-sm btn-outline-danger {}" href="{}?{}">Xóa</a>', lop,
                       reverse("xoa_xac_nhan", args=[ma]), urlencode(ts))
