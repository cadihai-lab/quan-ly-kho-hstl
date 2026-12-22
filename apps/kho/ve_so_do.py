"""Trang tự vẽ sơ đồ mặt bằng kho: người quản lý vị trí kéo thả dãy, kệ, tường, cửa trên trình duyệt rồi lưu.

Bản vẽ lưu cùng cấu trúc với `nap_so_do` (xem dich_vu.kiem_tra_so_do). Kệ vẽ thêm mà chưa có trong danh sách vị trí
thì được tạo luôn (dãy, kệ, tầng kệ) trong cùng một giao dịch: có một lỗi thì không lưu gì.
Bỏ kệ khỏi bản vẽ không xóa vị trí và không đụng tới hồ sơ.
"""
import json
import re

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.nhat_ky.models import NhatKyHeThong
from apps.tai_khoan.phan_quyen import tu_choi, yeu_cau_quyen

from . import dich_vu
from .models import Hop, ViTri

QUYEN = "kho.quan_ly_vi_tri"
_MA = re.compile(r"^[A-Z0-9][A-Z0-9._\-]{0,49}$")
TOI_DA_TANG = 15
TOI_DA_THEM = 300  # số dãy và kệ tạo mới trong một lần lưu


def _phien_ban(kho):
    return kho.ngay_cap_nhat.isoformat()


def _ds_tang_ke(kho):
    """{id kệ: [tầng kệ]} của cả kho, theo thứ tự mã."""
    kq = {}
    for t in ViTri.objects.filter(kho=kho, loai=ViTri.Loai.NGAN).order_by("ma"):
        kq.setdefault(t.vi_tri_cha_id, []).append(t)
    return kq


def du_lieu_trang_ve(kho):
    """Bản vẽ hiện có và danh sách dãy, kệ của kho để trang vẽ biết kệ nào chưa có trên bản vẽ."""
    from apps.ho_so.models import HoSo

    L = ViTri.Loai
    trong_kho = HoSo.objects.filter(trang_thai__in=(HoSo.TrangThai.TRONG_KHO, HoSo.TrangThai.CHO_HUY))
    ho_so = {}
    for truong in ("vi_tri", "hop__vi_tri"):
        for vt, n in trong_kho.filter(**{f"{truong}__kho": kho}).values_list(f"{truong}_id").annotate(n=Count("id")):
            ho_so[vt] = ho_so.get(vt, 0) + n
    tang = _ds_tang_ke(kho)
    ds = list(ViTri.objects.filter(kho=kho).exclude(loai=L.NGAN).order_by("ma"))
    co_ke = {v.vi_tri_cha_id for v in ds if v.loai == L.KE}
    ma = {v.pk: v.ma for v in ds}
    ke, day, phong = [], [], []
    for v in ds:
        cha = ma.get(v.vi_tri_cha_id, "")
        if v.loai == L.PHONG:
            phong.append({"ma": v.ma, "ten": v.ten})
        if v.loai == L.GIA and v.con_su_dung:
            day.append({"ma": v.ma, "ten": v.ten, "cha": cha})
        # Giá không chia kệ thì vẽ cả giá như một ô.
        if v.loai == L.KE or (v.loai == L.GIA and v.pk not in co_ke):
            cac_tang = tang.get(v.pk, [])
            ke.append({"ma": v.ma, "ten": v.ten, "cha": cha if v.loai == L.KE else "", "dung": v.con_su_dung,
                       "tang": sum(t.con_su_dung for t in cac_tang),
                       # Tầng 1 trên cùng, đánh số từ trên xuống dưới
                       "ds_tang": [{"pk": t.pk, "ma": t.ma, "ho_so": ho_so.get(t.pk, 0)} for t in cac_tang if t.con_su_dung],
                       "ho_so": ho_so.get(v.pk, 0) + sum(ho_so.get(t.pk, 0) for t in cac_tang)})
    return {"ma_kho": kho.ma, "ten_kho": kho.ten, "phien_ban": _phien_ban(kho), "so_do": kho.so_do,
            "ke": ke, "day": day, "phong": phong, "toi_da_tang": TOI_DA_TANG,
            "url_vi_tri": reverse("vi_tri_chi_tiet", args=[0]),
            # Mã đang có (kể cả đã ngừng dùng) để không gợi ý trùng
            "ma_da_co": sorted(ma.values())}


