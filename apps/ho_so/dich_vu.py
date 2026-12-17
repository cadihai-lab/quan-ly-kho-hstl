"""Nghiệp vụ nộp lưu (QT 2719 Điều 6) và nhập kho (Điều 11)."""
import re

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Max, Min, Q
from django.utils import timezone

from apps.danh_muc.dich_vu import _khong_dau
from apps.danh_muc.models import BangDanhMuc, LoaiHoSo
from apps.kho.models import Hop
from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip, yeu_cau_hien_tai
from apps.nhat_ky.models import NhatKyHeThong
from apps.to_chuc.models import DonVi

from .models import DeXuatXoa, DotNhapKho, DotNopLuu, HoSo, nam_cua

KHOA_SO_HO_SO = 734_201_003
TT = HoSo.TrangThai


def _ghi(hanh_dong, nguoi_dung, doi_tuong, mo_ta, **kw):
    nhat_ky.ghi(hanh_dong, nguoi_dung=nguoi_dung, dia_chi_ip=lay_ip(yeu_cau_hien_tai()),
                doi_tuong=doi_tuong._meta.label, doi_tuong_id=doi_tuong.pk, mo_ta=mo_ta, **kw)


def _khoa_danh_so():
    with connection.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_SO_HO_SO])


# ---------------- Hồ sơ ----------------

def chuan_bi_ho_so_moi(ho_so):
    """Hồ sơ mới phải gắn một loại của danh mục đang hiệu lực; thời hạn lấy từ danh mục."""
    if not ho_so.loai_ho_so_id:
        raise ValidationError({"loai_ho_so": "Chọn loại hồ sơ theo danh mục đang hiệu lực."})
    if ho_so.loai_ho_so.bang.trang_thai != BangDanhMuc.TrangThai.HIEU_LUC:
        raise ValidationError({"loai_ho_so": "Loại hồ sơ không thuộc danh mục đang hiệu lực."})
    ho_so.gan_thoi_han_tu_danh_muc()


@transaction.atomic
def them_ho_so_vao_dot(ho_so, dot, nguoi_dung):
    dot = DotNopLuu.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if not dot.sua_duoc:
        raise ValidationError("Đợt nộp lưu đã gửi, không thêm được hồ sơ.")
    ho_so.don_vi = dot.don_vi
    ho_so.dot_nop_luu = dot
    ho_so.trang_thai = TT.NHAP
    ho_so.nguoi_tao = nguoi_dung
    chuan_bi_ho_so_moi(ho_so)
    ho_so.full_clean()
    ho_so.save()
    return ho_so


@transaction.atomic
def huy_nhap(ho_so, nguoi_dung):
    ho_so = HoSo.objects.select_for_update(of=("self",)).get(pk=ho_so.pk)
    if ho_so.trang_thai != TT.NHAP:
        raise ValidationError("Chỉ hủy được hồ sơ đang lập trong đợt chưa gửi.")
    ho_so.trang_thai = TT.HUY_NHAP
    ho_so.save()


@transaction.atomic
def bo_khoi_dot_nop_luu(ho_so, nguoi_dung):
    ho_so = HoSo.objects.select_for_update(of=("self",)).select_related("dot_nop_luu").get(pk=ho_so.pk)
    if ho_so.trang_thai != TT.NHAP or not ho_so.dot_nop_luu_id or not ho_so.dot_nop_luu.sua_duoc:
        raise ValidationError("Chỉ bỏ được hồ sơ khỏi đợt chưa gửi.")
    dot_id = ho_so.dot_nop_luu_id
    ho_so.dot_nop_luu = None
    ho_so.save(update_fields=["dot_nop_luu"])
    _ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung, ho_so, f"Bỏ hồ sơ {ho_so.ma} khỏi đợt nộp lưu {dot_id}")


@transaction.atomic
def nop_luu_ho_so_da_lap(ho_so, nguoi_dung=None):
    """Nút "Nộp lưu" trên trang lập hồ sơ (người dùng yêu cầu 05/12/2026): hồ sơ đã kết thúc vào đợt nộp lưu đang lập
    của đơn vị; đơn vị chưa có đợt đang lập thì tạo một đợt. Ai mở được trang lập hồ sơ đều bấm được (kể cả không đăng
    nhập). Gửi đợt cho lưu trữ vẫn cần tài khoản có quyền lập hồ sơ của đơn vị. Trả về (đợt, có tạo đợt mới không)."""
    from .models import ChungTuKetThuc

    hs = HoSo.objects.select_for_update(of=("self",)).get(pk=ho_so.pk)
    if hs.trang_thai != TT.NHAP or hs.dot_nop_luu_id:
        raise ValidationError("Hồ sơ đã ở trong đợt nộp lưu hoặc không còn ở bước lập.")
    if not ChungTuKetThuc.objects.filter(ho_so=hs).exists():
        raise ValidationError("Kết thúc hồ sơ trước khi nộp lưu.")
    DonVi.objects.select_for_update().get(pk=hs.don_vi_id)  # hai người cùng bấm: chỉ tạo một đợt
    dot = DotNopLuu.objects.filter(don_vi_id=hs.don_vi_id, trang_thai=DotNopLuu.TrangThai.NHAP).order_by(
        "-ngay_tao", "-id").first()
    tao_moi = dot is None
    if tao_moi:
        dot = DotNopLuu.objects.create(don_vi_id=hs.don_vi_id, nguoi_lap=nguoi_dung,
                                       ghi_chu="Tạo khi bấm Nộp lưu trên trang lập hồ sơ.")
    hs.dot_nop_luu = dot
    hs.save(update_fields=["dot_nop_luu"])
    return dot, tao_moi


