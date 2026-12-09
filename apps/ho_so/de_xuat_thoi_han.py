"""Đề xuất thời hạn bảo quản cho hồ sơ chưa có thời hạn (yêu cầu 09/12/2026).

Hệ thống KHÔNG tự ghi thời hạn: chỉ dò tên hồ sơ với bảng thời hạn QĐ 1876/QĐ-NHNo.KH-TH (và hướng dẫn xác định
thời hạn hồ sơ kế toán của Phòng KTNQ) rồi đưa ra đề xuất. Cán bộ lưu trữ xem, bấm "Nhập" nếu đồng ý (ghi qua
thoi_han.ap_dung, có nhật ký) hoặc bấm "Sửa" để tự chọn.

Hai nguồn đề xuất:
1. Quy tắc theo tên (QUY_TAC): các loại hồ sơ đã gặp trong kho Vĩnh Hiệp và Hòn Rớ, đối chiếu với QĐ 1876 ngày
   09/12/2026. Mức "rõ" là đã đối chiếu khớp; "cần xem" là gần đúng nhất nhưng người dùng phải xác nhận.
2. Tên gần giống một mục trong QĐ 1876 (so từ khóa): chỉ là gợi ý, luôn ở mức "cần xem".
"""
import csv
import re
from functools import lru_cache
from pathlib import Path

from django.conf import settings

from apps.danh_muc.dich_vu import _khong_dau

SO_QD = "1876/QĐ-NHNo.KH-TH"
TEP_QD = Path(settings.BASE_DIR) / "du_lieu" / "danh_muc_qd1876.csv"
HUONG_DAN_KTNQ = "theo hướng dẫn thời hạn hồ sơ kế toán của Phòng KTNQ"
# Mã giả: sổ khác không nêu rõ trong QĐ 418, hướng dẫn KTNQ định thời hạn 5 năm (không có mục trong QĐ 1876).
SO_KHAC_5 = "SO5"

# Mã giả: hồ sơ phát hành thẻ. Mục 1113 tính 5 năm kể từ năm CHẤM DỨT sử dụng thẻ, còn năm kết thúc hồ sơ sổ cũ là
# năm phát hành; thẻ thường dùng thêm 5 năm (anh Long 09/12/2026). Nên hỏi năm chấm dứt (mặc định năm kết thúc + 5)
# và lưu 5 + (năm chấm dứt - năm kết thúc hồ sơ) năm tính từ năm kết thúc hồ sơ.
THE = "1113T"
THE_DUNG_THEM = 5

RO, CAN_XEM = "ro", "can_xem"

