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
  (ve.o || []).forEach(function (o) {
    var s = d.o[o.ma];
    if (!s) return;
    var a = tao("a", {href: d.url.replace(/0\/?$/, s.pk + "/"), "class": "sd-o" + (s.hop || s.ho_so ? " sd-co-hop" : "") + (s.chon ? " sd-chon" : "")});
    var tieu_de = tao("title", {}, a);
    tieu_de.textContent = o.ma + ": " + s.tang + " tầng kệ, " + s.ho_so + " hồ sơ trong kho, " + s.hop + " hộp/cặp/bìa";
    tao("rect", {x: o.x, y: o.y, width: o.w, height: o.h}, a);
    var cx = o.x + o.w / 2, cy = o.y + o.h / 2, co = Math.max(12, Math.min(19, o.w / 3.2));
    chu(cx, cy - 3, o.nhan || o.ma, co, "sd-nhan", a);
    chu(cx, cy + co, s.ho_so + " hồ sơ", co * 0.78, "sd-phu", a);
  });
  }
})();
