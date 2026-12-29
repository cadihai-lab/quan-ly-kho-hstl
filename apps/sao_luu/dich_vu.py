"""Sao lưu theo yêu cầu của quản trị (người dùng yêu cầu 29/12/2026).

- Toàn hệ thống: chạy đúng kịch bản sao lưu hằng ngày (scripts/sao_luu.ps1, sao_luu.sh), nên phục hồi được bằng
  phuc_hoi. Bản sao là thư mục <SAO_LUU_DIR>/<ngày-giờ>/.
- Từng chi nhánh: chi_nhanh.xuat(), thư mục <SAO_LUU_DIR>/chi_nhanh/<ngày-giờ>-CN<id>/. Để xem, đối chiếu; không nạp ngược.

Chạy trong luồng nền. Ứng dụng có nhiều tiến trình nên trạng thái nằm trong tệp, không nằm trong bộ nhớ: tệp khóa
(được cập nhật giờ liên tục khi đang chạy, quá KHOA_HET_HAN giây không cập nhật là tiến trình đã chết) và tệp kết quả.
"""
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, transaction

from apps.nhat_ky import dich_vu as nhat_ky
from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.models import NguoiDung
from apps.tai_khoan.phan_quyen import pham_vi_hop_nhat
from apps.to_chuc.models import DonVi

SAO_LUU = "he_thong.sao_luu"
CHI_NHANH = "chi_nhanh"
TEP_KHOA = "dang_sao_luu.lock"
TEP_KET_QUA = "ket_qua_gan_nhat.json"
MA_BAM = "SHA256SUMS"
KHOA_HET_HAN = 90
MAU_MA = re.compile(r"\d{8}-\d{6}(?:-\d+)?")
MAU_MA_CN = re.compile(r"\d{8}-\d{6}-CN\d+")
HD = NhatKyHeThong.HanhDong
_log = logging.getLogger(__name__)


def goc():
    return Path(settings.SAO_LUU_DIR)


# ---------------- Phạm vi ----------------

def toan_he_thong(user):
    """Bản toàn hệ thống chứa dữ liệu mọi chi nhánh: chỉ quản trị không bị giới hạn đơn vị."""
    return pham_vi_hop_nhat(user, (SAO_LUU,)) is None


def ds_chi_nhanh(user):
    """Chi nhánh nằm trọn trong phạm vi được giao. Agribank CN Khánh Hòa ở đây là khối Hội sở."""
    pv = pham_vi_hop_nhat(user, (SAO_LUU,))
    ds = DonVi.objects.filter(loai=DonVi.Loai.CHI_NHANH)
    return [d for d in ds if pv is None or d.ds_id_cua_chi_nhanh() <= pv]


# ---------------- Danh sách bản sao ----------------

@dataclass
class BanSao:
    ma: str
    thu_muc: Path
    luc: datetime
    dung_luong: int
    chi_nhanh_id: int | None = None
    ten: str = "Toàn hệ thống"
    tep_thieu: list = field(default_factory=list)

    @property
    def ten_tep(self):
        nhan = re.sub(r"[^A-Za-z0-9-]", "", self.ma_don_vi) if self.chi_nhanh_id else "ToanHeThong"
        return f"KhoHSTL_{nhan}_{self.ma}.zip"

    ma_don_vi: str = ""


def _doc_ban_sao(d, chi_nhanh):
    if not (MAU_MA_CN if chi_nhanh else MAU_MA).fullmatch(d.name):
        return None
    try:
        if not (d / MA_BAM).is_file():  # bản dở dang
            return None
        b = BanSao(d.name, d, datetime.strptime(d.name[:15], "%Y%m%d-%H%M%S"), 0)
        if not chi_nhanh:
            b.dung_luong = _dung_luong(d)
        else:
            tt = json.loads((d / "thong_tin.json").read_text(encoding="utf-8"))
            b.chi_nhanh_id, b.ten, b.ma_don_vi = tt["don_vi_id"], tt["ten"], tt["ma"]
            b.tep_thieu, b.dung_luong = tt["tep_thieu"], tt["dung_luong"]
        return b
    except (OSError, ValueError, KeyError):  # vừa bị dọn, hoặc hỏng
        return None


def _dung_luong(d):
    return sum(p.stat().st_size for p in d.rglob("*") if p.is_file())


def ds_ban_sao(user):
    """Bản sao đã hoàn tất mà người dùng được xem, mới nhất trước."""
    kq = []
    if toan_he_thong(user) and goc().is_dir():
        kq += [_doc_ban_sao(d, False) for d in goc().iterdir()]
    cho_phep = {d.pk for d in ds_chi_nhanh(user)}
    if cho_phep and (goc() / CHI_NHANH).is_dir():
        kq += [b for b in (_doc_ban_sao(d, True) for d in (goc() / CHI_NHANH).iterdir())
               if b and b.chi_nhanh_id in cho_phep]
    return sorted((b for b in kq if b), key=lambda b: b.ma, reverse=True)