@transaction.atomic
def huy_ho_so_dang_lap(ho_so):
    """Hủy hồ sơ phòng mở nhầm hoặc không dùng (quyết định 05/12/2026: hủy, vẫn giữ vết). Chỉ khi chưa vào đợt nộp
    lưu. Không xóa khỏi cơ sở dữ liệu: chuyển trạng thái "Hủy nhập", văn bản và nhật ký còn nguyên."""
    hs = HoSo.objects.select_for_update(of=("self",)).get(pk=ho_so.pk)
    if hs.trang_thai != TT.NHAP or hs.dot_nop_luu_id:
        raise ValidationError("Chỉ hủy được hồ sơ đang lập, chưa đưa vào đợt nộp lưu.")
    hs.trang_thai = TT.HUY_NHAP
    hs.save(update_fields=["trang_thai"])
    return hs


# ---------------- Nộp lưu ----------------

@transaction.atomic
def gui_dot(dot, nguoi_dung):
    dot = DotNopLuu.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if dot.trang_thai != DotNopLuu.TrangThai.NHAP:
        raise ValidationError("Đợt này không ở trạng thái đang lập.")
    ds = dot.ho_so.filter(trang_thai=TT.NHAP)
    if not ds.exists():
        raise ValidationError("Đợt chưa có hồ sơ nào.")
    ds.update(trang_thai=TT.CHO_TIEP_NHAN)
    dot.trang_thai = DotNopLuu.TrangThai.CHO_TIEP_NHAN
    dot.nguoi_gui = nguoi_dung
    dot.thoi_diem_gui = timezone.now()
    dot.save()


@transaction.atomic
def xoa_dot_trong(dot, nguoi_dung):
    """Xóa đợt còn đang lập mà không còn hồ sơ nào đang xử lý. Chỉ đánh dấu "đã xóa" (giữ vết, hồ sơ đã hủy vẫn còn),
    không xóa dòng khỏi cơ sở dữ liệu. Đợt đã gửi đi thì không xóa."""
    dot = DotNopLuu.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if dot.trang_thai != DotNopLuu.TrangThai.NHAP:
        raise ValidationError("Chỉ xóa được đợt còn đang lập.")
    if dot.ho_so_hieu_luc().exists():
        raise ValidationError("Đợt còn hồ sơ. Hủy hoặc rút hết hồ sơ khỏi đợt trước khi xóa.")
    mo_ta = f"Xóa đợt nộp lưu số {dot.pk} của {dot.don_vi.ten} (đợt trống, chưa gửi)"
    dot.trang_thai = DotNopLuu.TrangThai.DA_XOA
    dot.save(update_fields=["trang_thai"])
    _ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung, dot, mo_ta)


@transaction.atomic
def tra_lai_dot(dot, nguoi_dung, ly_do):
    """Lưu trữ không nhận hồ sơ chưa đầy đủ, chưa biên mục (QT 2719 Điều 6): trả lại để đơn vị hoàn chỉnh."""
    if not (ly_do or "").strip():
        raise ValidationError("Phải ghi lý do trả lại.")
    dot = DotNopLuu.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if dot.trang_thai != DotNopLuu.TrangThai.CHO_TIEP_NHAN:
        raise ValidationError("Chỉ trả lại đợt đang chờ tiếp nhận.")
    # trả về phòng: bỏ phông, số đã giữ chỗ (nếu cấp nhập đã ghi trước khi bị kiểm soát trả lại)
    dot.ho_so.filter(trang_thai=TT.CHO_TIEP_NHAN).update(trang_thai=TT.NHAP, phong=None, so_quan_ly=None,
                                                          ho_so_so=None)
    dot.trang_thai = DotNopLuu.TrangThai.NHAP
    dot.ly_do_tra_lai = ly_do.strip()
    dot.save()
    _ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung, dot, f"Lưu trữ trả lại đơn vị đợt nộp lưu {dot.pk}: {ly_do.strip()}")


def goi_y_so(phong, so_luong):
    """Gợi ý số quản lý và hồ sơ số tiếp theo, liên tục trong phông."""
    sql, shs = phong.so_tiep_theo("so_quan_ly"), phong.so_tiep_theo("ho_so_so")
    return [(sql + i, shs + i) for i in range(so_luong)]


