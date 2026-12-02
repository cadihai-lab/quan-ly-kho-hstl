from django import forms
from django.conf import settings

from apps.tai_khoan.forms import FormBootstrap

from .models import TepSoHoa


class TaiLenForm(FormBootstrap, forms.Form):
    tep = forms.FileField(label="Tệp số hóa (PDF)")
    stt = forms.IntegerField(label="Số thứ tự tài liệu", required=False, min_value=1,
                             help_text="Để trống: hệ thống lấy số tiếp theo.")
    thay_the = forms.BooleanField(label="Thay thế bản đã có cùng số thứ tự", required=False)
    trich_yeu = forms.CharField(label="Tài liệu (số, ký hiệu, trích yếu)", required=False, max_length=500,
                                help_text="Để trống nếu số hóa cả hồ sơ thành một tệp.")
    so_trang = forms.IntegerField(label="Số trang", required=False, min_value=1)
    do_phan_giai = forms.IntegerField(label="Độ phân giải khi quét (dpi)", required=False, min_value=1,
                                      help_text="Tối thiểu 200 dpi; bản đồ, bản vẽ 300 dpi (QĐ 424 Đ23).")
    mau_sac = forms.ChoiceField(label="Màu sắc", choices=TepSoHoa.MauSac.choices)
    ghi_chu = forms.CharField(label="Ghi chú", required=False, max_length=500)

    def clean_tep(self):
        tep = self.cleaned_data["tep"]
        if not tep.name.lower().endswith(".pdf") or tep.read(5) != b"%PDF-":
            raise forms.ValidationError("Chỉ nhận tệp PDF (QĐ 424 Đ23: PDF/A).")
        tep.seek(0)
        if tep.size > settings.SO_HOA_TOI_DA_MB * 1024 * 1024:
            raise forms.ValidationError(f"Tệp quá {settings.SO_HOA_TOI_DA_MB} MB.")
        return tep
