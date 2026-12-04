from django import forms

from apps.danh_muc.forms import kiem_tra_tep_pdf
from apps.tai_khoan.forms import FormBootstrap
from apps.to_chuc.models import DonVi

from .models import BienBanHuHong, PhieuYeuCau


class PhieuForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = PhieuYeuCau
        fields = ["ben_ngoai", "ho_ten", "chuc_vu", "don_vi", "co_quan", "giay_gioi_thieu", "giay_to_tuy_than",
                  "hinh_thuc", "muc_dich", "noi_dung", "so_luong", "han_tra", "so_van_ban", "da_duyet_van_ban", "van_ban_de_nghi",
                  "ghi_chu"]
        widgets = {"muc_dich": forms.Textarea(attrs={"rows": 2}), "noi_dung": forms.Textarea(attrs={"rows": 3}),
                   "ghi_chu": forms.Textarea(attrs={"rows": 2}),
                   "han_tra": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, lap_thay=False, nguoi_dung=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.lap_thay = lap_thay
        self.fields["don_vi"].queryset = DonVi.objects.filter(con_hieu_luc=True).order_by("ma")
        if not lap_thay:
            # Người dùng tự lập cho mình: họ tên, đơn vị lấy theo tài khoản.
            if nguoi_dung is not None:
                self.instance.ho_ten = nguoi_dung.ho_ten or nguoi_dung.username
                self.instance.don_vi_id = nguoi_dung.don_vi_id
                self.instance.ben_ngoai = False
                self.instance.nguoi_su_dung = nguoi_dung
            for ten in ("ben_ngoai", "ho_ten", "don_vi", "co_quan", "giay_gioi_thieu", "giay_to_tuy_than"):
                del self.fields[ten]

    def clean_van_ban_de_nghi(self):
        tep = self.cleaned_data.get("van_ban_de_nghi")
        if tep and hasattr(tep, "content_type"):
            kiem_tra_tep_pdf(tep)
        return tep


class TepPdfForm(FormBootstrap, forms.Form):
    tep = forms.FileField(label="Bản quét đã ký (PDF)")

    def clean_tep(self):
        return kiem_tra_tep_pdf(self.cleaned_data["tep"])


class BienBanForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = BienBanHuHong
        fields = ["loai", "ngay", "ho_ten", "chuc_vu", "dia_chi", "don_vi_cong_tac"]
        widgets = {"ngay": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}


class PhieuCongKhaiForm(FormBootstrap, forms.ModelForm):
    """Phiếu do người không có tài khoản lập (chỉ cán bộ trong Agribank; người ngoài liên hệ cán bộ lưu trữ).

    Không cho tải tệp lên khi không đăng nhập.
    """

    class Meta:
        model = PhieuYeuCau
        fields = ["ho_ten", "chuc_vu", "don_vi", "so_dien_thoai", "hinh_thuc", "muc_dich", "noi_dung", "so_luong",
                  "han_tra", "so_van_ban", "da_duyet_van_ban"]
        widgets = {"muc_dich": forms.Textarea(attrs={"rows": 2}), "noi_dung": forms.Textarea(attrs={"rows": 4}),
                   "han_tra": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["don_vi"].queryset = DonVi.objects.filter(con_hieu_luc=True).order_by("ma")
        for ten in ("chuc_vu", "don_vi", "so_dien_thoai"):
            self.fields[ten].required = True
        self.fields["da_duyet_van_ban"].required = True