@transaction.atomic
def tiep_nhan_dot(dot, nguoi_dung, phong, danh_so, ky_hieu=None):
    """danh_so: {ho_so_id: (so_quan_ly, ho_so_so)} do cán bộ lưu trữ xác nhận (gợi ý, sửa được).

    ky_hieu: {ho_so_id: ký hiệu thông tin (mã hồ sơ)}. Cán bộ lưu trữ ghi cho từng hồ sơ, từng tập khi tiếp nhận
    (quyết định 05/12/2026); hệ thống không tự đặt, chỉ chặn trống và trùng. None: giữ ký hiệu đang có của hồ sơ.
    """
    _khoa_danh_so()
    dot = DotNopLuu.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if dot.trang_thai != DotNopLuu.TrangThai.CHO_TIEP_NHAN:
        raise ValidationError("Đợt này không ở trạng thái chờ tiếp nhận.")
    if nguoi_dung.pk in {dot.nguoi_lap_id, dot.nguoi_gui_id}:
        raise ValidationError("Người lập hoặc gửi đợt nộp lưu không được tự tiếp nhận.")
    if not phong.con_su_dung:
        raise ValidationError("Phông đã ngừng sử dụng.")
    ds = list(dot.ho_so.filter(trang_thai=TT.CHO_TIEP_NHAN).select_for_update(of=("self",)))
    if ky_hieu is None:
        ky_hieu = {h.pk: h.ma for h in ds}
    if set(danh_so) != {h.pk for h in ds} or set(ky_hieu) != set(danh_so):
        raise ValidationError("Danh sách đánh số không khớp với hồ sơ của đợt.")
    ky_hieu = {k: (v or "").strip() for k, v in ky_hieu.items()}
    if not all(ky_hieu.values()):
        raise ValidationError("Ghi ký hiệu thông tin (mã hồ sơ) cho từng hồ sơ, từng tập.")
    if any(len(v) > 60 for v in ky_hieu.values()):
        raise ValidationError("Ký hiệu thông tin dài quá 60 ký tự.")
    thap = [v.lower() for v in ky_hieu.values()]
    lap = sorted({v for v in ky_hieu.values() if thap.count(v.lower()) > 1})
    if lap:
        raise ValidationError("Ký hiệu bị lặp trong đợt: " + ", ".join(lap))
    dk = Q()
    for v in ky_hieu.values():
        dk |= Q(ma__iexact=v)
    da_dung = sorted(HoSo.objects.filter(dk, don_vi_id=dot.don_vi_id).exclude(pk__in=ky_hieu).exclude(
        trang_thai=TT.HUY_NHAP).values_list("ma", flat=True))
    if da_dung:
        raise ValidationError("Ký hiệu đã có trong đơn vị: " + ", ".join(da_dung))
    so_ql = [v[0] for v in danh_so.values()]
    so_hs = [v[1] for v in danh_so.values()]
    if any(not isinstance(x, int) or x <= 0 for x in so_ql + so_hs):
        raise ValidationError("Số quản lý và hồ sơ số phải là số nguyên dương.")
    if len(set(so_ql)) != len(so_ql) or len(set(so_hs)) != len(so_hs):
        raise ValidationError("Có số bị lặp trong đợt.")
    khac = phong.ho_so.exclude(pk__in=danh_so)  # nhập lại sau khi bị trả: bỏ qua số của chính các hồ sơ này
    trung_ql = set(khac.filter(so_quan_ly__in=so_ql).values_list("so_quan_ly", flat=True))
    trung_hs = set(khac.filter(ho_so_so__in=so_hs).values_list("ho_so_so", flat=True))
    if trung_ql or trung_hs:
        raise ValidationError(
            "Số đã dùng trong phông: " + ", ".join([f"số quản lý {x}" for x in sorted(trung_ql)]
                                                    + [f"hồ sơ số {x}" for x in sorted(trung_hs)]))
    for h in ds:
        h.phong = phong
        h.ma = ky_hieu[h.pk]
        h.so_quan_ly, h.ho_so_so = danh_so[h.pk]
        h.save()  # hồ sơ vẫn "chờ tiếp nhận" đến khi lãnh đạo phê duyệt; số và ký hiệu đã giữ chỗ trong phông
    dot.trang_thai = DotNopLuu.TrangThai.CHO_KIEM_SOAT
    dot.nguoi_tiep_nhan = nguoi_dung
    dot.thoi_diem_tiep_nhan = timezone.now()
    dot.nguoi_kiem_soat = dot.nguoi_duyet = None
    dot.thoi_diem_kiem_soat = dot.thoi_diem_duyet = None
    dot.save()
    _ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung, dot, f"Lưu trữ nhập đợt nộp lưu {dot.pk} ({len(ds)} hồ sơ), "
                                                      "chuyển kiểm soát")


def _ly_do(ly_do):
    ly_do = (ly_do or "").strip()
    if not ly_do:
        raise ValidationError("Phải ghi lý do.")
    return ly_do[:2000]


@transaction.atomic
def kiem_soat_dot(dot, nguoi_dung, dat, ly_do=""):
    """Cấp kiểm soát: đạt thì chuyển lãnh đạo phê duyệt; không đạt thì trả lại cấp nhập (có lý do).
    Người nhập đợt không tự kiểm soát."""
    dot = DotNopLuu.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if dot.trang_thai != DotNopLuu.TrangThai.CHO_KIEM_SOAT:
        raise ValidationError("Đợt này không ở bước chờ kiểm soát.")
    if nguoi_dung.pk in {dot.nguoi_tiep_nhan_id, dot.nguoi_lap_id, dot.nguoi_gui_id}:
        raise ValidationError("Không tự kiểm soát đợt do chính mình lập, gửi hoặc nhập.")
    if dat:
        dot.trang_thai = DotNopLuu.TrangThai.CHO_PHE_DUYET
        dot.nguoi_kiem_soat, dot.thoi_diem_kiem_soat = nguoi_dung, timezone.now()
        mo_ta = f"Kiểm soát đạt đợt nộp lưu {dot.pk}, chuyển lãnh đạo phê duyệt"
    else:
        ly_do = _ly_do(ly_do)
        dot.trang_thai = DotNopLuu.TrangThai.CHO_TIEP_NHAN
        dot.ly_do_tra_lai = f"Kiểm soát trả lại: {ly_do}"
        mo_ta = f"Kiểm soát trả lại cấp nhập đợt nộp lưu {dot.pk}: {ly_do}"
    dot.save()
    _ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung, dot, mo_ta)


