// Vẽ sơ đồ mặt bằng kho từ dữ liệu JSON (đã kiểm tra ở máy chủ). Chỉ dùng setAttribute/textContent, không chèn HTML.
// Mỗi <svg data-so-do="ID"> lấy dữ liệu từ <script id="ID" type="application/json"> (json_script của Django).
(function () {
  var NS = "http://www.w3.org/2000/svg";
  document.querySelectorAll("svg[data-so-do]").forEach(function (svg) {
    var nut = document.getElementById(svg.getAttribute("data-so-do"));
    if (nut) ve_so_do(svg, JSON.parse(nut.textContent));
  });

  function ve_so_do(svg, d) {
  var ve = d.ve;
  function tao(ten, thuoc_tinh, cha) {
    var e = document.createElementNS(NS, ten);
    for (var k in thuoc_tinh) e.setAttribute(k, thuoc_tinh[k]);
    (cha || svg).appendChild(e);
    return e;
  }
  function chu(x, y, noi_dung, co, lop, cha) {
    var t = tao("text", {x: x, y: y, "font-size": co, "text-anchor": "middle", "class": lop}, cha);
    t.textContent = noi_dung;
    return t;
  }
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
  var khung = svg.getAttribute("data-khung") && document.getElementById(svg.getAttribute("data-khung"));
  var lon_nhat = 0, o_chon = null;
  for (var m in d.o) lon_nhat = Math.max(lon_nhat, d.o[m].ho_so || 0);
  (ve.o || []).forEach(function (o) {
    var s = d.o[o.ma];
    if (!s) return;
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
    tao("rect", {x: o.x, y: o.y, width: o.w, height: o.h}, a);
    // Ký hiệu kệ trên mặt bằng: khung kép (bề sâu ván), đường chéo, chân kệ ở bốn góc
    var le = Math.max(2, Math.min(4, Math.min(o.w, o.h) / 8)), x2 = o.x + o.w, y2 = o.y + o.h;
    tao("rect", {x: o.x + le, y: o.y + le, width: o.w - 2 * le, height: o.h - 2 * le, "class": "sd-ke-trong"}, a);
    tao("path", {d: "M" + (o.x + le) + " " + (o.y + le) + " L" + (x2 - le) + " " + (y2 - le) +
                    " M" + (x2 - le) + " " + (o.y + le) + " L" + (o.x + le) + " " + (y2 - le), "class": "sd-ke-cheo"}, a);
    [[o.x, o.y], [x2 - le * 1.6, o.y], [o.x, y2 - le * 1.6], [x2 - le * 1.6, y2 - le * 1.6]].forEach(function (g) {
      tao("rect", {x: g[0], y: g[1], width: le * 1.6, height: le * 1.6, "class": "sd-ke-chan"}, a);
    });
    var cx = o.x + o.w / 2, cy = o.y + o.h / 2, co = Math.max(12, Math.min(19, o.w / 3.2));
    chu(cx, cy - 3, o.nhan || o.ma, co, "sd-nhan", a);
    chu(cx, cy + co, s.ho_so + " hồ sơ", co * 0.78, "sd-phu", a);
  });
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
