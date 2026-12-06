"""Tình huống mẫu cho chế độ Thực hành, chạy trong kho thử là bản sao dữ liệu chi nhánh; phần dựng thêm là dữ liệu giả.

Mỗi tình huống dựng sẵn trạng thái bằng chính các hàm nghiệp vụ của ứng dụng, với "người khác" là tài khoản giả,
để quy tắc "không tự kiểm soát, không tự duyệt" vẫn đúng như khi làm thật.
Không đặt số hiệu, ký hiệu, số phông hay thời hạn bảo quản thật: người học tự gõ; mục danh mục là mục mẫu giả lập.
"""
from datetime import date

from django.utils import timezone

# giai_doan: 0 chưa có đợt; 1 đợt đã gửi, chờ tiếp nhận; 2 đã nhập, chờ kiểm soát; 3 đã kiểm soát, chờ phê duyệt
TINH_HUONG = {
    "lap_ho_so": {"vai_tro": "CAN_BO_LAP_HO_SO", "toan_chi_nhanh": False, "giai_doan": 0, "trang": "ho_so_dang_lap"},
    "luu_tru_nhap": {"vai_tro": "CAN_BO_LUU_TRU", "toan_chi_nhanh": True, "giai_doan": 1, "trang": "dot_nop_luu_ds"},
    "kiem_soat": {"vai_tro": "CAN_BO_LUU_TRU", "toan_chi_nhanh": True, "giai_doan": 2, "trang": "dot_nop_luu_ds"},
    "lanh_dao": {"vai_tro": "LANH_DAO_LUU_TRU", "toan_chi_nhanh": True, "giai_doan": 3, "trang": "dot_nop_luu_ds"},
}


def _nguoi_gia(ma, ten, vai_tro_ma, don_vi, stt):
    from apps.tai_khoan.models import NguoiDung, PhanCong, VaiTro

    from .kho_thu import NGUOI_GIA_TU

    u = NguoiDung(pk=NGUOI_GIA_TU + stt, username=f"thuc_hanh_gia_{ma}", ho_ten=f"{ten} (người giả)", don_vi=don_vi,
                  bat_buoc_doi_mat_khau=False)
    u.set_unusable_password()
    u.save()
    PhanCong.objects.create(nguoi_dung=u, vai_tro=VaiTro.objects.get(ma=vai_tro_ma), don_vi_pham_vi=None)
    return u


def gieo(nguoi_id, ma):
    """Chạy bên trong kho thử (search_path đã chuyển)."""
    from apps.danh_muc.models import BangDanhMuc, LoaiHoSo, NhomHoSo
    from apps.ho_so import dich_vu
    from apps.ho_so.models import DotNopLuu, HoSo, Phong
    from apps.tai_khoan.models import NguoiDung, PhanCong, VaiTro
    from apps.to_chuc.models import DonVi

    from .kho_thu import dong_bo_chuoi

    kb = TINH_HUONG[ma]
    nguoi = NguoiDung.objects.get(pk=nguoi_id)
    goc = DonVi.objects.filter(don_vi_cha__isnull=True).order_by("id").first() or nguoi.don_vi
    # chỉ giữ vai trò đang tập: quyền thật của người này (bản sao trong kho thử) bị bỏ
    PhanCong.objects.filter(nguoi_dung=nguoi).delete()
    PhanCong.objects.create(
        nguoi_dung=nguoi, vai_tro=VaiTro.objects.get(ma=kb["vai_tro"]),
        don_vi_pham_vi=None if kb["toan_chi_nhanh"] else nguoi.don_vi, bao_gom_don_vi_con=True)

    # danh mục giả đang hiệu lực, để mở hồ sơ được (danh mục thật không bị đụng tới)
    hom_nay = timezone.localdate()
    bang = BangDanhMuc.objects.create(
        so_quyet_dinh="THỰC HÀNH (giả lập)", ngay_quyet_dinh=hom_nay, nguoi_ky="Giả lập", hieu_luc_tu=hom_nay,
        trich_yeu="Danh mục giả lập dùng để thực hành, không phải danh mục của chi nhánh",
        trang_thai=BangDanhMuc.TrangThai.NHAP, nguoi_tao=nguoi)
    nhom = NhomHoSo.objects.create(bang=bang, ten="Nhóm mẫu (giả lập)", thu_tu=1)
    muc = [LoaiHoSo.objects.create(bang=bang, nhom=nhom, stt=i, ma=f"M{i}", ten=f"Mục mẫu {i} (giả lập)",
                                   loai_thoi_han=LoaiHoSo.LoaiThoiHan.VINH_VIEN) for i in (1, 2, 3)]
    # danh mục đã ban hành thì khóa sửa dòng: chỉ chuyển sang hiệu lực sau khi thêm đủ dòng (chỉ trong kho thử)
    BangDanhMuc.objects.filter(pk=bang.pk).update(trang_thai=BangDanhMuc.TrangThai.HIEU_LUC)
    muc = list(LoaiHoSo.objects.filter(bang=bang).select_related("bang").order_by("stt"))
    dong_bo_chuoi()
    if kb["giai_doan"] == 0:
        return

    phong_ban = DonVi.objects.create(ma="TH-GIA", ten="Phòng thực hành (giả lập)", loai=DonVi.Loai.PHONG,
                                     don_vi_cha=goc, thu_tu=9999)
    nvl = _nguoi_gia("lap", "Cán bộ lập hồ sơ", "CAN_BO_LAP_HO_SO", phong_ban, 1)
    dot = DotNopLuu.objects.create(don_vi=phong_ban, nguoi_lap=nvl, can_cu="Đợt mẫu để thực hành")
    ds = []
    for i, ten in enumerate(("Hồ sơ mẫu A (giả lập)", "Hồ sơ mẫu B (giả lập)"), 1):
        hs = HoSo(tieu_de=ten, loai_ho_so=muc[0], ngay_mo=date(hom_nay.year, 1, 15), hinh_thuc=HoSo.HinhThuc.GIAY,
                  so_to_trang=3 * i, thoi_gian_bat_dau=f"01/{hom_nay.year}", thoi_gian_ket_thuc=f"02/{hom_nay.year}")
        ds.append(dich_vu.them_ho_so_vao_dot(hs, dot, nvl))
    dich_vu.gui_dot(dot, nvl)
    if kb["giai_doan"] == 1:
        return

    ntn = _nguoi_gia("nhap", "Cán bộ lưu trữ nhập", "CAN_BO_LUU_TRU", None, 2)
    phong = Phong.objects.create(so="TH", ten="Phông thực hành (giả lập)", don_vi=phong_ban)
    dich_vu.tiep_nhan_dot(dot, ntn, phong, {h.pk: (i, i) for i, h in enumerate(ds, 1)},
                          {h.pk: f"GIA-{i:02d}" for i, h in enumerate(ds, 1)})
    if kb["giai_doan"] == 2:
        return

    nks = _nguoi_gia("ks", "Cán bộ lưu trữ kiểm soát", "CAN_BO_LUU_TRU", None, 3)
    dich_vu.kiem_soat_dot(dot, nks, True)
