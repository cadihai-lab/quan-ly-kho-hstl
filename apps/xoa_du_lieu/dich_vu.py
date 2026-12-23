"""Xóa bản nháp và xóa dữ liệu của quản trị (người dùng yêu cầu 22/12/2026).

- Bản nháp (chưa trình, chưa ai phê duyệt): người có quyền lập loại dữ liệu đó xóa được.
- Đợt đã dừng, đã hủy, phiếu không được duyệt: xóa như bản nháp (người dùng yêu cầu 23/12/2026).
- Đã được phê duyệt, ban hành, xác nhận: khóa với mọi người, trừ người có quyền "he_thong.xoa_tat_ca" (mặc định là vai
  trò Quản trị hệ thống), trong phạm vi đơn vị được giao. Phải ghi lý do.
- Hồ sơ và đợt nộp lưu: đánh dấu đã xóa, không còn trong danh sách, dữ liệu vẫn giữ (như đề xuất xóa hồ sơ trước đây).
  Các loại khác: xóa hẳn khỏi CSDL; toàn bộ nội dung đã xóa được chép vào một dòng nhật ký "Xóa".
- Nhật ký hệ thống không ai xóa được.

Trigger chặn xóa ở CSDL chỉ cho qua trong khối cho_phep_xoa() (xem migrations/0001).
"""
import contextlib
from dataclasses import dataclass
from typing import Callable

from django.core.exceptions import ValidationError
from django.db import connection, models, transaction
from django.db.models import Q
from django.db.models.deletion import CASCADE

from apps.danh_muc.models import BangDanhMuc, LoaiHoSo, NhomHoSo
from apps.dieu_chuyen.models import DongDieuChuyen, DotDieuChuyen
from apps.ho_so.models import ChungTuKetThuc, DeXuatXoa, DotNhapKho, DotNopLuu, HoSo, Phong
from apps.khai_thac.models import BienBanHuHong, DongBienBan, GiaoNhan, PhieuYeuCau
from apps.kho.models import DiChuyenHop, Hop, SoBanGiaoChiaKhoa, SoRaVaoKho, ViTri
from apps.kiem_ke.models import DongKiemKe, DotKiemKe, HopKiemKe
from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.middleware import lay_ip, yeu_cau_hien_tai
from apps.nhat_ky.models import NhatKyHeThong
from apps.nhat_ky.theo_doi import anh_chup
from apps.tai_khoan.models import NguoiDung, PhanCong
from apps.tai_khoan.phan_quyen import co_quyen, pham_vi_hop_nhat
from apps.to_chuc.models import DonVi
from apps.xet_huy.models import DongDanhMuc, DotXetHuy, TepDot, ThanhVienHoiDong

XOA_TAT_CA = "he_thong.xoa_tat_ca"
HS = HoSo.TrangThai


@contextlib.contextmanager
def cho_phep_xoa():
    """Mở khóa trigger chặn xóa, chỉ trong giao dịch hiện tại và chỉ trong khối này."""
    with connection.cursor() as c:
        c.execute("SELECT set_config('kho_hstl.cho_xoa', '1', true)")
    try:
        yield
    finally:
        if not connection.needs_rollback:  # giao dịch đã lỗi thì PostgreSQL tự trả về giá trị cũ khi hoàn tác
            with connection.cursor() as c:
                c.execute("SELECT set_config('kho_hstl.cho_xoa', '', true)")


def _chup(qs):
    return [anh_chup(o) for o in qs]


def _xoa_het(*ds_qs):
    """Chép nội dung rồi xóa từng tập, theo thứ tự con trước cha. Trả về {tên bảng: [nội dung]}."""
    kq = {}
    for qs in ds_qs:
        ban = _chup(qs)
        if ban:
            kq[qs.model._meta.label] = ban
        qs.delete()  # QuerySet.delete: không đi qua Model.delete đang bị khóa
    return kq


def _mot(o):
    return type(o).objects.filter(pk=o.pk)


