"""Xuất dữ liệu của một chi nhánh: du_lieu.xlsx (để đọc), du_lieu.json (đủ trường), tep/ (tệp đính kèm).

Thêm bảng mới vào hệ thống thì khai báo ở BANG hoặc KHONG_SAO (tests/test_sao_luu.py kiểm tra).
"""
import json
import shutil
import uuid
from datetime import datetime

import openpyxl
from django.apps import apps
from django.core.files.storage import default_storage
from django.core.serializers import serialize
from django.core.serializers.json import DjangoJSONEncoder
from django.db import connection, models, transaction
from django.db.models import Q
from django.utils import timezone
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from apps.ho_so.models import HoSo
from apps.kho.models import Hop, ViTri

_CHUNG = Q()  # dữ liệu dùng chung mọi chi nhánh, cần để hiểu dữ liệu riêng


class PhamVi:
    """Các tập id dùng để chọn dữ liệu của một chi nhánh."""

    def __init__(self, don_vi):
        self.dv = don_vi.ds_id_cua_chi_nhanh()
        hs = HoSo.objects.filter(don_vi__in=self.dv)
        hop = Hop.objects.filter(Q(don_vi__in=self.dv) | Q(pk__in=hs.filter(hop__isnull=False).values("hop")))
        self.hop = set(hop.values_list("pk", flat=True))
        self.kho = set(ViTri.objects.filter(kho__isnull=True, don_vi_quan_ly__in=self.dv).values_list("pk", flat=True))
        self.vi_tri = set(ViTri.objects.filter(Q(pk__in=self.kho) | Q(kho__in=self.kho)
                                               | Q(don_vi_quan_ly__in=self.dv)).values_list("pk", flat=True))
        self.vi_tri |= set(hs.filter(vi_tri__isnull=False).values_list("vi_tri", flat=True))
        self.vi_tri |= set(hop.filter(vi_tri__isnull=False).values_list("vi_tri", flat=True))
        moi = self.vi_tri
        while moi:  # kèm các cấp trên (tầng, kệ, dãy, kho) để biết nằm ở đâu
            moi = set(ViTri.objects.filter(pk__in=moi, vi_tri_cha__isnull=False)
                      .values_list("vi_tri_cha", flat=True)) - self.vi_tri
            self.vi_tri |= moi


def _dv(truong):
    return lambda p: Q(**{f"{truong}__in": p.dv})


def _phieu(dau=""):
    return lambda p: Q(**{f"{dau}don_vi__in": p.dv}) | Q(**{f"{dau}ho_so__don_vi__in": p.dv})


def _kiem_ke(dau=""):
    return lambda p: Q(**{f"{dau}pham_vi__in": p.kho}) | Q(**{f"{dau}pham_vi__kho__in": p.kho})


def _dieu_chuyen(dau=""):
    return lambda p: (Q(**{f"{dau}tu_don_vi__in": p.dv}) | Q(**{f"{dau}den_don_vi__in": p.dv})
                      | Q(**{f"{dau}tu_hop__don_vi__in": p.dv}))


