"""Lấy dữ liệu kho hiện tại cho chương trình kiểm kê trên điện thoại. CHỈ ĐỌC, không sửa gì phần mềm kho.

Chạy trên máy chủ kho bằng Python của phần mềm kho (hoặc bấm đúp LAY_DU_LIEU_KHO.bat):
    C:\\kho-hstl\\venv\\Scripts\\python.exe lay_du_lieu_kho.py C:\\kho-hstl D:\\KIEM-KE
Mỗi kho có hồ sơ ra một tệp kiem-ke-<mã kho>-<ngày giờ>.json để tải lên trang kiểm kê.

Tệp gồm thông tin đủ nhận ra hồ sơ: mã, tiêu đề, đơn vị, thời gian, thời hạn, số tờ, nơi đặt. Không có ghi chú, mục lục
văn bản, tệp quét. Tiêu đề có thể có tên khách hàng: dùng xong thì xóa tệp.
"""
import json
import os
import sys
from pathlib import Path


def chi_doc():
    """Khóa giao dịch đang mở ở chế độ chỉ đọc: PostgreSQL từ chối mọi lệnh ghi."""
    from django.db import connection

    with connection.cursor() as c:
        c.execute("SET TRANSACTION READ ONLY")


def _thoi_gian(hs):
    if hs.thoi_gian_bat_dau or hs.thoi_gian_ket_thuc:
        return " - ".join(x for x in (hs.thoi_gian_bat_dau, hs.thoi_gian_ket_thuc) if x)
    return hs.so_cu_thoi_gian


def du_lieu_kho(kho):
    from django.db.models import Q
    from django.utils import timezone

    from apps.ho_so.models import HoSo
    from apps.khai_thac.dich_vu import ho_so_dang_su_dung
    from apps.kho.models import Hop, ViTri

    ids = kho.ds_id_hau_due() | {kho.pk}
    cac_vi_tri = {v.pk: v for v in ViTri.objects.filter(pk__in=ids)}
    dang_muon = set(ho_so_dang_su_dung().values_list("pk", flat=True))

    def noi_dat(pk):
        ten, nut = [], cac_vi_tri[pk]
        while nut is not None:
            ten.insert(0, nut.ten.split(" - ")[0].strip() or nut.ten)
            nut = cac_vi_tri.get(nut.vi_tri_cha_id)
        return f"{cac_vi_tri[pk].ma} · " + " › ".join(ten)

    theo_noi = {("hop", h.pk): (h.ma, h.vi_tri_id) for h in Hop.objects.filter(vi_tri_id__in=ids, con_su_dung=True)}
    ho_so = {}
    for hs in (HoSo.objects.filter(Q(hop__vi_tri_id__in=ids) | Q(vi_tri_id__in=ids),
                                   trang_thai__in=(HoSo.TrangThai.TRONG_KHO, HoSo.TrangThai.CHO_HUY))
               .select_related("don_vi", "hop").order_by("ho_so_so", "ma", "id")):
        khoa = ("hop", hs.hop_id) if hs.hop_id else ("roi", hs.vi_tri_id)
        theo_noi.setdefault(khoa, (hs.hop.ma, hs.hop.vi_tri_id) if hs.hop_id
                            else (cac_vi_tri[hs.vi_tri_id].ma, hs.vi_tri_id))
        ho_so.setdefault(khoa, []).append({
            "id": hs.pk, "ma": hs.ma, "tieu_de": hs.tieu_de, "so": hs.ho_so_so, "don_vi": hs.don_vi.ten,
            "thoi_gian": _thoi_gian(hs), "thoi_han": hs.thoi_han_hien_thi, "so_to": hs.so_to_trang,
            "dang_muon": hs.pk in dang_muon})
    thu_tu = sorted(theo_noi.items(), key=lambda x: (cac_vi_tri[x[1][1]].ma, x[0][0], x[1][0]))
    return {
        "dinh_dang": "kiem-ke/du-lieu-kho", "phien_ban": 1,
        "kho": {"ma": kho.ma, "ten": kho.ten, "lay_luc": timezone.localtime().isoformat(timespec="seconds")},
        "hop": [{"id": i, "ma": ma, "vi_tri": noi_dat(vt), "de_roi": khoa[0] == "roi", "ho_so": ho_so.get(khoa, [])}
                for i, (khoa, (ma, vt)) in enumerate(thu_tu, 1)]}


def xuat(thu_muc):
    """[(tệp, số hộp/tầng, số hồ sơ)]; bỏ qua kho chưa có hộp hay hồ sơ nào."""
    from django.utils import timezone

    from apps.kho.models import ViTri

    kq = []
    thu_muc.mkdir(parents=True, exist_ok=True)
    for kho in ViTri.objects.filter(loai="KHO", con_su_dung=True).order_by("ma"):
        d = du_lieu_kho(kho)
        if not d["hop"]:
            continue
        ten = "".join(c if c.isalnum() or c in "-_" else "_" for c in kho.ma)
        if any(p.name.startswith(f"kiem-ke-{ten}-") for p, _, _ in kq):  # mã "A/1" và "A_1" ra cùng tên tệp
            ten = f"{ten}_{kho.pk}"
        tep = thu_muc / f"kiem-ke-{ten}-{timezone.localtime():%Y%m%d-%H%M%S}.json"
        tep.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        kq.append((tep, len(d["hop"]), sum(len(h["ho_so"]) for h in d["hop"])))
    return kq


def main():
    for luong in (sys.stdout, sys.stderr):
        luong.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 3:
        sys.exit("Cách dùng: python lay_du_lieu_kho.py <thư mục phần mềm kho> <thư mục lưu tệp>")
    phan_mem, ra = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    os.chdir(phan_mem)
    sys.path.insert(0, str(phan_mem))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()
    from django.db import transaction

    with transaction.atomic():
        chi_doc()
        kq = xuat(ra)
    for tep, hop, hs in kq:
        print(f"{tep}: {hop} hộp/tầng kệ, {hs} hồ sơ")
    if not kq:
        print("Không có kho nào có hồ sơ.")


if __name__ == "__main__":
    main()
