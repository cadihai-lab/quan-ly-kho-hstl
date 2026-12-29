// Màn hình kiểm kê trên điện thoại. Mọi thao tác ghi vào máy trước, rồi gửi lên máy chủ khi có mạng.
(function () {
  "use strict";
  var KK = window.KK, $ = function (id) { return document.getElementById(id); };
  var S = { phien: null, goi: null, seq: 0, sk: new Map(), cho: new Map(), kq: new Map() };
  var hopTheoId = new Map(), hopTheoMa = new Map(), hoSoTheoMa = new Map();
  var dangO = null, loc = "chua", lech = 0, luuDuoc = true, trangThaiGui = "", hetHan = 0, henGui = null, dangGui = false, khoaMoi = "";
  var camera = $("cam").querySelector("video");

  // ---------- Tiện ích
  function el(the, thuoc, ...con) {
    var e = document.createElement(the);
    Object.entries(thuoc || {}).forEach(function (x) {
      if (x[0] === "class") e.className = x[1];
      else if (x[0].slice(0, 2) === "on") e.addEventListener(x[0].slice(2), x[1]);
      else if (x[1] === true) e.setAttribute(x[0], "");
      else if (x[1] !== false && x[1] != null) e.setAttribute(x[0], x[1]);
    });
    con.flat().forEach(function (c) { if (c != null && c !== "") e.append(c); }); // chữ luôn là chữ, không diễn giải HTML
    return e;
  }
  function uuid() {
    if (crypto.randomUUID) return crypto.randomUUID();
    var b = crypto.getRandomValues(new Uint8Array(16)); b[6] = b[6] & 15 | 64; b[8] = b[8] & 63 | 128;
    var h = Array.from(b, function (x) { return x.toString(16).padStart(2, "0"); }).join("");
    return [h.slice(0, 8), h.slice(8, 12), h.slice(12, 16), h.slice(16, 20), h.slice(20)].join("-");
  }
  function khongDau(s) { return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D").toLowerCase(); }
  function bao(chu, loai) {
    var b = $("bao"); b.textContent = chu; b.className = loai || ""; b.classList.remove("nhay"); void b.offsetWidth; b.classList.add("nhay");
    $("cam").dataset.kq = loai || "";
  }
  function luu(viec) {
    return viec.catch(function () {
      if (luuDuoc) { luuDuoc = false; bao("Trình duyệt này không lưu được dữ liệu trên máy (có thể đang ở chế độ ẩn danh). Đừng tắt trang khi chưa gửi hết.", "loi"); }
    });
  }
  // Hộp hỏi. nut: [[chữ, giá trị, lớp]]. Trả về {gia, form} hoặc null nếu bấm ra ngoài/quay lại.
  function hoi(tieuDe, than, nut, kiemTra) {
    return new Promise(function (ok) {
      var d = $("hoi"), f = d.querySelector("form"), ra = null;
      var tb = el("p", { class: "tb loi", role: "alert", hidden: true });
      f.replaceChildren(el("h2", {}, tieuDe), ...[].concat(than || []), tb, ...nut.map(function (n) {
        return el("button", { type: "button", class: "nut " + (n[2] || ""), onclick: function () {
          var loi = kiemTra && n[1] !== null ? kiemTra(f, n[1]) : "";
          if (loi) { tb.textContent = loi; tb.hidden = false; return; }
          ra = n[1] === null ? null : { gia: n[1], form: f }; d.close();
        } }, n[0]);
      }));
      f.onsubmit = function (e) { e.preventDefault(); var c = f.querySelector(".chinh"); if (c) c.click(); };
      d.onclose = function () { ok(ra); };
      d.showModal();
    });
  }

  // ---------- Dữ liệu
  function napGoi() {
    hopTheoId.clear(); hopTheoMa.clear(); hoSoTheoMa.clear();
    S.goi.hop.forEach(function (h) {
      hopTheoId.set(h.id, h); hopTheoMa.set(h.ma.toUpperCase(), h);
      h.tim = khongDau(h.ma + " " + h.vi_tri + " " + h.ho_so.map(function (x) { return x.ma + " " + x.tieu_de; }).join(" "));
      h.ho_so.forEach(function (x) {
        x.hop = h;
        if (x.ma) { var k = x.ma.toUpperCase(); hoSoTheoMa.set(k, (hoSoTheoMa.get(k) || []).concat(x)); }
      });
    });
  }
  function tinhLai() { S.kq = KK.gop([...S.sk.values(), ...S.cho.values()]); }
  function kqHoSo(x) { var e = S.kq.get("HS:" + x.id); return e ? e.d : { kq: "", ghi_chu: "" }; }
  function kqHop(h) { var e = S.kq.get("HOP:" + h.id); return e ? e.d : { xong: false, khong_tim_thay: false, sai_vi_tri: "", tinh_trang: "" }; }
  function thuaCua(h) { return [...S.kq.values()].filter(function (e) { return e.loai === "THUA" && e.d.hop === h.id; }).sort(function (a, b) { return a.luc - b.luc; }); }
  function tomTat(h) {
    var d = kqHop(h), da = 0, cuoi = S.kq.get("HOP:" + h.id);
    h.ho_so.forEach(function (x) {
      var e = S.kq.get("HS:" + x.id);
      if (e && e.d.kq) { da++; if (!cuoi || e.luc > cuoi.luc) cuoi = e; }
    });
    return { da: da, tong: h.ho_so.length, xong: d.xong && (d.khong_tim_thay || da === h.ho_so.length), khongThay: d.khong_tim_thay, nguoi: cuoi ? cuoi.nguoi : "" };
  }
  function ghi(ds) {
    var gio = Date.now() + lech;
    ds = ds.map(function (x, i) { return { id: uuid(), luc: gio + i, loai: x[0], khoa: String(x[1]), d: x[2], nguoi: S.phien.ten }; });
    ds.forEach(function (e) { S.cho.set(e.id, e); });
    tinhLai(); ve();
    return luu(KK.kho.themCho(ds)).then(function () { henDongBo(250); });
  }

  // ---------- Gửi, nhận
  function goiApi(duong, d, cho) {
    var c = new AbortController(), t = setTimeout(function () { c.abort(); }, cho);
    var o = { signal: c.signal, headers: { "X-The": S.phien ? S.phien.the : "" }, cache: "no-store" };
    if (d) { o.method = "POST"; o.body = JSON.stringify(d); o.headers["Content-Type"] = "application/json"; }
    return fetch(duong, o).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok) { var e = new Error(j.loi || "Máy chủ báo lỗi " + r.status); e.ma = r.status; throw e; } return j; });
    }).finally(function () { clearTimeout(t); });
  }
  function henDongBo(ms) { clearTimeout(henGui); henGui = setTimeout(dongBo, ms); }
  function dongBo() {
    if (!S.phien || dangGui || hetHan) return;
    if (document.hidden && !S.cho.size) return; // hiện lại trang thì đồng bộ ngay
    dangGui = true;
    var phien = S.phien, lo = [...S.cho.values()].slice(0, 400);
    goiApi("/api/dong-bo/", { tu: S.seq, su_kien: lo.map(function (e) { return { id: e.id, luc: e.luc, loai: e.loai, khoa: e.khoa, d: e.d }; }) }, 25000).then(function (r) {
      if (S.phien !== phien) return;
      lech = r.gio - Date.now();
      var bo = lo.map(function (e) { return e.id; }), tuChoi = new Set(r.tu_choi);
      // Thao tác vừa gửi chuyển sang ngăn "đã nhận"; bản máy chủ trả về (nếu có) thay bản trên máy.
      var nhan = new Map(lo.filter(function (e) { return !tuChoi.has(e.id) && !S.sk.has(e.id); }).map(function (e) { return [e.id, e]; }));
      r.su_kien.forEach(function (e) { nhan.set(e.id, e); });
      return luu(KK.kho.nhan([...nhan.values()], bo, r.seq)).then(function () {
        if (S.phien !== phien) return;
        nhan.forEach(function (e, id) { S.sk.set(id, e); });
        bo.forEach(function (id) { S.cho.delete(id); });
        S.seq = r.seq; trangThaiGui = "";
        if (nhan.size || tuChoi.size) { tinhLai(); ve(); } else veGui();
        if (tuChoi.size) bao(tuChoi.size + " thao tác không ghi được trên máy chủ. Xem lại hồ sơ vừa kiểm.", "loi");
        henDongBo(r.con || S.cho.size ? 50 : 4000);
      });
    }).catch(function (e) {
      if (S.phien !== phien) return;
      if (e.ma === 410 || e.ma === 401) return dotDong(e.ma, e.message);
      trangThaiGui = e.ma ? "loi" : "mat"; veGui(); henDongBo(e.ma ? 15000 : 5000);
    }).finally(function () { dangGui = false; });
  }
  function dotDong(ma, tb) {
    hetHan = ma;
    if (!S.cho.size && ma === 410) return roi(tb + " Dữ liệu trên máy này đã xóa.");
    tatCamera(); if ($("hoi").open) $("hoi").close();
    var n = S.cho.size;
    if (ma === 401) return moVao("Phiên đã hết hạn. Vào lại bằng mã đợt, kết quả trên máy vẫn còn.");
    hoi("Đợt đã đóng", [el("p", {}, "Máy này còn " + n + " thao tác chưa gửi. Báo người quản lý mở lại đợt, rồi bấm Thử gửi lại.")],
      [["Thử gửi lại", "lai", "chinh"], ["Bỏ kết quả chưa gửi", "bo", "nguy"]]).then(function (r) {
      if (r && r.gia === "bo") return hoi("Bỏ " + n + " thao tác chưa gửi?", [el("p", {}, "Không lấy lại được.")], [["Bỏ và rời đợt", 1, "nguy"], ["Giữ lại", null]]).then(function (x) {
        if (x) roi("Đã rời đợt."); else dotDong(ma, tb);
      });
      hetHan = 0; henDongBo(0);
    });
  }
  function roi(tb) {
    tatCamera(); if ($("hoi").open) $("hoi").close();
    clearTimeout(henGui); S = { phien: null, goi: null, seq: 0, sk: new Map(), cho: new Map(), kq: new Map() };
    dangO = null; hetHan = 0; hopTheoId.clear(); hopTheoMa.clear(); hoSoTheoMa.clear();
    ["ds-hop", "ds-ho-so", "ds-thua"].forEach(function (i) { $(i).replaceChildren(); });
    return luu(KK.kho.xoa()).then(function () { moVao(tb); });
  }

  // ---------- Vào đợt
  function moVao(tb) {
    $("lam").hidden = true; $("vao").hidden = false;
    $("vao-tb").hidden = !tb; $("vao-tb").textContent = tb || "";
    if (S.phien) { $("vao-ma").value = S.phien.ma; $("vao-ten").value = S.phien.ten; }
  }
  function moLam() { $("vao").hidden = true; $("lam").hidden = false; $("ten-dot").textContent = S.goi.dot.ten; $("vao-tb").hidden = true; ve(); henDongBo(0); }
  $("vao").querySelector("form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    var nut = this.querySelector("button"), ma = $("vao-ma").value.replace(/\s/g, "").toUpperCase(), ten = $("vao-ten").value.trim(), cu = S.phien;
    var viec = Promise.resolve();
    if (cu && cu.ma !== ma && S.cho.size) viec = hoi("Bỏ kết quả của đợt cũ?", [el("p", {}, "Máy còn " + S.cho.size + " thao tác của đợt " + cu.ma + " chưa gửi.")], [["Bỏ và vào đợt mới", 1, "nguy"], ["Quay lại", null]]).then(function (r) { if (!r) throw null; });
    nut.disabled = true; nut.textContent = "Đang tải dữ liệu…";
    viec.then(function () { return goiApi("/api/vao/", { ma: ma, ten: ten }, 90000); }).then(function (r) {
      var phien = { ma: ma, ten: r.ten, the: r.the };
      if (cu && cu.ma === ma) { S.phien = phien; hetHan = 0; return luu(KK.kho.doiThe(phien)); }
      S.phien = phien;
      return goiApi("/api/goi/", null, 90000).then(function (g) {
        return luu(KK.kho.moDot(phien, g)).then(function () {
          S = { phien: phien, goi: g, seq: 0, sk: new Map(), cho: new Map(), kq: new Map() }; hetHan = 0; dangO = null; napGoi();
          if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(function () {});
        });
      }).catch(function (e) { S.phien = cu; throw e; });
    }).then(moLam).catch(function (e) {
      if (e) { $("vao-tb").textContent = e.ma ? e.message : "Không nối được máy chủ. Kiểm tra mạng rồi bấm lại; lần đầu trong ngày máy chủ có thể cần khoảng 1 phút để khởi động."; $("vao-tb").hidden = false; }
    }).finally(function () { nut.disabled = false; nut.textContent = "Vào đợt kiểm kê"; });
  });

  // ---------- Vẽ
  function veGui() {
    var n = S.cho.size, g = $("gui");
    g.textContent = n ? n + " chưa gửi" : trangThaiGui === "mat" ? "Mất mạng" : trangThaiGui === "loi" ? "Máy chủ lỗi" : "Đã gửi hết";
    g.dataset.tt = n || trangThaiGui ? "cho" : "xong";
  }
  function ve() {
    if (!S.goi || $("lam").hidden) return;
    veGui();
    $("ds").hidden = !!dangO; $("hop").hidden = !dangO; $("nut-ve").hidden = $("nut-khac").hidden = $("nut-xong").hidden = !dangO;
    $("ten-dot").hidden = !!dangO;
    if (dangO) veHop(); else veDs();
  }
  function veDs() {
    var tu = khongDau($("tim").value.trim()), xong = 0;
    var ds = S.goi.hop.map(function (h) { var t = tomTat(h); if (t.xong) xong++; return [h, t]; });
    $("td-so").textContent = "Đã xong " + xong + "/" + ds.length + " hộp, tầng kệ"; $("td").max = ds.length; $("td").value = xong;
    ds = ds.filter(function (x) { return (tu ? x[0].tim.includes(tu) : loc === "het" || !x[1].xong); });
    $("ds-hop").replaceChildren(...ds.map(function (x) {
      var h = x[0], t = x[1];
      return el("button", { class: "hop-dong", "data-xong": t.xong ? 1 : 0, onclick: function () { moHop(h); } },
        el("span", { class: "hop-ten" }, el("b", {}, h.ma), el("small", {}, h.vi_tri.split(" · ").slice(1).join(" · ")), t.nguoi ? el("small", { class: "nguoi" }, t.nguoi) : null),
        el("span", { class: "hop-so" }, t.xong && t.khongThay ? "Không thấy" : t.da + "/" + t.tong));
    }));
    if (!ds.length) $("ds-hop").append(el("p", { class: "phu" }, tu ? "Không có hộp, tầng kệ hay hồ sơ nào khớp." : "Đã kiểm xong tất cả. Báo người quản lý đợt tải kết quả."));
  }
  function veHop() {
    var h = dangO, d = kqHop(h), t = tomTat(h);
    $("hop-ma").textContent = h.ma; $("hop-vt").textContent = h.vi_tri + (h.de_roi ? " (hồ sơ để rời)" : "");
    $("hop-dem").textContent = [t.xong ? "Đã xong" : "Đã kiểm", t.da + "/" + t.tong + " hồ sơ"].join(" ") + (d.sai_vi_tri ? ". Thực tế ở: " + d.sai_vi_tri : "") + (d.tinh_trang ? ". " + d.tinh_trang : "");
    $("nut-xong").textContent = t.xong ? "Đã xong" : "Xong"; $("nut-xong").setAttribute("aria-label", h.de_roi ? "Xong tầng này" : "Xong hộp này");
    $("ds-ho-so").replaceChildren(...h.ho_so.map(function (x) {
      var k = kqHoSo(x);
      return el("article", { class: "ho-so", "data-id": x.id, "data-kq": k.kq, "data-moi": khoaMoi === "HS:" + x.id },
        el("p", { class: "ma" }, x.ma || "Không có mã", x.dang_muon ? el("span", { class: "nhan" }, "đang cho mượn") : null), el("p", {}, x.tieu_de),
        el("p", { class: "phu" }, [x.so ? "Hồ sơ số " + x.so : "", x.don_vi, x.thoi_gian, x.so_to ? x.so_to + " tờ" : "", x.thoi_han].filter(Boolean).join(", ")),
        k.ghi_chu ? el("p", { class: "ghi-chu" }, k.ghi_chu) : null,
        el("div", { class: "chon", role: "group", "aria-label": "Kết quả " + (x.ma || x.tieu_de) }, [["CO", "Có"], ["HU_HONG", "Hư hỏng"], ["THIEU", "Thiếu"]].map(function (n) {
          return el("button", { "data-kq": n[0], "aria-pressed": String(k.kq === n[0]), onclick: function () { chon(x, n[0]); } }, n[1]);
        })));
    }));
    $("ds-thua").replaceChildren(...thuaCua(h).map(function (e) {
      return el("article", { class: "thua-dong" }, el("p", { class: "ma" }, "Thừa: " + (e.d.ma || "không có mã")), el("p", {}, [e.d.mo_ta, e.d.ghi_chu].filter(Boolean).join(". ")),
        el("button", { class: "nut", onclick: function () { ghi([["XOA_THUA", e.khoa, {}]]); bao("Đã bỏ hồ sơ thừa " + (e.d.ma || ""), ""); } }, "Bỏ dòng này"));
    }));
  }
  function moHop(h) { dangO = h; khoaMoi = ""; $("go").value = ""; ve(); window.scrollTo(0, 0); }
  function veDanhSach() { dangO = null; $("tim").value = ""; ve(); window.scrollTo(0, 0); }

  // ---------- Kiểm
  function chon(x, kq) {
    var k = kqHoSo(x);
    if (kq === "HU_HONG") {
      return hoi("Hồ sơ hư hỏng", [el("p", {}, (x.ma ? x.ma + ": " : "") + x.tieu_de), el("label", { for: "h-gc" }, "Tình trạng"), el("textarea", { id: "h-gc", name: "ghi_chu", rows: 3, maxlength: 500, placeholder: "Ví dụ: ẩm mốc, rách bìa, mất trang" }, k.ghi_chu)],
        [["Ghi hư hỏng", 1, "chinh"], ["Quay lại", null]], function (f) { return f.elements.ghi_chu.value.trim() ? "" : "Ghi tình trạng hư hỏng."; }).then(function (r) {
        if (r) ghi([["HS", x.id, { kq: kq, ghi_chu: r.form.elements.ghi_chu.value.trim() }]]);
      });
    }
    ghi([["HS", x.id, { kq: k.kq === kq ? "" : kq, ghi_chu: "" }]]); // bấm lại nút đang chọn là bỏ chọn
  }
  function xong(h, d) {
    var t = tomTat(h), con = h.ho_so.filter(function (x) { return !kqHoSo(x).kq; });
    d = Object.assign({}, kqHop(h), d, { xong: true });
    function ket(them) {
      ghi(them.concat([["HOP", h.id, d]])); KK.quet.bao(true); veDanhSach(); bao("Đã xong " + h.ma, "tot");
    }
    if (d.khong_tim_thay || !con.length) return ket([]);
    var muon = con.filter(function (x) { return x.dang_muon; }).length;
    hoi("Còn " + con.length + " hồ sơ chưa kiểm", [el("p", {}, "Đã kiểm " + t.da + "/" + t.tong + "." + (muon ? " Trong số còn lại có " + muon + " hồ sơ đang cho mượn." : ""))],
      [["Ghi " + con.length + " hồ sơ là Thiếu", "THIEU"], ["Ghi " + con.length + " hồ sơ là Có", "CO"], ["Kiểm tiếp", null, "chinh"]]).then(function (r) {
      // Tính lại: trong lúc hỏi, máy khác có thể đã kiểm thêm.
      if (r) ket(h.ho_so.filter(function (x) { return !kqHoSo(x).kq; }).map(function (x) { return ["HS", x.id, { kq: r.gia, ghi_chu: "" }]; }));
    });
  }
  function hoiThua(h, ma, xNoiKhac) {
    var than = [];
    if (xNoiKhac) than.push(el("p", {}, xNoiKhac.tieu_de));
    than.push(el("label", { for: "h-ma" }, "Mã hồ sơ (nếu có)"), el("input", { id: "h-ma", name: "ma", value: ma, maxlength: 60, autocomplete: "off" }),
      el("label", { for: "h-mt" }, "Mô tả"), el("input", { id: "h-mt", name: "mo_ta", maxlength: 400, placeholder: "Tiêu đề, năm ghi trên bìa" }));
    return hoi("Ghi hồ sơ thừa ở " + h.ma, than, [["Ghi thừa", 1, "chinh"], ["Quay lại", null]], function (f) {
      return f.elements.ma.value.trim() || f.elements.mo_ta.value.trim() ? "" : "Ghi mã hoặc mô tả hồ sơ.";
    }).then(function (r) { if (r) { ghiThua(h, r.form.elements.ma.value.trim(), r.form.elements.mo_ta.value.trim()); } });
  }
  function ghiThua(h, ma, moTa) { ghi([["THUA", uuid(), { hop: h.id, ma: ma, mo_ta: moTa, ghi_chu: "" }]]); bao("Đã ghi thừa " + (ma || moTa) + " ở " + h.ma, "canh"); }

  // Một mã vừa quét hoặc gõ. Trả về true nếu nhận ra.
  function xuLyMa(ma) {
    ma = (ma || "").trim(); if (!ma || $("hoi").open) return true;
    var k = ma.toUpperCase(), h = hopTheoMa.get(k), ds = hoSoTheoMa.get(k) || [];
    if (h) { moHop(h); KK.quet.bao(true); bao("Đang kiểm " + h.ma, "tot"); return true; }
    var trong = S.goi.hop.filter(function (x) { return x.vi_tri.toUpperCase().startsWith(k + " ·"); });
    if (trong.length && !ds.length) { // mã tầng kệ có các hộp: lọc ra cho người kiểm chọn
      veDanhSach(); $("tim").value = ma; ve(); KK.quet.bao(true); bao("Tầng này có " + trong.length + " hộp, cặp. Quét nhãn hộp hoặc chọn trong danh sách.", ""); return true;
    }
    if (ds.length) {
      var o = dangO || ds[0].hop, x = ds.find(function (y) { return y.hop === o; });
      if (x) {
        if (!dangO) moHop(o);
        var c = kqHoSo(x).kq; khoaMoi = "HS:" + x.id;
        if (c === "HU_HONG" || c === "CO") { ve(); KK.quet.bao(true); bao(x.ma + (c === "CO" ? " đã ghi có rồi" : " đã ghi hư hỏng, giữ nguyên"), "tot"); }
        else { ghi([["HS", x.id, { kq: "CO", ghi_chu: "" }]]); KK.quet.bao(true); bao("Có " + x.ma, "tot"); }
        var dong = $("ds-ho-so").querySelector('[data-id="' + x.id + '"]'); if (dong) dong.scrollIntoView({ block: "center" });
        return true;
      }
      if (thuaCua(o).some(function (e) { return e.d.ma.toUpperCase() === k; })) { KK.quet.bao(true); bao(ma + " đã ghi thừa ở đây rồi", "canh"); return true; }
      KK.quet.bao(false); bao(ds[0].ma + " không thuộc " + o.ma, "canh");
      var kia = ds[0].hop;
      hoi("Hồ sơ của chỗ khác", [el("p", {}, el("b", {}, ds[0].ma), ": " + ds[0].tieu_de), el("p", {}, "Dữ liệu kho ghi ở " + kia.ma + ", anh/chị đang kiểm " + o.ma + ".")],
        [["Ghi thừa ở đây", "thua", "chinh"], ["Chuyển sang kiểm " + kia.ma, "sang"], ["Bỏ qua", null]]).then(function (r) {
        if (!r) return;
        if (r.gia === "thua") ghiThua(o, ds[0].ma, ""); else { moHop(kia); xuLyMa(ds[0].ma); }
      });
      return true;
    }
    if (dangO) { KK.quet.bao(false); bao(ma + " không có trong dữ liệu kho", "canh"); hoiThua(dangO, ma.slice(0, 60)); return true; }
    return false;
  }
  document.querySelectorAll("[data-go-ma]").forEach(function (o) {
    o.addEventListener("keydown", function (e) { // cũng nhận máy quét cầm tay: gõ mã rồi Enter
      if (e.key !== "Enter") return;
      e.preventDefault(); var ma = o.value;
      if (xuLyMa(ma)) { if (o.id === "go" || dangO) o.value = ""; } else o.blur();
    });
  });
  $("tim").addEventListener("input", veDs);
  document.querySelectorAll("[data-loc]").forEach(function (b) {
    b.addEventListener("click", function () { loc = b.dataset.loc; document.querySelectorAll("[data-loc]").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); }); ve(); });
  });
  $("nut-ve").addEventListener("click", veDanhSach);
  $("nut-xong").addEventListener("click", function () { xong(dangO, {}); });
  $("gui").addEventListener("click", function () { henDongBo(0); });
  $("nut-khac").addEventListener("click", function () {
    var h = dangO, d = kqHop(h), roi = h.de_roi;
    hoi("Ghi khác cho " + h.ma, [
      el("label", { class: "tich" }, el("input", { type: "checkbox", name: "khong_tim_thay", checked: d.khong_tim_thay }), roi ? " Không thấy hồ sơ nào trên tầng (mọi hồ sơ là thiếu)" : " Không tìm thấy hộp (mọi hồ sơ là thiếu)"),
      el("label", { for: "h-svt" }, roi ? "Thực tế hồ sơ nằm ở (nếu khác)" : "Thực tế hộp nằm ở (nếu khác)"), el("input", { id: "h-svt", name: "sai_vi_tri", value: d.sai_vi_tri, maxlength: 255, autocomplete: "off" }),
      el("label", { for: "h-tt" }, roi ? "Tình trạng chung" : "Tình trạng hộp, nhãn"), el("input", { id: "h-tt", name: "tinh_trang", value: d.tinh_trang, maxlength: 500, autocomplete: "off" })],
      [["Lưu", "luu", "chinh"], ["Ghi hồ sơ thừa không có mã", "thua"], ["Quay lại", null]]).then(function (r) {
      if (!r) return;
      if (r.gia === "thua") return hoiThua(h, "");
      var f = r.form.elements, m = { khong_tim_thay: f.khong_tim_thay.checked, sai_vi_tri: f.sai_vi_tri.value.trim(), tinh_trang: f.tinh_trang.value.trim() };
      if (m.khong_tim_thay) return xong(h, m);
      ghi([["HOP", h.id, Object.assign({}, d, m, { xong: d.xong && !d.khong_tim_thay })]]); bao("Đã lưu", "tot");
    });
  });
  $("thoat").addEventListener("click", function () {
    var n = S.cho.size;
    hoi("Rời đợt kiểm kê?", [el("p", {}, n ? "Còn " + n + " thao tác CHƯA GỬI, rời đợt là mất. Đợi có mạng cho gửi hết rồi hãy rời." : "Mọi kết quả đã gửi. Dữ liệu đợt này trên máy sẽ được xóa.")],
      [[n ? "Bỏ kết quả và rời" : "Rời và xóa dữ liệu trên máy", 1, "nguy"], ["Ở lại", null, "chinh"]]).then(function (r) { if (r) roi("Đã rời đợt, dữ liệu trên máy đã xóa."); });
  });

  // ---------- Camera
  function tatCamera() { KK.quet.tat(camera); $("cam").hidden = true; $("den").hidden = true; nhanQuet(false); }
  function nhanQuet(mo) { var b = document.querySelector("[data-quet]"); b.textContent = mo ? "Tắt quét" : "Quét mã"; b.setAttribute("aria-pressed", String(mo)); }
  document.querySelector("[data-quet]").addEventListener("click", function () {
    if (!$("cam").hidden) return tatCamera();
    $("cam").hidden = false; nhanQuet(true); bao("Đưa mã QR vào giữa khung", "");
    KK.quet.mo(camera, document.body.dataset.jsqr, function (ma) {
      if (!xuLyMa(ma)) { KK.quet.bao(false); bao(ma.slice(0, 60) + " không có trong dữ liệu kho. Quét nhãn hộp, tầng kệ trước rồi quét lại để ghi thừa.", "canh"); }
    }).then(function () { $("den").hidden = !KK.quet.coDen(); $("den").textContent = "Bật đèn"; }).catch(function (e) { tatCamera(); bao(e.message, "loi"); });
  });
  $("den").addEventListener("click", function () {
    var bat = $("den").textContent === "Bật đèn";
    KK.quet.den(bat).then(function () { $("den").textContent = bat ? "Tắt đèn" : "Bật đèn"; }).catch(function () { $("den").hidden = true; });
  });
  document.addEventListener("visibilitychange", function () { if (document.hidden) { if (!$("cam").hidden) tatCamera(); } else henDongBo(0); });
  window.addEventListener("online", function () { henDongBo(0); });

  // ---------- Bắt đầu
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(function () {});
  var maMoi = (/^#ma=([A-Za-z0-9]{1,20})$/.exec(location.hash) || [])[1];
  if (location.hash) history.replaceState(null, "", location.pathname);
  KK.kho.doc().catch(function () { luuDuoc = false; return {}; }).then(function (d) {
    if (d.phien && d.goi) {
      S.phien = d.phien; S.goi = d.goi; S.seq = d.seq;
      d.sk.forEach(function (e) { S.sk.set(e.id, e); }); d.cho.forEach(function (e) { S.cho.set(e.id, e); });
      napGoi(); tinhLai();
      if (!maMoi || maMoi.toUpperCase() === S.phien.ma) return moLam();
    }
    moVao(""); if (maMoi) { $("vao-ma").value = maMoi.toUpperCase(); $("vao-ten").focus(); }
  });
})();
