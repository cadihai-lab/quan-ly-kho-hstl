"""Trả lời câu hỏi cho Trợ lý lưu trữ: chọn nhóm câu hỏi, tra dữ liệu, dựng câu trả lời.

Chỉ đọc. Mọi truy vấn hồ sơ đi qua ho_so_trong_pham_vi và loc_ho_so (cùng bộ lọc với trang Tra cứu), kho đi
qua vi_tri_trong_pham_vi, phiếu qua phieu_trong_pham_vi; nên con số trợ lý đưa ra trùng với con số người hỏi
thấy khi bấm sang trang tương ứng, và không lộ dữ liệu ngoài quyền.
"""
import re
from urllib.parse import urlencode

from django.conf import settings
from django.db.models import Count, Q
from django.http import QueryDict
from django.urls import reverse
from django.utils import timezone

from apps.ho_so.models import HoSo
from apps.tai_khoan.phan_quyen import co_quyen

from . import huong_dan, van_ban, xep_cho
from .nhan_dang import co, tach, tim_don_vi, tim_kho

HS = HoSo.TrangThai
DANG_QUAN_LY = (HS.DA_NOP_LUU, HS.TRONG_KHO, HS.CHO_HUY)
TOI_DA_DONG = 5
TEN_TRO_LY = "Trợ lý lưu trữ"

TEN_THOI_HAN = {"VINH_VIEN": "vĩnh viễn", "SO_NAM": "có thời hạn", "KHAC": "chưa có hoặc thời hạn khác"}
TEN_TRANG_THAI = {"DA_NOP_LUU": "đã nộp lưu, chưa vào kho", "TRONG_KHO": "đang trong kho",
                  "CHO_HUY": "chờ tiêu hủy", "DA_HUY": "đã tiêu hủy", "RA_SOAT": "cần rà soát",
                  "DANG_QUAN_LY": "đang quản lý"}


def _kq(dong, ds=None, nut=None, goi_y=None, loai="tra_loi"):
    return {"loai": loai, "dong": [d for d in dong if d], "ds": ds or [], "nut": nut or [], "goi_y": goi_y or []}


def _so(n):
    return f"{n:,}".replace(",", ".")


# ---------------- Câu hỏi mẫu ----------------

def goi_y_mau(user):
    from apps.ho_so.views import _co_the_xem

    mau = []
    if _co_the_xem(user):
        mau += ["Có bao nhiêu hồ sơ đang quản lý?", "Hồ sơ năm 2013 hết hạn khi nào?",
                "Hồ sơ vĩnh viễn có bao nhiêu?"]
    if co_quyen(user, "kho.xem"):
        mau.append("Kho Vĩnh Hiệp có bao nhiêu hồ sơ?")
    mau += ["Hôm nay tôi cần làm gì?", "Cách mượn hồ sơ?", "Theo QĐ 424 hủy tài liệu chậm nhất mấy ngày?"]
    if co_quyen(user, "kho.nhap_kho"):
        mau.append("Xếp hồ sơ năm 2010 số 123 lên dãy 1 kệ 2 tầng 3")
    return mau[:7]


def chao(user):
    ten = user.get_full_name() if hasattr(user, "get_full_name") else ""
    ten = getattr(user, "ho_ten", "") or ten or user.get_username()
    return _kq([f"Chào {ten}. Em là {TEN_TRO_LY}, trả lời bằng số liệu thật trong hệ thống, trong phạm vi anh/chị "
                "được xem.",
                "Anh/chị có thể hỏi: tìm hồ sơ theo mã, đếm hồ sơ theo đơn vị, năm, thời hạn; hồ sơ hết hạn; "
                "tình trạng kho; việc cần làm; cách làm một nghiệp vụ; nội dung QĐ 424 (trích nguyên văn). "
                "Người có quyền nhập kho có thể nói \"xếp hồ sơ ... lên dãy ... kệ ... tầng ...\", "
                "trợ lý hỏi lại rồi mới lưu."],
               goi_y=goi_y_mau(user), loai="chao")


# ---------------- Điều phối ----------------

