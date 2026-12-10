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