# (biểu thức trên tên hồ sơ đã bỏ ngày tháng, [mã mục...], mức, lý do). Nhiều mục: đề xuất mục đầu, mục sau là lựa chọn.
QUY_TAC = [
    (r"^Chứng từ (quỹ chính|sổ quỹ|thẻ|tiết kiệm|thanh toán quốc tế|kế toán|quỹ|tín dụng|kinh doanh ngoại hối)",
     ["1203"], RO, "Chứng từ kế toán"),
    (r"^Tập chứng từ khác", ["1203"], CAN_XEM, "Tập chứng từ không rõ loại; gần nhất là chứng từ kế toán"),
    (r"^Hóa đơn giá trị gia tăng", ["1203"], RO, "Hóa đơn là chứng từ kế toán"),
    (r"^Chứng từ cho vay tổ", ["1203"], CAN_XEM, "Chứng từ cho vay, coi là chứng từ kế toán"),
    (r"^(Phiếu xuất – nhập ấn chỉ quan trọng|Chứng từ xuất – nhập ấn chỉ quan trọng|Phiếu nhập – xuất ấn chỉ"
     r"|Chứng từ xuất tài sản|Phiếu nhập – xuất kho|Phiếu xuất – nhập tài sản cầm cố|Phiếu nhập tài sản"
     r"|Bảng kê tài sản nhập kho và xuất kho)", ["1303"], RO, "Xuất, nhập tiền, tài sản, ấn chỉ quan trọng"),
    (r"(hết nợ,? bảo lãnh|gộp hồ sơ cho vay đã thu hết nợ)", ["414", "413"], CAN_XEM,
     "Gộp hồ sơ hết nợ (mục 414, 20 năm) và bảo lãnh (mục 413, 10 năm); đề xuất lấy mức dài hơn"),
    (r"^(Hồ sơ hết nợ|Hết nợ HMTD)", ["414"], RO, "Hồ sơ cho vay sau khi thu hết nợ, được chấp thuận"),
    (r"^(Báo cáo quyết toán|Bảng cân đối|Báo cáo bán niên|Cân đối toàn tỉnh|Quyết toán$|Báo cáo thu nhập chi phí"
     r"|Bảng thu nhập chi phí chi tiết|Báo cáo chuyển đổi tạm thời)", ["1202"], RO,
     "Báo cáo tài chính, báo cáo quyết toán"),
    (r"^Dự thu dự chi", ["1201"], CAN_XEM, "Gần với dự toán ngân sách"),
    (r"^Báo cáo tồn quỹ tiền mặt", ["1218"], RO, f"Báo cáo tồn quỹ 10 năm, {HUONG_DAN_KTNQ}"),
    (r"^(Sổ quỹ|Sổ nhật ký quỹ|Sổ kiểm quỹ cuối ngày)", ["1218"], RO, f"Sổ quỹ 10 năm, {HUONG_DAN_KTNQ}"),
    (r"^Bảng kê thu", ["1318"], RO, f"Bảng kê thu chi 5 năm, {HUONG_DAN_KTNQ}"),
    (r"^(Biên bản kiểm kê kho tiền|Kiểm kê ấn chỉ quan trọng|Biên bản kiểm kê ấn chỉ cuối ngày|Sổ bàn giao BQL kho"
     r"|Hồ sơ bàn giao, ban quản lý kho)", ["1312"], RO,
     f"Kiểm kê kho quỹ; hồ sơ bàn giao BQL kho lưu cùng kiểm kê, {HUONG_DAN_KTNQ}"),
    (r"^Biên bản kiểm tra công tác an toàn kho quỹ", ["1307"], RO, "Kiểm tra an toàn kho quỹ định kỳ"),
    (r"^Sổ đăng ký vào ra kho tiền", ["1317"], RO, f"Sổ vào ra kho tiền 5 năm, {HUONG_DAN_KTNQ}"),
    (r"^(Sổ theo dõi gửi, nhận bàn giao chìa khóa|HS giao nhận chìa khóa)", ["1320"], RO,
     "Giao nhận chìa khóa két sắt"),
    (r"^HS giao nhận hộp chìa khóa dự phòng", ["1319"], RO, "Giao nhận hộp chìa khóa dự phòng kho tiền"),
    (r"^(Sổ theo dõi nhập xuất kho ấn chỉ quan trọng|Cuốn séc)", ["1219"], RO,
     f"Sổ ấn chỉ, cuống séc 5 năm, {HUONG_DAN_KTNQ}"),
    (r"^Sổ theo dõi nhập xuất TSTC", ["1303"], RO, f"Sổ nhập xuất tài sản 20 năm, {HUONG_DAN_KTNQ}"),
    (r"^Sổ theo dõi điều chuyển hàng đặc biệt", ["1316"], RO, f"5 năm, {HUONG_DAN_KTNQ}"),
    (r"^(Sổ theo dõi gửi hòm tủ niêm phong|Sổ giao, nhận hóa đơn, chứng từ)", [SO_KHAC_5], RO,
     f"Sổ khác không nêu rõ trong QĐ 418: 5 năm, {HUONG_DAN_KTNQ}"),
    (r"^Sổ theo dõi mượn hồ sơ tài sản", [SO_KHAC_5], CAN_XEM,
     f"Sổ khác không nêu rõ trong QĐ 418: 5 năm, {HUONG_DAN_KTNQ}"),
    (r"^(Hồ sơ phát hành lại thẻ|Hồ sơ phát hành thẻ|Hồ sơ thẻ phát hành lại)", [THE], RO,
     "Mục 1113: 5 năm kể từ năm thẻ chấm dứt sử dụng; cần ghi đúng năm chấm dứt"),
    (r"^Hồ sơ ĐVCN thẻ", ["1114"], RO, "Quản lý đơn vị chấp nhận thẻ"),
    (r"^(Hồ sơ ngân hàng điện tử|Hồ sơ Mobile Banking|Hồ sơ SMS Banking|Hồ sơ (dịch vụ )?Internet Banking"
     r"|Hồ sơ đăng ký Agribank E-Banking|Hồ sơ đăng ký ví điện tử|Hồ sơ đăng ký Internet|Hồ sơ viễn thông"
     r"|Hồ sơ điện lực|Hồ sơ nước|Hồ sơ thuế điện tử)", ["1112"], CAN_XEM,
     "Cung ứng phương tiện, dịch vụ thanh toán (kể từ năm kết thúc giao dịch)"),
    (r"^(Hồ sơ khiếu nại sử dụng thẻ|Hồ sơ trả lời tra soát|Hồ sơ tra soát|Hồ sơ giấy đề nghị xử lý phát sinh)",
     ["1105"], CAN_XEM, "Xử lý vướng mắc, kiến nghị trong thanh toán"),
    (r"^Hồ sơ đóng tài khoản", ["1111"], RO, "Đóng mở tài khoản thanh toán cho khách hàng"),
    (r"^(Hồ sơ công văn Công đoàn|Giấy báo Công đoàn)", ["2314"], CAN_XEM, "Văn bản triển khai hoạt động công đoàn"),
]
_QUY_TAC = [(re.compile(rx, re.IGNORECASE), ma, muc, ly) for rx, ma, muc, ly in QUY_TAC]

