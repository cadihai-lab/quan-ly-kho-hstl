def thuc_hanh(request):
    """Cho biết đang thực hành để hiện dải cam. Chỉ đọc phiên, không truy vấn cơ sở dữ liệu."""
    tt = request.session.get("thuc_hanh") if hasattr(request, "session") else None
    return {"thuc_hanh_dang_chay": tt or None}
