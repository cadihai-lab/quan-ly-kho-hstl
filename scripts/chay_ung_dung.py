"""Chạy ứng dụng bằng Waitress (dùng thật trên Windows; Linux dùng được nhưng khuyến nghị Gunicorn).

Waitress chỉ nghe ở 127.0.0.1; HTTPS và truy cập từ máy khác đi qua Caddy (deploy/windows/Caddyfile).
Waitress tin tiêu đề X-Forwarded-For/Proto chỉ khi đến từ 127.0.0.1, nên nhật ký ghi đúng IP người dùng
và Django biết yêu cầu đến qua HTTPS.

Cách dùng: python scripts/chay_ung_dung.py   (biến CONG, mặc định 8000; SO_LUONG_LUONG, mặc định 8)
"""
import os
import sys
from pathlib import Path

THU_MUC_DU_AN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(THU_MUC_DU_AN))
os.chdir(THU_MUC_DU_AN)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")


def main():
    from waitress import serve

    from config.wsgi import application

    serve(application, host="127.0.0.1", port=int(os.environ.get("CONG", "8000")),
          threads=int(os.environ.get("SO_LUONG_LUONG", "8")),
          trusted_proxy="127.0.0.1", trusted_proxy_count=1,
          trusted_proxy_headers={"x-forwarded-for", "x-forwarded-proto"},
          clear_untrusted_proxy_headers=True, ident="kho-hstl")


if __name__ == "__main__":
    main()