def tim(user, ma):
    return next((b for b in ds_ban_sao(user) if b.ma == ma), None)


class _Ong:
    """Nơi zipfile ghi vào, lấy ra từng phần: không tạo tệp nén tạm trên ổ đĩa máy chủ."""

    def __init__(self):
        self.phan = []

    def write(self, b):
        self.phan.append(bytes(b))
        return len(b)

    def flush(self):
        pass

    def lay(self):
        kq, self.phan = b"".join(self.phan), []
        return kq


def nen(thu_muc):
    """Nén cả thư mục bản sao thành zip, trả về từng phần. Trong zip có thư mục tên như trên máy chủ."""
    ong = _Ong()
    with zipfile.ZipFile(ong, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for p in sorted(x for x in thu_muc.rglob("*") if x.is_file()):
            tt = zipfile.ZipInfo.from_file(p, f"{thu_muc.name}/{p.relative_to(thu_muc).as_posix()}")
            tt.compress_type = zipfile.ZIP_DEFLATED
            with p.open("rb") as vao, z.open(tt, "w") as ra:
                while khoi := vao.read(1 << 20):
                    ra.write(khoi)
                    yield ong.lay()
    yield ong.lay()


# ---------------- Khóa và trạng thái ----------------

def _khoa_con_song():
    try:
        return time.time() - (goc() / TEP_KHOA).stat().st_mtime < KHOA_HET_HAN
    except OSError:
        return False


def trang_thai():
    """{'dang_chay', 'loi', 'chi_nhanh', 'luc'}: đang chạy không, và kết quả lần gần nhất bấm trên phần mềm."""
    kq = {"loi": "", "chi_nhanh": None, "luc": ""}
    try:
        kq.update(json.loads((goc() / TEP_KET_QUA).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return {**kq, "dang_chay": _khoa_con_song()}


def _lay_khoa():
    goc().mkdir(parents=True, exist_ok=True)
    khoa = goc() / TEP_KHOA
    if khoa.exists() and not _khoa_con_song():
        khoa.unlink(missing_ok=True)
    try:
        khoa.touch(exist_ok=False)
    except FileExistsError:
        raise ValidationError("Đang có một lần sao lưu chạy. Chờ xong rồi bấm lại.")


def _giu_khoa(dung):
    while not dung.wait(15):
        try:
            os.utime(goc() / TEP_KHOA)
        except OSError:
            _log.warning("Không cập nhật được tệp khóa sao lưu")


# ---------------- Chạy ----------------

def bat_dau(user, ip, chi_nhanh=None):
    """Ghi nhật ký rồi chạy nền sau khi giao dịch của yêu cầu này đã lưu."""
    _lay_khoa()
    nhat_ky.ghi(HD.XUAT_DU_LIEU, nguoi_dung=user, dia_chi_ip=ip, doi_tuong="sao_luu",
                doi_tuong_id=chi_nhanh.pk if chi_nhanh else "", mo_ta=f"Bắt đầu sao lưu {_ten(chi_nhanh)}")
    cn_id = chi_nhanh.pk if chi_nhanh else None
    transaction.on_commit(lambda: _chay_nen(user.pk, ip, cn_id))


def _ten(chi_nhanh):
    return f"riêng {chi_nhanh.ten}" if chi_nhanh else "toàn hệ thống"


def _chay_nen(user_id, ip, chi_nhanh_id):
    def viec():
        try:
            chay(user_id, ip, chi_nhanh_id)
        except Exception:
            _log.exception("Sao lưu lỗi")
        finally:
            connection.close()

    threading.Thread(target=viec, name="sao-luu", daemon=True).start()


def chay(user_id, ip, chi_nhanh_id=None):
    """Sao lưu ngay trong luồng hiện tại. Trả về mã bản sao, hoặc None nếu lỗi (lỗi nằm ở trang_thai)."""
    goc().mkdir(parents=True, exist_ok=True)
    (goc() / TEP_KHOA).touch()
    dung = threading.Event()
    nhip = threading.Thread(target=_giu_khoa, args=(dung,), daemon=True)
    nhip.start()
    ma, loi, ten = None, "", ""
    try:
        cn = DonVi.objects.get(pk=chi_nhanh_id) if chi_nhanh_id else None
        ten = _ten(cn)
        ma = _mot_chi_nhanh(cn) if cn else _toan_bo()
    except Exception as e:
        _log.exception("Sao lưu %s thất bại", ten)
        loi = str(e)[:500] or type(e).__name__
    finally:
        dung.set()
        nhip.join()
        try:
            (goc() / TEP_KET_QUA).write_text(json.dumps(
                {"loi": loi, "chi_nhanh": chi_nhanh_id, "luc": f"{datetime.now():%d/%m/%Y %H:%M}"},
                ensure_ascii=False), encoding="utf-8")
        except OSError:
            _log.exception("Không ghi được kết quả sao lưu")
        (goc() / TEP_KHOA).unlink(missing_ok=True)
    nhat_ky.ghi(HD.XUAT_DU_LIEU, nguoi_dung=NguoiDung.objects.filter(pk=user_id).first(), dia_chi_ip=ip,
                doi_tuong="sao_luu", doi_tuong_id=ma or "",
                mo_ta=f"Sao lưu {ten} " + (f"thất bại: {loi}" if loi else f"xong, bản {ma}"))
    return ma


def _lenh():
    kb = settings.BASE_DIR / "scripts"
    if os.name == "nt":
        return ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(kb / "sao_luu.ps1")]
    return ["bash", str(kb / "sao_luu.sh")]


def _toan_bo():
    db = connection.settings_dict
    env = {**os.environ, "DB_NAME": db["NAME"], "DB_USER": db["USER"], "DB_PASSWORD": db["PASSWORD"],
           "DB_HOST": db["HOST"], "DB_PORT": str(db["PORT"]), "MEDIA_ROOT": str(settings.MEDIA_ROOT),
           "SAO_LUU_DIR": str(goc()), "SAO_LUU_DICH_2": str(settings.SAO_LUU_DICH_2 or "")}
    if db["OPTIONS"].get("sslmode"):
        env["PGSSLMODE"] = db["OPTIONS"]["sslmode"]
    # stdin phải tách riêng: tiến trình con của ứng dụng đang chờ đọc stdin (chay_ung_dung.py), trên Windows chương
    # trình dùng chung ống đó sẽ bị treo.
    kq = subprocess.run(_lenh(), env=env, cwd=settings.BASE_DIR, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                        timeout=6 * 3600)
    ra = kq.stdout.decode("utf-8", "replace")
    if kq.returncode:
        _log.error("Kịch bản sao lưu trả mã %s: %s", kq.returncode, ra[-2000:])
        raise RuntimeError(f"Kịch bản sao lưu báo lỗi (mã {kq.returncode}). Xem {goc() / 'sao_luu.log'} trên máy chủ.")
    ma = MAU_MA.search(ra)
    if not ma or not (goc() / ma.group() / MA_BAM).is_file():
        raise RuntimeError("Kịch bản chạy xong nhưng không thấy bản sao lưu.")
    return ma.group()


def _mot_chi_nhanh(cn):
    from .chi_nhanh import xuat

    d = goc() / CHI_NHANH / f"{datetime.now():%Y%m%d-%H%M%S}-CN{cn.pk}"
    d.parent.mkdir(exist_ok=True)
    for cu in d.parent.iterdir():  # phần dở dang của lần trước (máy tắt ngang): không để dữ liệu sót lại trên đĩa
        if MAU_MA_CN.fullmatch(cu.name) and not (cu / MA_BAM).exists():
            shutil.rmtree(cu, ignore_errors=True)
    d.mkdir(mode=0o700)
    try:
        kq = {**xuat(cn, d), "dung_luong": _dung_luong(d)}
        (d / "thong_tin.json").write_text(json.dumps(
            {"don_vi_id": cn.pk, "ma": cn.ma, "ten": cn.ten, **kq}, ensure_ascii=False, indent=1), encoding="utf-8")
        _ghi_ma_bam(d)
        if settings.SAO_LUU_DICH_2:
            d2 = Path(settings.SAO_LUU_DICH_2) / CHI_NHANH / d.name
            shutil.copytree(d, d2)
            _kiem_ma_bam(d2)
    except BaseException:
        shutil.rmtree(d, ignore_errors=True)
        raise
    return d.name


def _bam(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _ghi_ma_bam(d):
    ds = sorted(p for p in d.rglob("*") if p.is_file())
    (d / MA_BAM).write_text("".join(f"{_bam(p)}  {p.relative_to(d).as_posix()}\n" for p in ds), encoding="utf-8",
                            newline="\n")


def _kiem_ma_bam(d):
    for dong in (d / MA_BAM).read_text(encoding="utf-8").splitlines():
        bam, ten = dong.split("  ", 1)
        if _bam(d / ten) != bam:
            raise RuntimeError(f"Bản sao thứ hai không khớp mã băm: {ten}")
