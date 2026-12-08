// Vẽ sơ đồ mặt bằng kho từ dữ liệu JSON (đã kiểm tra ở máy chủ). Chỉ dùng setAttribute/textContent, không chèn HTML.
// Mỗi <svg data-so-do="ID"> lấy dữ liệu từ <script id="ID" type="application/json"> (json_script của Django).
(function () {
  var NS = "http://www.w3.org/2000/svg";
  document.querySelectorAll("svg[data-so-do]").forEach(function (svg) {
    var nut = document.getElementById(svg.getAttribute("data-so-do"));
    if (!nut) return;
    var du_lieu = JSON.parse(nut.textContent);
    ve_so_do(svg, du_lieu, false);
    var khung_ngoai = svg.parentNode && svg.parentNode.parentNode;
    if (!khung_ngoai) return;
    var hang = document.createElement("div");
    hang.className = "btn-group btn-group-sm mb-2 sd-chuyen";
    [["Sơ đồ phẳng", false], ["Xem 3D", true]].forEach(function (x, i) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "btn btn-outline-secondary" + (i === 0 ? " active" : "");
      b.textContent = x[0];
      b.addEventListener("click", function () {
        hang.querySelectorAll("button").forEach(function (y) { y.classList.remove("active"); });
        b.classList.add("active");
        ve_so_do(svg, du_lieu, x[1]);
      });
      hang.appendChild(b);
    });
    khung_ngoai.insertBefore(hang, svg.parentNode);
  });

  // Phép chiếu nhìn chéo (isometric): x ngang, y sâu, z cao.
  var C30 = 0.866, S30 = 0.5, bx = 0, by = 0, hien_tai = null;  // bx, by: gốc của khối (tầng nhà) đang vẽ
  function chieu(x, y, z) { return [(x - bx - (y - by)) * C30, (x - bx + (y - by)) * S30 - (z || 0)]; }
  function pt(x, y, z) { var q = chieu(x, y, z); return q[0].toFixed(1) + "," + q[1].toFixed(1); }

  // Chiều cao khối kệ theo số tầng kệ (kệ nhiều tầng cao hơn)
  function cao_ke(s) { return 8 + 7 * Math.min(Math.max(s.tang || 1, 1), 12); }
  // Đổi đường vẽ mặt bằng (M L H V A Z, tọa độ tuyệt đối) sang đường chiếu 3D; cung tròn thành nét thẳng tới điểm cuối
  function duong_3d(d) {
    var tk = d.match(/[MLHVAZmlhvaz]|-?[0-9]*\.?[0-9]+/g) || [], i = 0, lenh = "", x = 0, y = 0, kq = [];
    function so() { return parseFloat(tk[i++]); }
    while (i < tk.length) {
      if (/[A-Za-z]/.test(tk[i])) lenh = tk[i++].toUpperCase();
      if (lenh === "Z") { kq.push("Z"); continue; }
      if (lenh === "H") { x = so(); }
      else if (lenh === "V") { y = so(); }
      else if (lenh === "A") { i += 5; x = so(); y = so(); }
      else { x = so(); y = so(); }
      kq.push((lenh === "M" ? "M" : "L") + pt(x, y));
      if (lenh === "M") lenh = "L";
    }
    return kq.join(" ");
  }

  function ve_so_do(svg, d, che3d) {
  var ve = d.ve;
  svg.textContent = "";
  bx = 0; by = 0; hien_tai = null;
  function tao(ten, thuoc_tinh, cha) {
    var e = document.createElementNS(NS, ten);
    for (var k in thuoc_tinh) e.setAttribute(k, thuoc_tinh[k]);
    (cha || hien_tai || svg).appendChild(e);
    return e;
  }
  function chu(x, y, noi_dung, co, lop, cha) {
    var t = tao("text", {x: x, y: y, "font-size": co, "text-anchor": "middle", "class": lop}, cha);
    t.textContent = noi_dung;
    return t;
  }
  // Một mặt kệ nhìn thấy từ (x0,y0) tới (x1,y1): nền tối, hộp hồ sơ từng tầng, ván tầng, cột hai đầu
  function mat_ke(a, x0, y0, x1, y1, cao, n_tang, lop) {
    tao("polygon", {points: [pt(x0, y0, 0), pt(x1, y1, 0), pt(x1, y1, cao), pt(x0, y0, cao)].join(" "), "class": lop}, a);
    var dai = Math.hypot(x1 - x0, y1 - y0), ux = (x1 - x0) / dai, uy = (y1 - y0) / dai;
    var cao_tang = cao / n_tang, n_hop = Math.max(1, Math.floor(dai / 9)), rong = dai / n_hop;
    function diem(t, z) { return pt(x0 + ux * t, y0 + uy * t, z); }
    for (var t = 0; t < n_tang; t++) {
      var z0 = t * cao_tang + 3, hh = Math.max(2, (cao_tang - 4) * 0.9);
      for (var k = 0; k < n_hop; k++) {
        var s0 = k * rong + 1.2, s1 = (k + 1) * rong - 1.2;
        tao("polygon", {points: [diem(s0, z0), diem(s1, z0), diem(s1, z0 + hh), diem(s0, z0 + hh)].join(" "),
                        "class": "sd-hs sd-hs-" + ((k + t) % 3 + 1)}, a);
      }
      tao("polygon", {points: [diem(0, t * cao_tang), diem(dai, t * cao_tang), diem(dai, t * cao_tang + 2.5),
                               diem(0, t * cao_tang + 2.5)].join(" "), "class": "sd-van"}, a);
    }
    tao("path", {d: "M" + diem(0, 0) + " L" + diem(0, cao) + " M" + diem(dai, 0) + " L" + diem(dai, cao), "class": "sd-cot"}, a);
  }

  var khoi = [], g_khoi = [];
  function tim_khoi(x, y) {
    for (var i = 0; i < khoi.length; i++) {
      var k = khoi[i].khung;
      if (x >= k[0] && x <= k[0] + k[2] && y >= k[1] && y <= k[1] + k[3]) return i;
    }
    return 0;
  }
  function vao_khoi(i) { bx = khoi[i].khung[0]; by = khoi[i].khung[1]; hien_tai = g_khoi[i]; }
  if (che3d) {
    var cao_toi_da = 0;
    (ve.o || []).forEach(function (o) { var s0 = d.o[o.ma]; if (s0) cao_toi_da = Math.max(cao_toi_da, cao_ke(s0)); });
    // Mỗi khối (tầng nhà) dựng riêng rồi xếp chồng xuống dưới; không có khối thì cả khung là một khối
    khoi = (ve.khoi && ve.khoi.length) ? ve.khoi : [{khung: ve.khung}];
    var dy = 0, rong = 0;
    khoi.forEach(function (kh) {
      var k = kh.khung;
      g_khoi.push(tao("g", {transform: "translate(" + Math.round(k[3] * C30 + 20) + " " + Math.round(dy + cao_toi_da + 20) + ")"}, svg));
      dy += (k[2] + k[3]) * S30 + cao_toi_da + 40;
      rong = Math.max(rong, (k[2] + k[3]) * C30 + 40);
    });
    svg.setAttribute("viewBox", [0, 0, Math.round(rong), Math.round(dy)].join(" "));
    (ve.net || []).forEach(function (n) {
      var m = n.d.match(/-?[0-9]*\.?[0-9]+/g) || [0, 0];
      vao_khoi(tim_khoi(parseFloat(m[0]), parseFloat(m[1])));
      tao("path", {d: duong_3d(n.d), "stroke-width": n.day || 2, "class": n.mo ? "sd-net-mo" : "sd-net"});
    });
    (ve.o_trong || []).forEach(function (o) {
      vao_khoi(tim_khoi(o.x, o.y));
      tao("polygon", {points: [pt(o.x, o.y), pt(o.x + o.w, o.y), pt(o.x + o.w, o.y + o.h), pt(o.x, o.y + o.h)].join(" "),
                      "class": "sd-o-trong"});
    });
    (ve.chu || []).forEach(function (c) {
      vao_khoi(tim_khoi(c.x, c.y));
      var q = chieu(c.x, c.y, 0);
      var t = tao("text", {x: q[0], y: q[1], "font-size": c.co || 20, "class": "sd-chu" + (c.dam ? " sd-dam" : ""),
                           "text-anchor": c.giua ? "middle" : "start"});
      t.textContent = c.noi_dung;
    });
  } else {
    svg.setAttribute("viewBox", ve.khung.join(" "));
    (ve.net || []).forEach(function (n) {
      tao("path", {d: n.d, "stroke-width": n.day || 2, "class": n.mo ? "sd-net-mo" : "sd-net"});
    });
    (ve.o_trong || []).forEach(function (o) {
      tao("rect", {x: o.x, y: o.y, width: o.w, height: o.h, "class": "sd-o-trong"});
    });
    (ve.chu || []).forEach(function (c) {
      var t = tao("text", {x: c.x, y: c.y, "font-size": c.co || 20, "class": "sd-chu" + (c.dam ? " sd-dam" : ""),
                           "text-anchor": c.giua ? "middle" : "start"});
      t.textContent = c.noi_dung;
    });
  }
  var khung = svg.getAttribute("data-khung") && document.getElementById(svg.getAttribute("data-khung"));
  var lon_nhat = 0, o_chon = null;
  for (var m in d.o) lon_nhat = Math.max(lon_nhat, d.o[m].ho_so || 0);
  var ds_o = (ve.o || []).slice();
  // Vẽ từ xa tới gần để kệ phía trước che kệ phía sau
  if (che3d) ds_o.sort(function (a, b) { return (a.x + a.w + a.y + a.h) - (b.x + b.w + b.y + b.h); });
  ds_o.forEach(function (o) {
    var s = d.o[o.ma];
    if (!s) return;
    if (che3d) vao_khoi(tim_khoi(o.x + o.w / 2, o.y + o.h / 2));
    // Mức đậm nhạt theo số hồ sơ (0: trống, 1-4: tăng dần) để nhìn nhanh kệ nào đầy
    var muc = s.ho_so && lon_nhat ? Math.max(1, Math.ceil(s.ho_so * 4 / lon_nhat)) : 0;
    var a = tao("a", {href: d.url.replace(/0\/?$/, s.pk + "/"), "data-ma": o.ma,
                      "class": "sd-o sd-muc-" + muc + (s.hop || s.ho_so ? " sd-co-hop" : "") + (s.chon ? " sd-chon" : "")});
    if (khung) {
      a.addEventListener("click", function (e) {
        if (e.ctrlKey || e.metaKey || e.shiftKey) return;  // giữ cách mở tab mới
        e.preventDefault();
        chon_o(a, o, s);
      });
      if (s.chon && !o_chon) o_chon = [a, o, s];
    }
    var tieu_de = tao("title", {}, a);
    tieu_de.textContent = o.ma + ": " + s.tang + " tầng kệ, " + s.ho_so + " hồ sơ trong kho, " + s.hop + " hộp/cặp/bìa";
    if (che3d) {
      // Kệ thật: cột đứng, ván từng tầng, hộp hồ sơ xếp trên ván (hai mặt nhìn thấy: mặt trước và mặt bên phải)
      var cao = cao_ke(s), n_tang = Math.max(1, s.tang || 1);
      var x2 = o.x + o.w, y2 = o.y + o.h;
      mat_ke(a, o.x, y2, x2, y2, cao, n_tang, "sd-3d-truoc");
      mat_ke(a, x2, o.y, x2, y2, cao, n_tang, "sd-3d-phai");
      tao("polygon", {points: [pt(o.x, o.y, cao), pt(x2, o.y, cao), pt(x2, y2, cao), pt(o.x, y2, cao)].join(" "),
                      "class": "sd-3d-tren"}, a);
      var q = chieu(o.x + o.w / 2, o.y + o.h / 2, cao), co3 = 14;
      var t1 = tao("text", {x: q[0], y: q[1] + 4, "font-size": co3, "text-anchor": "middle", "class": "sd-nhan"}, a);
      t1.textContent = o.nhan || o.ma;
      var t2 = tao("text", {x: q[0], y: q[1] + 4 + co3 * 0.95, "font-size": co3 * 0.78, "text-anchor": "middle",
                            "class": "sd-phu"}, a);
      t2.textContent = (s.tang || 0) + " tầng";
    } else {
      tao("rect", {x: o.x, y: o.y, width: o.w, height: o.h}, a);
      var cx = o.x + o.w / 2, cy = o.y + o.h / 2, co = Math.max(12, Math.min(19, o.w / 3.2));
      chu(cx, cy - 3, o.nhan || o.ma, co, "sd-nhan", a);
      chu(cx, cy + co, s.ho_so + " hồ sơ", co * 0.78, "sd-phu", a);
    }
  });
  // 3D: đưa chữ (tên dãy, tiêu đề) lên trên cùng để không bị kệ che
  if (che3d) svg.querySelectorAll("text.sd-chu").forEach(function (t) { t.classList.add("sd-chu-3d"); t.parentNode.appendChild(t); });
  if (o_chon) chon_o.apply(null, o_chon);

  // Khung thông tin bên cạnh sơ đồ: dựng bằng createElement/textContent
  function the(ten, lop, noi_dung, cha) {
    var e = document.createElement(ten);
    if (lop) e.className = lop;
    if (noi_dung != null) e.textContent = noi_dung;
    if (cha) cha.appendChild(e);
    return e;
  }
  function lien_ket(href, lop, noi_dung, cha) {
    var e = the("a", lop, noi_dung, cha);
    e.href = href;
    return e;
  }
  function chon_o(a, o, s) {
    svg.querySelectorAll(".sd-dang-chon").forEach(function (x) { x.classList.remove("sd-dang-chon"); });
    a.classList.add("sd-dang-chon");
    var url_vt = function (pk) { return d.url.replace(/0\/?$/, pk + "/"); };
    khung.textContent = "";
    the("div", "sd-tt-nhan", "Vị trí đang chọn", khung);
    the("div", "sd-tt-ma", s.ma || o.ma, khung);
    var so = the("div", "sd-tt-so", null, khung);
    [[s.ho_so, "hồ sơ"], [s.tang, "tầng kệ"], [s.hop, "hộp/cặp/bìa"]].forEach(function (x) {
      var o2 = the("div", "", null, so);
      the("b", "", String(x[0]), o2);
      the("span", "", x[1], o2);
    });
    var nut = the("div", "sd-tt-nut", null, khung);
    lien_ket(url_vt(s.pk), "btn btn-sm btn-primary", "Xem chi tiết kệ", nut);
    if (d.url_tra_cuu) lien_ket(d.url_tra_cuu + "?hop=" + encodeURIComponent(s.ma || o.ma), "btn btn-sm btn-outline-secondary", "Tra cứu hồ sơ ở kệ", nut);
    if (d.url_nhan && s.tang) lien_ket(d.url_nhan.replace(/0\/nhan-qr\/?$/, s.pk + "/nhan-qr/"), "btn btn-sm btn-outline-secondary", "In nhãn QR tầng", nut);
    if ((s.ds_tang || []).length) {
      the("div", "sd-tt-nhan mt-3", "Các tầng kệ", khung);
      var ds = the("ul", "sd-tt-tang list-unstyled m-0", null, khung);
      s.ds_tang.forEach(function (t) {
        var li = the("li", t.chon ? "chon" : "", null, ds);
        var l = lien_ket(url_vt(t.pk), "", null, li);
        the("span", "ma", t.ma, l);
        the("span", "so", t.ho_so + " hồ sơ" + (t.hop ? " · " + t.hop + " hộp" : ""), l);
      });
    }
    if (window.matchMedia("(max-width: 1199.98px)").matches && khung.getBoundingClientRect().top > window.innerHeight)
      khung.scrollIntoView({behavior: "smooth", block: "start"});
  }
  }
})();
