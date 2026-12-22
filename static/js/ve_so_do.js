// Trang tự vẽ sơ đồ mặt bằng kho. Đọc và ghi đúng cấu trúc JSON mà so_do.js dùng để hiện (khung, net, chu, o, o_trong).
// Khi sửa, mỗi tầng nhà là một bản riêng với tọa độ bắt đầu từ (0, 0); lúc lưu mới xếp chồng lại theo chiều dọc,
// mỗi tầng mở đầu bằng nhãn chữ đậm "Tầng ..." (cách so_do.js nhận ra tầng nhà).
// Chỉ dùng createElement/textContent, không chèn HTML.
(function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg", LUOI = 10, HIT = 6;
  var kich_ban = document.currentScript;
  var D = JSON.parse(document.getElementById("vsd-du-lieu").textContent);
  var KHOA_NHAP = "kho-hstl-ve:" + kich_ban.dataset.nguoi + ":" + kich_ban.dataset.kho;
  var g = function (id) { return document.getElementById(id); };
  var svg = g("vsd-ban"), khung = g("vsd-khung"), hop_tt = g("vsd-tt"), hop_cv = g("vsd-chua-ve"), hoi = g("vsd-hoi");
  var KE = {}, DAY = {}, PHONG = {};
  D.phong.forEach(function (p) { PHONG[p.ma] = p; });
  D.ke.forEach(function (k) { KE[k.ma] = k; });
  D.day.forEach(function (d) { DAY[d.ma] = d; });

  // ---------- Hình học của nét vẽ ----------
  function doc_net(d) {
    // "M20 30 l10 5 H9 ..." -> [["M",20,30],["L",30,35],...], mọi lệnh đổi về tọa độ tuyệt đối
    var kq = [], x = 0, y = 0, dx = 0, dy = 0, so = {M: 2, L: 2, H: 1, V: 1, A: 7, Z: 0};
    (d.match(/[MLHVAZ][^MLHVAZ]*/gi) || []).forEach(function (doan) {
      var c = doan[0], C = c.toUpperCase(), td = c !== C;
      var v = (doan.slice(1).match(/-?(?:\d+\.?\d*|\.\d+)/g) || []).map(Number);
      if (C === "Z") { kq.push(["Z"]); x = dx; y = dy; return; }
      for (var i = 0; i + so[C] <= v.length; i += so[C]) {
        var a = v.slice(i, i + so[C]);
        if (C === "H") { x = a[0] + (td ? x : 0); kq.push(["L", x, y]); }
        else if (C === "V") { y = a[0] + (td ? y : 0); kq.push(["L", x, y]); }
        else {
          var n = a.length;
          x = a[n - 2] + (td ? x : 0); y = a[n - 1] + (td ? y : 0);
          if (C === "A") kq.push(["A", a[0], a[1], a[2], a[3], a[4], x, y]);
          else {
            kq.push([C === "M" && i === 0 ? "M" : "L", x, y]);
            if (C === "M" && i === 0) { dx = x; dy = y; }
          }
        }
      }
    });
    return kq;
  }
  function r1(v) { return Math.round(v * 10) / 10; }
  function ghi_net(p, ox, oy) {
    return p.map(function (s) {
      if (s[0] === "Z") return "Z";
      var n = s.length;
      return s[0] + s.slice(1, n - 2).map(r1).concat([r1(s[n - 2] + (ox || 0)), r1(s[n - 1] + (oy || 0))]).join(" ");
    }).join(" ");
  }
  function doi_diem(p, f) {
    p.forEach(function (s) {
      if (s[0] === "Z") return;
      var n = s.length, q = f(s[n - 2], s[n - 1]);
      s[n - 2] = q[0]; s[n - 1] = q[1];
    });
  }
  function bao(it) {
    if (it.k === "net") {
      var x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
      it.p.forEach(function (s) {
        if (s[0] === "Z") return;
        var a = s[s.length - 2], b = s[s.length - 1];
        x1 = Math.min(x1, a); x2 = Math.max(x2, a); y1 = Math.min(y1, b); y2 = Math.max(y2, b);
      });
      return {x: x1, y: y1, w: x2 - x1, h: y2 - y1};
    }
    if (it.k === "chu") {
      var r = Math.max(10, it.noi_dung.length * it.co * (it.dam ? 0.58 : 0.52));
      return {x: it.x - (it.giua ? r / 2 : 0), y: it.y - it.co * 0.82, w: r, h: it.co * 1.05};
    }
    return {x: it.x, y: it.y, w: it.w, h: it.h};
  }
  function bao_nhom(ds) {
    var b = ds.map(bao), x = Math.min.apply(null, b.map(function (o) { return o.x; })), y = Math.min.apply(null, b.map(function (o) { return o.y; }));
    return {x: x, y: y, w: Math.max.apply(null, b.map(function (o) { return o.x + o.w; })) - x,
            h: Math.max.apply(null, b.map(function (o) { return o.y + o.h; })) - y};
  }
  function doi_cho(it, dx, dy) {
    if (it.k === "net") doi_diem(it.p, function (x, y) { return [x + dx, y + dy]; });
    else { it.x += dx; it.y += dy; }
  }
  function xoay(it, cx, cy) {  // xoay 90 độ theo chiều kim đồng hồ quanh (cx, cy)
    var q = function (x, y) { return [cx - (y - cy), cy + (x - cx)]; };
    if (it.k === "net") {
      doi_diem(it.p, q);
      it.p.forEach(function (s) { if (s[0] === "A") { var t = s[1]; s[1] = s[2]; s[2] = t; } });
    } else if (it.k !== "chu") {
      var m = q(it.x + it.w / 2, it.y + it.h / 2), w = it.w;
      it.w = it.h; it.h = w; it.x = m[0] - it.w / 2; it.y = m[1] - it.h / 2;
    }
  }
  function lat(it) {
    var b = bao(it);
    doi_diem(it.p, function (x, y) { return [2 * b.x + b.w - x, y]; });
    it.p.forEach(function (s) { if (s[0] === "A") s[5] = s[5] ? 0 : 1; });
  }
  function dat_co(it, b) {  // đặt lại khung bao (x, y, w, h) của một hình
    if (it.k === "net") {
      var c = bao(it), sx = c.w ? b.w / c.w : 1, sy = c.h ? b.h / c.h : 1;
      doi_diem(it.p, function (x, y) { return [b.x + (x - c.x) * sx, b.y + (y - c.y) * sy]; });
      it.p.forEach(function (s) { if (s[0] === "A") { s[1] *= sx; s[2] *= sy; } });
    } else { it.x = b.x; it.y = b.y; it.w = b.w; it.h = b.h; }
  }

  // ---------- Bản vẽ ----------
  var dem_id = 1, S, tang = 0, chon = [], cc = "chon", sap_dat = null, zoom = 1, lui = [], toi = [], da_doi = false;
  var la_nhan_tang = function (c) { return c.dam && (c.co || 20) >= 20 && /^Tầng\s+\S+/i.test(c.noi_dung || ""); };

  function doc_so_do(d) {
    if (!d) return {w: 1000, day: {}, doi_tang: {}, tang: [{ten: "", h: 600, nhan: null, pt: []}]};
    var kx = d.khung[0], ky = d.khung[1];
    var nh = (d.chu || []).filter(la_nhan_tang).sort(function (a, b) { return a.y - b.y; });
    var ds = nh.map(function (c, i) {
      var dau = i ? c.y - (c.co || 20) - 8 : ky;
      return {ten: c.noi_dung, dau: dau, nhan: {x: c.x - kx, y: c.y - dau, co: c.co || 20, giua: !!c.giua}, pt: []};
    });
    if (!ds.length) ds = [{ten: "", dau: ky, nhan: null, pt: []}];
    ds.forEach(function (t, i) { t.h = (i + 1 < ds.length ? ds[i + 1].dau : ky + d.khung[3]) - t.dau; });
    function vao(y, it) {
      var i = ds.length - 1;
      while (i > 0 && y < ds[i].dau) i--;
      it.id = dem_id++;
      doi_cho(it, -kx, -ds[i].dau);
      ds[i].pt.push(it);
    }
    (d.net || []).forEach(function (n) {
      var p = doc_net(n.d);
      if (p.length) vao(p[0][2], {k: "net", p: p, day: n.day || 2, mo: !!n.mo});
    });
    (d.o_trong || []).forEach(function (o) { vao(o.y, {k: "trong", x: o.x, y: o.y, w: o.w, h: o.h}); });
    (d.o || []).forEach(function (o) { vao(o.y + o.h / 2, {k: "ke", ma: o.ma, nhan: o.nhan || "", x: o.x, y: o.y, w: o.w, h: o.h}); });
    (d.chu || []).forEach(function (c) {
      if (nh.indexOf(c) < 0) vao(c.y - (c.co || 20) / 2, {k: "chu", x: c.x, y: c.y, noi_dung: c.noi_dung, co: c.co || 20, dam: !!c.dam, giua: !!c.giua});
    });
    ds.forEach(function (t) { delete t.dau; });
    return {w: d.khung[2], day: {}, doi_tang: {}, tang: ds};
  }
  function ghi_so_do() {
    var d = {khung: [0, 0, r1(S.w), 0], net: [], chu: [], o: [], o_trong: []}, y0 = 0;
    S.tang.forEach(function (t, i) {
      if (t.nhan) {
        var c = {x: r1(t.nhan.x), y: r1(y0 + (i ? t.nhan.co + 8 : t.nhan.y)), noi_dung: t.ten, co: t.nhan.co, dam: true};
        if (t.nhan.giua) c.giua = true;
        d.chu.push(c);
      }
      t.pt.forEach(function (it) {
        var o = {x: r1(it.x), y: r1(it.y + y0)};
        if (it.k === "net") return d.net.push({d: ghi_net(it.p, 0, y0), day: it.day, mo: it.mo});
        if (it.k === "chu") {
          o.noi_dung = it.noi_dung; o.co = it.co; o.dam = it.dam; o.giua = it.giua;
          if (la_nhan_tang(o)) o.co = 19;  // chữ thường, không phải nhãn mở tầng nhà
          return d.chu.push(o);
        }
        o.w = r1(it.w); o.h = r1(it.h);
        if (it.k === "trong") return d.o_trong.push(o);
        o.ma = it.ma; o.nhan = it.nhan || "";
        d.o.push(o);
      });
      y0 += r1(t.h);
    });
    d.khung[3] = r1(y0);
    return d;
  }
  function moi_ke() {
    var kq = [];
    S.tang.forEach(function (t, i) { t.pt.forEach(function (it) { if (it.k === "ke" && !KE[it.ma]) kq.push({it: it, tang: i}); }); });
    return kq;
  }
  function T() { return S.tang[tang]; }
  function ds_chon() { return T().pt.filter(function (it) { return chon.indexOf(it.id) >= 0; }); }
  function chup() { return JSON.stringify({S: S, tang: tang}); }
  function ghi_nho() {  // gọi trước mỗi thay đổi
    lui.push(chup());
    if (lui.length > 100) lui.shift();
    toi = [];
    da_doi = true;
  }
  function phuc_hoi(tu, sang) {
    if (!tu.length) return;
    sang.push(chup());
    var c = JSON.parse(tu.pop());
    S = c.S; tang = c.tang; chon = []; sap_dat = null; da_doi = true;
    ve_het();
  }
  var hen_luu_nhap = null;
  function luu_nhap() {
    clearTimeout(hen_luu_nhap);
    hen_luu_nhap = setTimeout(function () {
      if (!da_doi) return;
      try {
        localStorage.setItem(KHOA_NHAP, JSON.stringify({luc: Date.now(), phien_ban: D.phien_ban, S: S}));
        g("vsd-trang-thai").textContent = "Chưa lưu lên hệ thống (đã giữ tạm trên máy này)";
      } catch (e) { g("vsd-trang-thai").textContent = "Chưa lưu lên hệ thống"; }
    }, 400);
  }
  // Nới khổ bản vẽ cho đủ chỗ; hình vượt mép trái hoặc mép trên thì đẩy vào trong.
  function vua_kho() {
    var t = T();
    t.pt.forEach(function (it) {
      var b = bao(it);
      if (b.x < 0 || b.y < 0) doi_cho(it, Math.max(0, -b.x), Math.max(0, -b.y));
      b = bao(it);
      S.w = Math.max(S.w, Math.ceil(b.x + b.w + 10));
      t.h = Math.max(t.h, Math.ceil(b.y + b.h + 10));
    });
  }
  function xong() { vua_kho(); ve_het(); luu_nhap(); }

  // ---------- Vẽ lên màn hình ----------
  function tao(ten, tt, cha) {
    var e = document.createElementNS(NS, ten);
    for (var k in tt) e.setAttribute(k, tt[k]);
    (cha || svg).appendChild(e);
    return e;
  }
  function so_ho_so(ma) { return KE[ma] ? KE[ma].ho_so : 0; }
  function ve_hinh(it, cha) {
    if (it.k === "net") return tao("path", {d: ghi_net(it.p), "stroke-width": it.day, "class": it.mo ? "sd-net-mo" : "sd-net"}, cha);
    if (it.k === "trong") return tao("rect", {x: it.x, y: it.y, width: it.w, height: it.h, "class": "sd-o-trong"}, cha);
    if (it.k === "chu") {
      var t = tao("text", {x: it.x, y: it.y, "font-size": it.co, "class": "sd-chu" + (it.dam ? " sd-dam" : ""), "text-anchor": it.giua ? "middle" : "start"}, cha);
      t.textContent = it.noi_dung;
      return t;
    }
    var n = so_ho_so(it.ma), a = tao("g", {"class": "sd-o" + (n ? " sd-muc-2" : "") + (KE[it.ma] ? "" : " vsd-moi")}, cha);
    window.soDoVeKe(a, it, n);
    return a;
  }
  var giong = [], quet = null;
  function ve_ban() {
    var t = T();
    svg.textContent = "";
    svg.setAttribute("viewBox", "0 0 " + S.w + " " + t.h);
    svg.style.width = S.w * zoom + "px";
    svg.style.height = t.h * zoom + "px";
    svg.classList.toggle("ve", cc !== "chon" || !!sap_dat);
    var dn = tao("defs", {}), pt = tao("pattern", {id: "vsd-luoi", width: 50, height: 50, patternUnits: "userSpaceOnUse"}, dn);
    tao("path", {d: "M10 0V50M20 0V50M30 0V50M40 0V50M0 10H50M0 20H50M0 30H50M0 40H50", stroke: "#eceeef", fill: "none", "stroke-width": 1}, pt);
    tao("path", {d: "M50 0H0V50", stroke: "#dcdfe2", fill: "none", "stroke-width": 1.2}, pt);
    tao("rect", {width: S.w, height: t.h, fill: "url(#vsd-luoi)"});
    if (t.nhan) ve_hinh({k: "chu", x: t.nhan.x, y: t.nhan.y, noi_dung: t.ten, co: t.nhan.co, dam: true, giua: t.nhan.giua}, svg);
    var thu_tu = {net: 0, trong: 1, ke: 2, chu: 3};
    t.pt.slice().sort(function (a, b) { return thu_tu[a.k] - thu_tu[b.k]; }).forEach(function (it) {
      var o = tao("g", {"class": "keo", "data-id": it.id}), b = bao(it);
      ve_hinh(it, o);
      if (it.k === "net") tao("path", {d: ghi_net(it.p), "class": "vsd-bat", "stroke-width": Math.max(16, it.day), style: "fill:none;pointer-events:stroke"}, o);
      else tao("rect", {x: b.x, y: b.y, width: b.w, height: b.h, "class": "vsd-bat"}, o);
    });
    var ds = ds_chon(), z = 1 / zoom;
    ds.forEach(function (it) {
      var b = bao(it);
      tao("rect", {x: b.x - 3, y: b.y - 3, width: b.w + 6, height: b.h + 6, "class": "vsd-duoc-chon"});
    });
    if (ds.length === 1 && ds[0].k !== "chu") tay_nam(ds[0]).forEach(function (p) {
      tao("rect", {x: p.x - 5 * z, y: p.y - 5 * z, width: 10 * z, height: 10 * z, "class": "vsd-tay", "data-tay": p.ten, style: "cursor:" + p.tro});
    });
    giong.forEach(function (l) { tao("line", {x1: l[0], y1: l[1], x2: l[2], y2: l[3], "class": "vsd-giong"}); });
    if (quet) tao("rect", {x: quet.x, y: quet.y, width: quet.w, height: quet.h, "class": "vsd-quet"});
    if (sap_dat && sap_dat.o) {
      var mo = tao("g", {"class": "vsd-mo", transform: "translate(" + sap_dat.o.x + " " + sap_dat.o.y + ")"});
      sap_dat.pt.forEach(function (it) { ve_hinh(it, mo); });
    }
  }
  function la_doan(it) { return it.k === "net" && it.p.length === 2 && it.p[1][0] === "L"; }
  function tay_nam(it) {
    if (la_doan(it)) return [0, 1].map(function (i) { return {ten: "d" + i, x: it.p[i][1], y: it.p[i][2], tro: "crosshair"}; });
    var b = bao(it);
    return [["tt", b.x, b.y, "nwse"], ["tp", b.x + b.w, b.y, "nesw"], ["dt", b.x, b.y + b.h, "nesw"], ["dp", b.x + b.w, b.y + b.h, "nwse"]]
      .map(function (p) { return {ten: p[0], x: p[1], y: p[2], tro: p[3] + "-resize"}; });
  }
  var GOI_Y = {
    chon: "Bấm để chọn, kéo để di chuyển. Bấm đúp vào kệ để chọn cả dãy. Kéo ở chỗ trống để khoanh nhiều hình. Phím mũi tên dịch từng chút, Delete để bỏ khỏi bản vẽ.",
    day: "Điền số kệ, số tầng ở khung bên phải rồi bấm “Đặt vào bản vẽ”.",
    phong: "Kéo chuột từ góc này sang góc kia để vẽ phòng.",
    tuong: "Kéo chuột để vẽ tường. Giữ Shift nếu cần vẽ xiên.",
    cua: "Bấm vào chỗ đặt cửa, sau đó dùng Xoay, Lật để chỉnh hướng mở.",
    thang: "Kéo chuột để vẽ cầu thang.",
    trong: "Kéo chuột để đánh dấu chỗ trống hoặc chỗ sẽ kê kệ sau.",
    chu: "Bấm vào chỗ cần ghi chữ, rồi sửa nội dung ở khung bên phải."
  };
  function ve_het() {
    chon = ds_chon().map(function (it) { return it.id; });
    ve_ban(); ve_nut_tang(); ve_tt(); ve_chua_ve();
    document.querySelectorAll("[data-cc]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.cc === cc)); });
    g("vsd-hoan").disabled = !lui.length;
    g("vsd-lam-lai").disabled = !toi.length;
    g("vsd-goi-y").textContent = sap_dat ? "Bấm vào bản vẽ để đặt xuống. Phím Esc để bỏ." : GOI_Y[cc];
  }

  // ---------- Khung bên phải ----------
  function the(ten, lop, chu, cha) {
    var e = document.createElement(ten);
    if (lop) e.className = lop;
    if (chu != null) e.textContent = chu;
    if (cha) cha.appendChild(e);
    return e;
  }
  function nut(cha, chu, ham, lop) {
    var b = the("button", "btn btn-sm " + (lop || "btn-outline-secondary"), chu, cha);
    b.type = "button";
    b.addEventListener("click", ham);
    return b;
  }
  function o_nhap(cha, nhan, gia_tri, tt, khi_doi) {
    var l = the("label", "", nhan, cha), i = the("input", "form-control form-control-sm", null, l);
    for (var k in tt) i.setAttribute(k, tt[k]);
    i.value = gia_tri;
    if (khi_doi) i.addEventListener("change", function () {
      if (i.type === "number") {
        var v = Math.round(Number(i.value));
        if (!i.value || isNaN(v)) { i.value = gia_tri; return; }
        v = Math.max(+tt.min, Math.min(+tt.max, v));
        if (v === gia_tri) { i.value = v; return; }
        khi_doi(v);
      } else khi_doi(i.value.trim());
    });
    return i;
  }
  function o_chon(cha, nhan, ds, gia_tri, khi_doi) {
    var l = the("label", "", nhan, cha), s = the("select", "form-select form-select-sm", null, l);
    s.setAttribute("data-khong-tim", "1");
    ds.forEach(function (d) { var o = the("option", "", d[1], s); o.value = d[0]; });
    s.value = gia_tri;
    if (khi_doi) s.addEventListener("change", function () { khi_doi(s.value); });
    return s;
  }
  function sua(ham) { return function (v) { ghi_nho(); ham(v); xong(); }; }
  function so_tang_ke(it) {
    if (!KE[it.ma]) return it.tang;
    return S.doi_tang[it.ma] || KE[it.ma].tang;
  }
  function dat_so_tang(it, v) {
    if (!KE[it.ma]) it.tang = v;
    else if (v === KE[it.ma].tang) delete S.doi_tang[it.ma];
    else S.doi_tang[it.ma] = v;
  }
  // Mặt đứng của kệ: tầng 1 trên cùng, xuống dần; kệ đã có thì kèm số hồ sơ và đường dẫn tới từng tầng.
  function mat_dung(it) {
    var n = so_tang_ke(it), cu = KE[it.ma] ? KE[it.ma].ds_tang : [], ds = the("ol", "vsd-mat-dung", null, hop_tt);
    ds.setAttribute("aria-label", "Các tầng kệ, từ trên xuống dưới");
    for (var i = 0; i < n; i++) {
      var li = the("li", "", null, ds), t = cu[i];
      the("b", "", "Tầng " + (t ? (+(/-T(\d+)$/.exec(t.ma) || [0, i + 1])[1]) : i + 1), li);
      if (t) {
        var a = the("a", "", t.ho_so.toLocaleString("vi-VN") + " hồ sơ", li);
        a.href = D.url_vi_tri.replace(/0\/?$/, t.pk + "/"); a.target = "_blank"; a.rel = "noopener";
        a.title = "Mở " + t.ma + " ở thẻ mới";
      } else the("span", "", "tạo khi lưu", li);
    }
  }
  function cha_cua(it) { return KE[it.ma] ? KE[it.ma].cha : it.cha; }
  function ten_day(ma) {
    var d = DAY[ma] || S.day[ma];
    if (PHONG[ma]) return "Kệ lẻ, " + PHONG[ma].ten;  // kệ đặt thẳng ở tầng nhà, không thuộc dãy
    return d ? d.ten : ma;
  }
  function nhan_day(ma) {  // chữ ghi trên bản vẽ cạnh dãy
    if (PHONG[ma]) return "Kệ lẻ";
    var m = /-D0*(\d+)$/.exec(ma || "");
    return m ? "Dãy " + m[1] : ten_day(ma);
  }
  function bo_chon() {
    ghi_nho();
    T().pt = T().pt.filter(function (it) { return chon.indexOf(it.id) < 0; });
    don_du_lieu_thua();
    chon = [];
    xong();
  }
  function don_du_lieu_thua() {  // dãy mới không còn kệ nào, số tầng của kệ đã bỏ khỏi bản vẽ
    var con = {}, tren_ban = {};
    moi_ke().forEach(function (m) { con[m.it.cha] = 1; });
    S.tang.forEach(function (t) { t.pt.forEach(function (it) { if (it.k === "ke") tren_ban[it.ma] = 1; }); });
    Object.keys(S.day).forEach(function (m) { if (!con[m]) delete S.day[m]; });
    Object.keys(S.doi_tang).forEach(function (m) { if (!tren_ban[m]) delete S.doi_tang[m]; });
  }
  function xoay_chon() {
    ghi_nho();
    var ds = ds_chon(), b = bao_nhom(ds);
    ds.forEach(function (it) { xoay(it, b.x + b.w / 2, b.y + b.h / 2); });
    var c = bao_nhom(ds), dx = Math.round(c.x / LUOI) * LUOI - c.x, dy = Math.round(c.y / LUOI) * LUOI - c.y;
    ds.forEach(function (it) { doi_cho(it, dx, dy); });
    xong();
  }
  function ca_day(it) {
    var ma = cha_cua(it), chu = nhan_day(ma).toLowerCase();
    if (!ma) return [it.id];
    return T().pt.filter(function (x) {
      return (x.k === "ke" && cha_cua(x) === ma) || (x.k === "chu" && x.noi_dung.trim().toLowerCase() === chu);
    }).map(function (x) { return x.id; });
  }
  function dan_deu(ngang) {
    ghi_nho();
    var ds = ds_chon().filter(function (i) { return i.k === "ke"; }), a = ngang ? "x" : "y", b = ngang ? "w" : "h";
    ds.sort(function (p, q) { return p[a] - q[a]; });
    var het = ds[ds.length - 1], tong = 0;
    ds.forEach(function (i) { tong += i[b]; });
    var khe = (het[a] + het[b] - ds[0][a] - tong) / (ds.length - 1), v = ds[0][a];
    ds.forEach(function (i) { i[a] = v; v += i[b] + khe; });
    xong();
  }
  function ve_tt() {
    hop_tt.textContent = "";
    if (cc === "day" && !sap_dat) return form_day();
    var ds = ds_chon();
    if (!ds.length) return tt_tang();
    if (ds.length > 1) return tt_nhieu(ds);
    var it = ds[0], b = bao(it), hai;
    if (it.k === "ke") {
      var cu = KE[it.ma];
      the("h2", "", "Kệ " + it.ma, hop_tt);
      the("p", "small text-muted mb-2", (cha_cua(it) ? ten_day(cha_cua(it)) + " · " : "") +
          (cu ? cu.ho_so.toLocaleString("vi-VN") + " hồ sơ đang ở kệ này" : "kệ mới, sẽ được tạo khi lưu"), hop_tt);
      hai = the("div", "vsd-hai", null, hop_tt);
      o_nhap(hai, "Chữ trên kệ", it.nhan, {maxlength: 20}, sua(function (v) { it.nhan = v; }));
      o_nhap(hai, "Số tầng kệ", so_tang_ke(it), {type: "number", min: 1, max: D.toi_da_tang}, sua(function (v) { dat_so_tang(it, v); }));
    } else if (it.k === "chu") {
      the("h2", "", "Chữ ghi trên sơ đồ", hop_tt);
      var i = o_nhap(hop_tt, "Nội dung", it.noi_dung, {maxlength: 80}, function (v) { if (v) sua(function () { it.noi_dung = v; })(); else bo_chon(); });
      if (it.moi_dat) { delete it.moi_dat; i.focus(); i.select(); }
      hai = the("div", "vsd-hai", null, hop_tt);
      o_nhap(hai, "Cỡ chữ", it.co, {type: "number", min: 8, max: 60}, sua(function (v) { it.co = v; }));
      var l = the("label", "ngang", null, hai), c = the("input", "form-check-input m-0", null, l);
      c.type = "checkbox"; c.checked = it.dam;
      l.appendChild(document.createTextNode("Chữ đậm"));
      c.addEventListener("change", sua(function () { it.dam = c.checked; }));
    } else {
      the("h2", "", it.k === "trong" ? "Chỗ trống" : la_doan(it) ? "Tường" : "Nét vẽ (phòng, cửa, tường)", hop_tt);
      if (it.k === "net") {
        hai = the("div", "vsd-hai", null, hop_tt);
        o_nhap(hai, "Độ dày nét", it.day, {type: "number", min: 1, max: 20}, sua(function (v) { it.day = v; }));
        o_chon(hai, "Kiểu nét", [["0", "Đậm"], ["1", "Nhạt"]], it.mo ? "1" : "0", sua(function (v) { it.mo = v === "1"; }));
      }
    }
    if (it.k !== "chu" && !la_doan(it)) {
      hai = the("div", "vsd-hai", null, hop_tt);
      var co = function (canh) { return sua(function (v) { var n = {x: b.x, y: b.y, w: b.w, h: b.h}; n[canh] = v; dat_co(it, n); }); };
      if (b.w) o_nhap(hai, "Rộng (ngang)", Math.round(b.w), {type: "number", min: 10, max: 5000}, co("w"));
      if (b.h) o_nhap(hai, "Cao (dọc)", Math.round(b.h), {type: "number", min: 10, max: 5000}, co("h"));
    }
    var n = the("div", "vsd-nut", null, hop_tt);
    if (it.k !== "chu") nut(n, "Xoay 90°", xoay_chon);
    if (it.k === "net" && !la_doan(it)) nut(n, "Lật", sua(function () { lat(it); }));
    if (it.k === "ke" && cha_cua(it)) nut(n, "Chọn cả dãy", function () { chon = ca_day(it); ve_het(); });
    nut(n, it.k === "ke" && KE[it.ma] ? "Bỏ khỏi bản vẽ" : "Xóa", bo_chon, "btn-outline-danger");
    if (it.k === "ke") mat_dung(it);
    if (it.k === "ke" && KE[it.ma]) the("p", "small text-muted mt-2 mb-0", "Bỏ khỏi bản vẽ không xóa kệ và không ảnh hưởng hồ sơ; kệ chuyển sang mục “Kệ chưa vẽ”.", hop_tt);
  }
  function tt_nhieu(ds) {
    var ke = ds.filter(function (i) { return i.k === "ke"; });
    the("h2", "", "Đang chọn " + ds.length + " hình" + (ke.length ? " (" + ke.length + " kệ)" : ""), hop_tt);
    if (ke.length) {
      the("div", "vsd-nhan-nho", "Số tầng từng kệ (tầng 1 trên cùng)", hop_tt);
      var o_tang = the("div", "vsd-o-tang", null, hop_tt), thu_tu = ke.slice().sort(function (a, b) { return a.ma < b.ma ? -1 : a.ma > b.ma ? 1 : 0; });
      thu_tu.forEach(function (k, vt) {
        var i = o_nhap(o_tang, k.nhan || k.ma, so_tang_ke(k), {type: "number", min: 1, max: D.toi_da_tang, "data-ke": k.ma, title: k.ma}, sua(function (v) { dat_so_tang(k, v); }));
        i.addEventListener("focus", function () { i.select(); });
        i.addEventListener("keydown", function (e) {  // Enter: ghi và sang ô của kệ kế tiếp
          if (e.key !== "Enter") return;
          e.preventDefault(); i.blur();
          var o = hop_tt.querySelectorAll("[data-ke]")[(vt + 1) % thu_tu.length];
          if (o) o.focus();
        });
      });
      o_nhap(hop_tt, "Đặt cùng số tầng cho " + ke.length + " kệ", "", {type: "number", min: 1, max: D.toi_da_tang, placeholder: "ví dụ 6"}, sua(function (v) { ke.forEach(function (k) { dat_so_tang(k, v); }); }));
      var hai = the("div", "vsd-hai", null, hop_tt);
      var dat = function (canh) { return sua(function (v) { ke.forEach(function (i) { i[canh] = v; }); }); };
      o_nhap(hai, "Rộng mỗi kệ", Math.round(ke[0].w), {type: "number", min: 10, max: 2000}, dat("w"));
      o_nhap(hai, "Cao mỗi kệ", Math.round(ke[0].h), {type: "number", min: 10, max: 2000}, dat("h"));
    }
    var n = the("div", "vsd-nut", null, hop_tt);
    if (ke.length > 1) {
      nut(n, "Thẳng hàng ngang", sua(function () { var y = ke[0].y; ke.forEach(function (i) { y = Math.min(y, i.y); }); ke.forEach(function (i) { i.y = y; }); }));
      nut(n, "Thẳng cột dọc", sua(function () { var x = ke[0].x; ke.forEach(function (i) { x = Math.min(x, i.x); }); ke.forEach(function (i) { i.x = x; }); }));
    }
    if (ke.length > 2) {
      nut(n, "Cách đều ngang", function () { dan_deu(true); });
      nut(n, "Cách đều dọc", function () { dan_deu(false); });
    }
    nut(n, "Xoay 90°", xoay_chon);
    nut(n, "Bỏ khỏi bản vẽ", bo_chon, "btn-outline-danger");
  }
  function tt_tang() {
    var t = T();
    the("h2", "", t.nhan ? t.ten : "Khổ bản vẽ", hop_tt);
    if (t.nhan) o_nhap(hop_tt, "Tên tầng nhà", t.ten.replace(/^Tầng\s+/i, ""), {maxlength: 40}, function (v) {
      if (v) sua(function () { t.ten = "Tầng " + v; })(); else ve_tt();
    });
    var hai = the("div", "vsd-hai", null, hop_tt);
    o_nhap(hai, "Rộng", Math.round(S.w), {type: "number", min: 200, max: 5000}, sua(function (v) { S.w = v; }));
    o_nhap(hai, "Cao", Math.round(t.h), {type: "number", min: 150, max: 5000}, sua(function (v) { t.h = v; }));
    the("p", "small text-muted mb-0", "Bản vẽ không cần đúng tỷ lệ, chỉ cần đúng vị trí tương đối để người tìm hồ sơ nhìn ra kệ.", hop_tt);
    if (S.tang.length > 1 && !t.pt.length) nut(the("div", "vsd-nut mt-2", null, hop_tt), "Xóa tầng nhà trống này", sua(function () {
      S.tang.splice(tang, 1); tang = Math.max(0, tang - 1); chon = [];
    }), "btn-outline-danger");
  }

  // ---------- Thêm dãy kệ ----------
  var F = {day: "", so: 6, tang: 6, huong: "ngang", chieu: "tu", dai: 120, sau: 50, khe: 4};
  function hai_so(n) { return (n < 10 ? "0" : "") + n; }
  function ma_da_dung() {
    var s = {};
    D.ma_da_co.forEach(function (m) { s[m] = 1; });
    Object.keys(S.day).forEach(function (m) { s[m] = 1; });
    moi_ke().forEach(function (m) { s[m.it.ma] = 1; });
    return s;
  }
  function so_day_moi() {
    var lon = 0, r = new RegExp("^" + D.ma_kho.replace(/[^A-Za-z0-9]/g, "\\$&") + "-D(\\d+)$");
    Object.keys(ma_da_dung()).forEach(function (m) { var k = r.exec(m); if (k) lon = Math.max(lon, +k[1]); });
    return lon + 1;
  }
  function form_day() {
    the("h2", "", "Thêm dãy kệ", hop_tt);
    var moi = so_day_moi(), ds = [["", "Dãy mới (Dãy " + moi + ")"]];
    D.day.concat(Object.keys(S.day).map(function (m) { return S.day[m]; })).forEach(function (d) { ds.push([d.ma, "Thêm vào " + nhan_day(d.ma) + " (" + d.ma + ")"]); });
    if (!ds.some(function (d) { return d[0] === F.day; })) F.day = "";
    o_chon(hop_tt, "Đặt kệ vào", ds, F.day, function (v) { F.day = v; });
    var hai = the("div", "vsd-hai", null, hop_tt), so = function (nhan, k, min, max) {
      o_nhap(hai, nhan, F[k], {type: "number", min: min, max: max}, function (v) { F[k] = v; ve_tt(); });
    };
    so("Số kệ", "so", 1, 40); so("Số tầng mỗi kệ", "tang", 1, D.toi_da_tang);
    o_chon(hai, "Hướng dãy", [["ngang", "Nằm ngang"], ["doc", "Nằm dọc"]], F.huong, function (v) { F.huong = v; F.chieu = "tu"; ve_tt(); });
    o_chon(hai, "Kệ số 1 ở", F.huong === "ngang" ? [["tu", "Bên trái"], ["nguoc", "Bên phải"]] : [["tu", "Phía ngoài (gần cửa)"], ["xuoi", "Phía trên"], ["nguoc", "Phía dưới"]],
           F.chieu, function (v) { F.chieu = v; });
    so("Chiều dài kệ", "dai", 20, 600); so("Bề sâu kệ", "sau", 20, 300);
    so("Khe giữa hai kệ", "khe", 0, 200);
    nut(the("div", "vsd-nut", null, hop_tt), "Đặt vào bản vẽ", dat_day, "btn-primary");
    the("p", "small text-muted mt-2 mb-0", "Số thứ tự kệ: từ trái sang phải, từ ngoài (cửa) vào trong. Nên vẽ cửa trước và đặt dãy ngoài cùng trước. Số tầng từng kệ nhập được ngay sau khi đặt.", hop_tt);
  }
  // Xếp một hàng kệ bắt đầu từ (0, 0), kèm nhãn dãy; trả về các hình để bấm đặt xuống.
  function xep_hang(ds, huong, nguoc, dai, sau, khe, nhan) {
    var pt = [], le = nhan ? 24 : 0;
    (nguoc ? ds.slice().reverse() : ds).forEach(function (k, i) {
      var v = i * (dai + khe), it = {k: "ke", id: dem_id++, ma: k.ma, nhan: k.nhan};
      if (k.cha !== undefined) { it.cha = k.cha; it.ten = k.ten; it.tang = k.tang; }
      it.x = huong === "ngang" ? v : 0; it.y = le + (huong === "ngang" ? 0 : v);
      it.w = huong === "ngang" ? dai : sau; it.h = huong === "ngang" ? sau : dai;
      pt.push(it);
    });
    if (nhan) pt.push({k: "chu", id: dem_id++, x: 0, y: 16, noi_dung: nhan, co: 16, dam: true, giua: false});
    return pt;
  }
  // Dãy nằm dọc: kệ số 1 ở đầu gần cửa nhất. Cửa là nét có cung tròn; chưa vẽ cửa thì coi phía dưới bản vẽ là phía ngoài.
  function so_1_o_duoi(x, y_tren, y_duoi) {
    var gan = null;
    T().pt.forEach(function (it) {
      if (it.k !== "net" || !it.p.some(function (s) { return s[0] === "A"; })) return;
      var b = bao(it), cx = b.x + b.w / 2, cy = b.y + b.h / 2;
      [y_tren, y_duoi].forEach(function (y, i) {
        var d = Math.hypot(cx - x, cy - y);
        if (!gan || d < gan.d) gan = {d: d, duoi: i === 1};
      });
    });
    return gan ? gan.duoi : true;
  }
  function cam_hang(ds, nhan, day) {  // cầm một hàng kệ trên con trỏ, chờ bấm để đặt xuống
    var doc = F.huong === "doc", lam = function (nguoc) { return xep_hang(ds, F.huong, nguoc, F.dai, F.sau, F.khe, nhan); };
    var tu = doc && F.chieu === "tu";
    sap_dat = {pt: lam(tu || F.chieu === "nguoc"), nguoc: tu, lam: tu ? lam : null, day: day, o: null};
    ve_het();
  }
  function dat_day() {
    var ma_day = F.day, co = ma_da_dung(), moi = null, ds = [], so = 1, i;
    if (!ma_day) {
      var s = so_day_moi();
      ma_day = D.ma_kho + "-D" + hai_so(s);
      moi = {ma: ma_day, ten: "Dãy kệ " + hai_so(s)};
    }
    // Dãy có sẵn: đánh số tiếp sau kệ có số lớn nhất
    Object.keys(co).concat(D.ke.map(function (k) { return k.ma; })).forEach(function (m) {
      if (m.indexOf(ma_day + "-K") === 0) { var n = parseInt(m.slice(ma_day.length + 2), 10); if (n >= so) so = n + 1; }
    });
    var duoi = ma_day.indexOf(D.ma_kho + "-") === 0 ? ma_day.slice(D.ma_kho.length + 1) : ma_day;
    for (i = 0; i < F.so; i++) {
      var k = "K" + hai_so(so + i);
      ds.push({ma: ma_day + "-" + k, nhan: k, ten: "Kệ " + hai_so(so + i) + " - " + duoi, tang: F.tang, cha: ma_day});
    }
    cam_hang(ds, moi ? nhan_day(ma_day) : "", moi);
  }

  // ---------- Kệ có trong danh sách vị trí nhưng chưa vẽ ----------
  function ve_chua_ve() {
    hop_cv.textContent = "";
    var co = {}, nhom = {}, n = 0;
    S.tang.forEach(function (t) { t.pt.forEach(function (it) { if (it.k === "ke") co[it.ma] = 1; }); });
    if (sap_dat) sap_dat.pt.forEach(function (it) { if (it.k === "ke") co[it.ma] = 1; });
    D.ke.forEach(function (k) { if (k.dung && !co[k.ma]) { (nhom[k.cha] = nhom[k.cha] || []).push(k); n++; } });
    the("h2", "", "Kệ chưa vẽ (" + n + ")", hop_cv);
    if (!n) return the("p", "small text-muted mb-0", D.ke.length ? "Mọi kệ đang dùng đều đã có trên bản vẽ." : "Kho chưa có kệ nào. Dùng công cụ “Dãy kệ” để thêm.", hop_cv);
    the("p", "small text-muted mb-1", "Bấm vào kệ, hoặc “Đặt cả dãy”, rồi bấm lên bản vẽ.", hop_cv);
    var ds = the("div", "vsd-ds", null, hop_cv);
    Object.keys(nhom).sort().forEach(function (ma) {
      var d = the("div", "nhom", null, ds), dat = function (cac_ke, nhan) {
        cc = "chon"; chon = [];
        cam_hang(cac_ke.map(function (k) { return {ma: k.ma, nhan: (/-(K\d+)$/.exec(k.ma) || [0, k.ma.slice(-20)])[1]}; }), nhan, null);
      };
      the("span", "", ma ? nhan_day(ma) : "Không thuộc dãy", d);
      if (nhom[ma].length > 1) nut(d, "Đặt cả dãy", function () {
        var chu = ma ? nhan_day(ma) : "", da_co = T().pt.some(function (i) { return i.k === "chu" && i.noi_dung.toLowerCase() === chu.toLowerCase(); });
        dat(nhom[ma], da_co ? "" : chu);
      }, "btn-outline-primary");
      var h = the("div", "cac-ke", null, ds);
      nhom[ma].forEach(function (k) {
        var b = nut(h, (/-(K\d+)$/.exec(k.ma) || [0, k.ma])[1], function () { dat([k], ""); });
        b.title = k.ma + ": " + k.ho_so + " hồ sơ";
      });
    });
  }

  // ---------- Tầng nhà ----------
  function ve_nut_tang() {
    var h = g("vsd-tang");
    h.textContent = "";
    if (S.tang.length > 1 || T().nhan) S.tang.forEach(function (t, i) {
      var b = the("button", i === tang ? "dang-mo" : "", t.ten || "Tầng 1", h);
      b.type = "button";
      b.setAttribute("aria-pressed", String(i === tang));
      b.addEventListener("click", function () { tang = i; chon = []; vua_khung(); ve_het(); });
    });
    var b = the("button", "them", "+ Thêm tầng nhà", h);
    b.type = "button";
    b.addEventListener("click", sua(function () {
      if (!S.tang[0].nhan) {  // kho một tầng: tầng đầu cũng phải có nhãn, đẩy hình xuống nhường chỗ
        S.tang[0].ten = "Tầng 1"; S.tang[0].nhan = {x: 20, y: 28, co: 22};
        S.tang[0].pt.forEach(function (it) { doi_cho(it, 0, 40); });
        S.tang[0].h += 40;
      }
      var lon = 0;
      S.tang.forEach(function (t) { var m = /^Tầng\s+(\d+)/i.exec(t.ten); if (m) lon = Math.max(lon, +m[1]); });
      S.tang.push({ten: "Tầng " + (lon + 1 || S.tang.length + 1), h: 600, nhan: {x: 20, y: 30, co: 22}, pt: []});
      tang = S.tang.length - 1; chon = [];
    }));
  }

  // ---------- Chuột ----------
  function diem(e) {
    var r = svg.getBoundingClientRect();
    return {x: (e.clientX - r.left) / zoom, y: (e.clientY - r.top) / zoom};
  }
  function bam(v) { return Math.round(v / LUOI) * LUOI; }
  // Hút vào mép của kệ, nét khác khi kéo; không có mép nào gần thì hút vào lưới. Trả về độ lệch và đường gióng.
  function hut(b, bo) {
    var kq = {dx: bam(b.x) - b.x, dy: bam(b.y) - b.y, giong: []}, gx = HIT / zoom, gy = gx, nguon = [], X = null, Y = null;
    T().pt.forEach(function (it) { if (bo.indexOf(it.id) < 0 && it.k !== "chu") nguon.push(bao(it)); });
    nguon.forEach(function (o) {
      [o.x, o.x + o.w].forEach(function (v) { [b.x, b.x + b.w].forEach(function (m) { if (Math.abs(v - m) < gx) { gx = Math.abs(v - m); kq.dx = v - m; X = v; } }); });
      [o.y, o.y + o.h].forEach(function (v) { [b.y, b.y + b.h].forEach(function (m) { if (Math.abs(v - m) < gy) { gy = Math.abs(v - m); kq.dy = v - m; Y = v; } }); });
    });
    if (X != null) kq.giong.push([X, 0, X, T().h]);
    if (Y != null) kq.giong.push([0, Y, S.w, Y]);
    return kq;
  }
  function khung_keo(a, b) { return {x: Math.min(a.x, b.x), y: Math.min(a.y, b.y), w: Math.abs(a.x - b.x), h: Math.abs(a.y - b.y)}; }
  function cau_thang(b) {
    var p = [["M", b.x, b.y], ["L", b.x + b.w, b.y], ["L", b.x + b.w, b.y + b.h], ["L", b.x, b.y + b.h], ["Z"]], dai = Math.max(b.w, b.h), n = Math.max(3, Math.round(dai / 25));
    for (var i = 1; i < n; i++) {
      if (b.h >= b.w) p.push(["M", b.x, b.y + b.h * i / n], ["L", b.x + b.w, b.y + b.h * i / n]);
      else p.push(["M", b.x + b.w * i / n, b.y], ["L", b.x + b.w * i / n, b.y + b.h]);
    }
    return p;
  }
  function hinh_moi(loai, a, b, xien) {
    var o = {id: dem_id++}, r = khung_keo(a, b);
    if (loai === "tuong") {
      var c = {x: b.x, y: b.y};
      if (!xien) { if (Math.abs(b.x - a.x) >= Math.abs(b.y - a.y)) c.y = a.y; else c.x = a.x; }
      o.k = "net"; o.day = 4; o.mo = false; o.p = [["M", a.x, a.y], ["L", c.x, c.y]];
      return Math.abs(c.x - a.x) + Math.abs(c.y - a.y) >= 10 ? o : null;
    }
    if (r.w < 20 || r.h < 20) return null;
    if (loai === "trong") { o.k = "trong"; o.x = r.x; o.y = r.y; o.w = r.w; o.h = r.h; return o; }
    o.k = "net"; o.mo = loai === "thang"; o.day = loai === "thang" ? 2 : 4;
    o.p = loai === "thang" ? cau_thang(r) : [["M", r.x, r.y], ["L", r.x + r.w, r.y], ["L", r.x + r.w, r.y + r.h], ["L", r.x, r.y + r.h], ["Z"]];
    return o;
  }
  var keo = null, cho_ve = 0, bam_truoc = {};
  function ve_sau() { if (!cho_ve) cho_ve = requestAnimationFrame(function () { cho_ve = 0; ve_ban(); }); }
  function dat_xuong() {
    ghi_nho();
    var o = sap_dat.o, day = sap_dat.day;
    sap_dat.pt.forEach(function (it) { doi_cho(it, o.x, o.y); T().pt.push(it); });
    if (day) S.day[day.ma] = day;
    chon = sap_dat.pt.map(function (it) { return it.id; });
    sap_dat = null; cc = "chon"; giong = [];
    xong();
    // Đặt kệ xong là nhập số tầng được ngay
    var o1 = hop_tt.querySelector("[data-ke], input[type=number]");
    if (o1) setTimeout(function () { o1.focus(); o1.select(); }, 0);
  }
  svg.addEventListener("pointerdown", function (e) {
    if (e.button) return;
    svg.focus({preventScroll: true});
    if (document.activeElement && document.activeElement !== svg) document.activeElement.blur();
    var p = diem(e), q = {x: bam(p.x), y: bam(p.y)};
    if (sap_dat) { di_theo(p); dat_xuong(); return; }
    if (cc === "day") return;
    if (cc === "cua" || cc === "chu") {
      ghi_nho();
      var m = cc === "cua" ? {k: "net", id: dem_id++, day: 3, mo: false, p: [["M", q.x, q.y], ["L", q.x, q.y - 80], ["A", 80, 80, 0, 0, 1, q.x + 80, q.y]]}
        : {k: "chu", id: dem_id++, x: q.x, y: q.y, noi_dung: "Ghi chú", co: 18, dam: false, giua: false, moi_dat: true};
      T().pt.push(m); chon = [m.id]; cc = "chon";
      e.preventDefault();
      return xong();
    }
    try { svg.setPointerCapture(e.pointerId); } catch (x) { /* con trỏ đã nhả */ }
    if (cc !== "chon") { keo = {kieu: "ve", a: q}; return; }
    var tay = e.target.getAttribute("data-tay"), n = e.target.closest("[data-id]");
    if (tay) { keo = {kieu: "co", tay: tay, truoc: chup(), it: ds_chon()[0]}; keo.b = bao(keo.it); return; }
    if (n) {
      var id = +n.getAttribute("data-id");
      if (e.shiftKey || e.ctrlKey) { chon = chon.indexOf(id) >= 0 ? chon.filter(function (i) { return i !== id; }) : chon.concat(id); return ve_het(); }
      // Tự nhận bấm đúp: bản vẽ được dựng lại sau mỗi lần bấm nên sự kiện dblclick không tới đúng hình.
      var it = T().pt.filter(function (i) { return i.id === id; })[0], dup = bam_truoc.id === id && e.timeStamp - bam_truoc.luc < 400;
      bam_truoc = {id: id, luc: e.timeStamp};
      if (dup && it.k === "ke") { chon = ca_day(it); ve_het(); }
      else if (chon.indexOf(id) < 0) { chon = [id]; ve_het(); }
      keo = {kieu: "doi", a: p, truoc: chup(), b: bao_nhom(ds_chon()), dx: 0, dy: 0};
      return;
    }
    if (!e.shiftKey) chon = [];
    keo = {kieu: "quet", a: p, giu: chon.slice()};
    ve_het();
  });
  function di_theo(p) {
    var b = bao_nhom(sap_dat.pt.filter(function (i) { return i.k === "ke"; })), o = {x: p.x - b.w / 2, y: p.y - b.y - b.h / 2};
    var h = hut({x: o.x + b.x, y: o.y + b.y, w: b.w, h: b.h}, []);
    giong = h.giong;
    sap_dat.o = {x: Math.max(0, o.x + h.dx), y: Math.max(0, o.y + h.dy)};
    if (sap_dat.lam) {
      var y0 = sap_dat.o.y + b.y, duoi = so_1_o_duoi(sap_dat.o.x + b.x + b.w / 2, y0, y0 + b.h);
      if (duoi !== sap_dat.nguoc) { sap_dat.nguoc = duoi; sap_dat.pt = sap_dat.lam(duoi); }
    }
  }
  svg.addEventListener("pointermove", function (e) {
    var p = diem(e);
    if (sap_dat) { di_theo(p); return ve_sau(); }
    if (!keo) return;
    if (keo.kieu === "doi") {
      var dx = p.x - keo.a.x, dy = p.y - keo.a.y;
      if (!keo.di && Math.abs(dx) + Math.abs(dy) < 4 / zoom) return;
      keo.di = true;
      var b = {x: keo.b.x + dx, y: keo.b.y + dy, w: keo.b.w, h: keo.b.h}, h = hut(b, chon);
      giong = h.giong;
      dx = Math.max(-keo.b.x, dx + h.dx); dy = Math.max(-keo.b.y, dy + h.dy);
      ds_chon().forEach(function (it) { doi_cho(it, dx - keo.dx, dy - keo.dy); });
      keo.dx = dx; keo.dy = dy;
    } else if (keo.kieu === "co") {
      keo.di = true;
      var x = Math.max(0, bam(p.x)), y = Math.max(0, bam(p.y)), c = keo.b, t = keo.tay;
      if (t[0] === "d" && t.length === 2 && /\d/.test(t)) { var s = keo.it.p[+t[1]]; s[1] = x; s[2] = y; }
      else {
        var x1 = c.x, y1 = c.y, x2 = c.x + c.w, y2 = c.y + c.h;
        if (t[1] === "t") x1 = Math.min(x, x2 - 10); else x2 = Math.max(x, x1 + 10);
        if (t[0] === "t") y1 = Math.min(y, y2 - 10); else y2 = Math.max(y, y1 + 10);
        dat_co(keo.it, {x: x1, y: y1, w: c.w ? x2 - x1 : 0, h: c.h ? y2 - y1 : 0});
      }
    } else if (keo.kieu === "quet") quet = khung_keo(keo.a, p);
    else quet = khung_keo(keo.a, {x: bam(p.x), y: bam(p.y)});
    ve_sau();
  });
  function tha(e) {
    if (!keo) return;
    var k = keo, p = diem(e);
    keo = null; giong = []; quet = null;
    if (k.kieu === "doi" || k.kieu === "co") {
      if (k.di) { lui.push(k.truoc); toi = []; da_doi = true; return xong(); }
      return ve_het();
    }
    if (k.kieu === "quet") {
      var r = khung_keo(k.a, p);
      chon = k.giu.concat(r.w + r.h < 6 ? [] : T().pt.filter(function (it) {
        var b = bao(it);  // hình nằm trọn trong khung quét
        return k.giu.indexOf(it.id) < 0 && b.x >= r.x && b.y >= r.y && b.x + b.w <= r.x + r.w && b.y + b.h <= r.y + r.h;
      }).map(function (it) { return it.id; }));
      return ve_het();
    }
    var m = hinh_moi(cc, k.a, {x: Math.max(0, bam(p.x)), y: Math.max(0, bam(p.y))}, e.shiftKey);
    if (!m) return ve_het();
    ghi_nho();
    T().pt.push(m); chon = [m.id];
    if (cc !== "tuong") cc = "chon";  // tường thường vẽ nhiều đoạn liền nhau
    xong();
  }
  svg.addEventListener("pointerup", tha);
  svg.addEventListener("pointercancel", tha);

  // ---------- Nút và phím ----------
  function doi_cc(c) { cc = c; sap_dat = null; giong = []; if (c !== "chon") chon = []; ve_het(); }
  document.querySelectorAll("[data-cc]").forEach(function (b) { b.addEventListener("click", function () { doi_cc(b.dataset.cc); }); });
  g("vsd-hoan").addEventListener("click", function () { phuc_hoi(lui, toi); luu_nhap(); });
  g("vsd-lam-lai").addEventListener("click", function () { phuc_hoi(toi, lui); luu_nhap(); });
  function vua_khung() { zoom = Math.max(0.2, Math.min(2, (khung.clientWidth - 4) / S.w, (Math.max(420, window.innerHeight - 300) - 4) / T().h)); }
  function phong(h) { zoom = Math.max(0.2, Math.min(4, zoom * h)); ve_ban(); }
  g("vsd-to").addEventListener("click", function () { phong(1.25); });
  g("vsd-nho").addEventListener("click", function () { phong(0.8); });
  g("vsd-vua").addEventListener("click", function () { vua_khung(); ve_ban(); });
  khung.addEventListener("wheel", function (e) { if (e.ctrlKey) { e.preventDefault(); phong(e.deltaY < 0 ? 1.1 : 0.9); } }, {passive: false});
  document.addEventListener("keydown", function (e) {
    if (hoi.open || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
    var ctrl = e.ctrlKey || e.metaKey, k = e.key.toLowerCase();
    if (ctrl && k === "z") { e.preventDefault(); if (e.shiftKey) phuc_hoi(toi, lui); else phuc_hoi(lui, toi); luu_nhap(); }
    else if (ctrl && k === "y") { e.preventDefault(); phuc_hoi(toi, lui); luu_nhap(); }
    else if (ctrl && k === "a" && document.activeElement === svg) { e.preventDefault(); chon = T().pt.map(function (i) { return i.id; }); ve_het(); }
    else if (ctrl || e.altKey) return;
    else if (k === "escape") { chon = []; doi_cc("chon"); }
    else if (k === "v") doi_cc("chon");
    else if ((k === "delete" || k === "backspace") && chon.length) { e.preventDefault(); bo_chon(); }
    else if (/^arrow/.test(k) && chon.length && document.activeElement === svg) {
      e.preventDefault();
      var b = e.shiftKey ? 1 : LUOI, dx = k === "arrowleft" ? -b : k === "arrowright" ? b : 0, dy = k === "arrowup" ? -b : k === "arrowdown" ? b : 0;
      var c = bao_nhom(ds_chon());
      sua(function () { ds_chon().forEach(function (it) { doi_cho(it, Math.max(dx, -c.x), Math.max(dy, -c.y)); }); })();
    }
  });

  // ---------- Lưu ----------
  function goi_luu() {
    var moi = moi_ke(), co = ma_da_dung(), phong = [], day = {}, phong_cua = {};
    // Kho chia tầng nhà: dãy mới thuộc đúng tầng nhà đang vẽ. Tìm tầng nhà theo kệ sẵn có trên tầng đó, rồi theo tên.
    function phong_tang(i) {
      if (i in phong_cua) return phong_cua[i];
      var t = S.tang[i], kq = "";
      t.pt.some(function (it) {
        var c = it.k === "ke" && KE[it.ma] ? KE[it.ma].cha : "";
        if (c && DAY[c]) c = DAY[c].cha;
        if (PHONG[c]) kq = c;
        return kq;
      });
      if (!kq && t.nhan) {
        var gon = function (v) { return v.trim().toLowerCase().replace(/^tầng(\s+nhà)?\s+/, ""); };
        D.phong.some(function (p) { return gon(p.ten) === gon(t.ten) && (kq = p.ma); });
        if (!kq && S.tang.length > 1) {
          var n = +(/\d+$/.exec(t.ten) || [i + 1])[0];
          while (co[D.ma_kho + "-L" + n]) n++;
          kq = D.ma_kho + "-L" + n; co[kq] = 1;
          phong.push({ma: kq, ten: t.ten.replace(/^Tầng\s+(nhà\s+)?/i, "Tầng nhà ")});
        }
      }
      return (phong_cua[i] = kq);
    }
    moi.forEach(function (m) {
      var c = m.it.cha;
      if (S.day[c] && !day[c]) day[c] = {ma: c, ten: S.day[c].ten, cha: phong_tang(m.tang)};
    });
    return {phien_ban: D.phien_ban, so_do: ghi_so_do(), them_phong: phong,
            them_day: Object.keys(day).map(function (m) { return day[m]; }),
            them_ke: moi.map(function (m) { return {ma: m.it.ma, ten: m.it.ten, cha: m.it.cha, tang: m.it.tang}; }),
            doi_tang: S.doi_tang};
  }
  function hop_hoi(tieu_de, dong, nut_chinh, lam) {
    hoi.textContent = "";
    the("h2", "", tieu_de, hoi).id = "vsd-hoi-ten";
    var ul = the("ul", "mb-3", null, hoi);
    dong.forEach(function (d) { the("li", "", d, ul); });
    var n = the("div", "d-flex justify-content-end gap-2", null, hoi);
    var b = the("button", "btn btn-outline-secondary", nut_chinh ? "Vẽ tiếp" : "Đóng", n);
    b.type = "button";
    b.addEventListener("click", function () { hoi.close(); });
    if (nut_chinh) {
      var c = the("button", "btn btn-primary", nut_chinh, n);
      c.type = "button";
      c.addEventListener("click", function () { hoi.close(); lam(); });
    }
    if (!hoi.open) hoi.showModal();
  }
  function gui(goi) {
    var b = g("vsd-luu");
    b.disabled = true; b.textContent = "Đang lưu…";
    fetch(location.pathname, {method: "POST", credentials: "same-origin", redirect: "manual", body: JSON.stringify(goi),
      headers: {"Content-Type": "application/json", "X-CSRFToken": document.querySelector('meta[name="csrf-token"]').content}})
      .then(function (r) {
        // Hết phiên đăng nhập: máy chủ chuyển hướng sang trang đăng nhập hoặc từ chối (403)
        if (r.type === "opaqueredirect" || r.status === 403) throw new Error("Phiên đăng nhập đã hết hoặc không có quyền. Bản vẽ vẫn được giữ trên máy này: đăng nhập lại, mở lại trang này rồi bấm “Vẽ tiếp bản đó”.");
        if (!/json/.test(r.headers.get("Content-Type") || "")) throw new Error("Máy chủ gặp lỗi (" + r.status + "). Bản vẽ vẫn được giữ trên máy này.");
        return r.json();
      }).then(function (kq) {
        if (!kq.ok) { hop_hoi("Chưa lưu được", kq.loi || ["Lỗi không rõ."]); return; }
        da_doi = false;
        clearTimeout(hen_luu_nhap);
        try { localStorage.removeItem(KHOA_NHAP); } catch (e) { /* bỏ qua */ }
        location.href = kq.url;
      }).catch(function (e) {
        hop_hoi("Chưa lưu được", [e instanceof TypeError ? "Không kết nối được máy chủ. Bản vẽ vẫn được giữ trên máy này, hãy thử lại." : e.message]);
      }).then(function () { b.disabled = false; b.textContent = "Lưu sơ đồ"; });
  }
  g("vsd-luu").addEventListener("click", function () {
    var goi = goi_luu(), dong = [], tang_moi = 0;
    goi.them_ke.forEach(function (k) { tang_moi += k.tang; });
    if (goi.them_phong.length) dong.push("Tạo tầng nhà: " + goi.them_phong.map(function (p) { return p.ten + " (" + p.ma + ")"; }).join(", "));
    if (goi.them_day.length) dong.push("Tạo dãy: " + goi.them_day.map(function (p) { return p.ten + " (" + p.ma + ")"; }).join(", "));
    if (goi.them_ke.length) dong.push("Tạo " + goi.them_ke.length + " kệ với " + tang_moi + " tầng kệ, từ " + goi.them_ke[0].ma + (goi.them_ke.length > 1 ? " đến " + goi.them_ke[goi.them_ke.length - 1].ma : ""));
    Object.keys(goi.doi_tang).forEach(function (m) { dong.push(m + ": đổi từ " + KE[m].tang + " sang " + goi.doi_tang[m] + " tầng kệ"); });
    if (!dong.length) return gui(goi);
    dong.push("Vị trí đã tạo không xóa được, chỉ chuyển sang ngừng sử dụng. Hãy kiểm tra số kệ, số tầng trước khi lưu.");
    hop_hoi("Lưu sơ đồ và cập nhật vị trí kho?", dong, "Lưu", function () { gui(goi); });
  });
  window.addEventListener("beforeunload", function (e) { if (da_doi) { e.preventDefault(); e.returnValue = ""; } });
  window.addEventListener("resize", function () { vua_khung(); ve_ban(); });

  // ---------- Mở trang ----------
  S = doc_so_do(D.so_do);
  var nhap = null;
  try { nhap = JSON.parse(localStorage.getItem(KHOA_NHAP) || "null"); } catch (e) { nhap = null; }
  if (nhap && nhap.S && nhap.phien_ban === D.phien_ban) {
    var hop = g("vsd-nhap");
    hop.classList.remove("d-none");
    hop.querySelector("span").textContent = new Date(nhap.luc).toLocaleString("vi-VN");
    hop.addEventListener("click", function (e) {
      var viec = e.target.getAttribute("data-nhap");
      if (!viec) return;
      if (viec === "lay") {
        ghi_nho();
        S = nhap.S; tang = 0; chon = [];
        S.tang.forEach(function (t) { t.pt.forEach(function (it) { dem_id = Math.max(dem_id, it.id + 1); }); });
        vua_khung(); ve_het(); luu_nhap();
      } else try { localStorage.removeItem(KHOA_NHAP); } catch (x) { /* bỏ qua */ }
      hop.classList.add("d-none");
    });
  } else if (nhap) try { localStorage.removeItem(KHOA_NHAP); } catch (e) { /* bản nháp của sơ đồ cũ */ }
  svg.addEventListener("pointerleave", function () { if (sap_dat) { sap_dat.o = null; giong = []; ve_sau(); } });
  vua_khung();
  ve_het();
})();