@transaction.atomic
def phe_duyet_dot(dot, nguoi_dung, dat, ly_do=""):
    """Cấp phê duyệt (lãnh đạo): duyệt thì hồ sơ thành "đã nộp lưu", được nhập kho; không duyệt thì trả lại cấp
    kiểm soát (có lý do). Người nhập hoặc kiểm soát đợt không tự duyệt."""
    dot = DotNopLuu.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if dot.trang_thai != DotNopLuu.TrangThai.CHO_PHE_DUYET:
        raise ValidationError("Đợt này không ở bước chờ phê duyệt.")
    if nguoi_dung.pk in {dot.nguoi_tiep_nhan_id, dot.nguoi_kiem_soat_id, dot.nguoi_lap_id, dot.nguoi_gui_id}:
        raise ValidationError("Không tự phê duyệt đợt do chính mình lập, gửi, nhập hoặc kiểm soát.")
    if dat:
        n = dot.ho_so.filter(trang_thai=TT.CHO_TIEP_NHAN).update(trang_thai=TT.DA_NOP_LUU)
        dot.trang_thai = DotNopLuu.TrangThai.DA_TIEP_NHAN
        dot.nguoi_duyet, dot.thoi_diem_duyet = nguoi_dung, timezone.now()
        mo_ta = f"Lãnh đạo phê duyệt đợt nộp lưu {dot.pk} ({n} hồ sơ), được nhập kho"
    else:
        ly_do = _ly_do(ly_do)
        dot.trang_thai = DotNopLuu.TrangThai.CHO_KIEM_SOAT
        dot.nguoi_kiem_soat = dot.thoi_diem_kiem_soat = None
        dot.ly_do_tra_lai = f"Lãnh đạo trả lại: {ly_do}"
        mo_ta = f"Lãnh đạo trả lại cấp kiểm soát đợt nộp lưu {dot.pk}: {ly_do}"
    dot.save()
    _ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung, dot, mo_ta)


# Ai được hủy một hồ sơ trong đợt ở từng bước (người dùng 06/12/2026: chưa phê duyệt thì cấp đang giữ được xóa).
QUYEN_HUY_THEO_BUOC = {"CHO_TIEP_NHAN": "ho_so.tiep_nhan", "CHO_KIEM_SOAT": "ho_so.kiem_soat_nop_luu",
                       "CHO_PHE_DUYET": "ho_so.duyet_nop_luu"}


@transaction.atomic
def huy_ho_so_trong_dot(ho_so, nguoi_dung, ly_do):
    """Cấp lưu trữ đang giữ đợt (nhập, kiểm soát hoặc phê duyệt) hủy một hồ sơ chưa được phê duyệt. Không xóa khỏi cơ
    sở dữ liệu: chuyển "Hủy nhập", bỏ phông, số, ký hiệu đã giữ chỗ; ghi nhật ký kèm lý do."""
    from apps.tai_khoan.phan_quyen import co_quyen

    ly_do = _ly_do(ly_do)
    hs = HoSo.objects.select_for_update(of=("self",)).select_related("dot_nop_luu").get(pk=ho_so.pk)
    dot = hs.dot_nop_luu
    quyen = QUYEN_HUY_THEO_BUOC.get(dot.trang_thai if dot else "")
    if hs.trang_thai != TT.CHO_TIEP_NHAN or not quyen:
        raise ValidationError("Chỉ hủy được hồ sơ của đợt đang ở lưu trữ, chưa được phê duyệt.")
    if not co_quyen(nguoi_dung, quyen):
        raise ValidationError("Đợt đang ở bước khác, bạn không phải người xử lý bước này.")
    truoc = {"trang_thai": hs.trang_thai, "ma": hs.ma, "phong": hs.phong_id, "so_quan_ly": hs.so_quan_ly,
             "ho_so_so": hs.ho_so_so}
    hs.trang_thai = TT.HUY_NHAP
    hs.phong, hs.so_quan_ly, hs.ho_so_so = None, None, None
    hs.save()
    _ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung, hs, f"Hủy hồ sơ trong đợt nộp lưu {dot.pk} ({dot.trang_thai}): "
                                                     f"{ly_do}", du_lieu_truoc=truoc,
         du_lieu_sau={"trang_thai": TT.HUY_NHAP})


# ---------------- Nhập kho ----------------

@transaction.atomic
def doi_nguoi_nhan_nhap_kho(dot, nguoi_dung, nguoi_nhan_moi):
    """Đổi người quản lý kho nhận khi đợt bàn giao nhập kho còn đang lập (chưa xác nhận). Người mới phải có quyền
    nhập kho: nơi gọi kiểm tra. Có ghi nhật ký."""
    dot = DotNhapKho.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if dot.trang_thai != DotNhapKho.TrangThai.NHAP:
        raise ValidationError("Đợt nhập kho đã xác nhận, không đổi người nhận được.")
    cu = dot.nguoi_nhan
    if cu.pk == nguoi_nhan_moi.pk:
        raise ValidationError("Người này đã là người nhận của đợt.")
    dot.nguoi_nhan = nguoi_nhan_moi
    dot.save(update_fields=["nguoi_nhan"])
    ten = lambda u: u.ho_ten or u.username  # noqa: E731
    _ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung, dot,
         f"Đổi người nhận đợt nhập kho {dot.pk}: {ten(cu)} → {ten(nguoi_nhan_moi)}")


@transaction.atomic
def them_vao_dot_nhap_kho(dot, ds_ho_so):
    dot = DotNhapKho.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if dot.trang_thai != DotNhapKho.TrangThai.NHAP:
        raise ValidationError("Đợt nhập kho đã xác nhận.")
    ids = [h.pk for h in ds_ho_so]
    hop_le = HoSo.objects.select_for_update(of=("self",)).filter(pk__in=ids, trang_thai=TT.DA_NOP_LUU, dot_nhap_kho__isnull=True)
    if hop_le.count() != len(set(ids)):
        raise ValidationError("Chỉ thêm được hồ sơ đã nộp lưu, chưa thuộc đợt nhập kho nào.")
    hop_le.update(dot_nhap_kho=dot)


@transaction.atomic
def bo_khoi_dot_nhap_kho(dot, ho_so):
    dot = DotNhapKho.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if dot.trang_thai != DotNhapKho.TrangThai.NHAP:
        raise ValidationError("Đợt nhập kho đã xác nhận.")
    HoSo.objects.filter(pk=ho_so.pk, dot_nhap_kho=dot).update(dot_nhap_kho=None)


