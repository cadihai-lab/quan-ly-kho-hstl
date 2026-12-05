"""Tra cứu nội dung văn bản quy định cho Trợ lý lưu trữ (không dùng AI): tìm điều khoản theo từ khóa và trích nguyên văn.

Nội dung nằm ở du_lieu/<mã>.json, mỗi điều gồm số điều, tên điều, chương và các đoạn (khoản, điểm) đúng thứ tự trong văn
bản. Trợ lý chỉ trích lại nguyên văn các đoạn đó, không diễn giải hay tự viết thêm quy định. QĐ 424 được đọc tự động
(OCR) từ bản scan chi nhánh gửi ngày 05/12/2026 rồi sửa lỗi chữ, nên câu trả lời luôn kèm lời nhắc đối chiếu bản gốc.

Thêm văn bản khác (ví dụ khi có bản gốc QĐ 418 hay văn bản 10989): đặt tệp JSON cùng cấu trúc vào du_lieu/ và thêm
một dòng vào VAN_BAN.
"""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

from .nhan_dang import chuan_hoa, co

THU_MUC = Path(__file__).resolve().parent / "du_lieu"
# mã -> (tệp, các cách gọi trong câu hỏi đã chuẩn hóa)
VAN_BAN = {"424": ("qd_424.json", ("424", "quy dinh hoat dong luu tru"))}
CHUA_CO = ("418", "10989")
LOI_NHAC = ("Trích nguyên văn từ bản scan QĐ 424 do chi nhánh gửi; chữ được đọc tự động nên có thể còn sai sót nhỏ. "
            "Khi trích dẫn chính thức, đối chiếu bản gốc.")
# Câu có những cụm này thường hỏi về quy định (không phải hỏi số liệu).
HOI_QUY_DINH = ("quy dinh", "bao lau", "may ngay", "may nam", "toi da", "toi thieu", "tham quyen", "ai quyet dinh",
                "ai ky", "nghiem cam", "bi cam", "co duoc", "duoc phep", "gom nhung", "gom nhung ai", "la gi",
                "nhu the nao", "trach nhiem", "hoi dong", "thanh phan", "yeu cau", "nguyen tac", "khai niem",
                "dinh nghia", "thoi han nop", "nop luu trong", "hieu luc")
TU_BO = set("""cua va la cac co duoc theo trong cho voi khi thi tai ve de nay do mot nhung nhu da se bi tu den ra vao
o hay hoac neu tren duoi sau truoc gi nao ai bao lau the sao khong phai can toi minh ban anh chi em hoi xin cho biet
quy dinh dieu khoan diem 424 qd van ban agribank luu tru tai lieu ho so""".split())
DOAN_TOI_DA = 4
PHU_TOI_THIEU = 0.6
_SO_THOI_GIAN = re.compile(r"\d+\s*(ngày|tháng|năm|quý)|hằng (ngày|tháng|năm)|mỗi (quý|năm)", re.I)
HOI_THOI_GIAN = ("bao lau", "may ngay", "may nam", "may thang", "khi nao", "bao nhieu nam", "bao nhieu ngay", "lan")
# Cụm hai từ đều là từ bỏ qua nhưng ghép lại có nghĩa riêng.
CAP_GIU = {("luu", "tru"), ("ho", "so"), ("tai", "lieu")}


def _tu(t):
    return [w for w in chuan_hoa(t).split() if w not in TU_BO and len(w) > 1]


@lru_cache(maxsize=None)
def tai(ma):
    tep, _ = VAN_BAN[ma]
    d = json.loads((THU_MUC / tep).read_text(encoding="utf-8"))
    so_dieu = len(d["dieu"])
    df = {}
    for x in d["dieu"]:
        x["_tu_ten"] = set(_tu(x["ten"]))
        x["_tu_doan"] = [set(_tu(p)) for p in x["doan"]]
        x["_ten_t"] = chuan_hoa(x["ten"])
        x["_co_so"] = [bool(_SO_THOI_GIAN.search(p)) for p in x["doan"]]
        x["_t"] = " " + " ".join(chuan_hoa(p).strip() for p in [x["ten"], *x["doan"]]) + " "
        for w in x["_tu_ten"].union(*x["_tu_doan"]):
            df[w] = df.get(w, 0) + 1
    d["_idf"] = {w: math.log(1 + so_dieu / n) for w, n in df.items()}
    return d


