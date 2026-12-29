"""Chạy trang kiểm kê bằng Waitress trên Render. Một tiến trình: bộ đếm nhập sai nằm trong bộ nhớ."""
import os

from waitress import serve

from kkdt.wsgi import application

serve(application, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), threads=8, trusted_proxy="*",
      trusted_proxy_headers={"x-forwarded-proto"}, clear_untrusted_proxy_headers=False, ident="kiem-ke")