def dang_tham_chieu(o, bo_qua=()):
    """Những chỗ còn trỏ tới đối tượng (dữ liệu danh mục gốc: đơn vị, vị trí, hộp, phông, người dùng)."""
    ds = []
    for f in o._meta.get_fields(include_hidden=True):
        if not (f.auto_created and not f.concrete and (f.one_to_many or f.one_to_one)):
            continue
        m = f.related_model
        if m in bo_qua or f.on_delete is CASCADE:
            continue
        n = m._base_manager.filter(**{f.field.name: o.pk}).count()
        if n:
            ds.append(f"{m._meta.verbose_name} ({n})")
    return list(dict.fromkeys(ds))


def _chan_tham_chieu(o, bo_qua=(), goi_y=""):
    ds = dang_tham_chieu(o, bo_qua)
    if not ds:
        return None
    return ("Còn dữ liệu gắn với mục này: " + ", ".join(ds[:6]) + (", …" if len(ds) > 6 else "")
            + ". Xóa hoặc chuyển các dữ liệu đó trước" + (f", hoặc {goi_y}" if goi_y else "") + ".")


# ---------------- Danh mục hồ sơ ----------------

def _dm_ho_so(b):
    return HoSo.objects.filter(loai_ho_so__bang=b)


def _dm_he_qua(b):
    kq = [f"{b.loai_ho_so.count()} dòng trong danh mục bị xóa theo."]
    n = _dm_ho_so(b).count()
    if n:
        kq.append(f"{n} hồ sơ đang gắn mục của danh mục này: vẫn giữ nguyên thời hạn bảo quản, chỉ bỏ liên kết tới mục.")
    if b.trang_thai == b.TrangThai.HIEU_LUC:
        cu = _dm_khoi_phuc(b)
        kq.append(f"Danh mục theo QĐ {cu.so_quyet_dinh} có hiệu lực trở lại." if cu else
                  "Sau khi xóa sẽ không còn danh mục nào đang hiệu lực: các phòng chưa mở được hồ sơ mới.")
    return kq


def _dm_khoi_phuc(b):
    cu = b.thay_the
    return cu if b.trang_thai == b.TrangThai.HIEU_LUC and cu and cu.trang_thai == b.TrangThai.HET_HIEU_LUC else None


def _dm_xoa(b, nguoi_dung):
    lien_ket = {}
    for loai in LoaiHoSo.objects.filter(bang=b, ho_so__isnull=False).distinct():
        hs = HoSo.objects.filter(loai_ho_so=loai)
        lien_ket[loai.ma] = sorted(hs.values_list("pk", flat=True))
        hs.filter(thoi_han_can_cu="").update(
            thoi_han_can_cu=f"Mục {loai.ma} theo QĐ {b.so_quyet_dinh} (danh mục đã xóa)"[:300])
        hs.update(loai_ho_so=None)
    cu = _dm_khoi_phuc(b)
    if cu is not None:
        _mot(cu).update(trang_thai=b.TrangThai.HIEU_LUC)
    BangDanhMuc.objects.filter(thay_the=b).update(thay_the=None)
    kq = _xoa_het(LoaiHoSo.objects.filter(bang=b), NhomHoSo.objects.filter(bang=b), _mot(b))
    if lien_ket:
        kq["ho_so_da_go_lien_ket"] = lien_ket
    if cu is not None:
        kq["danh_muc_hieu_luc_tro_lai"] = cu.pk
    return kq


# ---------------- Hồ sơ, nộp lưu, nhập kho ----------------

def _hs_chan(h):
    from apps.dieu_chuyen.dich_vu import ho_so_dang_trong_dot
    from apps.xet_huy.dich_vu import ho_so_dang_xet

    TP = PhieuYeuCau.TrangThai
    p = h.phieu_khai_thac.filter(trang_thai__in=[TP.DA_DUYET, TP.DANG_SU_DUNG]).first()
    if p:
        return f"Hồ sơ đang giao theo phiếu yêu cầu số {p.pk}. Nhận lại hồ sơ hoặc xóa phiếu đó trước."
    if ho_so_dang_xet().filter(pk=h.pk).exists():
        return "Hồ sơ đang nằm trong một đợt xét hủy chưa xong. Bỏ hồ sơ ra hoặc xóa đợt xét hủy đó trước."
    if ho_so_dang_trong_dot().filter(pk=h.pk).exists():
        return "Hồ sơ đang nằm trong một đợt điều chuyển chưa xong. Bỏ hồ sơ ra hoặc xóa đợt điều chuyển đó trước."
    return None


