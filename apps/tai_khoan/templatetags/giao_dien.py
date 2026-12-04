"""Bộ lọc hiển thị dùng chung cho giao diện (không chứa nghiệp vụ)."""
from django import template

register = template.Library()

# Màu nhãn theo trạng thái: xanh = đã ổn định, vàng = đang chờ xử lý, xanh dương = đang diễn ra,
# đỏ = cần chú ý, xám = đã kết thúc hoặc nháp.
_MAU = {
    "TRONG_KHO": "tt-xanh", "HOAN_TAT": "tt-xanh", "DA_NHAP_KHO": "tt-xanh", "DA_TIEP_NHAN": "tt-xanh",
    "CHO_TIEP_NHAN": "tt-vang", "DA_NOP_LUU": "tt-vang", "CHO_KIEM_TRA": "tt-vang", "CHO_DUYET": "tt-vang",
    "TRA_LAI": "tt-vang",
    "DA_DUYET": "tt-xanh-duong", "DANG_SU_DUNG": "tt-xanh-duong",
    "CHO_HUY": "tt-do", "TU_CHOI": "tt-do",
}


@register.filter
def lop_trang_thai(ma):
    """Lớp CSS cho nhãn trạng thái; trạng thái chưa khai báo dùng màu xám."""
    return _MAU.get(ma, "")