GOI_VAN_BAN = ("qd", "quyet dinh", "van ban", "vb", "cong van", "cv", "quy dinh", "thong tu", "nghi dinh", "theo")


def _goi_so(t, so):
    """Số hiệu văn bản đứng sau một từ chỉ văn bản ("QĐ 424", "văn bản 424"), để không nhầm với số hồ sơ."""
    return any(f" {g} {so} " in t or f" {g} so {so} " in t for g in GOI_VAN_BAN)


def van_ban_nhac_toi(t):
    """Mã văn bản được nhắc trong câu (đã chuẩn hóa), "" nếu không có."""
    for ma, (_, goi) in VAN_BAN.items():
        if _goi_so(t, ma) or co(t, *goi[1:]):
            return ma
    return ""


def chua_co_nhac_toi(t):
    return next((ma for ma in CHUA_CO if _goi_so(t, ma)), "")


def dieu(ma, so):
    return next((x for x in tai(ma)["dieu"] if x["dieu"] == so), None)


def tim(ma, cau, toi_da=4):
    """Các điều khớp nhất với câu hỏi: [(điểm, điều, [chỉ số đoạn khớp])], điểm giảm dần."""
    d = tai(ma)
    idf = d["_idf"]
    tu = list(dict.fromkeys(_tu(cau)))
    if not tu:
        return []
    toan = chuan_hoa(cau).split()
    cap = {f" {a} {b} " for a, b in zip(toan, toan[1:]) if not (a in TU_BO and b in TU_BO) or (a, b) in CAP_GIU}
    so_dieu = len(d["dieu"])
    idf_cap = {c: math.log(1 + so_dieu / n) for c in cap if (n := sum(c in x["_t"] for x in d["dieu"]))}
    hoi_tg = co(chuan_hoa(cau), *HOI_THOI_GIAN)
    kq = []
    for x in d["dieu"]:
        diem = sum(idf.get(w, 0) * 3 for w in tu if w in x["_tu_ten"])
        diem_doan = []
        for i, s in enumerate(x["_tu_doan"]):
            dd = sum(idf.get(w, 0) for w in tu if w in s)
            if dd and hoi_tg and x["_co_so"][i]:
                dd += 2
            if dd:
                diem_doan.append((dd, i))
        diem += sum(sorted((dd for dd, _ in diem_doan), reverse=True)[:3])
        diem += sum(2 * w for c, w in idf_cap.items() if c in x["_t"])
        diem += sum(3 * w for c, w in idf_cap.items() if c in x["_ten_t"])
        if diem > 0:
            chon = sorted(i for _, i in sorted(diem_doan, reverse=True)[:DOAN_TOI_DA])
            kq.append((diem, x, chon))
    kq.sort(key=lambda k: -k[0])
    return kq[:toi_da]


def _tieu_de(ma, x):
    return f"**QĐ {ma}, Điều {x['dieu']}. {x['ten']}**"


def tra_dieu(ma, so):
    """Toàn văn một điều. None nếu không có điều đó."""
    x = dieu(ma, so)
    if x is None:
        return None
    dong = [_tieu_de(ma, x) + f" ({x['chuong']})", *x["doan"], LOI_NHAC]
    nut = []
    for k in (so - 1, so + 1):
        if dieu(ma, k):
            nut.append({"nhan": f"Điều {k}", "url": f"#hoi:QĐ {ma} điều {k}"})
    return {"loai": "van_ban", "dong": dong, "ds": [], "nut": nut, "goi_y": []}