def _hs_he_qua(h):
    kq = ["Hồ sơ không còn trong mọi danh sách, tìm kiếm và thống kê. Dữ liệu và mục lục vẫn giữ trong hệ thống."]
    if h.hop_id or h.vi_tri_id:
        kq.append(f"Hồ sơ rời khỏi nơi đặt {h.ma_noi_dat}. Hồ sơ giấy ngoài kho phải tự lấy ra.")
    return kq


def _hs_xoa(h, nguoi_dung):
    truoc = anh_chup(h)
    h.trang_thai, h.hop, h.vi_tri = HS.HUY_NHAP, None, None
    if h.dot_nhap_kho_id and h.dot_nhap_kho.trang_thai == DotNhapKho.TrangThai.NHAP:
        h.dot_nhap_kho = None
    h.save()
    DeXuatXoa.objects.filter(ho_so=h, trang_thai=DeXuatXoa.TrangThai.CHO_DUYET).update(
        trang_thai=DeXuatXoa.TrangThai.DA_DUYET, nguoi_duyet=nguoi_dung)
    return {"ho_so.HoSo": [truoc]}


def _nl_chia(d):
    """(hồ sơ phòng đã lập xong: trở về danh sách đang lập, hồ sơ nhập thẳng trong đợt: xóa theo, đã duyệt: giữ)."""
    chua = d.ho_so.filter(trang_thai__in=[HS.NHAP, HS.CHO_TIEP_NHAN])
    da_lap = ChungTuKetThuc.objects.values("ho_so")
    return (chua.filter(pk__in=da_lap), chua.exclude(pk__in=da_lap),
            d.ho_so_hieu_luc().exclude(trang_thai__in=[HS.NHAP, HS.CHO_TIEP_NHAN]))


def _nl_he_qua(d):
    ve, xoa, giu = (q.count() for q in _nl_chia(d))
    kq = []
    if xoa:
        kq.append(f"{xoa} hồ sơ nhập thẳng trong đợt bị xóa theo.")
    if ve:
        kq.append(f"{ve} hồ sơ phòng đã lập xong trở về danh sách Hồ sơ đang lập.")
    if giu:
        kq.append(f"{giu} hồ sơ đã được phê duyệt vẫn giữ nguyên, chỉ không còn thuộc đợt này.")
    return kq or ["Đợt không có hồ sơ nào."]


def _nl_xoa(d, nguoi_dung):
    ve, xoa, giu = _nl_chia(d)
    truoc = {"ho_so.DotNopLuu": [anh_chup(d)], "ho_so_xoa_theo": _chup(xoa),
             "ho_so_tro_ve_dang_lap": _chup(ve), "ho_so_da_duyet_giu_lai": list(giu.values_list("pk", flat=True))}
    bo_so = {"phong": None, "so_quan_ly": None, "ho_so_so": None}
    giu.update(dot_nop_luu=None)
    # "xoa" trước "ve": đổi trạng thái xong thì tập đó không còn khớp điều kiện của tập kia
    xoa.update(trang_thai=HS.HUY_NHAP, **bo_so)
    ve.update(trang_thai=HS.NHAP, dot_nop_luu=None, **bo_so)
    d.trang_thai = d.TrangThai.DA_XOA
    d.save(update_fields=["trang_thai"])
    return truoc


def _nk_he_qua(d):
    n = d.ho_so.exclude(trang_thai=HS.HUY_NHAP).count()
    if d.trang_thai == d.TrangThai.NHAP:
        return [f"{n} hồ sơ trong đợt trở về danh sách chờ nhập kho."]
    return [f"{n} hồ sơ vẫn ở trong kho, đúng nơi đặt hiện tại.", "Đợt không còn trong sổ nhập kho M10."]


def _nk_xoa(d, nguoi_dung):
    ids = list(d.ho_so.values_list("pk", flat=True))
    d.ho_so.update(dot_nhap_kho=None)
    return {**_xoa_het(_mot(d)), "ho_so_trong_dot": ids}


# ---------------- Khai thác, kiểm kê, xét hủy, điều chuyển ----------------