def tra_loi(user, cau):
    from apps.ho_so.views import _co_the_xem, _pham_vi_xem
    from apps.to_chuc.models import DonVi

    ch = tach(cau)
    t = ch.t
    if not t.strip():
        return chao(user)
    if co(t, "xin chao", "chao", "hello", "hi", "alo", "ban la ai", "lam duoc gi", "giup", "tro giup", "help") \
            and len(t.split()) <= 6:
        return chao(user)

    # 0. Hỏi thẳng một văn bản: "QĐ 424 điều 9", "theo QĐ 424 ai quyết định hủy"
    if van_ban.van_ban_nhac_toi(t) or van_ban.chua_co_nhac_toi(t):
        return van_ban.tra_loi(t, ch.goc, bat_buoc=True)

    # 1. Hướng dẫn nghiệp vụ: "cách ...", "thủ tục ...", "quy trình ..."
    cd = _chu_de(t)
    if cd and (co(t, *huong_dan.TU_HOI_CACH) or len(t.split()) <= 3):
        return _huong_dan(user, cd)

    xem_hs = _co_the_xem(user)
    # 2a. Xếp hồ sơ lên kệ: "xếp hồ sơ ... lên dãy 1 kệ 2 tầng 3" (hỏi lại, bấm Xác nhận mới lưu)
    if xem_hs and (kq := xep_cho.tra_loi_xep(user, ch)) is not None:
        return kq
    # 2. Mã cụ thể: hồ sơ hoặc vị trí kho; hoặc nói "hồ sơ năm 2010 số 123 ở đâu"
    if xem_hs and not ch.ma and (kq := _tra_ho_so_noi(user, ch)) is not None:
        return kq
    if ch.ma:
        if xem_hs and (kq := _tra_ma_ho_so(user, ch)) is not None:
            return kq
        if (kq := _tra_ma_vi_tri(user, ch)) is not None:
            return kq

    # 3. Việc cần làm
    if co(t, "can lam gi", "viec can lam", "can xu ly", "viec gi", "nhac viec", "cong viec", "qua han tra",
          "cho duyet", "cho kiem tra", "viec hom nay", "toi can lam"):
        return _viec(user)

    pv = _pham_vi_xem(user) if xem_hs else set()
    ds_dv = DonVi.objects.all() if pv is None else DonVi.objects.filter(pk__in=pv or [])
    ch.don_vi = tim_don_vi(ch, ds_dv)
    from apps.kho.dich_vu import vi_tri_trong_pham_vi

    if co_quyen(user, "kho.xem"):
        ch.kho = tim_kho(ch, vi_tri_trong_pham_vi(user, "kho.xem").filter(vi_tri_cha__isnull=True))

    # 3b. Câu hỏi về quy định (không nhắc tên văn bản): trích điều khớp trong QĐ 424 nếu đủ rõ
    if co(t, *van_ban.HOI_QUY_DINH) and (kq := van_ban.tra_loi(t, ch.goc)) is not None:
        return kq

    # 4. Thời hạn, hết hạn, xét hủy
    if xem_hs and co(t, "het han", "den han", "xet huy", "huy nam", "duoc huy", "co the huy", "nam het han"):
        return _het_han(user, ch)

    # 5. Kho
    if ch.kho is not None and not co(t, "ho so", "chung tu"):
        return _kho(user, ch.kho)
    if co(t, "suc chua", "con trong", "het cho", "bao nhieu hop", "so hop", "cac kho", "nhung kho", "may kho"):
        return _cac_kho(user)

    # 6. Đếm / tìm hồ sơ
    if xem_hs and (ch.don_vi or ch.nam or ch.khoang_nam or ch.thang or ch.thoi_han or ch.trang_thai or ch.kho
                   or co(t, "ho so", "bao nhieu", "tong so", "so luong", "dem", "tim", "danh sach", "liet ke",
                         "chung tu")):
        return _ho_so(user, ch)

    if cd:
        return _huong_dan(user, cd)
    if (kq := van_ban.tra_loi(t, ch.goc)) is not None:
        return kq
    return khong_hieu(user)


def khong_hieu(user):
    return _kq(["Em chưa hiểu câu này. Anh/chị thử hỏi theo một trong các mẫu dưới đây, hoặc gõ mã hồ sơ, "
                "mã vị trí kho, tên đơn vị, năm."], goi_y=goi_y_mau(user), loai="khong_hieu")


# ---------------- Hướng dẫn ----------------

def _chu_de(t):
    tot, dai = None, 0
    for cd in huong_dan.CHU_DE:
        for k in cd["tu_khoa"]:
            if co(t, k) and len(k) > dai:
                tot, dai = cd, len(k)
    return tot