def cap_nhat_tu_den(hop):
    """Điền 'Từ hồ sơ số… đến hồ sơ số…' của nhãn M08 theo hồ sơ đang ở trong hộp."""
    agg = hop.ho_so.filter(trang_thai=TT.TRONG_KHO).aggregate(tu=Min("ho_so_so"), den=Max("ho_so_so"))
    Hop.objects.filter(pk=hop.pk).update(tu_ho_so=str(agg["tu"] or ""), den_ho_so=str(agg["den"] or ""))


@transaction.atomic
def xac_nhan_nhap_kho(dot, nguoi_dung, xep_hop):
    """xep_hop: {ho_so_id: Hop hoặc ViTri}. Hop: bỏ vào hộp/cặp/bìa; ViTri: để rời tại tầng kệ đó.

    Chỉ người quản lý kho được giao nhận xác nhận.
    """
    from apps.kho.dich_vu import kiem_tra_noi_de_roi
    dot = DotNhapKho.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if dot.trang_thai != DotNhapKho.TrangThai.NHAP:
        raise ValidationError("Đợt đã nhập kho.")
    if dot.nguoi_nhan_id != nguoi_dung.pk:
        raise ValidationError("Chỉ người quản lý kho được ghi trong đợt mới xác nhận nhập kho.")
    ds = list(dot.ho_so.select_for_update(of=("self",)))
    if not ds:
        raise ValidationError("Đợt chưa có hồ sơ.")
    if set(xep_hop) != {h.pk for h in ds}:
        raise ValidationError("Phải chọn hộp/cặp/bìa hoặc tầng kệ cho tất cả hồ sơ.")
    ds_hop = {x for x in xep_hop.values() if isinstance(x, Hop)}
    for hop in ds_hop:
        if not hop.con_su_dung:
            raise ValidationError(f"{hop} đã ngừng sử dụng.")
    for vt in set(xep_hop.values()) - ds_hop:
        kiem_tra_noi_de_roi(vt)
    for h in ds:
        if h.trang_thai != TT.DA_NOP_LUU:
            raise ValidationError(f"{h} không ở trạng thái đã nộp lưu.")
        noi = xep_hop[h.pk]
        h.hop, h.vi_tri = (noi, None) if isinstance(noi, Hop) else (None, noi)
        h.trang_thai = TT.TRONG_KHO
        h.save()
    for hop in ds_hop:
        cap_nhat_tu_den(hop)
    dot.trang_thai = DotNhapKho.TrangThai.DA_NHAP_KHO
    dot.thoi_diem_nhap_kho = timezone.now()
    dot.save()


# ---------------- Nhập từ tệp (danh sách M04 và dữ liệu cũ) ----------------

# Tên cột chấp nhận (không dấu, chữ thường) -> trường. Có thể bổ sung khi có tệp mẫu của chi nhánh.
COT_HO_SO = {
    "ma": "ma", "ma ho so": "ma", "ky hieu thong tin": "ma",
    "ma_loai": "ma_loai", "ma loai": "ma_loai", "so va ky hieu ho so": "ma_loai", "so ky hieu danh muc": "ma_loai",
    "tieu_de": "tieu_de", "tieu de": "tieu_de", "tieu de ho so/don vi bao quan": "tieu_de", "tieu de ho so": "tieu_de",
    "thoi_gian_bat_dau": "bat_dau", "thoi gian bat dau": "bat_dau",
    "thoi_gian_ket_thuc": "ket_thuc", "thoi gian ket thuc": "ket_thuc",
    "so_to": "so_to", "so to": "so_to", "so to/so trang": "so_to", "so to/ so trang": "so_to", "so trang": "so_to",
    "hinh_thuc": "hinh_thuc", "hinh thuc": "hinh_thuc",
    "ghi_chu": "ghi_chu", "ghi chu": "ghi_chu",
    "tap_so": "tap_so", "tap so": "tap_so", "tong_so_tap": "tong_so_tap", "tong so tap": "tong_so_tap",
}


def doc_tep_ho_so(tep):
    from apps.danh_muc.dich_vu import doc_tep

    return doc_tep(tep, cot=COT_HO_SO, bat_buoc=["tieu_de"])


def _so_nguyen(gia_tri, ten, loi, n, bat_buoc=False):
    g = (gia_tri or "").strip().removesuffix(".0")
    if not g:
        if bat_buoc:
            loi.append(f"Dòng {n}: thiếu {ten}.")
        return None
    if not g.isdigit() or int(g) <= 0:
        loi.append(f"Dòng {n}: {ten} '{gia_tri}' phải là số nguyên dương.")
        return None
    return int(g)