def _p_chan(p):
    if p.trang_thai == p.TrangThai.DANG_SU_DUNG and p.can_hoan_tra:
        return "Hồ sơ của phiếu này đang ở ngoài kho. Ghi nhận trả lại trước, để không mất dấu người đang giữ hồ sơ."
    return None


def _p_he_qua(p):
    kq = []
    if GiaoNhan.objects.filter(phieu=p).exists():
        kq.append("Dòng giao nhận trong sổ M12 (M14) bị xóa theo.")
    n = BienBanHuHong.objects.filter(giao_nhan__phieu=p).count()
    if n:
        kq.append(f"{n} biên bản hư hỏng, mất (M15) bị xóa theo.")
    return kq


def _p_xoa(p, nguoi_dung):
    kem = {"ho_so_cua_phieu": list(p.ho_so.values_list("pk", flat=True))}
    return {**_xoa_het(DongBienBan.objects.filter(bien_ban__giao_nhan__phieu=p),
                       BienBanHuHong.objects.filter(giao_nhan__phieu=p), GiaoNhan.objects.filter(phieu=p), _mot(p)),
            **kem}


def _kk_he_qua(d):
    return [f"Kết quả kiểm của {d.hop.filter(da_kiem=True).count()}/{d.hop.count()} hộp, tầng bị xóa theo. "
            "Hồ sơ trong kho không thay đổi."]


def _kk_xoa(d, nguoi_dung):
    return _xoa_het(DongKiemKe.objects.filter(hop_kiem_ke__dot=d), HopKiemKe.objects.filter(dot=d), _mot(d))


def _xh_cho_huy(d):
    if d.trang_thai not in (d.TrangThai.DA_QUYET_DINH, d.TrangThai.DA_BAN_GIAO):
        return HoSo.objects.none()
    return HoSo.objects.filter(pk__in=d.dong.filter(con_trong_danh_muc=True).values("ho_so"), trang_thai=HS.CHO_HUY)


def _xh_he_qua(d):
    kq = [f"Danh mục {d.dong.filter(con_trong_danh_muc=True).count()} hồ sơ, Hội đồng và {d.tep.count()} bản quét của "
          "đợt bị xóa theo."]
    n = _xh_cho_huy(d).count()
    if n:
        kq.append(f"{n} hồ sơ đang chờ tiêu hủy trở lại trạng thái trước khi có quyết định hủy.")
    if d.trang_thai == d.TrangThai.HOAN_TAT:
        kq.append("Hồ sơ đã tiêu hủy vẫn ghi là đã tiêu hủy. Lưu ý: QĐ 424 Điều 18 khoản 5 yêu cầu giữ hồ sơ về việc "
                  "hủy ít nhất 20 năm.")
    return kq


def _xh_xoa(d, nguoi_dung):
    cho_huy = _xh_cho_huy(d)
    ids = list(cho_huy.values_list("pk", flat=True))
    HoSo.objects.filter(pk__in=ids).filter(Q(hop__isnull=False) | Q(vi_tri__isnull=False)).update(
        trang_thai=HS.TRONG_KHO)
    HoSo.objects.filter(pk__in=ids, trang_thai=HS.CHO_HUY).update(trang_thai=HS.DA_NOP_LUU)
    # Ý kiến giữ lại của thành viên hội đồng (bảng của PR #94, có thể gộp sau): xóa trước vì trỏ tới thành viên và dòng
    y_kien = [f.related_model.objects.filter(dong__dot=d) for f in DongDanhMuc._meta.related_objects
              if f.name == "y_kien"]
    kq = _xoa_het(*y_kien, TepDot.objects.filter(dot=d), ThanhVienHoiDong.objects.filter(dot=d),
                  DongDanhMuc.objects.filter(dot=d), _mot(d))
    return {**kq, "ho_so_het_cho_huy": ids}


def _dc_he_qua(d):
    n = d.dong.filter(con_trong_dot=True).count()
    if d.trang_thai == d.TrangThai.DA_DIEU_CHUYEN:
        return [f"{n} hồ sơ đã điều chuyển vẫn ở nơi mới, không tự chuyển ngược lại."]
    return [f"Danh sách {n} hồ sơ của đợt bị xóa theo; bản thân hồ sơ không thay đổi."]


