from django import forms
from django.conf import settings

from apps.tai_khoan.forms import FormBootstrap

from .models import BangDanhMuc, LoaiHoSo, NhomHoSo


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


class SuaDoiForm(BangDanhMucForm):
    """Thông tin văn bản sửa đổi, bổ sung; danh mục bị thay thế là danh mục đang sửa nên không hỏi."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        del self.fields["thay_the"]


class LoaiHoSoForm(FormBootstrap, forms.ModelForm):
    """Một dòng danh mục, thời hạn gõ một ô đúng như văn bản (cùng cách đọc với nhập tệp)."""

    nhom_moi = forms.CharField(label="Hoặc nhóm mới", required=False, max_length=300,
                               help_text="Chỉ gõ khi văn bản thêm nhóm chưa có; khi đó bỏ qua ô Nhóm ở trên.")
    stt = forms.IntegerField(label="STT", required=False, min_value=1, max_value=9999,
                             help_text="Bỏ trống: xếp cuối nhóm. Trùng STT có sẵn: chèn vào đó, các dòng sau dồn xuống.")
    ghi_khac = forms.BooleanField(label="Văn bản ghi thời hạn khác, không phải \"Vĩnh viễn\" hoặc \"N năm\"",
                                  required=False)

    class Meta:
        model = LoaiHoSo
        fields = ["nhom", "nhom_moi", "ma", "ten", "thoi_han_nguyen_van", "ghi_khac", "stt", "ghi_chu"]
        labels = {"nhom": "Nhóm", "thoi_han_nguyen_van": "Thời hạn bảo quản"}
        help_texts = {"thoi_han_nguyen_van": "Chép đúng văn bản: \"Vĩnh viễn\" hoặc \"10 năm\"."}
        widgets = {"ten": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.order_fields(self.Meta.fields)
        self.fields["nhom"].queryset = self.instance.bang.nhom.all()
        self.fields["nhom"].required = False
        self.fields["ghi_khac"].initial = self.instance.loai_thoi_han == LoaiHoSo.LoaiThoiHan.KHAC

    def clean_ma(self):
        ma = " ".join(self.cleaned_data["ma"].split())
        if self.instance.bang.loai_ho_so.exclude(pk=self.instance.pk).filter(ma=ma).exists():
            raise forms.ValidationError(f"Số và ký hiệu {ma} đã có trong danh mục.")
        return ma

    def clean(self):
        from .dich_vu import phan_tich_thoi_han

        cd = super().clean()
        if not cd.get("nhom") and not cd.get("nhom_moi") and "nhom" not in self.errors:
            self.add_error("nhom", "Chọn nhóm hoặc gõ tên nhóm mới.")
        # Đổi nhóm mà không gõ lại STT: xếp cuối nhóm mới, không để dòng nằm lẫn trong nhóm cũ.
        if self.instance.pk and "stt" not in self.changed_data and {"nhom", "nhom_moi"} & set(self.changed_data):
            cd["stt"] = None
        K = LoaiHoSo.LoaiThoiHan
        if self.instance.pk and "thoi_han_nguyen_van" not in self.changed_data:
            return cd  # không đụng tới thời hạn: giữ nguyên cách phân loại đã có
        loai, so_nam = phan_tich_thoi_han(cd.get("thoi_han_nguyen_van"))
        lo, hi = settings.THOI_HAN_NAM_TOI_THIEU, settings.THOI_HAN_NAM_TOI_DA
        if loai == K.SO_NAM and not lo <= so_nam <= hi:
            self.add_error("thoi_han_nguyen_van", f"Thời hạn phải từ {lo} đến {hi} năm (QĐ 424 Điều 9).")
            loai, so_nam = K.KHAC, None
        elif loai == K.KHAC and cd.get("thoi_han_nguyen_van") and not cd.get("ghi_khac"):
            self.add_error("thoi_han_nguyen_van", "Ghi \"Vĩnh viễn\" hoặc \"N năm\". Nếu văn bản ghi khác, đánh dấu ô bên dưới.")
        self.instance.loai_thoi_han, self.instance.so_nam = loai, so_nam
        return cd


class NhomForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = NhomHoSo
        fields = ["ten"]
