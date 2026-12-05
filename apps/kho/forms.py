from django import forms

from apps.tai_khoan.forms import FormBootstrap
from apps.to_chuc.models import DonVi

from .models import Hop, ViTri


class ViTriForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = ViTri
        fields = ["loai", "ma", "ten", "vi_tri_cha", "don_vi_quan_ly", "ten_phong", "suc_chua_hop", "con_su_dung",
                  "ghi_chu"]

    def __init__(self, *args, vi_tri_cho_phep=None, don_vi_cho_phep=None, **kwargs):
        super().__init__(*args, **kwargs)
        qs = ViTri.objects.filter(con_su_dung=True)
        if vi_tri_cho_phep is not None:
            qs = qs & vi_tri_cho_phep
        if self.instance.pk:
            qs = qs.exclude(pk__in={self.instance.pk} | self.instance.ds_id_hau_due())
        self.fields["vi_tri_cha"].queryset = qs.order_by("ma")
        self.fields["vi_tri_cha"].label_from_instance = lambda v: f"{v.ma} · {v.duong_dan}"
        dv = DonVi.objects.filter(con_hieu_luc=True)
        if don_vi_cho_phep is not None:
            dv = dv.filter(pk__in=don_vi_cho_phep)
        self.fields["don_vi_quan_ly"].queryset = dv

    def clean(self):
        cd = super().clean()
        if cd.get("loai") == ViTri.Loai.KHO and not cd.get("don_vi_quan_ly"):
            self.add_error("don_vi_quan_ly", "Kho phải có đơn vị quản lý.")
        return cd


class HopForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = Hop
        fields = ["loai", "ma", "vi_tri", "don_vi", "tu_ho_so", "den_ho_so", "ghi_chu", "con_su_dung"]

    def __init__(self, *args, vi_tri_cho_phep=None, **kwargs):
        super().__init__(*args, **kwargs)
        qs = ViTri.objects.filter(con_su_dung=True)
        if vi_tri_cho_phep is not None:
            qs = qs & vi_tri_cho_phep
        self.fields["vi_tri"].queryset = qs.order_by("ma")
        self.fields["vi_tri"].label_from_instance = lambda v: f"{v.ma} · {v.duong_dan}"
        self.fields["don_vi"].queryset = DonVi.objects.filter(con_hieu_luc=True)
        if self.instance.pk:
            # Đổi vị trí phải qua chức năng Di chuyển (có lý do, có lịch sử).
            del self.fields["vi_tri"]
        else:
            del self.fields["con_su_dung"]


class DiChuyenForm(FormBootstrap, forms.Form):
    den_vi_tri = forms.ModelChoiceField(label="Chuyển đến vị trí", queryset=ViTri.objects.none())
    ly_do = forms.CharField(label="Lý do", max_length=500)

    def __init__(self, *args, vi_tri_cho_phep=None, **kwargs):
        super().__init__(*args, **kwargs)
        qs = ViTri.objects.filter(con_su_dung=True)
        if vi_tri_cho_phep is not None:
            qs = qs & vi_tri_cho_phep
        self.fields["den_vi_tri"].queryset = qs.order_by("ma")
        self.fields["den_vi_tri"].label_from_instance = lambda v: f"{v.ma} · {v.duong_dan}"


class SoRaVaoForm(FormBootstrap, forms.ModelForm):
    class Meta:
        from .models import SoRaVaoKho

        model = SoRaVaoKho
        fields = ["kho", "ngay", "gio_vao", "gio_ra", "muc_dich", "ho_ten", "ghi_chu"]
        widgets = {"ngay": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "gio_vao": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
                   "gio_ra": forms.TimeInput(attrs={"type": "time"}, format="%H:%M")}

    def __init__(self, *args, ds_kho=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kho"].queryset = ds_kho
        self.fields["kho"].label_from_instance = lambda v: f"{v.ma} · {v.ten}"
        if "nguoi_nhan" in self.fields:
            from django.contrib.auth import get_user_model

            self.fields["nguoi_nhan"].queryset = get_user_model().objects.filter(is_active=True).order_by("ho_ten")
        self.fields["gio_ra"].help_text = "Để trống nếu chưa ra; ghi bổ sung một lần khi ra khỏi kho."


class SoChiaKhoaForm(FormBootstrap, forms.ModelForm):
    class Meta:
        from .models import SoBanGiaoChiaKhoa

        model = SoBanGiaoChiaKhoa
        fields = ["kho", "thoi_gian", "loai", "ly_do", "nguoi_quan_ly_kho", "nguoi_giu_du_phong", "dia_chi_gui",
                  "ghi_chu", "nguoi_nhan"]
        widgets = {"thoi_gian": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")}

    def __init__(self, *args, ds_kho=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kho"].queryset = ds_kho
        self.fields["kho"].label_from_instance = lambda v: f"{v.ma} · {v.ten}"
        if "nguoi_nhan" in self.fields:
            from django.contrib.auth import get_user_model

            self.fields["nguoi_nhan"].queryset = get_user_model().objects.filter(is_active=True).order_by("ho_ten")