def _dc_xoa(d, nguoi_dung):
    return _xoa_het(DongDieuChuyen.objects.filter(dot=d), _mot(d))


# ---------------- Sổ kho, hộp, vị trí, phông, đơn vị, người dùng ----------------

def _don(o, nguoi_dung):
    return _xoa_het(_mot(o))


def _hop_xoa(h, nguoi_dung):
    return _xoa_het(DiChuyenHop.objects.filter(hop=h), _mot(h))


def _vt_xoa(v, nguoi_dung):
    kho = v.kho
    if kho is not None and kho.so_do and any(o.get("ma") == v.ma for o in kho.so_do.get("o", [])):
        kho.so_do = {**kho.so_do, "o": [o for o in kho.so_do["o"] if o.get("ma") != v.ma]}
        kho.save(update_fields=["so_do", "ngay_cap_nhat"])
    return _don(v, nguoi_dung)


def _nd_chan(u):
    return _chan_tham_chieu(u, bo_qua=(PhanCong,), goi_y="khóa tài khoản thay cho xóa")


def _nd_xoa(u, nguoi_dung):
    if u.pk == nguoi_dung.pk:
        raise ValidationError("Không tự xóa tài khoản của mình.")
    return _xoa_het(PhanCong.objects.filter(nguoi_dung=u), _mot(u))


# ---------------- Sổ đăng ký các loại xóa được ----------------

def _kho_trong(dau, pv):
    return (Q(**{f"{dau}__kho__isnull": True, f"{dau}__don_vi_quan_ly_id__in": pv})
            | Q(**{f"{dau}__kho__don_vi_quan_ly_id__in": pv}))


def _trong_pv_view(module, u, o):
    from importlib import import_module

    return import_module(module).dot_trong_pham_vi(u).filter(pk=o.pk).exists()


def _kho_ghi(u, o):
    from apps.kho.dich_vu import vi_tri_trong_pham_vi

    return vi_tri_trong_pham_vi(u, "kho.nhap_kho").filter(pk=o.kho_id).exists()


def _p_quyen(u, p):
    return (p.nguoi_lap_id == u.pk or co_quyen(u, "khai_thac.lap_phieu_thay")
            or (p.khong_dang_nhap and co_quyen(u, "khai_thac.giao_nhan")))


@dataclass(frozen=True)
class LoaiXoa:
    ten: str
    model: type
    trang_ds: str
    xoa: Callable
    pham_vi: Callable  # (tập id đơn vị) -> Q, cho quản trị được giao theo đơn vị
    he_qua: Callable = lambda o: []
    chan: Callable = lambda o: None
    nhap: Callable = lambda o: False  # còn là bản nháp, chưa ai phê duyệt
    dung: Callable = lambda o: False  # đã dừng, đã hủy hoặc không được duyệt: xóa như bản nháp
    quyen_nhap: Callable = lambda u, o: False  # người dùng thường xóa được bản nháp (hoặc việc đã dừng) này
    tim: tuple = ()
    lien_quan: tuple = ()
    bo_qua: Q = None  # đã xóa rồi, không liệt kê
    giu_du_lieu: bool = False  # chỉ đánh dấu đã xóa
    nhom: str = "Nghiệp vụ"

    def chua_duyet(self, o):
        """Chưa được phê duyệt và không còn ai đang xử lý: người lập tự xóa được, không phải ghi lý do."""
        return self.nhap(o) or self.dung(o)


_KHONG = Q(pk__in=[])  # không thuộc riêng đơn vị nào: chỉ quản trị toàn chi nhánh
TX, TK, TD, TP, TN = (DotXetHuy.TrangThai, DotKiemKe.TrangThai, DotDieuChuyen.TrangThai, PhieuYeuCau.TrangThai,
                      DotNopLuu.TrangThai)

