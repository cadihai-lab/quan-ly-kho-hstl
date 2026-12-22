from .phan_quyen import danh_sach_ma_quyen


def quyen_nguoi_dung(request):
    """Đưa tập mã quyền vào template để ẩn/hiện menu. Kiểm tra thật vẫn nằm ở view."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"quyen": set()}
    from apps.xet_huy.dich_vu import tham_gia_hoi_dong

    # Hàm, không phải giá trị: chỉ trang có menu mới gọi nên trang in, trang lẻ không tốn thêm truy vấn.
    return {"quyen": danh_sach_ma_quyen(user), "trong_hoi_dong_xet_huy": tham_gia_hoi_dong(user).exists}