_DUOI_NGAY = re.compile(r"\s+(ngày|tháng|năm|quý|từ)\s+[0-9].*$", re.IGNORECASE)
# Từ quá chung, không giúp phân biệt mục.
_TU_BO = set("""ho so tai lieu ve cac va cua cho trong theo tu den nam thang ngay so khac nhung lien quan
duoc viec cong tac nhan quan ly thuc hien bao cao""".split())


def ten_goc(tieu_de):
    """Tên hồ sơ bỏ phần ngày tháng ở cuối ('Chứng từ kế toán ngày 01/02/2010' → 'Chứng từ kế toán')."""
    return _DUOI_NGAY.sub("", (tieu_de or "").strip())


def _tu_khoa(s):
    """Cặp âm tiết liền nhau (tiếng Việt một âm tiết ít nghĩa): 'xác nhận số dư' → {'xac nhan', 'nhan so', 'so du'}."""
    am = [t for t in re.findall(r"[a-z0-9]+", _khong_dau(s)) if t not in _TU_BO]
    return {f"{a} {b}" for a, b in zip(am, am[1:])}


@lru_cache(maxsize=1)
def bang_qd1876():
    """{mã mục: {ten, loai, so_nam, hien_thi}} từ bản chép QĐ 1876 trong kho mã (đã đối chiếu khi nhập danh mục)."""
    kq = {}
    with open(TEP_QD, encoding="utf-8-sig") as f:
        for d in csv.DictReader(f):
            loai, so_nam = d["loai_thoi_han"], int(d["so_nam"]) if d["so_nam"] else None
            if loai == "VINH_VIEN":
                hien_thi = "Vĩnh viễn"
            elif loai == "SO_NAM" and so_nam:
                hien_thi = f"{so_nam} năm"
            else:
                continue  # Thời hạn ghi bằng lời (mục 101, 1513): không đề xuất tự động.
            kq[d["ma"]] = {"ten": d["ten"], "loai": loai, "so_nam": so_nam, "hien_thi": hien_thi,
                           "tu_khoa": _tu_khoa(d["ten"])}
    return kq