def kiem_tra_dong_ho_so(ds, *, don_vi):
    """Danh sách M04 do đơn vị nhập từ tệp. Kiểm tra toàn bộ, không ghi gì. Trả về (HoSo chưa lưu, lỗi)."""
    loi, ket_qua = [], []
    loai_hl = {l.ma: l for l in LoaiHoSo.objects.filter(bang__trang_thai=BangDanhMuc.TrangThai.HIEU_LUC)}
    # Ký hiệu thông tin (mã hồ sơ) do cán bộ lưu trữ ghi khi tiếp nhận (quyết định 05/12/2026): cột mã trong tệp
    # của đơn vị (nếu có) không được dùng.
    can = ["tieu_de", "bat_dau", "ket_thuc", "so_to", "ma_loai"]
    for d in ds:
        n = d["_dong"]
        if d.get("tieu_de", "").strip().lower().startswith("(ví dụ"):
            loi.append(f"Dòng {n}: dòng ví dụ của tệp mẫu, hãy xóa trước khi nhập.")
            continue
        thieu = [k for k in can if not d.get(k)]
        if thieu:
            loi.append(f"Dòng {n}: thiếu {', '.join(thieu)}.")
            continue
        dv = don_vi
        h = HoSo(don_vi=dv, ma="", tieu_de=d["tieu_de"], thoi_gian_bat_dau=d["bat_dau"],
                 thoi_gian_ket_thuc=d["ket_thuc"], ghi_chu=d.get("ghi_chu", ""))
        h.so_to_trang = _so_nguyen(d["so_to"], "số tờ/số trang", loi, n, True)
        h.tap_so = _so_nguyen(d.get("tap_so"), "tập số", loi, n)
        h.tong_so_tap = _so_nguyen(d.get("tong_so_tap"), "tổng số tập", loi, n)
        ht = _khong_dau(d.get("hinh_thuc", ""))
        h.hinh_thuc = HoSo.HinhThuc.DIEN_TU if ht in {"dien tu", "dien_tu", "dt"} else HoSo.HinhThuc.GIAY
        ma_loai = d["ma_loai"].removesuffix(".0")
        h.loai_ho_so = loai_hl.get(ma_loai)
        if h.loai_ho_so is None:
            loi.append(f"Dòng {n}: số ký hiệu '{ma_loai}' không có trong danh mục đang hiệu lực.")
            continue
        h.gan_thoi_han_tu_danh_muc()
        try:
            h.full_clean(exclude=["nguoi_tao", "loai_ho_so"])
        except ValidationError as e:
            for truong, ds_loi in e.message_dict.items():
                loi.append(f"Dòng {n}: {truong}: {' '.join(ds_loi)}")
            continue
        ket_qua.append(h)
    if not ket_qua and not loi:
        loi.append("Tệp không có dòng dữ liệu nào.")
    return ket_qua, loi


@transaction.atomic
def luu_ho_so_tu_tep(ds_ho_so, nguoi_dung, *, dot, ten_tep=""):
    dot = DotNopLuu.objects.select_for_update(of=("self",)).get(pk=dot.pk)
    if not dot.sua_duoc:
        raise ValidationError("Đợt nộp lưu đã gửi.")
    for h in ds_ho_so:
        h.nguoi_tao = nguoi_dung
        h.dot_nop_luu = dot
        h.trang_thai = TT.NHAP
        h.nam_ket_thuc = nam_cua(h.thoi_gian_ket_thuc)
        h.tinh_tim_kiem()
    HoSo.objects.bulk_create(ds_ho_so)
    _ghi(NhatKyHeThong.HanhDong.NHAP_DU_LIEU, nguoi_dung, dot, f"Nhập {len(ds_ho_so)} hồ sơ từ tệp {ten_tep}",
         du_lieu_sau={"so_ho_so": len(ds_ho_so), "tep": ten_tep, "ids": [h.pk for h in ds_ho_so][:500]})
    return len(ds_ho_so)


# ---------------- Sổ quản lý hồ sơ cũ ----------------

def khoa_don_vi_so_cu(gia_tri):
    from .so_cu import _chu

    return _chu(gia_tri) or "(để trống)"


def goi_y_don_vi(chu):
    """Gợi ý đơn vị cho tên ghi trong sổ cũ, so theo mã hoặc tên đơn vị (không dấu). Người dùng xác nhận."""
    t = re.sub(r"\(.*?\)", " ", _khong_dau(chu))
    t = re.sub(r"^(phong|to|bo phan)\s+", "", t.strip()).strip()
    for dv in DonVi.objects.filter(con_hieu_luc=True):
        ten = re.sub(r"^(phong|to|bo phan)\s+", "", _khong_dau(dv.ten))
        if t and t in {_khong_dau(dv.ma), ten}:
            return dv
    return None


def tom_tat_so_cu(trang):
    """Số liệu xem trước cho từng trang tính và từng tên đơn vị ghi trong sổ."""
    from collections import Counter

    from .so_cu import chuyen_dong

    ds_trang, don_vi, vi_du, ly_do = [], Counter(), [], Counter()
    for ten, v in trang.items():
        ra_soat = ghi_nhan = 0
        for d in v["dong"]:
            don_vi[khoa_don_vi_so_cu(d.get("don_vi"))] += 1
            _, rs, gn = chuyen_dong(d)
            ra_soat += bool(rs)
            ghi_nhan += bool(gn)
            for x in rs:
                ly_do[re.sub(r"'.*?'|\(.*?\)|\d+", "…", x)] += 1
                if len(vi_du) < 40:
                    vi_du.append((ten, d["_dong"], x))
        ds_trang.append({"ten": ten, "so_dong": len(v["dong"]), "bo_qua": v["bo_qua"], "ra_soat": ra_soat,
                         "ghi_nhan": ghi_nhan})
    return {"trang": ds_trang, "don_vi": sorted(don_vi.items(), key=lambda x: -x[1]), "vi_du": vi_du,
            "ly_do": ly_do.most_common()}


def da_nhap_tep(sha256):
    return NhatKyHeThong.objects.filter(hanh_dong=NhatKyHeThong.HanhDong.NHAP_DU_LIEU,
                                        du_lieu_sau__sha256=sha256).exists()


