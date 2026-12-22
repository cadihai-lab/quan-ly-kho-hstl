"""Nghiệp vụ xét hủy tài liệu (QT 2719 Điều 13; QĐ 424 Điều 9, 17, 18).

Các phương án chi nhánh xác nhận ngày 02/12/2026:
1. Hồ sơ kết thúc năm Y, thời hạn N năm: vào danh sách hết hạn từ năm Y + N + settings.HO_SO_HET_HAN_CONG_THEM_NAM.
2. Mỗi đợt có ô "thuộc đối tượng thẩm định"; có đánh dấu thì phải có văn bản thẩm định trước khi ghi quyết định.
3. M18, M19 ký tay rồi tải bản quét; số, ngày quyết định do người dùng nhập. Thành viên Hội đồng gắn tài khoản
   (chi nhánh yêu cầu 22/12/2026) để tự xem danh mục, cho ý kiến; hệ thống tổng hợp theo đa số vào biên bản M18.
   Thành viên chưa có tài khoản thì lưu trữ ghi theo phiếu ý kiến giấy.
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

from .models import DongDanhMuc, DotXetHuy, TepDot, ThanhVienHoiDong, YKienGiuLai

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


def tham_gia_hoi_dong(nguoi_dung):
    """Tư cách thành viên Hội đồng còn hiệu lực của một tài khoản, ở các đợt đã trình và chưa kết thúc.

    Quyền xem của thành viên đi theo đợt: Hội đồng tự giải thể khi xong việc (QĐ 424 Đ17 k1) thì hết quyền xem."""
    if not getattr(nguoi_dung, "is_authenticated", False):
        return ThanhVienHoiDong.objects.none()
    return ThanhVienHoiDong.objects.filter(
        nguoi_dung=nguoi_dung, con_hieu_luc=True,
        dot__trang_thai__in=[TT.HOI_DONG, TT.DA_HOP, TT.DA_QUYET_DINH, TT.DA_BAN_GIAO])


def tai_khoan_chon_duoc(dot):
    """Tài khoản đang hoạt động thuộc chi nhánh của đợt, chưa là thành viên Hội đồng của đợt."""
    from apps.tai_khoan.models import NguoiDung

    qs = NguoiDung.objects.filter(is_active=True)
    if dot.chi_nhanh_id:
        qs = qs.filter(don_vi_id__in=dot.chi_nhanh.ds_id_cua_chi_nhanh())
    da_co = dot.thanh_vien.filter(con_hieu_luc=True, nguoi_dung__isnull=False).values("nguoi_dung_id")
    return qs.exclude(pk__in=da_co).select_related("don_vi").order_by("ho_ten", "username")


def _khoa_hoi_dong(dot):
    dot = _khoa(dot)
    if dot.trang_thai != TT.HOI_DONG:
        raise ValidationError("Đợt không ở bước Hội đồng xem xét.")
    return dot


def _bo_tong_hop(dot):
    """Thành phần Hội đồng đổi: bản tổng hợp cũ không còn đúng, phải tổng hợp lại."""
    if dot.tong_hop_luc:
        dot.tong_hop_luc = None
        dot.save()


@transaction.atomic
def them_thanh_vien(dot, tv):
    dot = _khoa_hoi_dong(dot)
    if tv.nguoi_dung_id and not tai_khoan_chon_duoc(dot).filter(pk=tv.nguoi_dung_id).exists():
        raise ValidationError("Tài khoản không thuộc chi nhánh của đợt, đã khóa hoặc đã có trong Hội đồng.")
    tv.dot = dot
    tv.save()
    _bo_tong_hop(dot)
    return tv


@transaction.atomic
def gan_tai_khoan(dot, tv_id, tai_khoan_id):
    """Gắn tài khoản cho thành viên đã ghi tên trước đó."""
    dot = _khoa_hoi_dong(dot)
    tv = ThanhVienHoiDong.objects.select_for_update().filter(dot=dot, pk=tv_id, con_hieu_luc=True).first()
    if tv is None:
        raise ValidationError("Thành viên không còn trong Hội đồng.")
    if tv.nguoi_dung_id:
        raise ValidationError("Thành viên đã có tài khoản. Muốn đổi thì bỏ thành viên rồi thêm lại.")
    if tv.gui_luc:
        raise ValidationError("Đã ghi ý kiến theo phiếu giấy của thành viên này. Muốn đổi thì bỏ rồi thêm lại.")
    tk = tai_khoan_chon_duoc(dot).filter(pk=tai_khoan_id).first()
    if tk is None:
        raise ValidationError("Chọn tài khoản thuộc chi nhánh của đợt và chưa có trong Hội đồng.")
    tv.nguoi_dung = tk
    tv.save()
    return tv


@transaction.atomic
def bo_thanh_vien(dot, tv_id):
    dot = _khoa_hoi_dong(dot)
    tv = ThanhVienHoiDong.objects.select_for_update().filter(dot=dot, pk=tv_id, con_hieu_luc=True).first()
    if tv is None:
        raise ValidationError("Thành viên không còn trong Hội đồng.")
    tv.con_hieu_luc = False
    tv.save()
    _bo_tong_hop(dot)
    return tv


@transaction.atomic
def gui_y_kien(tv, nguoi_dung, *, giu_lai, y_kien_chung=""):
    """Ghi ý kiến của một thành viên. giu_lai: {id dòng danh mục: lý do}; dòng không có trong đó là đồng ý hủy.

    Thành viên có tài khoản thì chỉ chính người đó ghi; chưa có tài khoản thì lưu trữ ghi theo phiếu giấy."""
    dot = _khoa_hoi_dong(tv.dot)
    tv = ThanhVienHoiDong.objects.select_for_update().filter(pk=tv.pk, con_hieu_luc=True).first()
    if tv is None:
        raise ValidationError("Thành viên không còn trong Hội đồng.")
    if tv.nguoi_dung_id and tv.nguoi_dung_id != nguoi_dung.pk:
        raise ValidationError("Thành viên này có tài khoản, phải tự cho ý kiến.")
    dong = {d.pk: d for d in _dong_hieu_luc(dot).select_related("ho_so")}
    giu_lai = {k: (v or "").strip() for k, v in giu_lai.items() if k in dong}
    thieu = [str(dong[k].ho_so) for k, v in giu_lai.items() if not v]
    if thieu:
        raise ValidationError("Ghi lý do đề nghị giữ lại: " + "; ".join(thieu[:5])
                              + (f" … và {len(thieu) - 5} hồ sơ khác" if len(thieu) > 5 else "") + ".")
    cu = {y.dong_id: y for y in tv.y_kien.all()}
    for pk, ly_do in giu_lai.items():
        y = cu.get(pk) or YKienGiuLai(thanh_vien=tv, dong=dong[pk])
        if y.pk is None or not y.giu_lai or y.ly_do != ly_do:
            y.giu_lai, y.ly_do = True, ly_do
            y.save()
    for pk, y in cu.items():
        if y.giu_lai and pk not in giu_lai:
            y.giu_lai = False
            y.save()
    tv.y_kien_chung = (y_kien_chung or "").strip()
    tv.gui_luc, tv.nguoi_ghi = timezone.now(), nguoi_dung
    tv.save()
    return tv


@transaction.atomic
def tong_hop_y_kien(dot, nguoi_dung):
    """Tổng hợp ý kiến các thành viên vào danh mục và biên bản M18: kết luận theo đa số, ghi đủ ý kiến khác nhau
    (QĐ 424 Đ17 k4). Ngang nhau thì chưa có đa số đồng ý hủy: để giữ lại, Hội đồng thảo luận rồi sửa ở danh mục.

    Trả về số hồ sơ có ý kiến ngang nhau."""
    dot = _khoa_hoi_dong(dot)
    tv = list(dot.thanh_vien.filter(con_hieu_luc=True))
    chua = [t.ho_ten for t in tv if not t.gui_luc]
    if not tv or chua:
        raise ValidationError("Chưa đủ ý kiến của các thành viên" + (": " + ", ".join(chua) if chua else "") + ".")
    dong = list(_dong_hieu_luc(dot).select_related("ho_so"))
    ten = {t.pk: t.ho_ten for t in tv}
    theo_dong, theo_tv = {}, {}
    for y in YKienGiuLai.objects.filter(thanh_vien__in=tv, giu_lai=True).order_by("dong_id", "thanh_vien_id"):
        theo_dong.setdefault(y.dong_id, []).append(y)
        theo_tv.setdefault(y.thanh_vien_id, []).append(y)
    n, ngang = len(tv), 0
    for d in dong:
        ds = theo_dong.get(d.pk, [])
        giu, y_kien = len(ds) * 2 >= n and bool(ds), ""
        if ds:
            y_kien = f"{len(ds)}/{n} thành viên đề nghị giữ lại: " + "; ".join(f"{ten[y.thanh_vien_id]}: {y.ly_do}"
                                                                              for y in ds)
            if len(ds) * 2 == n:
                ngang += 1
                y_kien = "Ý kiến ngang nhau, chưa có đa số đồng ý hủy. " + y_kien
        if d.giu_lai != giu or d.y_kien_hoi_dong != y_kien:
            d.giu_lai, d.y_kien_hoi_dong = giu, y_kien
            d.save()
    ma = {d.pk: d.ho_so.ma or str(d.ho_so) for d in dong}
    cau = []
    for t in tv:
        ds = theo_tv.get(t.pk, [])
        if ds:
            y = (f"đồng ý hủy {len(dong) - len(ds)}/{len(dong)} hồ sơ, đề nghị giữ lại {len(ds)} hồ sơ: "
                 + "; ".join(f"{ma[x.dong_id]} ({x.ly_do})" for x in ds))
        else:
            y = f"đồng ý hủy toàn bộ {len(dong)} hồ sơ trong danh mục"
        cau.append(f"- {t.ho_ten}, {t.chuc_vu} ({t.get_vai_tro_display()}): {y}."
                   + (f" Ý kiến khác: {t.y_kien_chung}" if t.y_kien_chung else ""))
    dot.y_kien_hop = "\n".join(cau)
    dot.tong_hop_luc = timezone.now()
    dot.save()
    return ngang


def _kiem_tra_y_kien(dot):
    """Hội đồng có dùng tài khoản hoặc đã có ý kiến trên hệ thống: phải đủ ý kiến, đã tổng hợp, và bản M18 đã ký
    phải là bản in sau lần tổng hợp cuối. Hội đồng chỉ họp giấy (không ai gắn tài khoản) thì giữ cách làm cũ."""
    tv = list(dot.thanh_vien.filter(con_hieu_luc=True))
    if not any(t.nguoi_dung_id or t.gui_luc for t in tv):
        return
    chua = [t.ho_ten for t in tv if not t.gui_luc]
    if chua:
        raise ValidationError("Chưa có ý kiến của thành viên: " + ", ".join(chua) + ".")
    if not dot.tong_hop_luc or max(t.gui_luc for t in tv) > dot.tong_hop_luc:
        raise ValidationError("Có ý kiến thành viên chưa được tổng hợp. Bấm \"Tổng hợp ý kiến vào biên bản\".")
    if not dot.tep.filter(loai=TepDot.Loai.M18, thoi_diem__gte=dot.tong_hop_luc).exists():
        raise ValidationError("Bản quét M18 tải lên trước lần tổng hợp ý kiến cuối. In lại M18, ký và tải bản quét mới.")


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
    _kiem_tra_y_kien(dot)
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
