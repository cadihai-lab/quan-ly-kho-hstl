from django import forms
from django.conf import settings

from apps.tai_khoan.forms import FormBootstrap

from .models import BangDanhMuc, LoaiHoSo


def kiem_tra_tep_pdf(tep):
    """Chỉ nhận PDF thật (kiểm tra chữ ký tệp), giới hạn dung lượng. Dùng chung cho các bản quét."""
    if tep and hasattr(tep, "content_type"):
        if not tep.name.lower().endswith(".pdf"):
            raise forms.ValidationError("Chỉ nhận tệp PDF.")
        if tep.read(5) != b"%PDF-":
            raise forms.ValidationError("Tệp không phải PDF hợp lệ.")
        tep.seek(0)
        if tep.size > settings.TEP_TAI_LEN_TOI_DA_MB * 1024 * 1024:
            raise forms.ValidationError(f"Tệp quá {settings.TEP_TAI_LEN_TOI_DA_MB} MB.")
    return tep


class BangDanhMucForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = BangDanhMuc
        fields = ["so_quyet_dinh", "ngay_quyet_dinh", "nguoi_ky", "hieu_luc_tu", "trich_yeu", "thay_the",
                  "tep_quyet_dinh"]
        widgets = {
            "ngay_quyet_dinh": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "hieu_luc_tu": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = BangDanhMuc.objects.exclude(trang_thai=BangDanhMuc.TrangThai.NHAP)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        self.fields["thay_the"].queryset = qs
        self.fields["thay_the"].empty_label = "(không thay thế danh mục nào)"
        self.fields["tep_quyet_dinh"].widget.attrs["accept"] = "application/pdf"

    def clean_so_quyet_dinh(self):
        return " ".join(self.cleaned_data["so_quyet_dinh"].split())

    def clean_tep_quyet_dinh(self):
        return kiem_tra_tep_pdf(self.cleaned_data.get("tep_quyet_dinh"))

    def clean(self):
        cd = super().clean()
        if cd.get("ngay_quyet_dinh") and cd.get("hieu_luc_tu") and cd["hieu_luc_tu"] < cd["ngay_quyet_dinh"]:
            self.add_error("hieu_luc_tu", "Ngày hiệu lực không được trước ngày quyết định.")
        return cd


class NhapTepForm(FormBootstrap, forms.Form):
    tep = forms.FileField(label="Tệp danh mục (.xlsx hoặc .csv)",
                          help_text="Dòng đầu là tiêu đề cột: stt, ma, nhom, ten, thoi_han, ghi_chu (tùy chọn).")

    def clean_tep(self):
        tep = self.cleaned_data["tep"]
        if tep.size > settings.TEP_TAI_LEN_TOI_DA_MB * 1024 * 1024:
            raise forms.ValidationError(f"Tệp quá {settings.TEP_TAI_LEN_TOI_DA_MB} MB.")
        return tep


class LoaiHoSoForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = LoaiHoSo
        fields = ["nhom", "stt", "ma", "ten", "loai_thoi_han", "so_nam", "thoi_han_nguyen_van", "ghi_chu"]
        widgets = {"ten": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nhom"].queryset = self.instance.bang.nhom.all()
