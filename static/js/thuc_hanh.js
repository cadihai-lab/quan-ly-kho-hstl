// Thực hành mô phỏng: toàn bộ chạy trong trình duyệt, không gửi gì về máy chủ (không có fetch/XHR/form submit).
(function () {
  var le = document.getElementById("th-du-lieu"), tat_ca = document.getElementById("th-tat-ca");
  var kb = le ? JSON.parse(le.textContent) : null, i = 0, xong = false;
  var el = function (id) { return document.getElementById(id); };
  function tao(ten, lop, chu) { var e = document.createElement(ten); if (lop) e.className = lop; if (chu) e.textContent = chu; return e; }
  function bo_dau(s) { return s.normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D"); }

  function kiem(t, v) {
    v = (v || "").trim();
    if (!v) return "Chưa nhập \"" + t.nhan + "\".";
    if (t.kieu === "so" && !/^\d+$/.test(v)) return "\"" + t.nhan + "\" chỉ gõ chữ số.";
    if (t.kieu === "ngay" && !/^(\d{1,2}\/)?(\d{1,2}\/)?\d{4}$/.test(v)) return "\"" + t.nhan + "\": gõ dạng 15/03/2026, 03/2026 hoặc 2026.";
    if (t.khong_dau && (bo_dau(v) !== v || /\s/.test(v))) return "\"" + t.nhan + "\": ngắn, không dấu, không khoảng trắng.";
    return "";
  }

  function ve() {
    var b = kb.buoc[i], f = el("th-man"); f.innerHTML = "";
    el("th-tien-do").textContent = kb.ten + " · Bước " + (i + 1) + "/" + kb.buoc.length;
    el("th-thanh").style.width = (i / kb.buoc.length * 100) + "%";
    el("th-tieu-de").textContent = b.tieu_de; el("th-noi").textContent = b.noi; el("th-nhac").textContent = "";
    el("th-man-ten").textContent = "Màn hình giả lập · " + b.man;
    if (b.bang) {
      var t = tao("table", "table table-sm"), h = tao("tr"); b.bang.cot.forEach(function (c) { h.appendChild(tao("th", "", c)); });
      t.appendChild(tao("thead")).appendChild(h);
      var tb = tao("tbody");
      if (!b.bang.dong.length) { var r0 = tao("tr"), c0 = tao("td", "text-muted", "Chưa có dòng nào."); c0.colSpan = b.bang.cot.length; r0.appendChild(c0); tb.appendChild(r0); }
      b.bang.dong.forEach(function (d) { var r = tao("tr"); d.forEach(function (x) { r.appendChild(tao("td", "", x)); }); tb.appendChild(r); });
      t.appendChild(tb); f.appendChild(t);
    }
    (b.truong || []).forEach(function (t) {
      var g = tao("div", "mb-3"), l = tao("label", "form-label", t.nhan), c;
      l.htmlFor = "th-" + t.ten;
      if (t.kieu === "chon") {
        c = tao("select", "form-select"); c.appendChild(new Option("--- chọn ---", ""));
        t.tuy_chon.forEach(function (o) { c.appendChild(new Option(o, o)); });
      } else { c = tao("input", "form-control"); c.type = "text"; c.placeholder = t.mau || ""; c.autocomplete = "off"; }
      c.id = "th-" + t.ten; c.name = t.ten; g.appendChild(l); g.appendChild(c); f.appendChild(g);
    });
    var hang = tao("div", "d-flex gap-2 flex-wrap");
    b.nut.forEach(function (n) {
      var bt = tao("button", "btn " + (n.dung ? "btn-success" : "btn-outline-secondary"), n.nhan); bt.type = "button";
      bt.onclick = function () { bam(b, n); }; hang.appendChild(bt);
    });
    f.appendChild(hang);
    var dau = f.querySelector("input,select,button"); if (dau) dau.focus();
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
  el("th-lai").onclick = function () { i = 0; xong = false; ve(); };
  if (tat_ca) {
    // Trang chung: chọn việc muốn tập ngay trong trang, không chuyển trang.
    var moi = JSON.parse(tat_ca.textContent);
    Array.prototype.forEach.call(document.querySelectorAll("[data-th-chon]"), function (n) {
      n.addEventListener("click", function () {
        kb = moi[n.getAttribute("data-th-chon")]; i = 0; xong = false;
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