@transaction.atomic
def nhap_so_cu(trang, *, chon_trang, anh_xa, nguoi_dung, ten_tep, sha256, muc_trang=None):
    """anh_xa: {tên đơn vị ghi trong sổ: DonVi | None (bỏ qua các dòng đó)}.

    Hồ sơ vào trạng thái 'Đã nộp lưu, chưa vào kho': chưa gắn hộp trong hệ thống, vị trí cũ giữ nguyên văn.

    muc_trang: {tên trang tính: LoaiHoSo} do người nhập chọn sẵn cho cả trang. Chỉ áp cho dòng sổ cũ để trống thời hạn
    hoặc ghi "Chưa xác định"; thời hạn đọc được từ sổ giữ nguyên. Dòng được gán vẫn ghi "cần rà soát" để đối chiếu bìa.
    """
    from .so_cu import chuyen_dong

    muc_trang = muc_trang or {}
    so_gan = 0

    if da_nhap_tep(sha256):
        raise ValidationError("Tệp này đã được nhập trước đây (trùng nội dung). Không nhập lại để tránh trùng hồ sơ.")
    thieu = [k for k in {khoa_don_vi_so_cu(d.get("don_vi")) for t in chon_trang for d in trang[t]["dong"]}
             if k not in anh_xa]
    if thieu:
        raise ValidationError("Chưa chọn đơn vị cho: " + ", ".join(sorted(thieu)))
    ds, bo_qua, ra_soat = [], 0, 0
    for ten in chon_trang:
        for d in trang[ten]["dong"]:
            dv = anh_xa[khoa_don_vi_so_cu(d.get("don_vi"))]
            if dv is None:
                bo_qua += 1
                continue
            kq, rs, _ = chuyen_dong(d)
            nam_kt = kq.pop("nam_ket_thuc")
            muc = muc_trang.get(ten)
            if muc is not None and kq.get("thoi_han_loai") == LoaiHoSo.LoaiThoiHan.KHAC \
                    and (kq.get("thoi_han_hien_thi") or "").strip().lower() in ("", "chưa xác định"):
                kq.update(loai_ho_so=muc, thoi_han_loai=muc.loai_thoi_han, thoi_han_so_nam=muc.so_nam,
                          thoi_han_hien_thi=muc.thoi_han_hien_thi[:300],
                          thoi_han_can_cu=f"Mục {muc.ma} danh mục, chọn khi nhập sổ cũ cho cả trang tính {ten}"[:300])
                rs.append("Thời hạn gán theo mục danh mục chọn cho cả trang tính, chưa đối chiếu bìa hồ sơ.")
                so_gan += 1
            h = HoSo(**kq, don_vi=dv, nguon=HoSo.Nguon.DU_LIEU_CU, trang_thai=TT.DA_NOP_LUU,
                     hinh_thuc=HoSo.HinhThuc.GIAY, nguoi_tao=nguoi_dung, can_ra_soat="\n".join(rs),
                     so_cu_nguon=f"{ten_tep[:150]} · {ten} · dòng {d['_dong']}"
                                 + (f" · STT {d['stt']}" if d.get("stt") not in (None, "") else ""))
            h.nam_ket_thuc = nam_kt
            h.tinh_tim_kiem()
            ra_soat += bool(rs)
            ds.append(h)
    if not ds:
        raise ValidationError("Không có dòng nào để nhập.")
    HoSo.objects.bulk_create(ds, batch_size=500)
    _ghi(NhatKyHeThong.HanhDong.NHAP_DU_LIEU, nguoi_dung, nguoi_dung,
         f"Nhập {len(ds)} hồ sơ từ sổ cũ {ten_tep} ({ra_soat} hồ sơ cần rà soát)"
         + (f"; gán thời hạn theo mục danh mục cho {so_gan} hồ sơ" if so_gan else ""),
         du_lieu_sau={"so_ho_so": len(ds), "can_ra_soat": ra_soat, "gan_theo_muc": so_gan,
                      "muc_trang": {t: m.ma for t, m in muc_trang.items()}, "bo_qua": bo_qua, "tep": ten_tep,
                      "sha256": sha256, "trang_tinh": sorted(chon_trang),
                      "id_dau": ds[0].pk, "id_cuoi": ds[-1].pk,
                      "anh_xa_don_vi": {k: (v.ma if v else None) for k, v in anh_xa.items()}})
    return len(ds), ra_soat, bo_qua


# ---------------- Đề xuất xóa hồ sơ đã duyệt hoặc đã vào kho ----------------

DXX = DeXuatXoa.TrangThai


def ly_do_khong_de_xuat_xoa(hs):
    """None nếu đề xuất xóa được; ngược lại câu giải thích vì sao không."""
    from apps.dieu_chuyen.models import DongDieuChuyen, DotDieuChuyen
    from apps.khai_thac.models import PhieuYeuCau
    from apps.xet_huy.dich_vu import ho_so_dang_xet

    if hs.trang_thai not in (TT.DA_NOP_LUU, TT.TRONG_KHO):
        return ("Chỉ đề xuất xóa hồ sơ đã phê duyệt nộp lưu hoặc đã vào kho. Hồ sơ chưa duyệt thì hủy ở bước đang xử lý; "
                "hồ sơ đã có quyết định hủy, đã tiêu hủy hoặc đã chuyển đi thì theo thủ tục riêng.")
    if hs.de_xuat_xoa.filter(trang_thai=DXX.CHO_DUYET).exists():
        return "Hồ sơ đang có một đề xuất xóa chờ lãnh đạo duyệt."
    if ho_so_dang_xet().filter(pk=hs.pk).exists():
        return "Hồ sơ đang nằm trong danh mục của một đợt xét hủy chưa kết thúc."
    if hs.phieu_khai_thac.filter(trang_thai__in=[PhieuYeuCau.TrangThai.CHO_KIEM_TRA, PhieuYeuCau.TrangThai.CHO_DUYET,
                                                 PhieuYeuCau.TrangThai.DA_DUYET,
                                                 PhieuYeuCau.TrangThai.DANG_SU_DUNG]).exists():
        return "Hồ sơ đang có phiếu khai thác chưa hoàn tất (chờ duyệt, chờ giao hoặc đang sử dụng)."
    if DongDieuChuyen.objects.filter(ho_so=hs, dot__trang_thai__in=[DotDieuChuyen.TrangThai.NHAP,
                                                                    DotDieuChuyen.TrangThai.CHO_XAC_NHAN]).exists():
        return "Hồ sơ đang nằm trong một đợt điều chuyển chưa xong."
    if hs.dot_nhap_kho_id and hs.dot_nhap_kho.trang_thai == DotNhapKho.TrangThai.NHAP:
        return "Hồ sơ đang nằm trong đợt nhập kho chưa xác nhận. Bỏ hồ sơ khỏi đợt nhập kho trước."
    return None


