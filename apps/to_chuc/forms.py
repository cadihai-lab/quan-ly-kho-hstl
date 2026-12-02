from django import forms

from apps.tai_khoan.forms import FormBootstrap

from .models import DonVi


class DonViForm(FormBootstrap, forms.ModelForm):
    class Meta:
        model = DonVi
        fields = ["ma", "ten", "loai", "don_vi_cha", "thu_tu", "con_hieu_luc"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = DonVi.objects.all()
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        self.fields["don_vi_cha"].queryset = qs

    def clean_ma(self):
        ma = self.cleaned_data["ma"].strip().upper()
        if DonVi.objects.filter(ma__iexact=ma).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Mã đơn vị đã tồn tại.")
        return ma