LOAI = {
    "danh-muc": LoaiXoa(
        "Danh mục hồ sơ", BangDanhMuc, "danh_muc_ds", _dm_xoa, lambda pv: _KHONG, _dm_he_qua,
        nhap=lambda b: b.sua_duoc, quyen_nhap=lambda u, b: co_quyen(u, "danh_muc.quan_ly"),
        tim=("so_quyet_dinh__icontains", "trich_yeu__icontains")),
    "ho-so": LoaiXoa(
        "Hồ sơ", HoSo, "ho_so_ds", _hs_xoa, lambda pv: Q(don_vi_id__in=pv), _hs_he_qua, _hs_chan,
        nhap=lambda h: h.trang_thai == HS.NHAP, quyen_nhap=lambda u, h: co_quyen(u, "ho_so.lap_nop_luu", h.don_vi_id),
        tim=("tim_kiem__contains",), lien_quan=("don_vi", "hop", "vi_tri"), bo_qua=Q(trang_thai=HS.HUY_NHAP),
        giu_du_lieu=True),
    "nop-luu": LoaiXoa(
        "Đợt nộp lưu", DotNopLuu, "dot_nop_luu_ds", _nl_xoa, lambda pv: Q(don_vi_id__in=pv), _nl_he_qua,
        nhap=lambda d: d.sua_duoc, quyen_nhap=lambda u, d: co_quyen(u, "ho_so.lap_nop_luu", d.don_vi_id),
        tim=("don_vi__ten__icontains", "can_cu__icontains"), lien_quan=("don_vi",), bo_qua=Q(trang_thai=TN.DA_XOA),
        giu_du_lieu=True),
    "nhap-kho": LoaiXoa(
        "Đợt nhập kho", DotNhapKho, "nhap_kho_ds", _nk_xoa,
        lambda pv: Q(nguoi_ban_giao__don_vi_id__in=pv) & ~Q(pk__in=HoSo.objects.filter(
            dot_nhap_kho__isnull=False).exclude(don_vi_id__in=pv).values("dot_nhap_kho")), _nk_he_qua,
        nhap=lambda d: d.trang_thai == d.TrangThai.NHAP, quyen_nhap=lambda u, d: co_quyen(u, "ho_so.tiep_nhan"),
        tim=("nguoi_ban_giao__ho_ten__icontains", "ghi_chu__icontains")),
    "phieu": LoaiXoa(
        "Phiếu yêu cầu, mượn trả", PhieuYeuCau, "phieu_ds", _p_xoa, lambda pv: Q(don_vi_id__in=pv), _p_he_qua, _p_chan,
        nhap=lambda p: p.sua_duoc, dung=lambda p: p.trang_thai in (TP.TU_CHOI, TP.DA_HUY), quyen_nhap=_p_quyen, tim=("ho_ten__icontains", "noi_dung__icontains"),
        lien_quan=("don_vi",)),
    "kiem-ke": LoaiXoa(
        "Đợt kiểm kê", DotKiemKe, "kiem_ke_ds", _kk_xoa, lambda pv: _kho_trong("pham_vi", pv), _kk_he_qua,
        nhap=lambda d: d.trang_thai == TK.DANG_KIEM, dung=lambda d: d.trang_thai == TK.DUNG,
        quyen_nhap=lambda u, d: co_quyen(u, "kiem_ke.thuc_hien") and _trong_pv_view("apps.kiem_ke.views", u, d),
        tim=("ten__icontains",)),
    "dieu-chuyen": LoaiXoa(
        "Đợt điều chuyển", DotDieuChuyen, "dieu_chuyen_ds", _dc_xoa,
        lambda pv: Q(tu_don_vi_id__in=pv) | Q(tu_don_vi__isnull=True, tu_hop__don_vi_id__in=pv), _dc_he_qua,
        nhap=lambda d: d.trang_thai == TD.NHAP, dung=lambda d: d.trang_thai == TD.HUY,
        quyen_nhap=lambda u, d: co_quyen(u, "dieu_chuyen.lap") and _trong_pv_view("apps.dieu_chuyen.views", u, d),
        tim=("can_cu__icontains",), lien_quan=("tu_don_vi", "den_don_vi", "tu_hop", "den_hop")),
    "xet-huy": LoaiXoa(
        "Đợt xét hủy", DotXetHuy, "dot_xet_huy_ds", _xh_xoa, lambda pv: Q(chi_nhanh_id__in=pv), _xh_he_qua,
        nhap=lambda d: d.trang_thai == TX.LAP_DANH_MUC, dung=lambda d: d.trang_thai == TX.DUNG,
        quyen_nhap=lambda u, d: co_quyen(u, "xet_huy.lap") and _trong_pv_view("apps.xet_huy.views", u, d),
        tim=("ten__icontains",)),
    "so-ra-vao": LoaiXoa(
        "Sổ ra vào kho (M09)", SoRaVaoKho, "so_ra_vao", _don, lambda pv: _kho_trong("kho", pv),
        nhap=lambda o: o.trang_thai != o.TrangThai.DA_DUYET, quyen_nhap=_kho_ghi,
        tim=("ho_ten__icontains", "muc_dich__icontains"), lien_quan=("kho",)),
    "so-chia-khoa": LoaiXoa(
        "Sổ chìa khóa (M11)", SoBanGiaoChiaKhoa, "so_chia_khoa", _don, lambda pv: _kho_trong("kho", pv),
        nhap=lambda o: bool(o.nguoi_nhan_id) and o.thoi_diem_xac_nhan is None, quyen_nhap=_kho_ghi,
        tim=("ly_do__icontains", "nguoi_quan_ly_kho__icontains"), lien_quan=("kho",)),
    "hop": LoaiXoa(
        "Hộp, cặp, bìa", Hop, "hop_ds", _hop_xoa, lambda pv: Q(don_vi_id__in=pv),
        lambda h: ["Lịch sử di chuyển của hộp bị xóa theo."],
        lambda h: _chan_tham_chieu(h, (DiChuyenHop,), "chuyển hộp sang ngừng sử dụng"), tim=("ma__icontains",),
        lien_quan=("vi_tri",), nhom="Kho và hệ thống"),
    "vi-tri": LoaiXoa(
        "Vị trí kho", ViTri, "kho_ds", _vt_xoa,
        lambda pv: Q(kho__isnull=True, don_vi_quan_ly_id__in=pv) | Q(kho__don_vi_quan_ly_id__in=pv),
        lambda v: ["Ô của vị trí này trên sơ đồ kho (nếu có) cũng được bỏ."],
        lambda v: _chan_tham_chieu(v, (), "chuyển vị trí sang ngừng sử dụng"),
        tim=("ma__icontains", "ten__icontains"), lien_quan=("kho",), nhom="Kho và hệ thống"),
    "phong": LoaiXoa(
        "Phông lưu trữ", Phong, "phong_ds", _don, lambda pv: Q(don_vi_id__in=pv),
        chan=lambda p: _chan_tham_chieu(p, (), "chuyển phông sang ngừng sử dụng"),
        tim=("so__icontains", "ten__icontains"), nhom="Kho và hệ thống"),
    "don-vi": LoaiXoa(
        "Đơn vị", DonVi, "don_vi_ds", _don, lambda pv: Q(pk__in=pv),
        chan=lambda d: _chan_tham_chieu(d, (), "chuyển đơn vị sang ngừng hoạt động"),
        tim=("ma__icontains", "ten__icontains"), nhom="Kho và hệ thống"),
    "nguoi-dung": LoaiXoa(
        "Người dùng", NguoiDung, "nguoi_dung_ds", _nd_xoa, lambda pv: Q(don_vi_id__in=pv),
        lambda u: ["Các phân công vai trò của tài khoản bị xóa theo."], _nd_chan,
        tim=("username__icontains", "ho_ten__icontains"), lien_quan=("don_vi",), nhom="Kho và hệ thống"),
}
THEO_MODEL = {v.model: k for k, v in LOAI.items()}