def _muc(ma, muc_do, ly_do):
    if ma == SO_KHAC_5:
        return {"ma": SO_KHAC_5, "ten_muc": "Sổ khác không nêu rõ trong QĐ 418/QĐ-HĐTV-VP", "loai": "SO_NAM",
                "so_nam": 5, "hien_thi": "5 năm", "muc_do": muc_do, "ly_do": ly_do,
                "can_cu": f"Sổ khác không nêu rõ trong QĐ 418/QĐ-HĐTV-VP: 5 năm, {HUONG_DAN_KTNQ}"}
    if ma == THE:
        kq = _muc("1113", muc_do, ly_do)
        return kq and dict(kq, the=True)
    m = bang_qd1876().get(ma)
    if m is None:
        return None
    ten = m["ten"].rstrip()
    return {"ma": ma, "ten_muc": ten, "loai": m["loai"], "so_nam": m["so_nam"], "hien_thi": m["hien_thi"],
            "muc_do": muc_do, "ly_do": ly_do, "can_cu": f"Mục {ma} QĐ {SO_QD} ({ten})"}


def can_de_xuat(hs):
    """Chỉ đề xuất cho hồ sơ chưa có thời hạn (thời hạn ghi bằng lời như 'Đến khi văn bản hết hiệu lực' là đã có)."""
    return hs.thoi_han_loai not in ("SO_NAM", "VINH_VIEN") and (hs.thoi_han_hien_thi or "").strip() in (
        "", "Chưa xác định")


def de_xuat(hs, toi_da=3):
    """Danh sách đề xuất (tốt nhất trước) cho một hồ sơ chưa có thời hạn; rỗng nếu không tìm được."""
    if not can_de_xuat(hs):
        return []
    goc = ten_goc(hs.tieu_de)
    kq = []
    for rx, ds_ma, muc_do, ly_do in _QUY_TAC:
        if rx.search(goc) or rx.search(hs.can_ra_soat or ""):
            kq = [m for m in (_muc(ma, muc_do if i == 0 else CAN_XEM, ly_do) for i, ma in enumerate(ds_ma)) if m]
            break
    if not kq:
        tk = _tu_khoa(goc)
        diem = []
        for ma, m in bang_qd1876().items():
            chung = tk & m["tu_khoa"]
            if len(chung) >= 2 and len(chung) / max(len(tk), 1) >= 0.4:
                diem.append((len(chung) / len(tk | m["tu_khoa"]), len(chung), ma))
        for _, _, ma in sorted(diem, reverse=True)[:2]:
            kq.append(_muc(ma, CAN_XEM, "Tên hồ sơ gần giống tên mục này; chưa chắc, cần xem kỹ"))
    kq = [x for x in (_the(hs, m) if m["ma"] == "1113" and m.get("the") else m for m in kq) if x]
    return kq[:toi_da]


def the_so_nam(hs, nam_cham_dut):
    """Số năm lưu (tính từ năm kết thúc hồ sơ) cho hồ sơ phát hành thẻ, từ năm thẻ chấm dứt sử dụng."""
    return 5 + (nam_cham_dut - hs.nam_ket_thuc)


def can_cu_the(hs, nam_cham_dut):
    return (f"Mục 1113 QĐ {SO_QD} (Hồ sơ khách hàng phát hành thẻ: 5 năm kể từ năm chấm dứt sử dụng thẻ); "
            f"thẻ chấm dứt sử dụng năm {nam_cham_dut}, hồ sơ kết thúc năm {hs.nam_ket_thuc} "
            f"nên lưu {the_so_nam(hs, nam_cham_dut)} năm")


def _the(hs, m):
    """Đề xuất cho hồ sơ phát hành thẻ: hỏi năm chấm dứt sử dụng thẻ, mặc định năm kết thúc + 5."""
    if not hs.nam_ket_thuc:
        return dict(m, the=False, muc_do=CAN_XEM)  # không rõ năm kết thúc: chỉ đề xuất 5 năm của mục 1113, người dùng xem lại
    nam = hs.nam_ket_thuc + THE_DUNG_THEM
    so_nam = the_so_nam(hs, nam)
    return dict(m, ma=THE, so_nam=so_nam, hien_thi=f"{so_nam} năm", can_cu=can_cu_the(hs, nam), the=True,
                nam_mac_dinh=nam, nam_ket_thuc=hs.nam_ket_thuc)
