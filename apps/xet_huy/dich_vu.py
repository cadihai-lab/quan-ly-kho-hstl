"""Nghiệp vụ xét hủy tài liệu (QT 2719 Điều 13; QĐ 424 Điều 9, 17, 18).

Các phương án chi nhánh xác nhận ngày 02/12/2026:
1. Hồ sơ kết thúc năm Y, thời hạn N năm: vào danh sách hết hạn từ năm Y + N + settings.HO_SO_HET_HAN_CONG_THEM_NAM.
2. Mỗi đợt có ô "thuộc đối tượng thẩm định"; có đánh dấu thì phải có văn bản thẩm định trước khi ghi quyết định.
3. Thành viên Hội đồng ghi dạng chữ; M18, M19 ký tay rồi tải bản quét; số, ngày quyết định do người dùng nhập.
4. Hồ sơ vĩnh viễn không bao giờ được hủy; hồ sơ hệ thống không tự xác định được hạn thì thêm tay, bắt buộc
   giải trình; "Trùng lặp" chọn tay, bắt buộc giải trình.
5. Vẫn cho mượn trong lúc Hội đồng xem xét; từ khi có quyết định hủy thì khóa. Hồ sơ đã hủy không bị xóa.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.ho_so.models import HoSo

from .models import DongDanhMuc, DotXetHuy, TepDot, ThanhVienHoiDong

TT = DotXetHuy.TrangThai
HS = HoSo.TrangThai
DUOC_XET = (HS.TRONG_KHO, HS.DA_NOP_LUU)
SO_THANH_VIEN_TOI_THIEU = 5  # QĐ 424 Đ17 k3


def _khoa(dot):
    return DotXetHuy.objects.select_for_update(of=("self",)).get(pk=dot.pk)


def _dong_hieu_luc(dot):
    return dot.dong.filter(con_trong_danh_muc=True)


def dong_se_huy(dot):
    return _dong_hieu_luc(dot).filter(giu_lai=False)


def ho_so_dang_xet():
    """Hồ sơ đang nằm trong danh mục của một đợt chưa kết thúc."""
    return HoSo.objects.filter(dong_xet_huy__con_trong_danh_muc=True,
                               dong_xet_huy__dot__trang_thai__in=[TT.LAP_DANH_MUC, TT.HOI_DONG, TT.DA_HOP,
                                                                  TT.DA_QUYET_DINH, TT.DA_BAN_GIAO])


def ho_so_het_han(nam=None):
    """Hồ sơ hệ thống tự xác định được là đã hết thời hạn bảo quản tính đến năm `nam`."""
    nam = nam or timezone.localdate().year
    return (HoSo.objects.filter(trang_thai__in=DUOC_XET, thoi_han_loai="SO_NAM", thoi_han_so_nam__isnull=False,
                                nam_ket_thuc__isnull=False, can_ra_soat="")
            .annotate(nam_hh=F("nam_ket_thuc") + F("thoi_han_so_nam") + settings.HO_SO_HET_HAN_CONG_THEM_NAM)
            .filter(nam_hh__lte=nam))


def khong_tu_xac_dinh():
    """Hồ sơ có thời hạn nhưng hệ thống không tự tính được năm hết hạn: cần lưu trữ xem xét, thêm tay."""
    co_so = HoSo.objects.filter(trang_thai__in=DUOC_XET).exclude(thoi_han_loai="VINH_VIEN")
    return {
        "khac": co_so.filter(thoi_han_loai="KHAC"),
        "chua_ro_nam": co_so.filter(thoi_han_loai="SO_NAM", nam_ket_thuc__isnull=True),
        "can_ra_soat": co_so.filter(thoi_han_loai="SO_NAM", nam_ket_thuc__isnull=False).exclude(can_ra_soat=""),
    }


@transaction.atomic
def them_ho_so(dot, nguoi_dung, ds_ho_so, *, ly_do, giai_trinh=""):
    """Thêm hồ sơ vào danh mục M16. Trả về số dòng đã thêm."""
    dot = _khoa(dot)
    if dot.trang_thai != TT.LAP_DANH_MUC:
        raise ValidationError("Danh mục đã trình Hội đồng, không thêm được.")
    if ly_do not in DongDanhMuc.LyDo.values:
        raise ValidationError("Chọn lý do hủy.")
    giai_trinh = (giai_trinh or "").strip()
    ids = [h.pk for h in ds_ho_so]
    if not ids:
        raise ValidationError("Chọn ít nhất một hồ sơ.")
    khoa = list(HoSo.objects.select_for_update(of=("self",)).filter(pk__in=ids).order_by("id"))
    cua_chi_nhanh = dot.chi_nhanh.ds_id_cua_chi_nhanh() if dot.chi_nhanh_id else None
    het_han = set(ho_so_het_han(dot.nam_xet).filter(pk__in=ids).values_list("pk", flat=True))
    dang_xet = set(ho_so_dang_xet().filter(pk__in=ids).values_list("pk", flat=True))
    loi = []
    for h in khoa:
        if h.thoi_han_loai == "VINH_VIEN":
            loi.append(f"{h}: thời hạn vĩnh viễn, không được hủy")
        elif h.trang_thai not in DUOC_XET:
            loi.append(f"{h}: trạng thái {h.get_trang_thai_display()}")
        elif h.pk in dang_xet:
            loi.append(f"{h}: đã có trong một đợt xét hủy chưa kết thúc")
        elif cua_chi_nhanh is not None and h.don_vi_id not in cua_chi_nhanh:
            loi.append(f"{h}: không thuộc chi nhánh của đợt xét hủy")
        elif dot.phong_id and h.phong_id != dot.phong_id:
            loi.append(f"{h}: không thuộc phông của đợt")
        elif not giai_trinh and (ly_do == DongDanhMuc.LyDo.TRUNG_LAP or h.pk not in het_han):
            loi.append(f"{h}: phải ghi giải trình (hệ thống không tự xác định được hồ sơ đã hết hạn, "
                       f"hoặc lý do là trùng lặp)")
    if loi:
        raise ValidationError(loi[:10] + ([f"… và {len(loi) - 10} hồ sơ khác"] if len(loi) > 10 else []))
    DongDanhMuc.objects.bulk_create([
        DongDanhMuc(dot=dot, ho_so=h, ly_do=ly_do, giai_trinh=giai_trinh, nguoi_them=nguoi_dung,
                    tu_dong=ly_do == DongDanhMuc.LyDo.HET_HAN and h.pk in het_han) for h in khoa])
    return len(khoa)


@transaction.atomic
def bo_ra(dot, dong_id):
    dot = _khoa(dot)
    if dot.trang_thai != TT.LAP_DANH_MUC:
        raise ValidationError("Danh mục đã trình Hội đồng, không bỏ ra được.")
    d = DongDanhMuc.objects.select_for_update().get(dot=dot, pk=dong_id, con_trong_danh_muc=True)
    d.con_trong_danh_muc = False
    d.save()
    return d


def co_tep(dot, loai):
    return dot.tep.filter(loai=loai).exists()


def _can_tep(dot, *loai):
    thieu = [TepDot.Loai(x).label for x in loai if not co_tep(dot, x)]
    if thieu:
        raise ValidationError("Chưa tải bản quét: " + "; ".join(thieu) + ".")


@transaction.atomic
def trinh_hoi_dong(dot, nguoi_dung):
    """Bước 1 xong: danh mục M16 và thuyết minh M17 đã ký, trình người có thẩm quyền, chuyển Hội đồng."""
    dot = _khoa(dot)
    if dot.trang_thai != TT.LAP_DANH_MUC:
        raise ValidationError("Đợt không ở bước lập danh mục.")
    if not _dong_hieu_luc(dot).exists():
        raise ValidationError("Danh mục chưa có hồ sơ nào.")
    _can_tep(dot, TepDot.Loai.M16, TepDot.Loai.M17)
    dot.trang_thai = TT.HOI_DONG
    dot.save()
    return dot


def kiem_tra_hoi_dong(dot):
    tv = list(dot.thanh_vien.filter(con_hieu_luc=True))
    loi = []
    if len(tv) < SO_THANH_VIEN_TOI_THIEU:
        loi.append(f"Hội đồng phải có tối thiểu {SO_THANH_VIEN_TOI_THIEU} người (QĐ 424 Đ17 k3), hiện có {len(tv)}.")
    for vt, ten in ((ThanhVienHoiDong.VaiTro.CHU_TICH, "Chủ tịch"), (ThanhVienHoiDong.VaiTro.THU_KY, "Thư ký")):
        n = sum(t.vai_tro == vt for t in tv)
        if n != 1:
            loi.append(f"Hội đồng phải có đúng 1 {ten} (hiện có {n}).")
    return loi


@transaction.atomic
def ghi_ket_qua_hop(dot, nguoi_dung):
    """Bước 2 xong: Hội đồng đã họp, biên bản M18 đã ký. Dòng giữ lại và ý kiến đã ghi trên từng dòng."""
    dot = _khoa(dot)
    if dot.trang_thai != TT.HOI_DONG:
        raise ValidationError("Đợt không ở bước Hội đồng xem xét.")
    loi = kiem_tra_hoi_dong(dot)
    if not dot.qd_hoi_dong_so.strip():
        loi.append("Ghi số, ngày quyết định thành lập Hội đồng.")
    if not dot.ngay_hop:
        loi.append("Ghi thời gian họp Hội đồng.")
    if loi:
        raise ValidationError(loi)
    _can_tep(dot, TepDot.Loai.QD_HOI_DONG, TepDot.Loai.M18)
    giu = _dong_hieu_luc(dot).filter(giu_lai=True)
    if giu.filter(y_kien_hoi_dong="").exists():
        raise ValidationError("Ghi lý do Hội đồng đề nghị giữ lại cho từng hồ sơ giữ lại.")
    dot.trang_thai = TT.DA_HOP
    dot.save()
    return dot


@transaction.atomic
def ghi_quyet_dinh(dot, nguoi_dung, *, so, ngay, nguoi_ky):
    """Bước 3, 4: (thẩm định nếu thuộc đối tượng) và quyết định hủy M19. Khóa hồ sơ: chuyển "chờ tiêu hủy"."""
    from apps.khai_thac.dich_vu import ho_so_dang_su_dung

    dot = _khoa(dot)
    if dot.trang_thai != TT.DA_HOP:
        raise ValidationError("Hội đồng chưa họp xong.")
    so, nguoi_ky = (so or "").strip(), (nguoi_ky or "").strip()
    if not so or not ngay or not nguoi_ky:
        raise ValidationError("Ghi đủ số, ngày quyết định và người ký.")
    if ngay > timezone.localdate():
        raise ValidationError("Ngày quyết định không được sau ngày hôm nay.")
    if dot.ngay_hop and ngay < timezone.localtime(dot.ngay_hop).date():
        raise ValidationError("Ngày quyết định không được trước ngày họp Hội đồng.")
    if dot.thuoc_doi_tuong_tham_dinh:
        if not dot.tham_dinh_so.strip():
            raise ValidationError("Ghi số, ngày văn bản thẩm định (QT 2719 Đ13 Bước 3).")
        _can_tep(dot, TepDot.Loai.THAM_DINH)
    _can_tep(dot, TepDot.Loai.M19)
    ids = list(dong_se_huy(dot).values_list("ho_so_id", flat=True))
    if not ids:
        raise ValidationError("Hội đồng đề nghị giữ lại toàn bộ; không có hồ sơ để hủy. Hãy dừng đợt.")
    khoa = list(HoSo.objects.select_for_update(of=("self",)).filter(pk__in=ids))
    sai = [h for h in khoa if h.trang_thai not in DUOC_XET]
    if sai:
        raise ValidationError("Hồ sơ không còn ở lưu trữ: " + "; ".join(str(h) for h in sai[:5]))
    dang_dung = list(ho_so_dang_su_dung().filter(pk__in=ids).distinct())
    if dang_dung:
        raise ValidationError("Hồ sơ đang cho mượn, phải nhận lại trước: " + "; ".join(str(h) for h in dang_dung[:5]))
    for h in khoa:
        h.trang_thai = HS.CHO_HUY
        h.save(update_fields=["trang_thai", "tim_kiem", "nam_ket_thuc"])
    dot.qd_huy_so, dot.qd_huy_ngay, dot.qd_huy_nguoi_ky = so, ngay, nguoi_ky
    dot.trang_thai = TT.DA_QUYET_DINH
    dot.save()
    return dot


def han_huy(dot):
    if not dot.qd_huy_ngay:
        return None
    return dot.qd_huy_ngay + timezone.timedelta(days=settings.HUY_HAN_THUC_HIEN_NGAY)


@transaction.atomic
def ghi_ban_giao(dot, nguoi_dung, *, ngay, ben_giao, ben_nhan):
    dot = _khoa(dot)
    if dot.trang_thai != TT.DA_QUYET_DINH:
        raise ValidationError("Đợt chưa có quyết định hủy.")
    if not ngay or not (ben_giao or "").strip() or not (ben_nhan or "").strip():
        raise ValidationError("Ghi đủ ngày bàn giao, bên giao, bên nhận.")
    if ngay < dot.qd_huy_ngay or ngay > timezone.localdate():
        raise ValidationError("Ngày bàn giao phải từ ngày quyết định đến hôm nay.")
    _can_tep(dot, TepDot.Loai.M20)
    dot.ban_giao_ngay, dot.ban_giao_ben_giao, dot.ban_giao_ben_nhan = ngay, ben_giao.strip(), ben_nhan.strip()
    dot.trang_thai = TT.DA_BAN_GIAO
    dot.save()
    return dot


@transaction.atomic
def ghi_da_huy(dot, nguoi_dung, *, ngay, noi, phuong_phap, thanh_phan):
    """Biên bản hủy M21: hồ sơ chuyển "đã tiêu hủy". Không xóa bản ghi nào."""
    dot = _khoa(dot)
    if dot.trang_thai != TT.DA_BAN_GIAO:
        raise ValidationError("Đợt chưa bàn giao tài liệu để hủy.")
    if not ngay or not (noi or "").strip() or not (phuong_phap or "").strip() or not (thanh_phan or "").strip():
        raise ValidationError("Ghi đủ ngày hủy, nơi hủy, phương pháp hủy và thành phần tham gia.")
    if ngay < dot.ban_giao_ngay or ngay > timezone.localdate():
        raise ValidationError("Ngày hủy phải từ ngày bàn giao đến hôm nay.")
    _can_tep(dot, TepDot.Loai.M21)
    dong = list(dong_se_huy(dot).select_for_update(of=("self",)))
    khoa = list(HoSo.objects.select_for_update(of=("self",)).filter(pk__in=[d.ho_so_id for d in dong]))
    for h in khoa:
        h.trang_thai = HS.DA_HUY
        h.save(update_fields=["trang_thai", "tim_kiem", "nam_ket_thuc"])
    DongDanhMuc.objects.filter(pk__in=[d.pk for d in dong]).update(da_huy=True)
    dot.huy_ngay, dot.huy_noi, dot.huy_phuong_phap = ngay, noi.strip(), phuong_phap.strip()
    dot.huy_thanh_phan = thanh_phan.strip()
    dot.trang_thai = TT.HOAN_TAT
    dot.save()
    return dot


@transaction.atomic
def dung(dot, nguoi_dung, ly_do):
    """Dừng đợt trước khi có quyết định hủy (ví dụ người có thẩm quyền không đồng ý)."""
    dot = _khoa(dot)
    if dot.trang_thai not in (TT.LAP_DANH_MUC, TT.HOI_DONG, TT.DA_HOP):
        raise ValidationError("Đã có quyết định hủy, không dừng được.")
    if not (ly_do or "").strip():
        raise ValidationError("Ghi lý do dừng.")
    dot.ly_do_dung = ly_do.strip()
    dot.trang_thai = TT.DUNG
    dot.save()
    return dot


def luu_den_nam(dot):
    """QĐ 424 Đ18 k5b: hồ sơ về việc hủy bảo quản ít nhất 20 năm kể từ ngày hủy."""
    return dot.huy_ngay.year + settings.HUY_LUU_HO_SO_NAM if dot.huy_ngay else None


def qua_han_huy(hom_nay=None):
    """Đợt đã có quyết định nhưng chưa hủy xong sau 15 ngày."""
    hom_nay = hom_nay or timezone.localdate()
    moc = hom_nay - timezone.timedelta(days=settings.HUY_HAN_THUC_HIEN_NGAY)
    return DotXetHuy.objects.filter(Q(trang_thai__in=[TT.DA_QUYET_DINH, TT.DA_BAN_GIAO]), qd_huy_ngay__lt=moc)
