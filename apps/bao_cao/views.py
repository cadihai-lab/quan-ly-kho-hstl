from datetime import date
from urllib.parse import urlencode

from django import forms
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.forms import FormBootstrap
from apps.tai_khoan.phan_quyen import _pham_vi_cua, co_quyen, phan_cong_hieu_luc, tu_choi
from apps.to_chuc.models import DonVi

from . import dich_vu

QUYEN_XEM = "bao_cao.xem"
NGAY = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class KyForm(FormBootstrap, forms.Form):
    tu = forms.DateField(label="Từ ngày", widget=NGAY)
    den = forms.DateField(label="Đến ngày", widget=NGAY)
    don_vi = forms.ModelChoiceField(label="Đơn vị hình thành hồ sơ", queryset=DonVi.objects.order_by("ma"),
                                    required=False, empty_label="Toàn chi nhánh")

    def __init__(self, *a, pham_vi=None, **kw):
        super().__init__(*a, **kw)
        if pham_vi is not None:  # người dùng chỉ được xem số liệu của các đơn vị trong phạm vi phân quyền
            self.fields["don_vi"].queryset = DonVi.objects.filter(id__in=pham_vi).order_by("ma")
            self.fields["don_vi"].empty_label = "Toàn bộ đơn vị của tôi"

    def clean(self):
        d = super().clean()
        if d.get("tu") and d.get("den") and d["tu"] > d["den"]:
            raise forms.ValidationError("Từ ngày phải trước hoặc bằng đến ngày.")
        return d


def _so_lieu(request):
    hom_nay = timezone.localdate()
    pham_vi = _pham_vi_cua(phan_cong_hieu_luc(request.user), QUYEN_XEM)  # None: toàn chi nhánh
    form = KyForm(request.GET or {"tu": date(hom_nay.year, 1, 1), "den": hom_nay}, pham_vi=pham_vi)
    if not form.is_valid():
        return form, None
    tu, den, dv = form.cleaned_data["tu"], form.cleaned_data["den"], form.cleaned_data["don_vi"]
    dvs = pham_vi  # tập đơn vị được tính; None là toàn chi nhánh
    if dv:  # chọn chi nhánh hoặc Hội sở: cộng mọi đơn vị bên dưới, chỉ trong phạm vi được phân quyền
        dvs = dv.ds_id_loc() if pham_vi is None else dv.ds_id_loc() & set(pham_vi)
    theo_dv, tong_dv = dich_vu.theo_don_vi(dvs)
    theo_nam, tong_nam = dich_vu.theo_nam(dvs)
    return form, {"tu": tu, "den": den, "don_vi": dv, "thoi_diem": timezone.localtime(),
                  "theo_dv": theo_dv, "tong_dv": tong_dv, "theo_nam": theo_nam, "tong_nam": tong_nam,
                  "kho": None if dvs is not None else dich_vu.kho(), "ky": dich_vu.trong_ky(tu, den, dvs),
                  "hien_tai": dich_vu.hien_tai(dvs), "gioi_han": pham_vi is not None}


def thong_ke(request):
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    if not co_quyen(request.user, QUYEN_XEM):
        return tu_choi(request, "Thiếu quyền xem báo cáo thống kê")
    form, sl = _so_lieu(request)
    if sl and request.GET.get("xuat") == "excel":
        nhat_ky.ghi(NhatKyHeThong.HanhDong.XUAT_DU_LIEU, nguoi_dung=request.user, dia_chi_ip=lay_ip(request),
                    doi_tuong="Báo cáo thống kê", mo_ta=f"Xuất Excel {sl['tu']:%d/%m/%Y}–{sl['den']:%d/%m/%Y}"
                    + (f", đơn vị {sl['don_vi']}" if sl["don_vi"] else ""))
        return _excel(sl)
    return render(request, "bao_cao/thong_ke.html", {"form": form, "sl": sl, "bd": _bieu_do(sl) if sl else None,
                                                     "lk_the": _lien_ket_the(request.user, sl) if sl else {}})


