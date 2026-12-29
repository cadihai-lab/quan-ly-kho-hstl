"""Thử trang Sao lưu dữ liệu qua HTTPS trên máy vừa cài (dong-goi-ngoai-tuyen.yml): ứng dụng thật chạy bằng tài khoản
SYSTEM, nhiều tiến trình, gọi PowerShell 5.1. Chạy sau khi đã tạo tài khoản thusaoluu."""
import http.cookiejar
import io
import re
import ssl
import time
import urllib.parse
import urllib.request
import zipfile

GOC = "https://localhost"
MK = "ThuSaoLuu@2026"
ctx = ssl._create_unverified_context()  # chứng chỉ nội bộ của Caddy trên máy thử
mo = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
                                 urllib.request.HTTPSHandler(context=ctx))


def lay(duong, dl=None):
    yc = urllib.request.Request(GOC + duong, headers={"Referer": GOC + duong})
    if dl is not None:
        ma = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', lay(duong).decode()).group(1)
        yc.data = urllib.parse.urlencode({**dl, "csrfmiddlewaretoken": ma}).encode()
    return mo.open(yc, timeout=60).read()


def sao_luu(dl):
    lay("/sao-luu/", dl)
    for _ in range(60):
        time.sleep(2)
        html = lay("/sao-luu/").decode()
        if 'id="dang-sao-luu"' not in html:
            break
    else:
        raise SystemExit("Sao lưu không xong sau 2 phút")
    if "thất bại" in html:
        raise SystemExit("Sao lưu thất bại: " + re.search(r"Lần sao lưu gần nhất[^<]*", html).group())
    ban = re.search(r'href="(/sao-luu/tai/[^"]+)"', html).group(1)  # mới nhất ở đầu
    z = zipfile.ZipFile(io.BytesIO(lay(ban, {"mat_khau": MK})))
    assert z.testzip() is None
    print(ban, z.namelist())
    return ban, z.namelist()


lay("/tai-khoan/dang-nhap/", {"username": "thusaoluu", "password": MK})
ban, ds = sao_luu({"loai": "toan-bo"})
assert "-CN" not in ban and any(t.endswith("/csdl.dump") for t in ds), ds
cn = re.search(r'<option value="(\d+)">', lay("/sao-luu/").decode()).group(1)
ban, ds = sao_luu({"loai": "chi-nhanh", "chi_nhanh": cn})
assert ban.endswith(f"-CN{cn}/") and any(t.endswith("/du_lieu.xlsx") for t in ds), ds
print("Sao lưu trên phần mềm: ĐẠT")