BANG = {
    "to_chuc.DonVi": _dv("pk"),
    "tai_khoan.NguoiDung": _dv("don_vi"),
    "tai_khoan.PhanCong": _dv("nguoi_dung__don_vi"),
    "tai_khoan.VaiTro": lambda p: _CHUNG,
    "tai_khoan.Quyen": lambda p: _CHUNG,
    "danh_muc.BangDanhMuc": lambda p: _CHUNG,
    "danh_muc.NhomHoSo": lambda p: _CHUNG,
    "danh_muc.LoaiHoSo": lambda p: _CHUNG,
    "kho.ViTri": lambda p: Q(pk__in=p.vi_tri),
    "kho.Hop": lambda p: Q(pk__in=p.hop),
    "kho.DiChuyenHop": lambda p: Q(hop__in=p.hop),
    "kho.SoRaVaoKho": lambda p: Q(kho__in=p.kho),
    "kho.SoBanGiaoChiaKhoa": lambda p: Q(kho__in=p.kho),
    "ho_so.Phong": _dv("don_vi"),
    "ho_so.DotNopLuu": _dv("don_vi"),
    "ho_so.DotNhapKho": _dv("ho_so__don_vi"),
    "ho_so.HoSo": _dv("don_vi"),
    "ho_so.VanBanHoSo": _dv("ho_so__don_vi"),
    "ho_so.ChungTuKetThuc": _dv("ho_so__don_vi"),
    "ho_so.LapKhongDangNhap": _dv("ho_so__don_vi"),
    "ho_so.DeXuatXoa": _dv("ho_so__don_vi"),
    "khai_thac.PhieuYeuCau": _phieu(),
    "khai_thac.GiaoNhan": _phieu("phieu__"),
    "khai_thac.BienBanHuHong": _phieu("giao_nhan__phieu__"),
    "khai_thac.DongBienBan": _phieu("bien_ban__giao_nhan__phieu__"),
    "xet_huy.DotXetHuy": _dv("chi_nhanh"),
    "xet_huy.DongDanhMuc": _dv("dot__chi_nhanh"),
    "xet_huy.ThanhVienHoiDong": _dv("dot__chi_nhanh"),
    "xet_huy.YKienGiuLai": _dv("dong__dot__chi_nhanh"),
    "xet_huy.TepDot": _dv("dot__chi_nhanh"),
    "kiem_ke.DotKiemKe": _kiem_ke(),
    "kiem_ke.HopKiemKe": _kiem_ke("dot__"),
    "kiem_ke.DongKiemKe": _kiem_ke("hop_kiem_ke__dot__"),
    "dieu_chuyen.DotDieuChuyen": _dieu_chuyen(),
    "dieu_chuyen.DongDieuChuyen": _dieu_chuyen("dot__"),
}
KHONG_SAO = {
    "nhat_ky.NhatKyHeThong": "một chuỗi băm chung cho mọi chi nhánh, chỉ có trong bản toàn hệ thống",
    "thuc_hanh.ThucHanhPhien": "phiên thực hành tạm",
}
BI_MAT = {"tai_khoan.NguoiDung": {"password"}, "ho_so.LapKhongDangNhap": {"ma_sua_bam"}}

DOC_TOI = """BẢN SAO DỮ LIỆU CỦA MỘT CHI NHÁNH: {ten}
Tạo lúc {luc}, phần mềm Kho HSTL.

du_lieu.xlsx   mở bằng Excel để xem, mỗi bảng một trang tính
du_lieu.json   cùng dữ liệu, đủ mọi trường, dùng khi cần xử lý bằng phần mềm
tep/           tệp đính kèm, bản quét
SHA256SUMS     mã băm để kiểm tra tệp còn nguyên vẹn

Bản này để lưu giữ, xem lại, đối chiếu, KHÔNG nạp ngược vào hệ thống được. Muốn phục hồi hệ thống phải dùng bản sao
lưu toàn hệ thống. Không có mật khẩu người dùng và nhật ký hệ thống. Tệp không mã hóa: cất giữ kín.
"""


def xuat(don_vi, thu_muc):
    """Ghi dữ liệu của chi nhánh vào thu_muc. Trả về {'so_dong': {tên bảng: số dòng}, 'tep_thieu': [...]}."""
    rieng = not connection.in_atomic_block
    with transaction.atomic():
        if rieng:  # mọi bảng đọc tại cùng một thời điểm, dù người khác đang nhập liệu
            with connection.cursor() as c:
                c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return _xuat(don_vi, thu_muc)