def _lien_ket_the(user, sl):
    """Liên kết của 5 thẻ số: mở danh sách đã lọc đúng như con số, chỉ khi người dùng mở được trang đó."""
    from apps.ho_so.views import _co_the_xem
    from apps.khai_thac.views import _lap_duoc, _xem_tat_ca
    from apps.xet_huy.views import _xem_duoc

    dv = {"don_vi": sl["don_vi"].pk} if sl["don_vi"] else {}
    lk = {}
    if _co_the_xem(user):
        ds = reverse("ho_so_ds")
        lk["quan_ly"] = f"{ds}?{urlencode({'trang_thai': 'DANG_QUAN_LY', **dv})}"
        lk["vinh_vien"] = f"{ds}?{urlencode({'trang_thai': 'DANG_QUAN_LY', 'thoi_han': 'VINH_VIEN', **dv})}"
        lk["co_thoi_han"] = f"{ds}?{urlencode({'trang_thai': 'DANG_QUAN_LY', 'thoi_han': 'SO_NAM', **dv})}"
    if _xem_duoc(user):
        lk["het_han"] = f"{reverse('het_han')}?{urlencode(dv)}" if dv else reverse("het_han")
    if _lap_duoc(user) or _xem_tat_ca(user):
        lk["qua_han"] = f"{reverse('phieu_ds')}?loc=qua_han"
    return lk


def _bieu_do(sl):
    """Số liệu cho biểu đồ HTML/CSS trên trang, dựng lại từ đúng các bảng đã có (không thêm chỉ tiêu)."""
    from apps.tai_khoan.bieu_do import co_cau_thoi_han

    t = sl["tong_dv"]
    dv = {"don_vi": sl["don_vi"].pk} if sl["don_vi"] else {}
    tu, den = sl["tu"].isoformat(), sl["den"].isoformat()
    ds = reverse("ho_so_ds")

    def lk(ten=None, **loc):
        """Liên kết danh sách tương ứng; mặc định là hồ sơ đang quản lý (cùng phạm vi các bảng Thống kê)."""
        if ten:
            return f"{reverse(ten)}?{urlencode({**loc, **dv})}"
        return f"{ds}?{urlencode({'trang_thai': 'DANG_QUAN_LY', **dv, **loc})}"

    theo_dv = sorted(({"nhan": d["ten"] or d["ma"], "so": d["tong"], "url": lk(don_vi=d["don_vi_id"], chi_don_vi=1),
                       "goi_y": "Xem hồ sơ của đơn vị"} for d in sl["theo_dv"]), key=lambda d: -d["so"])
    theo_nam = [{"nhan": d["nam_ket_thuc"], "so": d["tong"],
                 "url": lk(nam_tu=d["nam_ket_thuc"], nam_den=d["nam_ket_thuc"])}
                for d in sl["theo_nam"] if d["nam_ket_thuc"]][-20:]
    k = sl["ky"]
    hoat_dong = [
        {"nhan": "Tiếp nhận nộp lưu", "so": k["tiep_nhan"], "url": lk("dot_nop_luu_ds", tu=tu, den=den),
         "goi_y": "Xem các đợt nộp lưu"},
        {"nhan": "Nhập kho", "so": k["nhap_kho"], "url": lk("nhap_kho_ds", tu=tu, den=den),
         "goi_y": "Xem lịch sử nhập kho"},
        {"nhan": "Nhập từ dữ liệu cũ", "so": k["du_lieu_cu"],
         "url": f"{ds}?{urlencode({'nguon': 'DU_LIEU_CU', 'nhap_tu': tu, 'nhap_den': den, **dv})}",
         "goi_y": "Xem hồ sơ nhập từ dữ liệu cũ"},
        {"nhan": "Phiếu khai thác đã giao", "so": k["khai_thac_phieu"], "url": lk("phieu_ds", tu=tu, den=den),
         "goi_y": "Xem các phiếu khai thác"},
        {"nhan": "Hồ sơ đã tiêu hủy", "so": k["da_huy"],
         "url": f"{ds}?{urlencode({'trang_thai': 'DA_HUY', 'huy_tu': tu, 'huy_den': den, **dv})}",
         "goi_y": "Xem hồ sơ đã tiêu hủy"}]
    phan, tong = co_cau_thoi_han(t.get("vinh_vien", 0), t.get("co_thoi_han", 0), t.get("khac", 0),
                                 url=lambda m: lk(thoi_han=m))
    return {"theo_dv": theo_dv, "toi_da_dv": max([d["so"] for d in theo_dv] or [0]),
            "theo_nam": theo_nam, "toi_da_nam": max([d["so"] for d in theo_nam] or [0]),
            "hoat_dong": hoat_dong, "toi_da_hd": max(d["so"] for d in hoat_dong),
            "thoi_han": phan, "tong": tong}


