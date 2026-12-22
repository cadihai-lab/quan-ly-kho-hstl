import re

from django.core.exceptions import ValidationError
from django.db import models


def ten_in_mau(ten):
    """Tên đơn vị ghi ở đầu mẫu biểu: bỏ chữ "Agribank" đứng đầu vì hai dòng trên đã ghi đủ tên Ngân hàng
    (chi nhánh yêu cầu 08/12/2026). Tên lưu trong dữ liệu giữ nguyên."""
    return re.sub(r"^\s*agribank\s+", "", ten or "", flags=re.IGNORECASE)


class DonVi(models.Model):
    """Đơn vị, bộ phận trong chi nhánh (phòng, phòng giao dịch, tổ...).

    Cơ cấu (chi nhánh yêu cầu 22/12/2026): Agribank CN Khánh Hòa là đơn vị chung, dưới có Hội sở và các chi nhánh
    loại II. Hội sở gồm Ban Giám đốc (cũng là Ban Giám đốc Agribank CN Khánh Hòa) và các phòng nghiệp vụ. Hội sở không
    phải một chi nhánh riêng: phông, mẫu biểu, phân quyền của Hội sở vẫn đứng tên Agribank CN Khánh Hòa.

    Không xóa đơn vị: khi đơn vị giải thể hoặc sáp nhập, đặt con_hieu_luc = False
    để giữ nguyên liên kết với hồ sơ đã nộp (QĐ 424 Đ35: không phân tán phông).
    """

    class Loai(models.TextChoices):
        CHI_NHANH = "CHI_NHANH", "Chi nhánh"
        HOI_SO = "HOI_SO", "Hội sở"
        PHONG = "PHONG", "Phòng"
        PHONG_GIAO_DICH = "PGD", "Phòng giao dịch"
        TO = "TO", "Tổ"
        KHAC = "KHAC", "Khác"

    ma = models.CharField("Mã đơn vị", max_length=20, unique=True)
    ten = models.CharField("Tên đơn vị", max_length=255)
    loai = models.CharField("Loại", max_length=20, choices=Loai.choices, default=Loai.PHONG)
    don_vi_cha = models.ForeignKey(
        "self",
        verbose_name="Đơn vị cấp trên",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="don_vi_con",
    )
    thu_tu = models.PositiveIntegerField("Thứ tự hiển thị", default=0)
    con_hieu_luc = models.BooleanField("Còn hoạt động", default=True)
    ngay_tao = models.DateTimeField(auto_now_add=True)
    ngay_cap_nhat = models.DateTimeField(auto_now=True)

    @property
    def ten_tren_mau(self):
        """Tên ghi ở dòng "TÊN ĐƠN VỊ" của mẫu biểu QT 2719: chi nhánh chứa đơn vị này (phòng thì lấy chi nhánh
        cấp trên), không có chi nhánh thì lấy đơn vị cấp cao nhất. Chi nhánh yêu cầu 05/12/2026."""
        dv, da_qua = self, set()
        while dv is not None and dv.pk not in da_qua:
            if dv.loai == self.Loai.CHI_NHANH:
                return ten_in_mau(dv.ten)
            da_qua.add(dv.pk)
            if dv.don_vi_cha_id is None:
                return ten_in_mau(dv.ten)
            dv = dv.don_vi_cha
        return ten_in_mau(self.ten)

    @property
    def ten_phong_tren_mau(self):
        """Tên phòng ghi dưới tên chi nhánh ở đầu mẫu biểu; để trống nếu đơn vị là chi nhánh."""
        return "" if self.loai == self.Loai.CHI_NHANH else self.ten

    class Meta:
        verbose_name = "Đơn vị"
        verbose_name_plural = "Đơn vị"
        ordering = ["thu_tu", "ma"]
        default_permissions = ()

    def __str__(self):
        return f"{self.ma} - {self.ten}"

    @classmethod
    def ds_id_loc_theo_id(cls, pk):
        """Như ds_id_loc, nhận id lấy từ tham số trên đường dẫn; id không có thật thì không khớp hồ sơ nào."""
        dv = cls.objects.filter(pk=pk).first()
        return dv.ds_id_loc() if dv else set()

    def clean(self):
        super().clean()
        self.ma = (self.ma or "").strip().upper()
        if self.pk and self.don_vi_cha_id:
            if self.don_vi_cha_id == self.pk or self.don_vi_cha_id in self.ds_id_hau_due():
                raise ValidationError({"don_vi_cha": "Không được chọn chính đơn vị này hoặc đơn vị cấp dưới làm cấp trên."})
        cha = self.don_vi_cha if self.don_vi_cha_id else None
        if self.loai == self.Loai.HOI_SO:
            if cha is None or cha.loai != self.Loai.CHI_NHANH:
                raise ValidationError({"don_vi_cha": "Hội sở phải trực thuộc một chi nhánh."})
            if DonVi.objects.filter(loai=self.Loai.HOI_SO, don_vi_cha=cha).exclude(pk=self.pk).exists():
                raise ValidationError({"loai": f"{cha.ten} đã có Hội sở."})
        if self.loai == self.Loai.CHI_NHANH and cha is not None and cha.loai != self.Loai.CHI_NHANH:
            raise ValidationError({"don_vi_cha": "Chi nhánh phải trực thuộc chi nhánh cấp trên, không thuộc Hội sở "
                                                 "hay phòng."})

    def ds_id_hau_due(self):
        """Trả về tập id của mọi đơn vị cấp dưới (không gồm chính nó)."""
        ket_qua = set()
        dang_xet = [self.pk]
        while dang_xet:
            con = list(DonVi.objects.filter(don_vi_cha_id__in=dang_xet).values_list("id", flat=True))
            con = [i for i in con if i not in ket_qua]
            ket_qua.update(con)
            dang_xet = con
        return ket_qua

    @property
    def ten_loai(self):
        """Loại hiển thị ở danh sách đơn vị: chi nhánh trực thuộc chi nhánh khác là chi nhánh loại II."""
        if self.loai == self.Loai.CHI_NHANH and self.don_vi_cha_id:
            return "Chi nhánh loại II"
        return self.get_loai_display()

    def ds_id_loc(self):
        """Id đơn vị khi lọc, thống kê theo đơn vị này: chọn chi nhánh hoặc Hội sở là lấy mọi đơn vị bên dưới (chọn
        Agribank CN Khánh Hòa là toàn bộ Hội sở và các chi nhánh loại II); chọn phòng thì chỉ phòng đó. Đây chỉ là
        bộ lọc: nơi gọi phải tự giới hạn theo phạm vi phân quyền."""
        if self.loai in (self.Loai.CHI_NHANH, self.Loai.HOI_SO):
            return self.ds_id_hau_due() | {self.pk}
        return {self.pk}

    def chi_nhanh(self):
        """Chi nhánh chứa đơn vị này (chính nó nếu là chi nhánh); không có thì lấy đơn vị cấp cao nhất."""
        dv, da_qua = self, set()
        while dv.loai != self.Loai.CHI_NHANH and dv.don_vi_cha_id and dv.pk not in da_qua:
            da_qua.add(dv.pk)
            dv = dv.don_vi_cha
        return dv

    def ds_id_cua_chi_nhanh(self):
        """Id đơn vị thuộc riêng chi nhánh này: chính nó và cấp dưới, không gồm chi nhánh cấp dưới và đơn vị của
        các chi nhánh đó (mỗi chi nhánh là một khối riêng)."""
        ket_qua, dang_xet = {self.pk}, [self.pk]
        while dang_xet:
            con = list(DonVi.objects.filter(don_vi_cha_id__in=dang_xet).exclude(loai=self.Loai.CHI_NHANH)
                       .values_list("id", flat=True))
            con = [i for i in con if i not in ket_qua]
            ket_qua.update(con)
            dang_xet = con
        return ket_qua

    def delete(self, *args, **kwargs):
        raise ValidationError("Không được xóa đơn vị. Hãy chuyển sang trạng thái ngừng hoạt động.")
