"""Đọc số nguyên thành chữ tiếng Việt, dùng cho dòng "Viết bằng chữ" trên M02/M03."""

CHU = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def _ba_so(n, day_du):
    """Đọc 0..999. day_du: đã có nhóm đứng trước nên phải đọc "không trăm", "lẻ"."""
    tram, chuc, dv = n // 100, n // 10 % 10, n % 10
    ra = []
    if tram or day_du:
        ra += [CHU[tram], "trăm"]
    if chuc == 0:
        if dv and (tram or day_du):
            ra.append("lẻ")
    elif chuc == 1:
        ra.append("mười")
    else:
        ra += [CHU[chuc], "mươi"]
    if dv:
        if dv == 1 and chuc >= 2:
            ra.append("mốt")
        elif dv == 5 and chuc >= 1:
            ra.append("lăm")
        elif dv == 4 and chuc >= 2:
            ra.append("tư")
        else:
            ra.append(CHU[dv])
    return ra


def doc_so(n):
    if n is None:
        return ""
    n = int(n)
    if n == 0:
        return "Không"
    nhom = []
    while n:
        nhom.append(n % 1000)
        n //= 1000
    ten = ["", "nghìn", "triệu", "tỷ"]
    ra = []
    for i in range(len(nhom) - 1, -1, -1):
        g = nhom[i]
        if g == 0:
            continue
        ra += _ba_so(g, day_du=bool(ra))
        if ten[i]:
            ra.append(ten[i])
    s = " ".join(ra)
    return s[0].upper() + s[1:]