def _excel(sl):
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    dam = Font(bold=True)
    pham_vi = str(sl["don_vi"]) if sl["don_vi"] else (
        "Các đơn vị trong phạm vi được phân quyền" if sl["gioi_han"] else "Toàn chi nhánh")

    def trang(ws, tieu_de, dau, dong):
        ws.append([tieu_de])
        ws["A1"].font = Font(bold=True, size=13)
        ws.append([f"Phạm vi: {pham_vi}. Số liệu lấy từ hệ thống lúc {sl['thoi_diem']:%H:%M %d/%m/%Y}."])
        ws.append([])
        ws.append(dau)
        for c in ws[4]:
            c.font = dam
        for d in dong:
            ws.append(d)
        for cot in ws.columns:
            ws.column_dimensions[cot[3].column_letter].width = max(10, min(45, max(len(str(c.value or ""))
                                                                                  for c in cot[3:]) + 2))

    ws = wb.active
    ws.title = "Theo đơn vị"
    t = sl["tong_dv"]
    trang(ws, "Hồ sơ lưu trữ đang quản lý theo đơn vị",
          ["Mã", "Đơn vị", "Tổng", "Vĩnh viễn", "Có thời hạn", "Khác", "Giấy", "Điện tử", "Chưa vào kho",
           "Chờ tiêu hủy", "Số tờ/trang"],
          [[d["ma"], d["ten"], d["tong"], d["vinh_vien"], d["co_thoi_han"], d["khac"], d["giay"], d["dien_tu"],
            d["chua_vao_kho"], d["cho_huy"], d["so_to"]] for d in sl["theo_dv"]]
          + [["", "Cộng"] + [t.get(k, 0) for k in ("tong", "vinh_vien", "co_thoi_han", "khac", "giay", "dien_tu",
                                                    "chua_vao_kho", "cho_huy", "so_to")]])
    t = sl["tong_nam"]
    trang(wb.create_sheet("Theo năm"), "Hồ sơ lưu trữ đang quản lý theo năm kết thúc",
          ["Năm kết thúc", "Tổng", "Vĩnh viễn", "Có thời hạn", "Khác"],
          [[d["nam_ket_thuc"] or "Chưa rõ", d["tong"], d["vinh_vien"], d["co_thoi_han"], d["khac"]]
           for d in sl["theo_nam"]] + [["Cộng", t.get("tong", 0), t.get("vinh_vien", 0), t.get("co_thoi_han", 0),
                                        t.get("khac", 0)]])
    if sl["kho"] is not None:
        trang(wb.create_sheet("Kho"), "Sức chứa kho", ["Mã kho", "Tên kho", "Hộp đang dùng", "Sức chứa (hộp)",
                                                       "Tỷ lệ %", "Hồ sơ trong kho"],
              [[k["kho"].ma, k["kho"].ten, k["so_hop"], k["suc_chua"], k["ty_le"], k["so_ho_so"]] for k in sl["kho"]])
    ky, ht = sl["ky"], sl["hien_tai"]
    dong = [["Hồ sơ lưu trữ tiếp nhận nộp lưu", ky["tiep_nhan"]], ["Hồ sơ nhập kho", ky["nhap_kho"]],
            ["Hồ sơ nhập từ dữ liệu cũ", ky["du_lieu_cu"]],
            ["Phiếu khai thác đã giao tài liệu", ky["khai_thac_phieu"]],
            ["  trong đó người ngoài Agribank", ky["khai_thac_ngoai"]]]
    dong += [[f"  {k['hinh_thuc']}: số phiếu / số lượng", k["so_phieu"], k["so_luong"]] for k in ky["khai_thac"]]
    dong += [["Đợt xét hủy đã hủy xong", ky["dot_huy"]], ["Hồ sơ đã tiêu hủy", ky["da_huy"]],
             ["Đợt kiểm kê hoàn tất", ky["dot_kiem_ke"]],
             ["  Kiểm kê: thiếu (không kể đang mượn) / hư hỏng / thừa", ky["kk_thieu"], ky["kk_hu_hong"],
              ky["kk_thua"]]]
    dong += [[f"Điều chuyển {k['loai']}: số đợt / số hồ sơ", k["so_dot"], k["so_ho_so"]] for k in ky["dieu_chuyen"]]
    dong += [[], ["Tại thời điểm lấy số liệu"],
             ["Hồ sơ đã hết thời hạn, chưa đưa vào đợt xét hủy", ht["het_han_chua_xet"]],
             ["Phiếu khai thác quá hạn trả", ht["qua_han_tra"]]]
    trang(wb.create_sheet("Trong kỳ"), f"Hoạt động từ {sl['tu']:%d/%m/%Y} đến {sl['den']:%d/%m/%Y}",
          ["Chỉ tiêu", "Số liệu"], dong)
    tra_ve = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    tra_ve["Content-Disposition"] = f'attachment; filename="thong_ke_{sl["tu"]:%Y%m%d}_{sl["den"]:%Y%m%d}.xlsx"'
    wb.save(tra_ve)
    return tra_ve
