// Vẽ sơ đồ mặt bằng kho từ dữ liệu JSON (đã kiểm tra ở máy chủ). Chỉ dùng setAttribute/textContent, không chèn HTML.
// Mỗi <svg data-so-do="ID"> lấy dữ liệu từ <script id="ID" type="application/json"> (json_script của Django).
(function () {
  var NS = "http://www.w3.org/2000/svg";
  // Ký hiệu một kệ; dùng chung với trang vẽ sơ đồ (ve_so_do.js) để bản vẽ giống hệt sơ đồ khi xem.
  function ve_ke(a, o, so_ho_so) {
    function tao(ten, thuoc_tinh) {
      var e = document.createElementNS(NS, ten);
      for (var k in thuoc_tinh) e.setAttribute(k, thuoc_tinh[k]);
      a.appendChild(e);
      return e;
    }
    function chu(x, y, noi_dung, co, lop) {
      tao("text", {x: x, y: y, "font-size": co, "text-anchor": "middle", "class": lop}).textContent = noi_dung;
    }
    tao("rect", {x: o.x, y: o.y, width: o.w, height: o.h});
    // Ký hiệu kệ trên mặt bằng: khung kép (bề sâu ván), đường chéo, chân kệ ở bốn góc
    var le = Math.max(2, Math.min(4, Math.min(o.w, o.h) / 8)), x2 = o.x + o.w, y2 = o.y + o.h;
    tao("rect", {x: o.x + le, y: o.y + le, width: o.w - 2 * le, height: o.h - 2 * le, "class": "sd-ke-trong"});
    tao("path", {d: "M" + (o.x + le) + " " + (o.y + le) + " L" + (x2 - le) + " " + (y2 - le) +
                    " M" + (x2 - le) + " " + (o.y + le) + " L" + (o.x + le) + " " + (y2 - le), "class": "sd-ke-cheo"});
    [[o.x, o.y], [x2 - le * 1.6, o.y], [o.x, y2 - le * 1.6], [x2 - le * 1.6, y2 - le * 1.6]].forEach(function (g) {
      tao("rect", {x: g[0], y: g[1], width: le * 1.6, height: le * 1.6, "class": "sd-ke-chan"});
    });
    // Chữ vừa trong lòng kệ: hai dòng (mã kệ, số hồ sơ) không đè lên viền; kệ hẹp chỉ ghi con số.
    var cx = o.x + o.w / 2, cy = o.y + o.h / 2, rong = o.w - 4 * le;
    var co = Math.max(10, Math.min(19, o.w / 3.2, (o.h - 2 * le) / 1.9));
    chu(cx, cy - co * 0.08, o.nhan || o.ma, co, "sd-nhan");
    var phu = so_ho_so + " hồ sơ", co_phu = co * 0.78;
    if (phu.length * co_phu * 0.56 > rong) phu = String(so_ho_so);
    chu(cx, cy + co * 0.86, phu, Math.min(co_phu, rong / Math.max(1, phu.length * 0.56)), "sd-phu");
  }
  window.soDoVeKe = ve_ke;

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
  // Chia sơ đồ theo tầng nhà: mỗi nhãn chữ đậm, cỡ lớn bắt đầu bằng "Tầng ..." mở một dải ngang của bản vẽ.
  // Kho chỉ có một tầng (không có nhãn như vậy) thì vẽ như cũ, không có nút chọn tầng.
  var kx = ve.khung[0], ky = ve.khung[1], kw = ve.khung[2], kh = ve.khung[3];
  var ds_tang = (ve.chu || []).filter(function (c) {
    return c.dam && (c.co || 20) >= 20 && /^T\u1ea7ng\s+\S+/i.test(c.noi_dung || "");
  }).sort(function (a, b) { return a.y - b.y; }).map(function (c, i) {
    return {ten: c.noi_dung, dau: i ? c.y - (c.co || 20) - 8 : ky, so_ke: 0, so_hs: 0};
  });
  ds_tang.forEach(function (t, i) { t.cuoi = i + 1 < ds_tang.length ? ds_tang[i + 1].dau : ky + kh; });
  if (ds_tang.length < 2) ds_tang = [];
  var nhom = ds_tang.map(function (t, i) { return tao("g", {"data-tang": i}); });
  function tang_cua(y) {
    for (var i = ds_tang.length - 1; i >= 0; i--) if (y >= ds_tang[i].dau) return i;
    return 0;
  }
  function cha_theo(y) { return nhom.length ? nhom[tang_cua(y)] : svg; }
  svg.setAttribute("viewBox", ve.khung.join(" "));
  (ve.net || []).forEach(function (n) {
    var m = /M\s*-?[\d.]+[\s,]+(-?[\d.]+)/.exec(n.d || "");
    tao("path", {d: n.d, "stroke-width": n.day || 2, "class": n.mo ? "sd-net-mo" : "sd-net"}, cha_theo(m ? +m[1] : ky));
  });
  (ve.o_trong || []).forEach(function (o) {
    tao("rect", {x: o.x, y: o.y, width: o.w, height: o.h, "class": "sd-o-trong"}, cha_theo(o.y));
  });
  (ve.chu || []).forEach(function (c) {
    var t = tao("text", {x: c.x, y: c.y, "font-size": c.co || 20, "class": "sd-chu" + (c.dam ? " sd-dam" : ""),
                         "text-anchor": c.giua ? "middle" : "start"}, cha_theo(c.y - (c.co || 20) / 2));
    t.textContent = c.noi_dung;
  });
  var khung = svg.getAttribute("data-khung") && document.getElementById(svg.getAttribute("data-khung"));
  var trong_ban_dau = document.createDocumentFragment();
  if (khung) khung.childNodes.forEach(function (n) { trong_ban_dau.appendChild(n.cloneNode(true)); });
  var lon_nhat = 0, o_chon = null, tang_mo = null;
  for (var m in d.o) lon_nhat = Math.max(lon_nhat, d.o[m].ho_so || 0);
  (ve.o || []).forEach(function (o) {
    var s = d.o[o.ma];
    if (!s) return;
    // Mức đậm nhạt theo số hồ sơ (0: trống, 1-4: tăng dần) để nhìn nhanh kệ nào đầy
    var muc = s.ho_so && lon_nhat ? Math.max(1, Math.ceil(s.ho_so * 4 / lon_nhat)) : 0;
    var so_tang = tang_cua(o.y + o.h / 2);
    if (ds_tang.length) { ds_tang[so_tang].so_ke++; ds_tang[so_tang].so_hs += s.ho_so || 0; }
    if (s.chon && tang_mo == null) tang_mo = so_tang;
    var a = tao("a", {href: d.url.replace(/0\/?$/, s.pk + "/"), "data-ma": o.ma, "data-tang": so_tang,
                      "class": "sd-o sd-muc-" + muc + (s.hop || s.ho_so ? " sd-co-hop" : "") + (s.chon ? " sd-chon" : "")},
                  cha_theo(o.y + o.h / 2));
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
    ve_ke(a, o, s.ho_so);
  });
  if (o_chon) chon_o.apply(null, o_chon);
  if (ds_tang.length) dung_nut_tang();

  // Nút chọn tầng: chỉ hiện sơ đồ của tầng đang chọn, khung nhìn thu lại vừa tầng đó.
  function dung_nut_tang() {
    var khoa = "so-do-tang:" + location.pathname + ":" + svg.getAttribute("data-so-do");
    var nho = null;
    try { nho = sessionStorage.getItem(khoa); } catch (e) { /* trình duyệt chặn lưu tạm */ }
    var mo = tang_mo != null ? tang_mo : (nho != null && ds_tang[+nho] ? +nho : 0);
    var thanh = document.createElement("div");
    thanh.className = "sd-tang-nut";
    thanh.setAttribute("role", "group");
    thanh.setAttribute("aria-label", "Chọn tầng nhà để xem sơ đồ");
    var nut = ds_tang.map(function (t, i) {
      var b = document.createElement("button");
      b.type = "button";
      var ten = document.createElement("b");
      ten.textContent = t.ten;
      var so = document.createElement("span"), ke = document.createElement("i");
      ke.textContent = t.so_ke + " kệ · ";
      so.appendChild(ke);
      so.appendChild(document.createTextNode(t.so_hs.toLocaleString("vi-VN") + " hồ sơ"));
      b.appendChild(ten);
      b.appendChild(so);
      b.addEventListener("click", function () {
        mo_tang(i);
        try { sessionStorage.setItem(khoa, String(i)); } catch (e) { /* bỏ qua */ }
      });
      thanh.appendChild(b);
      return b;
    });
    var vo = svg.closest(".so-do-khung") || svg;
    vo.parentNode.insertBefore(thanh, vo);
    function mo_tang(i) {
      var t = ds_tang[i];
      nhom.forEach(function (g, j) { g.style.display = j === i ? "" : "none"; });
      nut.forEach(function (b, j) {
        b.classList.toggle("dang-mo", j === i);
        b.setAttribute("aria-pressed", j === i ? "true" : "false");
      });
      svg.setAttribute("viewBox", [kx, t.dau, kw, t.cuoi - t.dau].join(" "));
      if (vo.scrollLeft) vo.scrollLeft = 0;
      // Kệ đang chọn ở tầng khác thì xoá khung thông tin
      var dang = svg.querySelector(".sd-dang-chon");
      if (khung && dang && +dang.getAttribute("data-tang") !== i) {
        dang.classList.remove("sd-dang-chon");
        khung.textContent = "";
        khung.appendChild(trong_ban_dau.cloneNode(true));
      }
    }
    mo_tang(mo);
  }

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
