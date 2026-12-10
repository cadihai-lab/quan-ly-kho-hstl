"""Kho tệp tĩnh cho WhiteNoise: tên tệp kèm mã băm nội dung, có bản nén.

Chỉ đổi đường dẫn url()/@import trong CSS. Bỏ qua dòng sourceMappingURL: thư viện Bootstrap đi kèm không có tệp
.map nên Django sẽ báo thiếu tệp khi collectstatic; trình duyệt chỉ cần .map khi mở công cụ gỡ lỗi."""
from whitenoise.storage import CompressedManifestStaticFilesStorage


class KhoTepTinh(CompressedManifestStaticFilesStorage):
    # Tệp có trong STATIC_ROOT nhưng thiếu trong bảng mã băm thì tính mã băm khi dùng, không báo lỗi.
    manifest_strict = False
    patterns = (
        ("*.css", (
            r"""(?P<matched>url\(['"]{0,1}\s*(?P<url>.*?)["']{0,1}\))""",
            (r"""(?P<matched>@import\s*["']\s*(?P<url>.*?)["'])""", """@import url("%(url)s")"""),
        )),
    )