def con_lai(lx):
    qs = lx.model.objects.all()
    if lx.lien_quan:
        qs = qs.select_related(*lx.lien_quan)
    return qs.exclude(lx.bo_qua) if lx.bo_qua is not None else qs


def trong_pham_vi_quan_tri(user, lx):
    """Dữ liệu người dùng được xóa với quyền quản trị (rỗng nếu không có quyền)."""
    pv = pham_vi_hop_nhat(user, (XOA_TAT_CA,))
    qs = con_lai(lx)
    if pv is None:
        return qs
    return qs.filter(lx.pham_vi(pv)) if pv else qs.none()


def la_quan_tri(user, lx, o):
    if not co_quyen(user, XOA_TAT_CA):
        return False
    return pham_vi_hop_nhat(user, (XOA_TAT_CA,)) is None or trong_pham_vi_quan_tri(user, lx).filter(pk=o.pk).exists()


def duoc_xoa(user, lx, o):
    """Người dùng có được xóa đối tượng này không: quản trị trong phạm vi, hoặc người lập khi còn là bản nháp."""
    if not getattr(user, "is_authenticated", False):
        return False
    return (lx.chua_duyet(o) and lx.quyen_nhap(user, o)) or la_quan_tri(user, lx, o)


def trang_thai_chu(o):
    if hasattr(o, "get_trang_thai_display"):
        return o.get_trang_thai_display()
    for truong, co, khong in (("con_su_dung", "Đang sử dụng", "Ngừng sử dụng"),
                              ("con_hieu_luc", "Hoạt động", "Ngừng hoạt động"), ("is_active", "Hoạt động", "Đã khóa")):
        if hasattr(o, truong):
            return co if getattr(o, truong) else khong
    if isinstance(o, SoBanGiaoChiaKhoa):
        return "Đã xác nhận" if o.thoi_diem_xac_nhan else ("Chờ xác nhận" if o.nguoi_nhan_id else "Đã ghi sổ")
    return ""