def _duoc(user, quyen):
    return quyen is None or any(co_quyen(user, q) for q in quyen)


def _huong_dan(user, cd):
    dong = [f"**{cd['ten']}** (căn cứ: {cd['can_cu']})"]
    dong += [f"{i}. {b}" for i, b in enumerate(cd["buoc"], 1)]
    dong.append(huong_dan.CHU_Y)
    nut = [{"nhan": n, "url": reverse(u)} for n, u, q in cd["nut"] if _duoc(user, q)]
    # Các điều QĐ 424 được dẫn: bấm để đọc nguyên văn.
    ds = []
    if (m := re.search(r"QĐ 424 Điều ([\d, đếnv]+)", cd["can_cu"])):
        so = [int(x) for x in re.findall(r"\d+", m.group(1))]
        if "đến" in m.group(1) and len(so) == 2:
            so = list(range(so[0], so[1] + 1))
        for n in so:
            if (x := van_ban.dieu("424", n)) is not None:
                ds.append({"nhan": f"QĐ 424, Điều {n}. {x['ten']}", "phu": "Đọc nguyên văn", "url": f"#hoi:QĐ 424 điều {n}"})
    return _kq(dong, ds=ds, nut=nut, loai="huong_dan")


# ---------------- Hồ sơ theo mã ----------------

def _dong_ho_so(h):
    phu = " · ".join(x for x in (h.don_vi.ten, str(h.nam_ket_thuc or ""), h.thoi_han_hien_thi or "chưa có thời hạn",
                                  h.get_trang_thai_display()) if x)
    return {"nhan": f"{h.ma or 'Không mã'}: {h.tieu_de[:90]}", "phu": phu,
            "url": reverse("ho_so_chi_tiet", args=[h.pk])}


def _tra_ma_ho_so(user, ch):
    from apps.ho_so.views import ho_so_trong_pham_vi

    qs = ho_so_trong_pham_vi(user).select_related("don_vi", "hop__vi_tri", "vi_tri")
    for ma in ch.ma:
        h = qs.filter(ma__iexact=ma).first()
        if h is None:
            continue
        dong = [f"**{h.ma}**: {h.tieu_de}",
                f"Đơn vị: {h.don_vi.ten}. Năm kết thúc: {h.nam_ket_thuc or 'chưa rõ'}. "
                f"Thời hạn: {h.thoi_han_hien_thi or 'chưa có'}.",
                f"Trạng thái: {h.get_trang_thai_display()}."]
        dong.append(f"Nơi đặt: {h.noi_dat}." if h.noi_dat else "Chưa có nơi đặt trong kho.")
        if h.nam_het_han:
            dong.append(f"Hết thời hạn bảo quản ngày 31/12/{h.nam_het_han - 1}, đưa vào xét hủy từ năm "
                        f"{h.nam_het_han}.")
        elif h.thoi_han_loai == "VINH_VIEN":
            dong.append("Hồ sơ vĩnh viễn, không xét hủy.")
        if h.can_ra_soat:
            dong.append(f"Cần rà soát: {h.can_ra_soat}.")
        nut = [{"nhan": "Mở hồ sơ", "url": reverse("ho_so_chi_tiet", args=[h.pk])}]
        if h.noi_dat and co_quyen(user, "kho.xem"):
            nut.append({"nhan": "Xem trên sơ đồ kho", "url": f"{reverse('kho_ds')}?{urlencode({'tim': h.ma})}"})
        return _kq(dong, nut=nut, loai="ho_so")
    # Không khớp đúng: thử tìm gần đúng theo từ khóa.
    # Ngoặc kép: tìm như chữ, không hiểu thành mã phòng / vị trí / hộp (mã vị trí do _tra_ma_vi_tri trả lời).
    qs2, _ = _loc(user, {"q": f'"{ch.ma[0]}"'})
    n = qs2.count()
    if n:
        return _kq([f"Không có hồ sơ mang đúng mã {ch.ma[0]}, nhưng có {_so(n)} hồ sơ chứa chuỗi này."],
                   ds=[_dong_ho_so(h) for h in qs2.select_related("don_vi")[:TOI_DA_DONG]],
                   nut=[{"nhan": "Xem tất cả", "url": f"{reverse('ho_so_ds')}?{urlencode({'q': f'"{ch.ma[0]}"'})}"}],
                   loai="ho_so")
    return None


