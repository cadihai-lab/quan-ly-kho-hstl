from django import forms

from apps.danh_muc.forms import kiem_tra_tep_pdf
from apps.danh_muc.models import BangDanhMuc, LoaiHoSo
from apps.tai_khoan.forms import FormBootstrap
from apps.tai_khoan.models import NguoiDung
from apps.to_chuc.models import DonVi

from .models import DotNhapKho, DotNopLuu, HoSo, Phong


class LoaiHoSoChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.ma} · {obj.ten[:90]} ({obj.thoi_han_hien_thi})"


class HoSoForm(FormBootstrap, forms.ModelForm):
    loai_ho_so = LoaiHoSoChoice(label="Loại hồ sơ theo danh mục", queryset=LoaiHoSo.objects.none())

    class Meta:
        model = HoSo
        fields = ["loai_ho_so", "ma", "tieu_de", "ngay_mo", "thoi_gian_bat_dau", "thoi_gian_ket_thuc", "hinh_thuc",
                  "so_to_trang", "noi_luu_dien_tu", "tap_so", "tong_so_tap", "ghi_chu"]
        widgets = {"tieu_de": forms.Textarea(attrs={"rows": 3}),
                   "ngay_mo": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "thoi_gian_bat_dau": forms.TextInput(attrs={"placeholder": "15/03/2024, 03/2024 hoặc 2024"}),
                   "thoi_gian_ket_thuc": forms.TextInput(attrs={"placeholder": "15/03/2024, 03/2024 hoặc 2024"})}

    def __init__(self, *args, sua_loai=True, du_lieu_cu=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.du_lieu_cu = du_lieu_cu
        if du_lieu_cu:
            # Hồ sơ từ sổ cũ: sửa thời hạn theo bìa hồ sơ thực tế và ghi kết quả rà soát.
            self.fields["thoi_han_cu"] = forms.CharField(
                label="Thời hạn bảo quản (theo bìa hồ sơ)", required=False, max_length=300,
                initial=self.instance.thoi_han_hien_thi, help_text="Ghi 'Vĩnh viễn' hoặc 'N năm'.")
            self.fields["can_ra_soat"] = forms.CharField(
                label="Điểm cần rà soát", required=False, widget=forms.Textarea(attrs={"rows": 3}),
                initial=self.instance.can_ra_soat, help_text="Xóa hết khi đã rà soát xong.")
            for f in self.fields.values():
                f.widget.attrs.setdefault("class", "form-control")
        else:
            for ten in ("ma", "thoi_gian_bat_dau", "thoi_gian_ket_thuc", "so_to_trang"):
                self.fields[ten].required = True
        self.fields["loai_ho_so"].queryset = LoaiHoSo.objects.filter(
            bang__trang_thai=BangDanhMuc.TrangThai.HIEU_LUC).order_by("stt")
        if not sua_loai:
            del self.fields["loai_ho_so"]

    def save(self, commit=True):
        hs = super().save(commit=False)
        if self.du_lieu_cu:
            from .so_cu import doc_thoi_han

            chu = self.cleaned_data.get("thoi_han_cu", "").strip()
            if chu != hs.thoi_han_hien_thi:
                hs.thoi_han_loai, hs.thoi_han_so_nam, hs.thoi_han_hien_thi = doc_thoi_han(chu)
            hs.can_ra_soat = self.cleaned_data.get("can_ra_soat", "").strip()
        if commit:
            hs.save()
        return hs


class DotNopLuuForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = DotNopLuu
        fields = ["don_vi", "can_cu", "ghi_chu"]
        widgets = {"ghi_chu": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, don_vi_cho_phep=None, **kwargs):
        super().__init__(*args, **kwargs)
        qs = DonVi.objects.filter(con_hieu_luc=True)
        if don_vi_cho_phep is not None:
            qs = qs.filter(pk__in=don_vi_cho_phep)
        self.fields["don_vi"].queryset = qs


class BanQuetForm(FormBootstrap, forms.Form):
    ban_quet = forms.FileField(label="Bản quét đã ký (PDF)")

    def clean_ban_quet(self):
        return kiem_tra_tep_pdf(self.cleaned_data["ban_quet"])


class NhapTepHoSoForm(FormBootstrap, forms.Form):
    tep = forms.FileField(label="Tệp danh sách hồ sơ (.xlsx hoặc .csv)")


class PhongForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = Phong
        fields = ["so", "ten", "con_su_dung"]


class DotNhapKhoForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = DotNhapKho
        fields = ["nguoi_nhan", "tinh_trang", "ghi_chu"]
        widgets = {"ghi_chu": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, nguoi_nhan_hop_le=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nguoi_nhan"].required = True
        self.fields["nguoi_nhan"].queryset = nguoi_nhan_hop_le if nguoi_nhan_hop_le is not None else NguoiDung.objects.none()
        self.fields["nguoi_nhan"].help_text = ("Người có quyền nhập kho. Nếu cán bộ lưu trữ kiêm người quản lý kho thì "
                                               "chọn chính mình; khi đó không cần mẫu M06 (QT 2719).")
