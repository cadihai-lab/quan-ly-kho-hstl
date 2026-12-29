from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import F
from django.utils import timezone

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip
from apps.nhat_ky.models import NhatKyHeThong
from apps.to_chuc.models import DonVi

from .models import NguoiDung, PhanCong, Quyen, VaiTro


class FormBootstrap:
    """Gắn class CSS Bootstrap cho mọi ô nhập."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            w = field.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs.setdefault("class", "form-check-input")
            elif isinstance(w, forms.CheckboxSelectMultiple):
                pass
            elif isinstance(w, forms.Select):
                w.attrs.setdefault("class", "form-select")
            else:
                w.attrs.setdefault("class", "form-control")


class DangNhapForm(FormBootstrap, AuthenticationForm):
    error_messages = {
        "invalid_login": "Tên đăng nhập hoặc mật khẩu không đúng.",
        "inactive": "Tài khoản đã bị khóa. Liên hệ quản trị hệ thống.",
        "tam_khoa": "Tài khoản đang tạm khóa do nhập sai mật khẩu nhiều lần. Thử lại sau %(phut)s phút.",
    }

    def clean(self):
        ten = (self.cleaned_data.get("username") or "").strip()
        user = NguoiDung.objects.filter(username__iexact=ten).first()
        if user is not None and user.dang_bi_tam_khoa():
            con_lai = max(1, int((user.khoa_den - timezone.now()).total_seconds() // 60) + 1)
            nhat_ky.ghi(
                NhatKyHeThong.HanhDong.DANG_NHAP_SAI,
                nguoi_dung=user,
                dia_chi_ip=lay_ip(self.request),
                mo_ta="Thử đăng nhập khi tài khoản đang tạm khóa",
            )
            raise forms.ValidationError(self.error_messages["tam_khoa"], code="tam_khoa", params={"phut": con_lai})
        try:
            ket_qua = super().clean()
        except forms.ValidationError:
            self._ghi_nhan_sai(ten, user)
            raise
        # Bỏ trống mật khẩu thì chưa xác thực gì: không được xóa số lần đã nhập sai
        if self.get_user() is not None and (user.so_lan_dang_nhap_sai or user.khoa_den):
            NguoiDung.objects.filter(pk=user.pk).update(so_lan_dang_nhap_sai=0, khoa_den=None)
        return ket_qua

    def _ghi_nhan_sai(self, ten, user):
        ip = lay_ip(self.request)
        if user is None:
            nhat_ky.ghi(NhatKyHeThong.HanhDong.DANG_NHAP_SAI, ten_dang_nhap=ten, dia_chi_ip=ip,
                        mo_ta="Tên đăng nhập không tồn tại")
            return
        NguoiDung.objects.filter(pk=user.pk).update(so_lan_dang_nhap_sai=F("so_lan_dang_nhap_sai") + 1)
        user.refresh_from_db(fields=["so_lan_dang_nhap_sai"])
        nhat_ky.ghi(NhatKyHeThong.HanhDong.DANG_NHAP_SAI, nguoi_dung=user, dia_chi_ip=ip,
                    mo_ta=f"Sai mật khẩu lần {user.so_lan_dang_nhap_sai}")
        if user.so_lan_dang_nhap_sai >= settings.SO_LAN_SAI_TOI_DA:
            khoa_den = timezone.now() + timedelta(minutes=settings.PHUT_KHOA_TAI_KHOAN)
            NguoiDung.objects.filter(pk=user.pk).update(khoa_den=khoa_den, so_lan_dang_nhap_sai=0)
            nhat_ky.ghi(NhatKyHeThong.HanhDong.TAM_KHOA, nguoi_dung=user, dia_chi_ip=ip,
                        mo_ta=f"Tạm khóa {settings.PHUT_KHOA_TAI_KHOAN} phút")


class NguoiDungForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = NguoiDung
        fields = ["username", "ho_ten", "chuc_vu", "don_vi", "email"]
        labels = {"username": "Tên đăng nhập", "email": "Thư điện tử"}

    def __init__(self, *args, don_vi_cho_phep=None, **kwargs):
        super().__init__(*args, **kwargs)
        qs = DonVi.objects.filter(con_hieu_luc=True)
        if don_vi_cho_phep is not None:
            qs = qs & don_vi_cho_phep
        self.fields["don_vi"].queryset = qs
        self.fields["don_vi"].required = True
        self.fields["ho_ten"].required = True

    def clean_username(self):
        ten = self.cleaned_data["username"].strip().lower()
        if NguoiDung.objects.filter(username__iexact=ten).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Tên đăng nhập đã tồn tại.")
        return ten


class MatKhauTamForm(FormBootstrap, forms.Form):
    mat_khau = forms.CharField(label="Mật khẩu tạm", widget=forms.PasswordInput, strip=False)
    nhap_lai = forms.CharField(label="Nhập lại mật khẩu tạm", widget=forms.PasswordInput, strip=False)

    def __init__(self, *args, nguoi_dung=None, **kwargs):
        self.nguoi_dung = nguoi_dung
        super().__init__(*args, **kwargs)

    def clean(self):
        cd = super().clean()
        if cd.get("mat_khau") != cd.get("nhap_lai"):
            raise forms.ValidationError("Hai lần nhập mật khẩu không khớp.")
        if cd.get("mat_khau"):
            password_validation.validate_password(cd["mat_khau"], self.nguoi_dung)
        return cd


class TaoNguoiDungForm(NguoiDungForm):
    mat_khau = forms.CharField(label="Mật khẩu tạm", widget=forms.PasswordInput, strip=False,
                               help_text="Người dùng phải đổi mật khẩu ở lần đăng nhập đầu tiên.")

    def clean_mat_khau(self):
        mk = self.cleaned_data["mat_khau"]
        tam = NguoiDung(username=self.cleaned_data.get("username", ""), ho_ten=self.cleaned_data.get("ho_ten", ""))
        password_validation.validate_password(mk, tam)
        return mk


class PhanCongForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = PhanCong
        fields = ["vai_tro", "don_vi_pham_vi", "bao_gom_don_vi_con", "tu_ngay", "den_ngay", "van_ban_phan_cong"]
        widgets = {
            "tu_ngay": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "den_ngay": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["don_vi_pham_vi"].queryset = DonVi.objects.filter(con_hieu_luc=True)
        self.fields["don_vi_pham_vi"].empty_label = "Toàn chi nhánh"


class VaiTroQuyenForm(forms.ModelForm):
    class Meta:
        model = VaiTro
        fields = ["ten", "mo_ta", "quyen"]
        widgets = {"quyen": forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["quyen"].queryset = Quyen.objects.all()
        self.fields["ten"].widget.attrs["class"] = "form-control"
        self.fields["mo_ta"].widget.attrs.update({"class": "form-control", "rows": 3})
