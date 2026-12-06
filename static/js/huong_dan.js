// Hướng dẫn theo vai trò: chọn vai trò, rồi từng bước được làm nổi bật ngay trên trang thật kèm chú thích cách nhập.
// Chỉ lưu bước đang dở trong sessionStorage của tab này. Nội dung lấy từ /huong-dan/ (do máy chủ soạn).
(function () {
  var KHOA = "kho-hstl-huong-dan", nut = document.querySelectorAll("[data-mo-huong-dan]");
  if (!nut.length) return;
  var url = nut[0].getAttribute("data-url"), du_lieu = null, trang = null, khung = null, chu_thich = null;

  function doc() { try { return JSON.parse(sessionStorage.getItem(KHOA)) || null; } catch (e) { return null; } }
  function ghi(t) { try { if (t) sessionStorage.setItem(KHOA, JSON.stringify(t)); else sessionStorage.removeItem(KHOA); } catch (e) { /* bỏ qua */ } }
  function tao(ten, lop, chu) { var e = document.createElement(ten); if (lop) e.className = lop; if (chu) e.textContent = chu; return e; }

  function tai(xong) {
    if (du_lieu) return xong(du_lieu);
    fetch(url, { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (j) {
      du_lieu = j.ds || []; xong(du_lieu);
    }).catch(function () { alert("Không tải được hướng dẫn. Thử lại sau."); });
  }

  // Thực hành trên kho thử riêng: máy chủ dựng kho thử rồi chuyển sang trang đầu; hướng dẫn chạy tiếp trên trang thật.
  function thuc_hanh_that(g) {
    var m = document.querySelector('meta[name="csrf-token"]'), f = tao("form"); f.method = "post"; f.action = g.thuc_hanh_that;
    var i = tao("input"); i.type = "hidden"; i.name = "csrfmiddlewaretoken"; i.value = m ? m.content : ""; f.appendChild(i);
    ghi({ vt: g.ma, i: 0 }); document.body.appendChild(f); f.submit();
  }

  // ---- khung chọn vai trò ----
  function dong_khung() { if (khung) { khung.remove(); khung = null; } }
  function mo_khung() {
    tai(function (ds) {
      dong_khung();
      khung = tao("div", "hd-khung-nen");
      var hop = tao("section", "hd-hop"); hop.setAttribute("role", "dialog"); hop.setAttribute("aria-label", "Hướng dẫn sử dụng");
      var dau = tao("div", "hd-hop-dau");
      dau.appendChild(tao("h2", "h5 m-0", "Hướng dẫn sử dụng"));
      var x = tao("button", "btn-close"); x.type = "button"; x.setAttribute("aria-label", "Đóng"); x.onclick = dong_khung; dau.appendChild(x);
      hop.appendChild(dau);
      hop.appendChild(tao("p", "small text-muted", "Chọn việc bạn làm. Hệ thống sẽ chỉ vào từng nút trên trang thật và nói cách nhập. Bạn vẫn tự bấm, hướng dẫn không làm thay."));
      var ds_e = tao("div", "hd-ds");
      ds.forEach(function (g) {
        var b = tao("button", "hd-the"); b.type = "button";
        b.appendChild(tao("span", "hd-the-ten", g.ten));
        if (g.cua_ban) b.appendChild(tao("span", "hd-the-nhan", "Vai trò của bạn"));
        b.appendChild(tao("span", "hd-the-mo-ta", g.mo_ta + " (" + g.buoc.length + " bước)"));
        b.onclick = function () { bat_dau(g.ma, 0); };
        var o = tao("div", "hd-o"); o.appendChild(b);
        if (g.thuc_hanh_that) {
          var tt = tao("button", "btn btn-sm btn-warning hd-thuc-hanh", "Thực hành trên kho thử (làm thật, tự xóa)"); tt.type = "button";
          tt.onclick = function () { thuc_hanh_that(g); };
          o.appendChild(tt);
        } else if (g.thuc_hanh) {
          var th = tao("a", "btn btn-sm btn-warning hd-thuc-hanh", "Thực hành thử (không lưu)"); th.href = g.thuc_hanh;
          o.appendChild(th);
        }
        ds_e.appendChild(o);
      });
      hop.appendChild(ds_e);
      khung.appendChild(hop);
      khung.addEventListener("click", function (ev) { if (ev.target === khung) dong_khung(); });
      document.body.appendChild(khung);
      var dau_tien = hop.querySelector(".hd-the"); if (dau_tien) dau_tien.focus();
    });
  }

  // ---- từng bước ----
  function vai_tro(ma) { for (var i = 0; i < du_lieu.length; i++) if (du_lieu[i].ma === ma) return du_lieu[i]; return null; }
  function bat_dau(ma, i) { dong_khung(); ghi({ vt: ma, i: i }); hien(); }
  function thoat() { ghi(null); go(); }
  function go() {
    if (chu_thich) { chu_thich.remove(); chu_thich = null; }
    var s = document.querySelector(".hd-sang"); if (s) s.remove();
    var mt = document.querySelector(".hd-mui-ten"); if (mt) mt.remove();
    window.removeEventListener("resize", dat_lai); window.removeEventListener("scroll", dat_lai, true);
  }

  function tim(b) {
    if (!b.chon) return null;
    var ds = [];
    try { ds = Array.prototype.slice.call(document.querySelectorAll(b.chon)); } catch (e) { return null; }
    var main = document.getElementById("noi-dung") || document.body;
    ds = ds.filter(function (e) {
      if (e.closest && e.closest("#hd-chu-thich")) return false;
      var r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0;
    });
    if (b.chu) ds = ds.filter(function (e) { return (e.textContent || "").indexOf(b.chu) >= 0; });
    // Khi chữ khớp nhiều phần lồng nhau (ví dụ form chứa nút), lấy phần nhỏ nhất để vòng sáng ôm đúng nút.
    if (b.chu && ds.length > 1) ds = ds.filter(function (e) { return !ds.some(function (o) { return o !== e && e.contains(o); }); });
    return ds[0] || null;
  }

  var hien_tai = null;
  // Vị trí người dùng đã kéo khung hướng dẫn tới (giữ qua các bước và các trang trong phiên).
  var vi_tri_keo = null;
  try { vi_tri_keo = JSON.parse(sessionStorage.getItem("kho-hstl-hd-vitri") || "null"); } catch (e) { vi_tri_keo = null; }
  // Giao của tia đi từ tâm hình chữ nhật r theo hướng (dx, dy) với biên hình chữ nhật.
  function ra_bien(r, dx, dy) {
    var cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    var t = Math.min(dx ? (r.width / 2) / Math.abs(dx) : Infinity, dy ? (r.height / 2) / Math.abs(dy) : Infinity);
    return { x: cx + dx * t, y: cy + dy * t };
  }
  // Mũi tên từ khung hướng dẫn tới chỗ cần bấm; vẽ lại khi cuộn, đổi cỡ hoặc kéo khung.
  function ve_mui_ten() {
    var cu = document.querySelector(".hd-mui-ten");
    var e = hien_tai && hien_tai.e;
    if (!e || !chu_thich || !chu_thich.isConnected) { if (cu) cu.remove(); return; }
    var a = chu_thich.getBoundingClientRect(), r = e.getBoundingClientRect(), le = 6;
    var m = { left: r.left - le, top: r.top - le, width: r.width + 2 * le, height: r.height + 2 * le };
    var ax = a.left + a.width / 2, ay = a.top + a.height / 2, mx = m.left + m.width / 2, my = m.top + m.height / 2;
    var dx = mx - ax, dy = my - ay, d = Math.sqrt(dx * dx + dy * dy);
    var chong = a.left < m.left + m.width && a.right > m.left && a.top < m.top + m.height && a.bottom > m.top;
    if (chong || d < 1) { if (cu) cu.remove(); return; }
    var NS = "http://www.w3.org/2000/svg", svg = cu;
    if (!svg) {
      svg = document.createElementNS(NS, "svg"); svg.setAttribute("class", "hd-mui-ten"); svg.setAttribute("aria-hidden", "true");
      ["vien", "than", "dau-vien", "dau"].forEach(function (k) {
        var el = document.createElementNS(NS, k.indexOf("dau") === 0 ? "polygon" : "line"); el.setAttribute("class", "hd-mt-" + k); svg.appendChild(el);
      });
      document.body.appendChild(svg);
    }
    var bd = ra_bien(a, dx / d, dy / d), kt = ra_bien(m, -dx / d, -dy / d);
    var ux = dx / d, uy = dy / d, n = 12, rong = 8;
    var gx = kt.x - ux * 6, gy = kt.y - uy * 6;               // đỉnh mũi tên, cách chỗ sáng một chút
    var bx = gx - ux * n * 1.6, by = gy - uy * n * 1.6;        // đáy đầu mũi tên
    if ((gx - bd.x) * ux + (gy - bd.y) * uy < n * 1.6 + 6) { svg.remove(); return; }  // quá ngắn thì thôi
    var ds = svg.querySelectorAll("line");
    [ds[0], ds[1]].forEach(function (l) { l.setAttribute("x1", bd.x); l.setAttribute("y1", bd.y); l.setAttribute("x2", bx); l.setAttribute("y2", by); });
    var pts = gx + "," + gy + " " + (bx - uy * rong) + "," + (by + ux * rong) + " " + (bx + uy * rong) + "," + (by - ux * rong);
    svg.querySelectorAll("polygon").forEach(function (g) { g.setAttribute("points", pts); });
  }
  function ap_vi_tri_keo() {
    if (!chu_thich || !vi_tri_keo) return;
    var c = chu_thich.getBoundingClientRect();
    var l = Math.min(Math.max(0, vi_tri_keo.l), Math.max(0, window.innerWidth - Math.min(c.width, 80)));
    var t = Math.min(Math.max(0, vi_tri_keo.t), Math.max(0, window.innerHeight - 40));
    chu_thich.classList.remove("hd-ct-giua");
    chu_thich.style.left = l + "px"; chu_thich.style.top = t + "px"; chu_thich.style.bottom = "auto"; chu_thich.style.transform = "none";
    ve_mui_ten();
  }
  function cho_keo(khung_ct) {
    var dang = null;
    khung_ct.addEventListener("pointerdown", function (ev) {
      if (ev.button > 0 || (ev.target.closest && ev.target.closest("button, a, input, select, textarea"))) return;
      var c = khung_ct.getBoundingClientRect();
      dang = { dx: ev.clientX - c.left, dy: ev.clientY - c.top, id: ev.pointerId };
      try { khung_ct.setPointerCapture(ev.pointerId); } catch (e) { /* bỏ qua */ }
      khung_ct.classList.add("hd-dang-keo");
      ev.preventDefault();
    });
    khung_ct.addEventListener("pointermove", function (ev) {
      if (!dang) return;
      vi_tri_keo = { l: ev.clientX - dang.dx, t: ev.clientY - dang.dy };
      ap_vi_tri_keo();
    });
    function tha() {
      if (!dang) return;
      dang = null; khung_ct.classList.remove("hd-dang-keo");
      try { sessionStorage.setItem("kho-hstl-hd-vitri", JSON.stringify(vi_tri_keo)); } catch (e) { /* bỏ qua */ }
    }
    khung_ct.addEventListener("pointerup", tha); khung_ct.addEventListener("pointercancel", tha);
    khung_ct.addEventListener("dblclick", function (ev) {
      if (ev.target.closest && ev.target.closest("button, a")) return;
      vi_tri_keo = null;
      try { sessionStorage.removeItem("kho-hstl-hd-vitri"); } catch (e) { /* bỏ qua */ }
      khung_ct.style.transform = ""; dat_lai(); ve_mui_ten();
      if (!hien_tai || !hien_tai.e) khung_ct.classList.add("hd-ct-giua");
    });
  }
  function dat_lai() { if (hien_tai) dat_vong(hien_tai.e, hien_tai.b); }

  function dat_vong(e, b) {
    var s = document.querySelector(".hd-sang");
    if (!e) { if (s) s.remove(); return; }
    if (!s) { s = tao("div", "hd-sang"); s.setAttribute("aria-hidden", "true"); document.body.appendChild(s); }
    var r = e.getBoundingClientRect(), le = 6;
    s.style.top = (r.top - le) + "px"; s.style.left = (r.left - le) + "px";
    s.style.width = (r.width + 2 * le) + "px"; s.style.height = (r.height + 2 * le) + "px";
    if (chu_thich && !vi_tri_keo) {
      var c = chu_thich.getBoundingClientRect(), vh = window.innerHeight, vw = window.innerWidth;
      var kc = 44, duoi = r.bottom + le + kc, top = duoi + c.height < vh ? duoi : Math.max(8, r.top - le - kc - c.height);  // chừa chỗ cho mũi tên
      var left = Math.min(Math.max(8, r.left), Math.max(8, vw - c.width - 8));
      if (vw < 600) { left = 8; }
      // Màn hình rộng, còn chỗ bên phải chỗ cần bấm: đặt khung bên phải để không che các ô bên dưới.
      var kn = e.closest ? e.closest("form") : null, phai = Math.max(r.right, kn ? kn.getBoundingClientRect().right : 0);
      if (vw >= 900 && vw - phai - le >= c.width + kc + 16) {
        left = phai + le + kc;
        top = Math.min(Math.max(8, r.top), Math.max(8, vh - c.height - 8));
      }
      chu_thich.style.top = top + "px"; chu_thich.style.left = left + "px"; chu_thich.style.bottom = "auto";
    }
    ve_mui_ten();
  }

  // nhay = true khi vừa mở trang: nếu trang hiện tại không phải trang của bước đang dở nhưng khớp một bước khác của
  // cùng hướng dẫn (người dùng tự bấm sang trang đó), nhảy tới bước ấy thay vì nói "làm ở trang khác".
  function hien(nhay) {
    go();
    var t = doc(); if (!t) return;
    tai(function () {
      var g = vai_tro(t.vt); if (!g) { ghi(null); return; }
      var i = Math.max(0, Math.min(t.i, g.buoc.length - 1)), b = g.buoc[i];
      var dung_trang = new RegExp(b.khop).test(location.pathname);
      if (nhay && !dung_trang) {
        var j, tim_j = -1;
        for (j = i + 1; j < g.buoc.length && tim_j < 0; j++) if (new RegExp(g.buoc[j].khop).test(location.pathname)) tim_j = j;
        for (j = 0; j < i && tim_j < 0; j++) if (new RegExp(g.buoc[j].khop).test(location.pathname)) tim_j = j;
        if (tim_j >= 0) { i = tim_j; b = g.buoc[i]; dung_trang = true; ghi({ vt: g.ma, i: i }); }
      }
      chu_thich = tao("aside", "hd-chu-thich"); chu_thich.id = "hd-chu-thich";
      chu_thich.setAttribute("role", "dialog"); chu_thich.setAttribute("aria-live", "polite"); chu_thich.setAttribute("aria-label", "Hướng dẫn: " + g.ten);
      var dau = tao("div", "hd-ct-dau");
      dau.appendChild(tao("span", "hd-ct-vt", g.ten + " · Bước " + (i + 1) + "/" + g.buoc.length));
      var x = tao("button", "btn-close"); x.type = "button"; x.setAttribute("aria-label", "Thoát hướng dẫn"); x.onclick = thoat; dau.appendChild(x);
      chu_thich.appendChild(dau);
      chu_thich.appendChild(tao("div", "hd-ct-tieu-de", b.tieu_de));
      chu_thich.appendChild(tao("p", "hd-ct-noi", b.noi));
      if (b.nhap && b.nhap.length) {
        chu_thich.appendChild(tao("div", "hd-ct-nhap-tieu-de", "Cách nhập"));
        var ul = tao("ul", "hd-ct-nhap"); b.nhap.forEach(function (n) { ul.appendChild(tao("li", "", n)); }); chu_thich.appendChild(ul);
      }
      // Đang ở trang danh sách còn bước nằm ở trang chi tiết: chỉ vào mục cần bấm để mở trang chi tiết.
      var tren_ds = !dung_trang && !!b.trang_chon && location.pathname === b.url;
      var e = dung_trang ? tim(b) : (tren_ds ? tim({ chon: b.trang_chon, chu: b.trang_chu }) : null);
      if (tren_ds) {
        chu_thich.appendChild(tao("p", "hd-ct-luu-y", b.trang_noi || "Mở mục cần làm từ danh sách này."));
      } else if (!dung_trang) {
        chu_thich.appendChild(tao("p", "hd-ct-luu-y", "Bước này làm ở một trang khác."));
      } else if (!e && b.chon) {
        chu_thich.appendChild(tao("p", "hd-ct-luu-y", b.khi ? b.khi : "Chưa thấy phần này trên trang. Có thể bạn chưa có quyền hoặc hồ sơ chưa ở bước này."));
      }
      var hang = tao("div", "hd-ct-nut");
      var truoc = tao("button", "btn btn-sm btn-outline-secondary", "Trước"); truoc.type = "button"; truoc.disabled = i === 0;
      truoc.onclick = function () { chuyen(g, i - 1); };
      hang.appendChild(truoc);
      if (!dung_trang && !tren_ds) {
        var mo = tao("a", "btn btn-sm btn-success", "Mở trang này"); mo.href = b.url; hang.appendChild(mo);
      }
      var tiep = tao("button", "btn btn-sm " + (dung_trang || tren_ds ? "btn-success" : "btn-outline-secondary"), i === g.buoc.length - 1 ? "Xong" : "Bước tiếp");
      tiep.type = "button";
      tiep.onclick = function () { if (i === g.buoc.length - 1) thoat(); else chuyen(g, i + 1); };
      hang.appendChild(tiep);
      var ds_b = tao("button", "btn btn-sm btn-link", "Chọn vai trò khác"); ds_b.type = "button"; ds_b.onclick = function () { go(); ghi(null); mo_khung(); };
      hang.appendChild(ds_b);
      chu_thich.appendChild(hang);
      document.body.appendChild(chu_thich);
      chu_thich.title = "Kéo để di chuyển khung này. Bấm đúp để đặt lại vị trí.";
      cho_keo(chu_thich);
      hien_tai = { e: e, b: b };
      if (e) {
        e.scrollIntoView({ block: "center", behavior: "smooth" });
        window.addEventListener("resize", dat_lai); window.addEventListener("scroll", dat_lai, true);
        setTimeout(dat_lai, 350);
        dat_vong(e, b);
      } else {
        chu_thich.classList.add("hd-ct-giua");
      }
      ap_vi_tri_keo();
    });
  }

  function chuyen(g, i) {
    ghi({ vt: g.ma, i: i });
    var b = g.buoc[i];
    if (new RegExp(b.khop).test(location.pathname)) hien(); else hien();
  }

  document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") { if (khung) dong_khung(); else if (chu_thich) thoat(); } });
  Array.prototype.forEach.call(nut, function (n) { n.addEventListener("click", function (ev) { ev.preventDefault(); ghi(null); go(); mo_khung(); }); });
  if (doc()) hien(true);
})();