def _chuoi(d, khoa, toi_da=200):
    v = d.get(khoa) if isinstance(d, dict) else None
    v = v.strip() if isinstance(v, str) else ""
    if not v or len(v) > toi_da:
        raise ValidationError(f"Dữ liệu vẽ thiếu hoặc sai mục “{khoa}”.")
    return v


def _so_tang(v, ma):
    if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= TOI_DA_TANG:
        raise ValidationError(f"Kệ {ma}: số tầng phải từ 1 đến {TOI_DA_TANG}.")
    return v


def _danh_sach(goi, khoa):
    v = goi.get(khoa) or []
    if not isinstance(v, list):
        raise ValidationError(f"Dữ liệu vẽ sai mục “{khoa}”.")
    return v


def _tao(kho, ma, ten, loai, cha):
    ma = ma.upper()
    if not _MA.match(ma) or not ma.startswith(f"{kho.ma.upper()}-"):
        raise ValidationError(f"Mã {ma} không hợp lệ: phải bắt đầu bằng {kho.ma}-, chỉ gồm chữ không dấu, số, dấu gạch.")
    vt = ViTri(ma=ma, ten=ten, loai=loai, vi_tri_cha=cha)
    try:
        vt.full_clean()
    except ValidationError as e:
        raise ValidationError([f"{ma}: {m}" for m in e.messages]) from e
    vt.save()
    return vt


def _tao_tang(kho, ke, so):
    """Tạo tầng kệ thứ `so`; tên theo cách đặt đang dùng ở các kho: "Tầng 01 - K01 - D01"."""
    duoi = ke.ma[len(kho.ma) + 1:].split("-") if ke.ma.startswith(f"{kho.ma}-") else [ke.ma]
    return _tao(kho, f"{ke.ma}-T{so:02d}", " - ".join([f"Tầng {so:02d}", *reversed(duoi)])[:200], ViTri.Loai.NGAN, ke)


def _doi_so_tang(kho, ke, so_tang, cac_tang):
    """Thêm hoặc bớt tầng kệ. Tầng 1 trên cùng nên bớt từ tầng dưới cùng (số lớn nhất) lên, chỉ ngừng dùng tầng không còn hồ sơ, hộp."""
    from apps.ho_so.models import HoSo

    dang_dung = [t for t in cac_tang if t.con_su_dung]
    while len(dang_dung) > so_tang:
        t = dang_dung.pop()
        if (Hop.objects.filter(vi_tri=t, con_su_dung=True).exists()
                or HoSo.objects.filter(vi_tri=t).exclude(trang_thai=HoSo.TrangThai.DA_HUY).exists()):
            raise ValidationError(f"Không bớt được tầng {t.ma}: trên tầng còn hồ sơ hoặc hộp. Hãy chuyển đi trước.")
        t.con_su_dung = False
        t.save()
    ngung = [t for t in cac_tang if not t.con_su_dung and t not in dang_dung]
    da_co = {t.ma for t in cac_tang}
    so = 1
    while len(dang_dung) < so_tang:
        if ngung:
            t = ngung.pop(0)
            t.con_su_dung = True
            t.save()
        else:
            while f"{ke.ma}-T{so:02d}" in da_co:
                so += 1
            t = _tao_tang(kho, ke, so)
            da_co.add(t.ma)
        dang_dung.append(t)