def tra_loi_cau(ma, cau, nguong=0.0):
    """Trích điều khớp nhất với câu hỏi. None nếu không điều nào đạt ngưỡng."""
    kq = tim(ma, cau)
    if not kq or kq[0][0] < nguong:
        return None
    if nguong:  # câu không nhắc tên văn bản: đa số từ trong câu phải có trong điều đó, tránh trả lời lạc đề
        tu = set(_tu(cau))
        x0 = kq[0][1]
        if not tu or len(tu & x0["_tu_ten"].union(*x0["_tu_doan"])) < PHU_TOI_THIEU * len(tu):
            return None
    diem, x, chon = kq[0]
    # Kèm dòng khoản ("5. ...") đứng trên mỗi đoạn được chọn, để điểm/gạch đầu dòng không bị mất ngữ cảnh.
    them = set(chon)
    for i in chon:
        if not re.match(r"\d+\.", x["doan"][i]):
            j = next((k for k in range(i - 1, -1, -1) if re.match(r"\d+\.", x["doan"][k])), None)
            if j is not None:
                them.add(j)
    doan = [x["doan"][i] for i in sorted(them)] if chon else x["doan"][:DOAN_TOI_DA]
    dong = [f"Theo {_tieu_de(ma, x)}:", *doan]
    if len(doan) < len(x["doan"]):
        dong.append("(Trích các khoản liên quan; bấm \"Xem toàn văn\" để đọc đủ điều này.)")
    dong.append(LOI_NHAC)
    ds = [{"nhan": f"Điều {y['dieu']}. {y['ten']}", "phu": f"QĐ {ma}", "url": f"#hoi:QĐ {ma} điều {y['dieu']}"}
          for d2, y, _ in kq[1:] if d2 >= diem * 0.5]
    nut = [{"nhan": f"Xem toàn văn Điều {x['dieu']}", "url": f"#hoi:QĐ {ma} điều {x['dieu']}"}]
    return {"loai": "van_ban", "dong": dong, "ds": ds, "nut": nut, "goi_y": []}


def muc_luc(ma):
    d = tai(ma)
    ds = [{"nhan": f"Điều {x['dieu']}. {x['ten']}", "phu": x["chuong"], "url": f"#hoi:QĐ {ma} điều {x['dieu']}"}
          for x in d["dieu"]]
    return {"loai": "van_ban", "dong": [f"**{d['van_ban']}**: {d['ten']}. Có {len(ds)} điều. Bấm một điều để đọc, "
                                        "hoặc hỏi thẳng, ví dụ \"theo QĐ 424 thời hạn nộp lưu là bao lâu\"."],
            "ds": ds, "nut": [], "goi_y": []}


_DIEU = re.compile(r" dieu (\d{1,3}) ")


def tra_loi(t, cau, bat_buoc=False):
    """Điểm vào cho tra_loi.py. t: câu đã chuẩn hóa. bat_buoc: câu có nhắc tên văn bản nên luôn trả lời."""
    if (ma_chua := chua_co_nhac_toi(t)) and not van_ban_nhac_toi(t):
        return {"loai": "van_ban", "dong": [
            f"Trợ lý chưa có nội dung văn bản số {ma_chua}. Khi chi nhánh gửi bản gốc (Word hoặc PDF), văn bản sẽ được "
            "nạp vào để tra cứu. Trợ lý không trả lời theo trí nhớ để tránh trích sai quy định."],
            "ds": [], "nut": [], "goi_y": []}
    ma = van_ban_nhac_toi(t) or "424"
    if (m := _DIEU.search(t)) and (bat_buoc or co(t, "qd", "quyet dinh", "quy dinh")):
        kq = tra_dieu(ma, int(m.group(1)))
        if kq is not None:
            return kq
    if bat_buoc:
        bo = t
        for g in VAN_BAN[ma][1]:
            bo = bo.replace(f" {g} ", " ")
        if not _tu(bo):
            return muc_luc(ma)
        return tra_loi_cau(ma, cau) or muc_luc(ma)
    return tra_loi_cau(ma, cau, nguong=6.0)