def _tra_ho_so_noi(user, ch):
    """Hồ sơ nói theo năm và số thứ tự (giọng nói không đọc được cả mã). Một hồ sơ: trả như tra mã; nhiều: liệt kê."""
    from apps.ho_so.views import ho_so_trong_pham_vi

    ds, _ = xep_cho.tim_ho_so_noi(user, ch, ho_so_trong_pham_vi(user).select_related("don_vi"))
    if not ds:
        return None
    if len(ds) == 1:
        ch.ma = [ds[0].ma]
        return _tra_ma_ho_so(user, ch)
    return _kq(["Có nhiều hồ sơ khớp năm và số này:"],
               ds=[dict(_dong_ho_so(h), phu=h.noi_dat or _dong_ho_so(h)["phu"]) for h in ds[:TOI_DA_DONG]],
               loai="ho_so")


def _tra_ma_vi_tri(user, ch):
    from apps.kho.dich_vu import vi_tri_trong_pham_vi

    if not co_quyen(user, "kho.xem"):
        return None
    pv = vi_tri_trong_pham_vi(user, "kho.xem")
    for ma in ch.ma:
        vt = pv.filter(ma__iexact=ma).first()
        if vt is not None:
            return _kho(user, vt)
    return None


# ---------------- Đếm, tìm hồ sơ ----------------

def _loc(user, tham_so):
    from apps.ho_so.views import _pham_vi_xem, ho_so_trong_pham_vi, loc_ho_so

    g = QueryDict(mutable=True)
    for k, v in tham_so.items():
        g[k] = str(v)
    return loc_ho_so(ho_so_trong_pham_vi(user), g, _pham_vi_xem(user))


def _tham_so(ch):
    ts = {}
    if ch.trang_thai == "RA_SOAT":
        ts["ra_soat"] = "1"
        ts["trang_thai"] = "DANG_QUAN_LY"
    else:
        ts["trang_thai"] = ch.trang_thai or "DANG_QUAN_LY"
    if ch.don_vi is not None:
        ts["don_vi"] = ch.don_vi.pk
    if ch.thoi_han:
        ts["thoi_han"] = ch.thoi_han
    if ch.khoang_nam:
        ts["nam_tu"], ts["nam_den"] = ch.khoang_nam
    elif ch.thang:
        ts["q"] = f"{ch.thang[0]:02d}/{ch.thang[1]}"
    elif ch.nam:
        ts["nam_tu"] = ts["nam_den"] = ch.nam[0]
    if ch.kho is not None:
        ts["hop"] = ch.kho.ma
    return ts


def _mo_ta(ch, ts):
    phan = ["hồ sơ"]
    tt = ts.get("trang_thai")
    if ch.trang_thai == "RA_SOAT":
        phan.append("cần rà soát")
    elif tt:
        phan.append(TEN_TRANG_THAI.get(tt, tt))
    if ch.thoi_han:
        phan.append(TEN_THOI_HAN[ch.thoi_han])
    if ch.don_vi is not None:
        phan.append(f"của {ch.don_vi.ten}")
    if ch.kho is not None:
        phan.append(f"tại {ch.kho.ten}")
    if ch.khoang_nam:
        phan.append(f"năm kết thúc từ {ch.khoang_nam[0]} đến {ch.khoang_nam[1]}")
    elif ch.thang:
        phan.append(f"có ngày trong tháng {ch.thang[0]:02d}/{ch.thang[1]}")
    elif ch.nam:
        phan.append(f"năm kết thúc {ch.nam[0]}")
    return " ".join(phan)


def _ho_so(user, ch):
    ts = _tham_so(ch)
    qs, _ = _loc(user, ts)
    n = qs.count()
    url = f"{reverse('ho_so_ds')}?{urlencode(ts)}"
    dong = [f"Có **{_so(n)}** {_mo_ta(ch, ts)}."]
    ds = []
    if n and (n <= TOI_DA_DONG or co(ch.t, "tim", "danh sach", "liet ke", "nhung ho so", "o dau")):
        ds = [_dong_ho_so(h) for h in qs.select_related("don_vi").order_by("nam_ket_thuc", "ma")[:TOI_DA_DONG]]
    if n and not ch.thoi_han and n > TOI_DA_DONG:
        d = qs.aggregate(vv=Count("id", filter=Q(thoi_han_loai="VINH_VIEN")),
                         sn=Count("id", filter=Q(thoi_han_loai="SO_NAM")))
        dong.append(f"Trong đó vĩnh viễn {_so(d['vv'])}, có thời hạn {_so(d['sn'])}, "
                    f"chưa có hoặc khác {_so(n - d['vv'] - d['sn'])}.")
    if n and ch.don_vi is None and not ch.kho and not ch.nam and not ch.khoang_nam and not ch.thang and n > TOI_DA_DONG:
        top = list(qs.values("don_vi__ten").annotate(so=Count("id")).order_by("-so")[:3])
        if len(top) > 1:
            dong.append("Nhiều nhất: " + ", ".join(f"{x['don_vi__ten']} {_so(x['so'])}" for x in top) + ".")
    nut = [{"nhan": "Xem tất cả" if ds and n > len(ds) else "Mở danh sách", "url": url}] if n else []
    return _kq(dong, ds=ds, nut=nut, loai="dem")


