"""Bản sửa đổi, bổ sung danh mục nhập bằng tay.

Danh mục đang hiệu lực không sửa trực tiếp. Khi có văn bản sửa đổi: chép toàn bộ sang một bản nháp, thêm, sửa hoặc bỏ
những dòng văn bản thay đổi, rồi người khác đối chiếu và ghi nhận ban hành (dich_vu.ghi_nhan_ban_hanh).
"""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Max

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip, yeu_cau_hien_tai
from apps.nhat_ky.models import NhatKyHeThong

from .dich_vu import ghi_nguoi_sua
from .models import BangDanhMuc, LoaiHoSo, NhomHoSo

# Cột so sánh giữa hai bản. Không so STT: chèn một dòng làm mọi dòng sau đổi STT.
COT_SO_SANH = [("Nhóm", lambda r: r.nhom.ten), ("Tên loại", lambda r: r.ten),
               ("Thời hạn", lambda r: r.thoi_han_nguyen_van), ("Ghi chú", lambda r: r.ghi_chu)]
CACH_XA = 1_000_000  # dời tạm khi dồn STT, tránh đụng ràng buộc duy nhất


def _khoa_ban_nhap(bang_id):
    bang = BangDanhMuc.objects.select_for_update().get(pk=bang_id)
    if not bang.sua_duoc:
        raise ValidationError("Danh mục đã ban hành, không sửa được. Hãy lập bản sửa đổi, bổ sung.")
    return bang


def _bo_nhom_rong(bang):
    NhomHoSo.objects.filter(bang=bang, loai_ho_so__isnull=True).delete()


@transaction.atomic
def lap_ban_sua_doi(goc, bang, nguoi_dung):
    """Lưu `bang` (chưa lưu, đã có số quyết định, ngày...) thành bản nháp chép đủ nhóm và dòng của `goc`."""
    goc = BangDanhMuc.objects.select_for_update().get(pk=goc.pk)
    if goc.trang_thai != BangDanhMuc.TrangThai.HIEU_LUC:
        raise ValidationError("Chỉ lập bản sửa đổi từ danh mục đang hiệu lực.")
    bang.thay_the, bang.nguoi_tao, bang.nguoi_nhap_cuoi = goc, nguoi_dung, nguoi_dung
    bang.nguoi_da_sua = [nguoi_dung.pk]
    bang.save()  # nhật ký "Tạo mới" do theo_doi ghi, có cả danh mục bị thay thế
    nhom = {n.pk: NhomHoSo.objects.create(bang=bang, ten=n.ten, thu_tu=n.thu_tu) for n in goc.nhom.all()}
    LoaiHoSo.objects.bulk_create([
        LoaiHoSo(bang=bang, nhom=nhom[r.nhom_id], stt=r.stt, ma=r.ma, ten=r.ten, loai_thoi_han=r.loai_thoi_han,
                 so_nam=r.so_nam, thoi_han_nguyen_van=r.thoi_han_nguyen_van, ghi_chu=r.ghi_chu)
        for r in goc.loai_ho_so.all()])
    return bang


@transaction.atomic
def luu_dong(loai, nguoi_dung, ten_nhom_moi=""):
    """Thêm hoặc sửa một dòng của bản nháp. `loai.stt` trống: xếp cuối nhóm. STT đã có dòng khác: các dòng từ đó dồn xuống."""
    bang = _khoa_ban_nhap(loai.bang_id)
    khac = LoaiHoSo.objects.filter(bang=bang).exclude(pk=loai.pk)
    if khac.filter(ma=loai.ma).exists():
        raise ValidationError({"ma": f"Số và ký hiệu {loai.ma} đã có trong danh mục."})
    ten = " ".join(ten_nhom_moi.split())
    if ten:
        loai.nhom = bang.nhom.filter(ten__iexact=ten).first() or NhomHoSo.objects.create(
            bang=bang, ten=ten, thu_tu=(bang.nhom.aggregate(m=Max("thu_tu"))["m"] or 0) + 1)
    lon_nhat = khac.aggregate(m=Max("stt"))["m"] or 0
    cuoi_nhom = khac.filter(nhom=loai.nhom).aggregate(m=Max("stt"))["m"] or lon_nhat
    cu = LoaiHoSo.objects.filter(pk=loai.pk).values_list("stt", flat=True).first()
    if cu is None:  # dòng mới
        loai.stt = min(loai.stt or cuoi_nhom + 1, lon_nhat + 1)
        dich = khac.filter(stt__gte=loai.stt) if khac.filter(stt=loai.stt).exists() else khac.none()
        buoc = 1
    else:  # chuyển chỗ: chỉ dồn những dòng nằm giữa chỗ cũ và chỗ mới
        if loai.stt is None:
            loai.stt = cuoi_nhom if cuoi_nhom > cu else cuoi_nhom + 1
        loai.stt = min(loai.stt, max(lon_nhat, cu))
        len_tren = loai.stt < cu
        dich = khac.filter(stt__gte=loai.stt, stt__lt=cu) if len_tren else khac.filter(stt__gt=cu, stt__lte=loai.stt)
        buoc = 1 if len_tren else -1
    dich.update(stt=F("stt") + CACH_XA)
    loai.full_clean()
    loai.save()
    khac.filter(stt__gte=CACH_XA).update(stt=F("stt") - CACH_XA + buoc)
    _bo_nhom_rong(bang)
    ghi_nguoi_sua(bang, nguoi_dung)
    return loai