def ten_hien_thi(o):
    if isinstance(o, HoSo):
        return f"{o.ma or '(chưa có mã)'} · {o.tieu_de}"
    if isinstance(o, SoRaVaoKho):
        return f"{o.kho.ma} {o.ngay:%d/%m/%Y} {o.gio_vao:%H:%M} · {o.ho_ten}: {o.muc_dich}"
    if isinstance(o, SoBanGiaoChiaKhoa):
        return f"{o.kho.ma} · {o.get_loai_display()}: {o.ly_do}"
    if isinstance(o, PhieuYeuCau):
        return f"{o} · {o.ho_ten}"
    if isinstance(o, ViTri):
        return f"{o.ma} · {o.ten}"
    return str(o)


@transaction.atomic
def xoa(ma_loai, ids, nguoi_dung, ly_do=""):
    """Xóa một hoặc nhiều đối tượng cùng loại. Một đối tượng không xóa được thì không xóa đối tượng nào."""
    lx = LOAI[ma_loai]
    ly_do = (ly_do or "").strip()[:500]
    ids = set(ids)
    ds = list(lx.model.objects.select_for_update().filter(pk__in=ids).order_by("pk"))
    if lx.bo_qua is not None:
        con = set(con_lai(lx).filter(pk__in=ids).values_list("pk", flat=True))
        ds = [o for o in ds if o.pk in con]
    if len(ds) != len(ids):
        raise ValidationError("Dữ liệu đã được xóa hoặc không còn tồn tại. Tải lại danh sách.")
    for o in ds:
        ten = ten_hien_thi(o)
        if not duoc_xoa(nguoi_dung, lx, o):
            raise ValidationError(f"{ten}: đã được phê duyệt hoặc ngoài phạm vi của bạn, chỉ quản trị xóa được.")
        nhap = lx.nhap(o)
        if not lx.chua_duyet(o) and not ly_do:
            raise ValidationError("Ghi lý do xóa.")
        if (loi := lx.chan(o)) is not None:
            raise ValidationError(f"{ten}: {loi}")
        pk, tt = o.pk, trang_thai_chu(o)
        try:
            with cho_phep_xoa(), transaction.atomic():
                truoc = lx.xoa(o, nguoi_dung)
        except models.ProtectedError as e:
            con = sorted({str(x._meta.verbose_name) for x in e.protected_objects})
            raise ValidationError(f"{ten}: còn dữ liệu gắn với mục này ({', '.join(con)}).") from e
        nhat_ky.ghi(NhatKyHeThong.HanhDong.XOA, nguoi_dung=nguoi_dung, dia_chi_ip=lay_ip(yeu_cau_hien_tai()),
                    doi_tuong=lx.model._meta.label, doi_tuong_id=pk,
                    mo_ta=f"Xóa {'bản nháp ' if nhap else ''}{lx.ten.lower()}: {ten}" + (f" ({tt})" if tt else "")
                    + (f". Lý do: {ly_do}" if ly_do else ""), du_lieu_truoc=truoc)
    return len(ds)