# ---------------- Hết hạn, xét hủy ----------------

def _het_han(user, ch):
    from apps.ho_so.views import ho_so_trong_pham_vi
    from apps.xet_huy import dich_vu as xh
    from apps.xet_huy.views import _xem_duoc

    cong = settings.HO_SO_HET_HAN_CONG_THEM_NAM
    t = ch.t
    hoi_khi_nao = co(t, "khi nao", "bao gio", "nam nao", "luc nao", "ngay nao", "den khi")
    if ch.nam and hoi_khi_nao:  # "Hồ sơ năm 2013 hết hạn khi nào?": năm là năm kết thúc
        nam = ch.nam[0]
        ts = _tham_so(ch)
        qs, _ = _loc(user, ts)
        nhom = list(qs.filter(thoi_han_loai="SO_NAM", can_ra_soat="", thoi_han_so_nam__isnull=False)
                    .values("thoi_han_so_nam").annotate(so=Count("id")).order_by("thoi_han_so_nam"))
        vv = qs.filter(thoi_han_loai="VINH_VIEN").count()
        tong = qs.count()
        dong = [f"Có {_so(tong)} {_mo_ta(ch, ts)}."]
        for x in nhom:
            hh = nam + x["thoi_han_so_nam"] + cong
            dong.append(f"{_so(x['so'])} hồ sơ thời hạn {x['thoi_han_so_nam']} năm: hết hạn ngày 31/12/{hh - 1}, "
                        f"đưa vào xét hủy từ năm {hh}.")
        if vv:
            dong.append(f"{_so(vv)} hồ sơ vĩnh viễn: không xét hủy.")
        con = tong - vv - sum(x["so"] for x in nhom)
        if con:
            dong.append(f"{_so(con)} hồ sơ chưa có thời hạn hoặc cần rà soát: chưa tính được năm hết hạn.")
        dong.append("Cách tính: đủ trọn N năm kể từ 01/01 năm sau năm kết thúc (QĐ 424 Điều 9 khoản 3).")
        return _kq(dong, nut=[{"nhan": "Mở danh sách", "url": f"{reverse('ho_so_ds')}?{urlencode(ts)}"}],
                   loai="het_han")
    # "Năm 2027 có bao nhiêu hồ sơ đến hạn hủy?" / "hồ sơ hết hạn": năm là năm xét
    nam = ch.nam[0] if ch.nam else timezone.localdate().year
    qs = (xh.ho_so_het_han(nam).filter(pk__in=ho_so_trong_pham_vi(user).values("pk"))
          .exclude(pk__in=xh.ho_so_dang_xet().values("pk")))
    if ch.don_vi is not None:
        qs = qs.filter(don_vi_id__in=ch.don_vi.ds_id_loc())
    n = qs.count()
    dang_xet = xh.ho_so_dang_xet().filter(pk__in=ho_so_trong_pham_vi(user).values("pk")).count()
    dong = [f"Tính đến năm {nam}, có **{_so(n)}** hồ sơ đã hết thời hạn bảo quản và chưa đưa vào đợt xét hủy"
            + (f" (của {ch.don_vi.ten})" if ch.don_vi else "") + "."]
    if dang_xet:
        dong.append(f"{_so(dang_xet)} hồ sơ khác đang nằm trong đợt xét hủy chưa kết thúc.")
    if n:
        top = list(qs.values("nam_ket_thuc").annotate(so=Count("id")).order_by("nam_ket_thuc")[:6])
        dong.append("Theo năm kết thúc: " + ", ".join(f"{x['nam_ket_thuc']}: {_so(x['so'])}" for x in top)
                    + (", ..." if len(top) == 6 else "") + ".")
    dong.append("Hồ sơ vĩnh viễn, chưa có thời hạn hoặc cần rà soát không nằm trong số này.")
    nut = []
    if _xem_duoc(user):
        q = {"nam": nam} | ({"don_vi": ch.don_vi.pk} if ch.don_vi else {})
        nut.append({"nhan": "Danh sách hồ sơ hết hạn", "url": f"{reverse('het_han')}?{urlencode(q)}"})
    nut.append({"nhan": "Cách xét hủy", "url": "#hoi:Cách xét hủy hồ sơ?"})
    return _kq(dong, nut=nut, loai="het_han")


