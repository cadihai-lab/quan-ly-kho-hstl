from django import forms
from django.utils import timezone

from apps.danh_muc.forms import kiem_tra_tep_pdf
from apps.ho_so.models import Phong
from apps.tai_khoan.forms import FormBootstrap
from apps.tai_khoan.phan_quyen import pham_vi_hop_nhat
from apps.to_chuc.models import DonVi

from .models import DotXetHuy, TepDot, ThanhVienHoiDong

NGAY = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class DotForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = DotXetHuy
        fields = ["ten", "nam_xet", "chi_nhanh", "phong", "ten_phong_khoi", "thuoc_doi_tuong_tham_dinh",
                  "tm_hinh_thanh", "tm_tong_so_xac_dinh", "tm_tong_so_chinh_ly", "tm_thoi_gian",
                  "tm_nhom_het_han", "tm_nhom_trung_lap", "tm_nhom_khac"]
        widgets = {k: forms.Textarea(attrs={"rows": 2}) for k in
                   ("tm_hinh_thanh", "tm_nhom_het_han", "tm_nhom_trung_lap", "tm_nhom_khac")}

    def __init__(self, *args, sua_pham_vi=True, nguoi_dung=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["phong"].queryset = Phong.objects.order_by("so")
        # Chi nhánh: chỉ chọn trong phạm vi của người lập (mỗi chi nhánh là một khối riêng).
        cn = DonVi.objects.filter(loai="CHI_NHANH", con_hieu_luc=True).order_by("ma")
        if nguoi_dung is not None:
            pv = pham_vi_hop_nhat(nguoi_dung, ("xet_huy.lap",))
            if pv is not None:
                cn = cn.filter(id__in=pv)
        self.fields["chi_nhanh"].queryset = cn
        self.fields["chi_nhanh"].required = False
        self.fields["chi_nhanh"].empty_label = None if cn.count() == 1 else "---------"
        if not self.instance.pk:
            self.initial.setdefault("nam_xet", timezone.localdate().year)
        if not sua_pham_vi:
            # Đã có hồ sơ trong danh mục: không đổi năm xét, phông.
            del self.fields["nam_xet"], self.fields["phong"], self.fields["chi_nhanh"]

    def clean_chi_nhanh(self):
        cn = self.cleaned_data.get("chi_nhanh")
        if cn is None:
            ds = list(self.fields["chi_nhanh"].queryset[:2])
            if len(ds) == 1:  # chỉ có một chi nhánh trong phạm vi: dùng luôn
                return ds[0]
            raise forms.ValidationError("Chọn chi nhánh của đợt xét hủy.")
        return cn

    def clean_nam_xet(self):
        nam = self.cleaned_data["nam_xet"]
        if nam > timezone.localdate().year:
            raise forms.ValidationError("Năm xét hủy không được sau năm hiện tại.")
        return nam


class HoiDongForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = DotXetHuy
        fields = ["qd_hoi_dong_so", "ngay_hop", "noi_hop", "can_cu_hop", "y_kien_hop", "bieu_quyet"]
        widgets = {"ngay_hop": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
                   "y_kien_hop": forms.Textarea(attrs={"rows": 8})}

    def clean_ngay_hop(self):
        v = self.cleaned_data.get("ngay_hop")
        if v and v > timezone.now():
            raise forms.ValidationError("Thời gian họp không được sau hiện tại.")
        return v


class ThanhVienForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = ThanhVienHoiDong
        fields = ["nguoi_dung", "ho_ten", "chuc_vu", "vai_tro"]

    def __init__(self, *args, dot, **kwargs):
        super().__init__(*args, **kwargs)
        from .dich_vu import tai_khoan_chon_duoc

        o = self.fields["nguoi_dung"]
        o.queryset = tai_khoan_chon_duoc(dot)
        o.empty_label = "Chưa có tài khoản"
        o.label_from_instance = lambda u: " - ".join(
            x for x in (u.ho_ten or u.username, u.chuc_vu, u.don_vi.ten if u.don_vi_id else "", u.username) if x)
        # Chọn tài khoản thì được bỏ trống họ tên, chức vụ: lấy theo tài khoản.
        self.fields["ho_ten"].required = self.fields["chuc_vu"].required = False
        self.fields["ho_ten"].widget.attrs["placeholder"] = "Để trống: lấy theo tài khoản"
        self.fields["chuc_vu"].widget.attrs["placeholder"] = "Để trống: lấy theo tài khoản"
        self.fields["vai_tro"].initial = ThanhVienHoiDong.VaiTro.UY_VIEN

    def clean(self):
        d = super().clean()
        u = d.get("nguoi_dung")
        if u:
            d["ho_ten"] = d.get("ho_ten") or u.ho_ten or u.username
            d["chuc_vu"] = d.get("chuc_vu") or ", ".join(x for x in (u.chuc_vu, u.don_vi.ten if u.don_vi_id else "")
                                                         if x)
        if not d.get("ho_ten") or not d.get("chuc_vu"):
            raise forms.ValidationError("Chọn tài khoản, hoặc ghi đủ họ tên và chức vụ.")
        return d


class TepForm(FormBootstrap, forms.Form):
    loai = forms.ChoiceField(choices=TepDot.Loai.choices)
    tep = forms.FileField(label="Bản quét (PDF)")

    def clean_tep(self):
        return kiem_tra_tep_pdf(self.cleaned_data["tep"])


class QuyetDinhForm(FormBootstrap, forms.Form):
    so = forms.CharField(label="Số quyết định hủy", max_length=60)
    ngay = forms.DateField(label="Ngày quyết định", widget=NGAY)
    nguoi_ky = forms.CharField(label="Người ký (họ tên, chức vụ)", max_length=200)


class BanGiaoForm(FormBootstrap, forms.Form):
    ngay = forms.DateField(label="Ngày bàn giao", widget=NGAY)
    ben_giao = forms.CharField(label="Bên giao (lưu trữ hiện hành): mỗi dòng họ tên - chức vụ",
                               widget=forms.Textarea(attrs={"rows": 2}))
    ben_nhan = forms.CharField(label="Bên nhận (đại diện Hội đồng): mỗi dòng họ tên - chức vụ",
                               widget=forms.Textarea(attrs={"rows": 2}))


class DaHuyForm(FormBootstrap, forms.Form):
    ngay = forms.DateField(label="Ngày hủy", widget=NGAY)
    noi = forms.CharField(label="Nơi tiêu hủy", max_length=255)
    phuong_phap = forms.CharField(label="Phương pháp hủy (nghiền bột giấy, cắt nhỏ…)", max_length=255)
    thanh_phan = forms.CharField(label="Thành phần tham gia (mỗi dòng: họ tên - đơn vị)",
                                 widget=forms.Textarea(attrs={"rows": 4}))
