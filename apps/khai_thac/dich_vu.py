"""Nghiệp vụ sử dụng tài liệu lưu trữ (QT 2719 Điều 12)."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.ho_so.models import HoSo

from .models import BienBanHuHong, DongBienBan, GiaoNhan, PhieuYeuCau

TT = PhieuYeuCau.TrangThai
HT = PhieuYeuCau.HinhThuc


def _khoa(phieu):
    return PhieuYeuCau.objects.select_for_update(of=("self",)).get(pk=phieu.pk)


def ho_so_dang_su_dung():
    """Hồ sơ đang ở ngoài kho theo một phiếu chưa hoàn trả."""
    return HoSo.objects.filter(phieu_khai_thac__trang_thai=TT.DANG_SU_DUNG,
                               phieu_khai_thac__hinh_thuc__in=[HT.TAI_CHO, HT.MANG_RA])


def qua_han(hom_nay=None):
    return PhieuYeuCau.objects.filter(trang_thai=TT.DANG_SU_DUNG, han_tra__lt=hom_nay or timezone.localdate())


@transaction.atomic
def gui(phieu, nguoi_dung):
    phieu = _khoa(phieu)
    if not phieu.sua_duoc:
        raise ValidationError("Phiếu không ở trạng thái đang lập.")
    if phieu.nguoi_lap_id != nguoi_dung.pk:
        raise ValidationError("Chỉ người lập phiếu được gửi.")
    if not phieu.da_duyet_van_ban:
        raise ValidationError("Xác nhận Văn bản/Tờ trình đề nghị đã được lãnh đạo duyệt trước khi gửi.")
    phieu.full_clean()
    phieu.trang_thai = TT.CHO_KIEM_TRA
    phieu.thoi_diem_gui = timezone.now()
    phieu.save()
    return phieu


KHOA_PHIEU_KHONG_DANG_NHAP = 734_201_013


@transaction.atomic
def lap_khong_dang_nhap(phieu, ip):
    """Phiếu do người không có tài khoản lập từ máy trong mạng nội bộ: gửi thẳng cho người quản lý kho kiểm tra.

    Giới hạn số phiếu mỗi máy mỗi giờ (settings.PHIEU_KHONG_DANG_NHAP_MOI_GIO); ghi nhật ký kèm địa chỉ máy.
    """
    from datetime import timedelta

    from django.conf import settings
    from django.db import connection

    from apps.nhat_ky import dich_vu as nhat_ky
    from apps.nhat_ky.models import NhatKyHeThong

    with connection.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(%s)", [KHOA_PHIEU_KHONG_DANG_NHAP])
    da_lap = PhieuYeuCau.objects.filter(khong_dang_nhap=True, ip_lap=ip,
                                        ngay_tao__gte=timezone.now() - timedelta(hours=1)).count()
    if da_lap >= settings.PHIEU_KHONG_DANG_NHAP_MOI_GIO:
        raise ValidationError(f"Máy này đã lập {da_lap} phiếu trong 1 giờ qua. Vui lòng thử lại sau hoặc liên hệ "
                              "cán bộ lưu trữ.")
    if not phieu.da_duyet_van_ban:
        raise ValidationError("Xác nhận Văn bản/Tờ trình đề nghị đã được lãnh đạo duyệt trước khi gửi.")
    phieu.nguoi_lap, phieu.nguoi_su_dung, phieu.ben_ngoai = None, None, False
    phieu.khong_dang_nhap, phieu.ip_lap = True, ip
    phieu.full_clean()
    phieu.trang_thai, phieu.thoi_diem_gui = TT.CHO_KIEM_TRA, timezone.now()
    phieu.save()
    nhat_ky.ghi(NhatKyHeThong.HanhDong.TAO, ten_dang_nhap="(không đăng nhập)", dia_chi_ip=ip,
                doi_tuong="khai_thac.PhieuYeuCau", doi_tuong_id=phieu.pk,
                mo_ta=f"{phieu} lập không đăng nhập: {phieu.ho_ten}, {phieu.ten_don_vi}, SĐT {phieu.so_dien_thoai}")
    return phieu


@transaction.atomic
def huy(phieu, nguoi_dung, ly_do):
    phieu = _khoa(phieu)
    if phieu.nguoi_lap_id != nguoi_dung.pk:
        raise ValidationError("Chỉ người lập phiếu được hủy.")
    if phieu.trang_thai not in (TT.NHAP, TT.TRA_LAI, TT.CHO_KIEM_TRA):
        raise ValidationError("Phiếu đã được kiểm tra, không hủy được.")
    phieu.trang_thai = TT.DA_HUY
    phieu.y_kien = (ly_do or "").strip()
    phieu.save()
    return phieu


@transaction.atomic
def kiem_tra(phieu, nguoi_dung, *, dat, y_kien=""):
    """Bước 3: người quản lý kho kiểm tra phiếu so với Văn bản/Tờ trình và giấy tờ (QĐ 424 Đ14 k2)."""
    phieu = _khoa(phieu)
    if phieu.trang_thai != TT.CHO_KIEM_TRA:
        raise ValidationError("Phiếu không ở trạng thái chờ kiểm tra.")
    if nguoi_dung.pk == phieu.nguoi_lap_id:
        raise ValidationError("Người lập phiếu không tự kiểm tra phiếu của mình.")
    if not dat and not (y_kien or "").strip():
        raise ValidationError("Ghi lý do trả lại để người lập bổ sung.")
    phieu.nguoi_kiem_tra = nguoi_dung
    phieu.thoi_diem_kiem_tra = timezone.now()
    # Phiếu lập không đăng nhập không ai sửa tiếp được: không đạt thì kết thúc, người yêu cầu lập phiếu mới.
    phieu.trang_thai = TT.CHO_DUYET if dat else (TT.TU_CHOI if phieu.khong_dang_nhap else TT.TRA_LAI)
    phieu.y_kien = (y_kien or "").strip()
    phieu.save()
    return phieu


@transaction.atomic
def duyet(phieu, nguoi_dung, *, dong_y, y_kien=""):
    """Bước 4: Lãnh đạo lưu trữ hiện hành (hoặc người được ủy quyền) duyệt."""
    phieu = _khoa(phieu)
    if phieu.trang_thai != TT.CHO_DUYET:
        raise ValidationError("Phiếu không ở trạng thái chờ duyệt.")
    if nguoi_dung.pk in {phieu.nguoi_lap_id, phieu.nguoi_kiem_tra_id, phieu.nguoi_su_dung_id}:
        raise ValidationError("Người lập, người sử dụng hoặc người kiểm tra phiếu không tự duyệt.")
    if not dong_y and not (y_kien or "").strip():
        raise ValidationError("Ghi lý do không duyệt.")
    phieu.nguoi_duyet = nguoi_dung
    phieu.thoi_diem_duyet = timezone.now()
    phieu.trang_thai = TT.DA_DUYET if dong_y else TT.TU_CHOI
    phieu.y_kien = (y_kien or "").strip()
    phieu.save()
    return phieu


@transaction.atomic
def giao(phieu, nguoi_dung, *, ds_ho_so, so_luong, nguoi_ky_ban_sao="", ghi_chu=""):
    """Bước 5, 6: tra tìm, giao tài liệu; lập M14 và ghi sổ M12."""
    phieu = _khoa(phieu)
    if phieu.trang_thai != TT.DA_DUYET:
        raise ValidationError("Phiếu chưa được duyệt.")
    if nguoi_dung.pk in {phieu.nguoi_lap_id, phieu.nguoi_su_dung_id}:
        raise ValidationError("Người quản lý kho không tự giao tài liệu cho chính mình.")
    if not ds_ho_so:
        raise ValidationError("Chọn ít nhất một hồ sơ đã tra tìm được.")
    if not so_luong or so_luong <= 0:
        raise ValidationError("Ghi số lượng giao.")
    if phieu.hinh_thuc == HT.BAN_SAO_XAC_THUC and not (nguoi_ky_ban_sao or "").strip():
        raise ValidationError("Ghi họ tên, chức vụ người ký bản sao có xác thực.")
    ids = [h.pk for h in ds_ho_so]
    khoa_hs = list(HoSo.objects.select_for_update(of=("self",)).filter(pk__in=ids))
    if len(khoa_hs) != len(set(ids)):
        raise ValidationError("Có hồ sơ không tồn tại.")
    da_huy = [h for h in khoa_hs if h.trang_thai in (HoSo.TrangThai.CHO_HUY, HoSo.TrangThai.DA_HUY)]
    if da_huy:
        raise ValidationError("Hồ sơ đã có quyết định hủy hoặc đã tiêu hủy: " + "; ".join(str(h) for h in da_huy[:5]))
    di = [h for h in khoa_hs if h.trang_thai == HoSo.TrangThai.DA_CHUYEN_DI]
    if di:
        raise ValidationError("Hồ sơ đã chuyển ra kho, chi nhánh khác: " + "; ".join(str(h) for h in di[:5]))
    if phieu.can_hoan_tra:
        ngoai_kho = [h for h in khoa_hs if h.trang_thai != HoSo.TrangThai.TRONG_KHO]
        if ngoai_kho:
            raise ValidationError("Hồ sơ chưa ở trong kho: " + "; ".join(str(h) for h in ngoai_kho[:5]))
        dang_dung = list(ho_so_dang_su_dung().filter(pk__in=ids))
        if dang_dung:
            raise ValidationError("Hồ sơ đang được sử dụng theo phiếu khác: " + "; ".join(str(h) for h in dang_dung[:5]))
    phieu.ho_so.set(khoa_hs)
    gn = GiaoNhan.objects.create(phieu=phieu, nguoi_giao=nguoi_dung, thoi_gian_giao=timezone.now(), so_luong=so_luong,
                                 nguoi_ky_ban_sao=(nguoi_ky_ban_sao or "").strip(), ghi_chu=(ghi_chu or "").strip())
    phieu.trang_thai = TT.DANG_SU_DUNG if phieu.can_hoan_tra else TT.HOAN_TAT
    phieu.save()
    return gn


@transaction.atomic
def nhan_lai(phieu, nguoi_dung, *, nguoi_tra, chuc_vu_tra="", tinh_trang, da_kiem_tung_to):
    """Nhận lại: người quản lý kho kiểm tra từng tờ và tình trạng vật lý (QT 2719 Đ12 B6)."""
    phieu = _khoa(phieu)
    if phieu.trang_thai != TT.DANG_SU_DUNG:
        raise ValidationError("Phiếu không ở trạng thái đang sử dụng.")
    if not da_kiem_tung_to:
        raise ValidationError("Phải xác nhận đã kiểm tra từng tờ tài liệu.")
    if not (nguoi_tra or "").strip() or not (tinh_trang or "").strip():
        raise ValidationError("Ghi họ tên người trả và tình trạng tài liệu.")
    gn = GiaoNhan.objects.select_for_update().get(phieu=phieu)
    gn.nguoi_tra = nguoi_tra.strip()
    gn.chuc_vu_tra = (chuc_vu_tra or "").strip()
    gn.tinh_trang_tra = tinh_trang.strip()
    gn.thoi_gian_tra = timezone.now()
    gn.nguoi_nhan_lai = nguoi_dung
    gn.save()
    phieu.trang_thai = TT.HOAN_TAT
    phieu.save()
    return gn


@transaction.atomic
def lap_bien_ban(giao_nhan, nguoi_dung, *, loai, ho_ten, chuc_vu="", dia_chi="", don_vi_cong_tac="", ngay, dong):
    """M15. dong: [{"so_ky_hieu", "trich_yeu", "so_trang", "ghi_chu"}]; phải có ít nhất 1 dòng có trích yếu."""
    dong = [d for d in dong if (d.get("trich_yeu") or "").strip()]
    if not dong:
        raise ValidationError("Ghi ít nhất một tài liệu bị hư hỏng hoặc mất.")
    if loai not in BienBanHuHong.Loai.values:
        raise ValidationError("Chọn hư hỏng hoặc mất.")
    if not (ho_ten or "").strip():
        raise ValidationError("Ghi họ tên người làm hư hỏng/mất tài liệu.")
    bb = BienBanHuHong.objects.create(giao_nhan=giao_nhan, loai=loai, ho_ten=ho_ten.strip(), chuc_vu=chuc_vu,
                                      dia_chi=dia_chi, don_vi_cong_tac=don_vi_cong_tac, ngay=ngay,
                                      nguoi_lap=nguoi_dung)
    DongBienBan.objects.bulk_create([DongBienBan(bien_ban=bb, so_ky_hieu=(d.get("so_ky_hieu") or "").strip(),
                                                 trich_yeu=d["trich_yeu"].strip(), so_trang=d.get("so_trang"),
                                                 ghi_chu=(d.get("ghi_chu") or "").strip()) for d in dong])
    return bb