@transaction.atomic
def luu_ban_ve(kho, goi, nguoi_dung):
    """Tạo dãy, kệ, tầng mới (nếu có), đổi số tầng, rồi lưu bản vẽ. Trả về số vị trí đã tạo."""
    L = ViTri.Loai
    if not isinstance(goi, dict):
        raise ValidationError("Dữ liệu vẽ không hợp lệ.")
    kho = ViTri.objects.select_for_update().get(pk=kho.pk)
    if kho.loai != L.KHO:
        raise ValidationError("Sơ đồ chỉ gắn ở cấp Kho.")
    if goi.get("phien_ban") != _phien_ban(kho):
        raise ValidationError("Sơ đồ kho này vừa được người khác sửa. Tải lại trang để lấy bản mới nhất rồi vẽ tiếp.",
                              code="cu")
    them = {k: _danh_sach(goi, k) for k in ("them_phong", "them_day", "them_ke")}
    if sum(map(len, them.values())) > TOI_DA_THEM:
        raise ValidationError(f"Mỗi lần lưu chỉ thêm tối đa {TOI_DA_THEM} dãy và kệ.")
    theo_ma = {v.ma.upper(): v for v in ViTri.objects.filter(kho=kho).exclude(loai=L.NGAN)}
    dem = {"day": 0, "ke": 0, "tang": 0}

    def cha_cua(d, loai_cho_phep):
        ma = d.get("cha") or ""
        if not ma:
            return kho
        cha = theo_ma.get(str(ma).upper())
        if cha is None or cha.loai not in loai_cho_phep:
            raise ValidationError(f"{d.get('ma')}: không tìm thấy vị trí cấp trên {ma} trong kho {kho.ma}.")
        return cha

    for d in them["them_phong"]:
        vt = _tao(kho, _chuoi(d, "ma", 50), _chuoi(d, "ten"), L.PHONG, kho)
        theo_ma[vt.ma] = vt
    for d in them["them_day"]:
        vt = _tao(kho, _chuoi(d, "ma", 50), _chuoi(d, "ten"), L.GIA, cha_cua(d, {L.PHONG}))
        theo_ma[vt.ma] = vt
        dem["day"] += 1
    for d in them["them_ke"]:
        so_tang = _so_tang(d.get("tang"), d.get("ma"))
        vt = _tao(kho, _chuoi(d, "ma", 50), _chuoi(d, "ten"), L.KE, cha_cua(d, {L.PHONG, L.GIA}))
        theo_ma[vt.ma] = vt
        dem["ke"] += 1
        for so in range(1, so_tang + 1):
            _tao_tang(kho, vt, so)
            dem["tang"] += 1
    doi_tang = goi.get("doi_tang") or {}
    if not isinstance(doi_tang, dict):
        raise ValidationError("Dữ liệu vẽ sai mục “doi_tang”.")
    if doi_tang:
        cac_tang = _ds_tang_ke(kho)
        for ma, so in doi_tang.items():
            ke = theo_ma.get(str(ma).upper())
            if ke is None or ke.loai not in (L.KE, L.GIA):
                raise ValidationError(f"Không tìm thấy kệ {ma} trong kho {kho.ma}.")
            _doi_so_tang(kho, ke, _so_tang(so, ma), cac_tang.get(ke.pk, []))
    viec = "Vẽ sơ đồ mặt bằng"
    if dem["ke"]:
        viec += f" (thêm {dem['day']} dãy, {dem['ke']} kệ, {dem['tang']} tầng kệ)"
    dich_vu.luu_so_do(kho, goi.get("so_do"), nguoi_dung, viec=viec, hanh_dong=NhatKyHeThong.HanhDong.SUA)
    return dem


@require_http_methods(["GET", "POST"])
@yeu_cau_quyen(QUYEN)
def ve_so_do(request, pk):
    kho = get_object_or_404(ViTri, pk=pk, loai=ViTri.Loai.KHO)
    if not dich_vu.vi_tri_trong_pham_vi(request.user, QUYEN).filter(pk=kho.pk).exists():
        return tu_choi(request, "Vị trí thuộc kho ngoài phạm vi được giao")
    if request.method == "POST":
        try:
            goi = json.loads(request.body)
        except ValueError:
            return JsonResponse({"loi": ["Dữ liệu vẽ không đọc được."]}, status=400)
        try:
            dem = luu_ban_ve(kho, goi, request.user)
        except ValidationError as e:
            cu = getattr(e, "code", None) == "cu"
            return JsonResponse({"loi": e.messages[:20], "cu": cu}, status=409 if cu else 400)
        return JsonResponse({"ok": True, "them": dem, "url": f"{reverse('kho_ds')}#kho-{kho.pk}"})
    return render(request, "kho/ve_so_do.html", {"kho": kho, "du_lieu": du_lieu_trang_ve(kho)})