@transaction.atomic
def bo_dong(loai, nguoi_dung):
    bang = _khoa_ban_nhap(loai.bang_id)
    loai = LoaiHoSo.objects.select_related("nhom").get(pk=loai.pk)  # STT có thể vừa đổi
    truoc = {"stt": loai.stt, "ma": loai.ma, "nhom": loai.nhom.ten, "ten": loai.ten,
             "thoi_han": loai.thoi_han_nguyen_van, "ghi_chu": loai.ghi_chu}
    LoaiHoSo.objects.filter(pk=loai.pk).delete()
    con_lai = LoaiHoSo.objects.filter(bang=bang)
    con_lai.filter(stt__gt=loai.stt).update(stt=F("stt") + CACH_XA)
    con_lai.filter(stt__gte=CACH_XA).update(stt=F("stt") - CACH_XA - 1)
    _bo_nhom_rong(bang)
    ghi_nguoi_sua(bang, nguoi_dung)
    nhat_ky.ghi(NhatKyHeThong.HanhDong.XOA, nguoi_dung=nguoi_dung, dia_chi_ip=lay_ip(yeu_cau_hien_tai()),
                doi_tuong="danh_muc.LoaiHoSo", doi_tuong_id=loai.pk,
                mo_ta=f"Bỏ dòng {loai.ma} khỏi bản nháp {bang}", du_lieu_truoc=truoc)


@transaction.atomic
def doi_ten_nhom(nhom, ten, nguoi_dung):
    bang = _khoa_ban_nhap(nhom.bang_id)
    ten, cu = " ".join(ten.split()), nhom.ten
    if bang.nhom.exclude(pk=nhom.pk).filter(ten__iexact=ten).exists():
        raise ValidationError("Đã có nhóm tên này trong danh mục.")
    nhom.ten = ten
    nhom.full_clean()
    nhom.save()
    ghi_nguoi_sua(bang, nguoi_dung)
    nhat_ky.ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung=nguoi_dung, dia_chi_ip=lay_ip(yeu_cau_hien_tai()),
                doi_tuong="danh_muc.NhomHoSo", doi_tuong_id=nhom.pk, mo_ta=f"Đổi tên nhóm trong bản nháp {bang}",
                du_lieu_truoc={"ten": cu}, du_lieu_sau={"ten": ten})


def so_sanh(bang):
    """Dòng thêm, sửa, bỏ so với danh mục bị thay thế, đối chiếu theo số ký hiệu. None nếu không thay thế danh mục nào."""
    if not bang.thay_the_id:
        return None
    cu = {r.ma: r for r in LoaiHoSo.objects.filter(bang_id=bang.thay_the_id).select_related("nhom")}
    kq = {"them": [], "sua": [], "bo": []}
    for r in bang.loai_ho_so.select_related("nhom"):
        truoc = cu.pop(r.ma, None)
        if truoc is None:
            kq["them"].append(r)
            continue
        doi = [(nhan, lay(truoc), lay(r)) for nhan, lay in COT_SO_SANH if lay(truoc) != lay(r)]
        if doi:
            kq["sua"].append((r, doi))
    kq["bo"] = list(cu.values())
    return kq
