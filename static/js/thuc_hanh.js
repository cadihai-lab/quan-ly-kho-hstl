// Thực hành mô phỏng: toàn bộ chạy trong trình duyệt, không gửi gì về máy chủ (không có fetch/XHR/form submit).
(function () {
  var le = document.getElementById("th-du-lieu"), tat_ca = document.getElementById("th-tat-ca");
  var kb = le ? JSON.parse(le.textContent) : null, i = 0, xong = false;
  var el = function (id) { return document.getElementById(id); };
  function tao(ten, lop, chu) { var e = document.createElement(ten); if (lop) e.className = lop; if (chu) e.textContent = chu; return e; }
  function bo_dau(s) { return s.normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D"); }

  var lu = {};  // mọi giá trị người học đã nhập, để các màn hình sau hiện lại như trang thật
  function dinh_dang(t, v) {
    if (t && t.kieu === "ngay_chon" && /^\d{4}-\d{2}-\d{2}$/.test(v)) return v.split("-").reverse().join("/");
    return v;
  }
  function the(chu) { return (chu || "").replace(/\{(\w+)\}/g, function (m, k) { return lu[k] !== undefined ? lu[k] : "…"; }); }

  function kiem(t, v) {
    v = (v || "").trim();
    if (!v) return t.bat_buoc ? "Chưa nhập \"" + t.nhan + "\" (ô có dấu * là bắt buộc)." : "";
    if (t.kieu === "so" && !/^\d+$/.test(v)) return "\"" + t.nhan + "\" chỉ gõ chữ số.";
    if (t.kieu === "ngay" && !/^(\d{1,2}\/)?(\d{1,2}\/)?\d{4}$/.test(v)) return "\"" + t.nhan + "\": gõ dạng 15/03/2024, 03/2024 hoặc 2024.";
    if (t.khong_dau && (bo_dau(v) !== v || /\s/.test(v))) return "\"" + t.nhan + "\": ngắn, không dấu, không khoảng trắng.";
    return "";
  }

  var BUOC_LAP = ["1. Đang lập", "2. Đã kết thúc", "3. Trong đợt nộp lưu, phòng chưa gửi", "4. Lưu trữ nhập, kiểm soát, phê duyệt", "5. Đã phê duyệt, vào kho"];

  function ve() {
    var b = kb.buoc[i], f = el("th-man"); f.innerHTML = "";
    el("th-tien-do").textContent = kb.ten + " · Bước " + (i + 1) + "/" + kb.buoc.length;
    el("th-thanh").style.width = (i / kb.buoc.length * 100) + "%";
    el("th-tieu-de").textContent = b.tieu_de; el("th-noi").textContent = b.noi; el("th-nhac").textContent = "";
    el("th-man-ten").textContent = "Màn hình giả lập · " + b.man;
    if (b.h1) f.appendChild(tao("h1", "h5 mb-1", the(b.h1)));
    if (b.phu) f.appendChild(tao("div", "small text-muted mb-2", the(b.phu)));
    if (b.buoc_lap) {
      var ol = tao("ol", "d-flex flex-wrap gap-1 list-unstyled mb-2 small");
      BUOC_LAP.forEach(function (c, k) { ol.appendChild(tao("li", "badge " + (k + 1 === b.buoc_lap ? "text-bg-primary" : "text-bg-light"), c)); });
      f.appendChild(ol);
    }
    if (b.thong_bao) f.appendChild(tao("div", b.thong_bao.lop, the(b.thong_bao.noi)));
    if (b.chu_y) f.appendChild(tao("p", "small text-muted", b.chu_y));
    if (b.bang) {
      if (b.bang.tieu) f.appendChild(tao("h2", "h6", b.bang.tieu));
      var bo = tao("div", "table-responsive"), t = tao("table", "table table-sm bg-white bang-gon"), h = tao("tr");
      b.bang.cot.forEach(function (c) { h.appendChild(tao("th", "", c)); });
      t.appendChild(tao("thead")).appendChild(h);
      var tb = tao("tbody"), dong = b.bang.dong || [];
      if (!dong.length) { var r0 = tao("tr"), c0 = tao("td", "text-muted", b.bang.trong || "Chưa có dòng nào."); c0.colSpan = b.bang.cot.length; r0.appendChild(c0); tb.appendChild(r0); }
      dong.forEach(function (d) {
        var r = tao("tr");
        d.forEach(function (x) {
          var td = tao("td"), tx = the(x);
          if (tx === "Bỏ dòng") td.appendChild(tao("span", "small text-danger", tx));
          else if (tx === "Hủy dòng") td.appendChild(tao("span", "small text-danger", tx));
          else td.textContent = tx;
          r.appendChild(td);
        });
        tb.appendChild(r);
      });
      t.appendChild(tb); bo.appendChild(t); f.appendChild(bo);
    }
    var kv = tao("div", b.truong && b.truong.length ? "col-md-9" : "");
    (b.truong || []).forEach(function (t) {
      var g = tao("div", "mb-3"), l = tao("label", "form-label", t.nhan + (t.bat_buoc ? " *" : "")), c;
      l.htmlFor = "th-" + t.ten;
      if (t.kieu === "chon") {
        c = tao("select", "form-select");
        if (!t.san) c.appendChild(new Option("---------", ""));
        t.tuy_chon.forEach(function (o) { c.appendChild(new Option(o, o)); });
        if (t.san) c.value = t.san;
      } else if (t.kieu === "nhieu_dong") {
        c = tao("textarea", "form-control"); c.rows = 3; c.placeholder = t.mau || ""; if (t.san) c.value = the(t.san);
      } else if (t.kieu === "ngay_chon") {
        c = tao("input", "form-control"); c.type = "date";
      } else {
        c = tao("input", "form-control"); c.type = "text"; c.placeholder = t.mau || ""; c.autocomplete = "off"; if (t.san) c.value = the(t.san);
      }
      c.id = "th-" + t.ten; c.name = t.ten; g.appendChild(l); g.appendChild(c);
      if (t.tro_giup) g.appendChild(tao("div", "form-text", t.tro_giup));
      kv.appendChild(g);
    });
    f.appendChild(kv);
    var hang = tao("div", "d-flex gap-2 flex-wrap");
    b.nut.forEach(function (n) {
      var bt = tao("button", n.lop || ("btn " + (n.dung ? "btn-success" : "btn-outline-secondary")), n.nhan); bt.type = "button";
      bt.onclick = function () { bam(b, n); }; hang.appendChild(bt);
    });
    f.appendChild(hang);
    var dau = f.querySelector("input,select,textarea"); if (dau) dau.focus();
  }

  function bam(b, n) {
    var nhac = el("th-nhac");
    if (!n.dung) { nhac.textContent = n.sai || "Chưa phải nút cần bấm ở bước này."; return; }
    var gt = {}, loi = "";
    (b.truong || []).forEach(function (t) {
      var v = el("th-" + t.ten).value; gt[t.ten] = v.trim();
      if (!loi) loi = kiem(t, v);
    });
    if (!loi) (b.truong || []).forEach(function (t) { if (!loi && t.khac && gt[t.ten] === gt[t.khac]) loi = "\"" + t.nhan + "\" không được trùng ô trên."; });
    if (loi) { nhac.textContent = loi; return; }
    (b.truong || []).forEach(function (t) { lu[t.ten] = dinh_dang(t, gt[t.ten]); });
    i++;
    if (i >= kb.buoc.length) hoan_tat(); else ve();
  }

  function hoan_tat() {
    xong = true; el("th-thanh").style.width = "100%";
    el("th-tien-do").textContent = kb.ten + " · Hoàn thành";
    el("th-tieu-de").textContent = "Bạn đã làm xong các bước";
    el("th-noi").textContent = "Mọi thứ vừa nhập chỉ nằm trên màn hình này và đã bị bỏ đi, kho thật không bị thay đổi. Muốn tập lại thì bấm \"Làm lại từ đầu\".";
    el("th-nhac").textContent = ""; el("th-man-ten").textContent = "Màn hình giả lập";
    var f = el("th-man"); f.innerHTML = ""; f.appendChild(tao("div", "alert alert-success mb-0", "Hoàn thành. Dữ liệu thử không được lưu."));
  }

  el("th-man").addEventListener("submit", function (e) { e.preventDefault(); });
  el("th-lai").onclick = function () { lu = {}; i = 0; xong = false; ve(); };
  if (tat_ca) {
    // Trang chung: chọn việc muốn tập ngay trong trang, không chuyển trang.
    var moi = JSON.parse(tat_ca.textContent);
    Array.prototype.forEach.call(document.querySelectorAll("[data-th-chon]"), function (n) {
      n.addEventListener("click", function () {
        kb = moi[n.getAttribute("data-th-chon")]; lu = {}; i = 0; xong = false;
        document.getElementById("th-hop").hidden = false; document.getElementById("th-chua-chon").hidden = true;
        ve(); document.getElementById("th-hop").scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });
    var thoat = document.querySelector("#th-goc a[href]"); if (thoat) thoat.hidden = true;
    return;
  }
  window.addEventListener("beforeunload", function () { /* không lưu gì */ });
  ve();
})();
