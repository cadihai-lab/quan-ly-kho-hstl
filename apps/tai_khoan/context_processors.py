from .phan_quyen import danh_sach_ma_quyen


def quyen_nguoi_dung(request):
    """Đưa tập mã quyền vào template để ẩn/hiện menu. Kiểm tra thật vẫn nằm ở view."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"quyen": set()}
    return {"quyen": danh_sach_ma_quyen(user)}