# ---------------- Kho ----------------

def _kho(user, vt):
    so = vt.ds_id_hau_due() | {vt.pk}
    from apps.kho.models import Hop

    so_hs = HoSo.objects.filter(Q(hop__vi_tri_id__in=so) | Q(vi_tri_id__in=so),
                                trang_thai__in=(HS.TRONG_KHO, HS.CHO_HUY)).count()
    so_hop = Hop.objects.filter(vi_tri_id__in=so, con_su_dung=True).count()
    dong = [f"**{vt.ma}** ({vt.get_loai_display()}{', ' + vt.ten if vt.ten and vt.ten != vt.ma else ''}): "
            f"{_so(so_hs)} hồ sơ trong kho, {_so(so_hop)} hộp/cặp/bìa đang dùng."]
    if vt.suc_chua_hop:
        dong.append(f"Sức chứa {_so(vt.suc_chua_hop)} hộp, đã dùng {round(so_hop * 100 / vt.suc_chua_hop)}%.")
    con = vt.vi_tri_con.count()
    if con:
        dong.append(f"Gồm {con} vị trí cấp dưới.")
    nut = [{"nhan": "Mở vị trí", "url": reverse("vi_tri_chi_tiet", args=[vt.pk])},
           {"nhan": "Hồ sơ tại đây", "url": f"{reverse('ho_so_ds')}?{urlencode({'hop': vt.ma})}"}]
    return _kq(dong, nut=nut, loai="kho")


def _cac_kho(user):
    from apps.kho.dich_vu import vi_tri_trong_pham_vi
    from apps.kho.models import Hop

    if not co_quyen(user, "kho.xem"):
        return _kq(["Anh/chị chưa có quyền xem kho nên em không trả lời được câu này."], loai="khong_quyen")
    dong, ds = ["Các kho anh/chị được xem:"], []
    for k in vi_tri_trong_pham_vi(user, "kho.xem").filter(vi_tri_cha__isnull=True).order_by("ma"):
        ids = k.ds_id_hau_due() | {k.pk}
        so_hs = HoSo.objects.filter(Q(hop__vi_tri_id__in=ids) | Q(vi_tri_id__in=ids),
                                    trang_thai__in=(HS.TRONG_KHO, HS.CHO_HUY)).count()
        so_hop = Hop.objects.filter(vi_tri_id__in=ids, con_su_dung=True).count()
        suc = f", sức chứa {_so(k.suc_chua_hop)} hộp" if k.suc_chua_hop else ""
        ds.append({"nhan": f"{k.ma}: {k.ten}", "phu": f"{_so(so_hs)} hồ sơ, {_so(so_hop)} hộp{suc}",
                   "url": reverse("vi_tri_chi_tiet", args=[k.pk])})
    return _kq(dong, ds=ds, nut=[{"nhan": "Mở sơ đồ kho", "url": reverse("kho_ds")}], loai="kho")


# ---------------- Việc cần làm ----------------

def _viec(user):
    from apps.tai_khoan.tong_quan import chi_so

    _, viec = chi_so(user)
    co_viec = [v for v in viec if v["so"]]
    if not viec:
        return _kq(["Vai trò của anh/chị hiện không có việc nào cần xử lý trên hệ thống."], loai="viec")
    if not co_viec:
        return _kq(["Hiện không có việc nào đang chờ anh/chị xử lý."], loai="viec")
    return _kq([f"Anh/chị có {len(co_viec)} nhóm việc cần xử lý:"],
               ds=[{"nhan": v["ten"], "phu": f"{_so(v['so'])} mục", "url": v["url"]} for v in co_viec],
               loai="viec")