def _noi_dat_chu(hs):
    if hs.hop_id:
        return f"Hộp/cặp/bìa {hs.hop.ma}"
    if hs.vi_tri_id:
        return f"Để rời tại {hs.vi_tri.ma}"
    return ""


@transaction.atomic
def de_xuat_xoa(hs, nguoi_dung, ly_do):
    from apps.tai_khoan.phan_quyen import co_quyen

    if not co_quyen(nguoi_dung, "ho_so.de_xuat_xoa"):
        raise ValidationError("Bạn không có quyền đề xuất xóa hồ sơ.")
    ly_do = _ly_do(ly_do)
    hs = HoSo.objects.select_for_update(of=("self",)).get(pk=hs.pk)
    if (loi := ly_do_khong_de_xuat_xoa(hs)) is not None:
        raise ValidationError(loi)
    dx = DeXuatXoa.objects.create(ho_so=hs, ly_do=ly_do, nguoi_de_xuat=nguoi_dung,
                                  trang_thai_hs_luc_de_xuat=hs.trang_thai)
    _ghi(NhatKyHeThong.HanhDong.TAO, nguoi_dung, dx, f"Đề xuất xóa hồ sơ {hs.ma or hs.pk}: {ly_do}",
         du_lieu_sau={"ho_so": hs.pk, "trang_thai_ho_so": hs.trang_thai})
    return dx


@transaction.atomic
def xu_ly_de_xuat_xoa(dx, nguoi_dung, hanh_dong, ly_do=""):
    """hanh_dong: "duyet" | "tu_choi" (lãnh đạo, không phải người đề xuất) | "rut" (chính người đề xuất)."""
    from apps.tai_khoan.phan_quyen import co_quyen

    dx = DeXuatXoa.objects.select_for_update(of=("self",)).select_related("ho_so").get(pk=dx.pk)
    if dx.trang_thai != DXX.CHO_DUYET:
        raise ValidationError("Đề xuất này đã được xử lý.")
    now = timezone.now()
    if hanh_dong == "rut":
        if dx.nguoi_de_xuat_id != nguoi_dung.pk:
            raise ValidationError("Chỉ người đề xuất mới rút lại được.")
        dx.trang_thai = DXX.RUT_LAI
        dx.save()
        _ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung, dx, "Rút lại đề xuất xóa hồ sơ",
             du_lieu_truoc={"trang_thai": DXX.CHO_DUYET}, du_lieu_sau={"trang_thai": DXX.RUT_LAI})
        return dx
    if hanh_dong not in ("duyet", "tu_choi"):
        raise ValidationError("Thao tác không hợp lệ.")
    if not co_quyen(nguoi_dung, "ho_so.duyet_xoa"):
        raise ValidationError("Bạn không có quyền duyệt đề xuất xóa hồ sơ.")
    if dx.nguoi_de_xuat_id == nguoi_dung.pk:
        raise ValidationError("Người đề xuất không tự duyệt đề xuất của mình.")
    if hanh_dong == "tu_choi":
        dx.ly_do_tu_choi = _ly_do(ly_do)
        dx.trang_thai, dx.nguoi_duyet, dx.thoi_diem_duyet = DXX.TU_CHOI, nguoi_dung, now
        dx.save()
        _ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung, dx, f"Không duyệt đề xuất xóa hồ sơ: {dx.ly_do_tu_choi}",
             du_lieu_truoc={"trang_thai": DXX.CHO_DUYET}, du_lieu_sau={"trang_thai": DXX.TU_CHOI})
        return dx
    hs = HoSo.objects.select_for_update(of=("self",)).select_related("hop", "vi_tri", "dot_nhap_kho").get(
        pk=dx.ho_so_id)
    # Kiểm tra lại: từ lúc đề xuất, hồ sơ có thể đã vào danh mục hủy, có phiếu mượn...
    dx.trang_thai = DXX.RUT_LAI  # tạm, để kiểm tra không tính chính đề xuất này là "đang chờ"
    dx.save(update_fields=["trang_thai"])
    if (loi := ly_do_khong_de_xuat_xoa(hs)) is not None:
        raise ValidationError("Không xóa được lúc này: " + loi)
    truoc = {"trang_thai": hs.trang_thai, "hop": hs.hop_id, "vi_tri": hs.vi_tri_id, "ma": hs.ma,
             "phong": hs.phong_id, "so_quan_ly": hs.so_quan_ly, "ho_so_so": hs.ho_so_so}
    dx.noi_dat_cu = _noi_dat_chu(hs)[:300]
    # Giữ phông, số quản lý, hồ sơ số để còn đối chiếu M04, M07 đã ký; không dùng lại các số này. Chỉ gỡ khỏi hộp, vị trí.
    hs.trang_thai = TT.HUY_NHAP
    hs.hop, hs.vi_tri = None, None
    hs.save()
    dx.trang_thai, dx.nguoi_duyet, dx.thoi_diem_duyet = DXX.DA_DUYET, nguoi_dung, now
    dx.save()
    _ghi(NhatKyHeThong.HanhDong.SUA, nguoi_dung, hs,
         f"Xóa hồ sơ theo đề xuất {dx.pk} của {dx.nguoi_de_xuat.ho_ten or dx.nguoi_de_xuat.username}: {dx.ly_do}",
         du_lieu_truoc=truoc, du_lieu_sau={"trang_thai": TT.HUY_NHAP, "noi_dat_cu": dx.noi_dat_cu})
    return dx
