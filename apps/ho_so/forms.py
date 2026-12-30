from django import forms

from apps.danh_muc.forms import kiem_tra_tep_pdf
from apps.danh_muc.models import BangDanhMuc, LoaiHoSo
from apps.tai_khoan.forms import FormBootstrap
from apps.tai_khoan.models import NguoiDung
from apps.to_chuc.models import DonVi

from .models import DotNhapKho, DotNopLuu, HoSo, Phong


class LoaiHoSoChoice(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.ma} · {obj.ten} ({obj.thoi_han_hien_thi})"


class HoSoForm(FormBootstrap, forms.ModelForm):
    loai_ho_so = LoaiHoSoChoice(label="Loại hồ sơ theo danh mục", queryset=LoaiHoSo.objects.none())

    class Meta:
        model = HoSo
        fields = ["loai_ho_so", "ma", "tieu_de", "ngay_mo", "thoi_gian_bat_dau", "thoi_gian_ket_thuc", "hinh_thuc",
                  "so_to_trang", "tap_so", "tong_so_tap", "ghi_chu"]
        widgets = {"tieu_de": forms.Textarea(attrs={"rows": 3}),
                   "ngay_mo": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "thoi_gian_bat_dau": forms.TextInput(attrs={"placeholder": "15/03/2024, 03/2024 hoặc 2024"}),
                   "thoi_gian_ket_thuc": forms.TextInput(attrs={"placeholder": "15/03/2024, 03/2024 hoặc 2024"})}

    def __init__(self, *args, sua_loai=True, du_lieu_cu=False, dang_lap=False, **kwargs):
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
        elif not dang_lap:  # hồ sơ phòng đang lập (chưa vào đợt): các mục này bắt buộc khi kết thúc hồ sơ
            for ten in ("ma", "thoi_gian_bat_dau", "thoi_gian_ket_thuc", "so_to_trang"):
                self.fields[ten].required = True
        if not du_lieu_cu and self.instance.trang_thai == HoSo.TrangThai.NHAP:
            # Quyết định 05/12/2026: ký hiệu thông tin do cán bộ lưu trữ ghi khi tiếp nhận; phòng để trống.
            del self.fields["ma"]
        self.fields["loai_ho_so"].queryset = LoaiHoSo.objects.filter(
            bang__trang_thai=BangDanhMuc.TrangThai.HIEU_LUC).order_by("stt")
        cu = self.instance.loai_ho_so if self.instance.loai_ho_so_id else None
        if cu is not None and sua_loai and cu.bang.trang_thai != BangDanhMuc.TrangThai.HIEU_LUC:
            # Danh mục đã có bản sửa đổi: chọn sẵn mục cùng số ký hiệu để người lập không phải tìm lại.
            moi = self.fields["loai_ho_so"].queryset.filter(ma=cu.ma).first()
            self.initial["loai_ho_so"] = moi.pk if moi else None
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
    # data-keo-tha: ô kéo thả tệp (static/js/keo_tha.js); data-tu-gui: thả tệp là gửi luôn để xem trước.
    tep = forms.FileField(label="Tệp danh sách hồ sơ (.xlsx hoặc .csv)",
                          widget=forms.ClearableFileInput(attrs={"data-keo-tha": "", "data-tu-gui": ""}))


class MoHoSoExcelForm(FormBootstrap, forms.Form):
    tep = forms.FileField(label="Tệp danh sách hồ sơ cần mở", widget=forms.ClearableFileInput(attrs={
        "data-keo-tha": "", "data-tu-gui": "", "accept": ".xlsx,.xlsm,.xltx,.xltm,.xls,.ods,.csv,.tsv,.txt,.xml,.htm,.html"}))


class PhongForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = Phong
        fields = ["so", "ten", "don_vi", "con_su_dung"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["don_vi"].queryset = DonVi.objects.filter(con_hieu_luc=True).order_by("ma")
        self.fields["so"].help_text = "Số phông do lưu trữ quy định, ví dụ 01."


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


class ThoiHanForm(FormBootstrap, forms.Form):
    """Thời hạn mới cho một hoặc nhiều hồ sơ. Không có giá trị mặc định: người sửa tự chọn và ghi căn cứ."""

    CACH = [("DANH_MUC", "Theo mục danh mục đang hiệu lực"), ("NHAP_TAY", "Nhập tay (Vĩnh viễn hoặc số năm)")]
    cach = forms.ChoiceField(label="Cách xác định thời hạn", choices=CACH, widget=forms.RadioSelect)
    loai_ho_so = LoaiHoSoChoice(label="Mục danh mục", queryset=LoaiHoSo.objects.none(), required=False,
                                help_text="Chọn mục thì hồ sơ được gắn luôn vào loại hồ sơ đó.")
    thoi_han = forms.ChoiceField(label="Thời hạn", required=False, choices=[
        ("", "---"), (LoaiHoSo.LoaiThoiHan.VINH_VIEN, "Vĩnh viễn"), (LoaiHoSo.LoaiThoiHan.SO_NAM, "Số năm")])
    so_nam = forms.IntegerField(label="Số năm", required=False)
    can_cu = forms.CharField(label="Căn cứ", max_length=300,
                             help_text="Ví dụ: Mục 1203 QĐ 1876/QĐ-NHNo.KH-TH; Theo bìa hồ sơ; Văn bản số ...")
    xong_ra_soat = forms.BooleanField(label="Đã rà soát xong (xóa nội dung 'Cần rà soát')", required=False)

    def __init__(self, *args, **kwargs):
        from django.conf import settings

        super().__init__(*args, **kwargs)
        self.fields["cach"].widget.attrs["class"] = "form-check-input"
        self.fields["loai_ho_so"].queryset = LoaiHoSo.objects.filter(
            bang__trang_thai=BangDanhMuc.TrangThai.HIEU_LUC).select_related("bang").order_by("stt")
        self.lo, self.hi = settings.THOI_HAN_NAM_TOI_THIEU, settings.THOI_HAN_NAM_TOI_DA
        from django.core.validators import MaxValueValidator, MinValueValidator

        self.fields["so_nam"].validators += [MinValueValidator(self.lo), MaxValueValidator(self.hi)]
        self.fields["so_nam"].widget.attrs.update({"min": self.lo, "max": self.hi})
        self.fields["so_nam"].help_text = f"Từ {self.lo} đến {self.hi} năm (QĐ 424 Đ9)."
        self.co_danh_muc = self.fields["loai_ho_so"].queryset.exists()

    def clean(self):
        d = super().clean()
        if d.get("cach") == "DANH_MUC":
            if not d.get("loai_ho_so"):
                self.add_error("loai_ho_so", "Chọn mục danh mục." if self.co_danh_muc
                               else "Chưa có danh mục nào đang hiệu lực; dùng cách nhập tay.")
            d["thoi_han"], d["so_nam"] = None, None
        elif d.get("cach") == "NHAP_TAY":
            d["loai_ho_so"] = None
            if not d.get("thoi_han"):
                self.add_error("thoi_han", "Chọn Vĩnh viễn hoặc Số năm.")
            elif (d["thoi_han"] == LoaiHoSo.LoaiThoiHan.SO_NAM and not d.get("so_nam")
                  and "so_nam" not in self.errors):
                self.add_error("so_nam", "Nhập số năm.")
            elif d["thoi_han"] == LoaiHoSo.LoaiThoiHan.VINH_VIEN:
                d["so_nam"] = None
        return d

    def gia_tri(self):
        d = self.cleaned_data
        return {"loai_ho_so": d.get("loai_ho_so"), "loai": d.get("thoi_han") or None, "so_nam": d.get("so_nam"),
                "can_cu": d["can_cu"], "xong_ra_soat": d.get("xong_ra_soat", False)}

    def hien_thi_moi(self):
        from .thoi_han import thoi_han_moi

        g = self.gia_tri()
        return thoi_han_moi(g["loai_ho_so"], g["loai"], g["so_nam"])[2]


# ---------------- Phòng lập hồ sơ (QT 2719 Điều 5, mẫu M01–M03) ----------------

class MoHoSoForm(FormBootstrap, forms.ModelForm):
    """Bước 1: mở hồ sơ khi bắt đầu công việc: tên đơn vị, ngày mở, tiêu đề.

    Ký hiệu thông tin (mã hồ sơ) không có ở đây: cán bộ lưu trữ ghi khi tiếp nhận (quyết định 05/12/2026).
    """

    loai_ho_so = LoaiHoSoChoice(label="Loại hồ sơ theo danh mục", queryset=LoaiHoSo.objects.none())

    class Meta:
        model = HoSo
        fields = ["don_vi", "loai_ho_so", "tieu_de", "ngay_mo", "hinh_thuc", "ghi_chu"]
        widgets = {"tieu_de": forms.Textarea(attrs={"rows": 3}),
                   "ngay_mo": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "ghi_chu": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, don_vi_cho_phep=None, **kwargs):
        super().__init__(*args, **kwargs)
        qs = DonVi.objects.filter(con_hieu_luc=True)
        if don_vi_cho_phep is not None:
            qs = qs.filter(pk__in=don_vi_cho_phep)
        self.fields["don_vi"].queryset = qs
        self.fields["ngay_mo"].required = True
        self.fields["loai_ho_so"].queryset = LoaiHoSo.objects.filter(
            bang__trang_thai=BangDanhMuc.TrangThai.HIEU_LUC).order_by("stt")


class VanBanForm(FormBootstrap, forms.ModelForm):
    class Meta:
        from .models import VanBanHoSo

        model = VanBanHoSo
        fields = ["stt", "so_ky_hieu", "ngay", "trich_yeu", "tac_gia", "to_so", "ghi_chu"]
        widgets = {"ngay": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "trich_yeu": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, ho_so=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.ho_so = ho_so

    def clean_stt(self):
        stt = self.cleaned_data["stt"]
        if self.ho_so is not None and self.ho_so.van_ban.filter(stt=stt).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Số TT này đã có trong hồ sơ.")
        return stt


class KetThucHoSoForm(FormBootstrap, forms.ModelForm):
    """Bước 4: kết thúc hồ sơ. Các trường của hồ sơ (tiêu đề, thời gian, số tờ) cùng chứng từ kết thúc.

    Ký hiệu thông tin do cán bộ lưu trữ ghi khi tiếp nhận (quyết định 05/12/2026), phòng không ghi.
    """

    tieu_de = forms.CharField(label="Tiêu đề hồ sơ", widget=forms.Textarea(attrs={"rows": 3}))
    thoi_gian_bat_dau = forms.CharField(label="Thời gian bắt đầu", max_length=10,
                                        help_text="Ngày sớm nhất của tài liệu trong hồ sơ: 15/03/2024, 03/2024 "
                                                  "hoặc 2024.")
    thoi_gian_ket_thuc = forms.CharField(label="Thời gian kết thúc", max_length=10,
                                         help_text="Ngày muộn nhất của tài liệu trong hồ sơ.")
    so_to_trang = forms.IntegerField(label="Hồ sơ/đơn vị bảo quản này gồm có (số tờ)", min_value=1)

    class Meta:
        from .models import ChungTuKetThuc

        model = ChungTuKetThuc
        fields = ["ghi_muc_luc", "tu_so", "den_so", "so_trung", "so_khuyet", "dac_diem", "ngay_lap", "phan_bo_sung"]
        widgets = {"ngay_lap": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
                   "dac_diem": forms.Textarea(attrs={"rows": 2}), "phan_bo_sung": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, ho_so, **kwargs):
        super().__init__(*args, **kwargs)
        self.ho_so = ho_so
        for ten in ("tieu_de", "thoi_gian_bat_dau", "thoi_gian_ket_thuc", "so_to_trang"):
            self.fields[ten].initial = getattr(ho_so, ten)
        # sắp các trường của hồ sơ lên đầu
        self.order_fields(["tieu_de", "thoi_gian_bat_dau", "thoi_gian_ket_thuc", "so_to_trang"])

    def clean(self):
        cd = super().clean()
        hs = self.ho_so
        for ten in ("tieu_de", "thoi_gian_bat_dau", "thoi_gian_ket_thuc", "so_to_trang"):
            if ten in cd:
                setattr(hs, ten, cd[ten].strip() if isinstance(cd[ten], str) else cd[ten])
        try:
            hs.full_clean(exclude=["nguoi_tao", "loai_ho_so", "don_vi"])
        except forms.ValidationError as e:
            for k, v in e.message_dict.items():
                self.add_error(k if k in self.fields else None, v)
        return cd


class MoHoSoCongKhaiForm(MoHoSoForm):
    """Mở hồ sơ không đăng nhập (chỉ mạng nội bộ): thêm danh tính tự khai của người mở."""

    ho_ten = forms.CharField(label="Họ và tên người mở hồ sơ", max_length=150)
    chuc_vu = forms.CharField(label="Chức vụ", max_length=150, required=False)
    so_dien_thoai = forms.RegexField(label="Số điện thoại", regex=r"^[0-9 +.()-]{8,20}$", max_length=20,
                                     error_messages={"invalid": "Số điện thoại chưa đúng."})

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for ten in ("ho_ten", "chuc_vu", "so_dien_thoai"):
            self.fields[ten].widget.attrs.setdefault("class", "form-control")