def _xuat(don_vi, thu_muc):
    pv = PhamVi(don_vi)
    wb = openpyxl.Workbook(write_only=True)
    json_, so_dong, ten_tep, nho = {}, {}, set(), {}
    for nhan, chon in BANG.items():
        model = apps.get_model(nhan)
        # Lọc qua bảng khác có thể lặp dòng: lấy id trước
        ds = list(model._base_manager.filter(pk__in=model._base_manager.filter(chon(pv)).values("pk")).order_by("pk"))
        truong = [f for f in model._meta.concrete_fields if f.name not in BI_MAT.get(nhan, ())]
        ten = str(model._meta.verbose_name)
        so_dong[ten] = len(ds)
        json_[nhan] = serialize("python", ds, fields=[f.name for f in truong]
                                + [f.name for f in model._meta.many_to_many])
        for f in truong:
            if isinstance(f, models.FileField):
                ten_tep |= {getattr(o, f.name).name for o in ds if getattr(o, f.name)}
        _trang_tinh(wb, ten, truong, ds, nho, pv.dv)
    wb.save(thu_muc / "du_lieu.xlsx")
    with (thu_muc / "du_lieu.json").open("w", encoding="utf-8") as f:
        json.dump(json_, f, cls=DjangoJSONEncoder, ensure_ascii=False)
    (thu_muc / "DOC_TOI.txt").write_text(DOC_TOI.format(ten=don_vi.ten, luc=f"{datetime.now():%d/%m/%Y %H:%M}"),
                                         encoding="utf-8-sig")
    return {"so_dong": so_dong, "tep_thieu": _chep_tep(sorted(ten_tep), thu_muc / "tep")}


def _chep_tep(ds, dich):
    thieu = []
    for ten in ds:
        d = dich / ten
        try:
            with default_storage.open(ten, "rb") as vao:
                d.parent.mkdir(parents=True, exist_ok=True)
                with d.open("wb") as ra:
                    shutil.copyfileobj(vao, ra)
        except FileNotFoundError:
            thieu.append(ten)
    return thieu


def _ten_doi_tuong(o, dv):
    """Hồ sơ của chi nhánh khác (cất nhờ trong kho, chuyển đến) chỉ ghi mã số, không ghi tiêu đề."""
    if isinstance(o, HoSo) and o.don_vi_id not in dv:
        return f"Hồ sơ #{o.pk} của chi nhánh khác"
    return str(o)


def _trang_tinh(wb, ten, truong, ds, nho, dv):
    ws = wb.create_sheet(ten.translate(str.maketrans("", "", "[]:*?/\\"))[:31])
    ws.append([_o(ws, str(f.verbose_name)) for f in truong])
    for f in truong:  # đọc một lần mọi đối tượng được trỏ tới, không truy vấn từng dòng
        if f.is_relation:
            bang = nho.setdefault(f.related_model, {})
            can = {getattr(o, f.attname) for o in ds} - {None} - bang.keys()
            for lo in _chia(sorted(can), 5000):
                bang.update({o.pk: _ten_doi_tuong(o, dv) for o in f.related_model._base_manager.filter(pk__in=lo)})
    for o in ds:
        ws.append([_o(ws, _gia_tri(o, f, nho)) for f in truong])


def _chia(ds, n):
    return (ds[i:i + n] for i in range(0, len(ds), n))


def _gia_tri(o, f, nho):
    v = getattr(o, f.attname)
    if v is None:
        return None
    if f.is_relation:
        return nho[f.related_model].get(v, v)
    if f.choices:
        return str(getattr(o, f"get_{f.name}_display")())
    if isinstance(v, bool):
        return "Có" if v else "Không"
    if isinstance(v, datetime):
        return timezone.make_naive(v) if timezone.is_aware(v) else v
    if isinstance(f, models.JSONField):
        return json.dumps(v, ensure_ascii=False, cls=DjangoJSONEncoder)
    if isinstance(f, models.FileField):
        return v.name
    return str(v) if isinstance(v, uuid.UUID) else v


def _o(ws, v):
    if not isinstance(v, str):
        return v
    o = WriteOnlyCell(ws, value=ILLEGAL_CHARACTERS_RE.sub("", v)[:32767])
    o.data_type = "s"  # chữ bắt đầu bằng "=" không thành công thức
    return o
