// Ô chọn có gõ tìm kiếm: thay giao diện các <select class="form-select"> dài (nhiều mục hoặc tên dài)
// bằng nút hiện đủ tên mục đang chọn và bảng chọn có ô tìm. Ô <select> gốc vẫn nằm trong form nên
// dữ liệu gửi đi, kiểm tra "bắt buộc" và các onchange cũ không đổi. Không dùng thư viện ngoài.
// Tìm không phân biệt hoa/thường và dấu tiếng Việt ("ke toan" khớp "Kế toán"; "d" khớp "đ"); gõ nhiều
// từ thì mục phải chứa đủ các từ, theo thứ tự bất kỳ. Bỏ qua ô có data-khong-tim; ép dùng với data-tim.
(function () {
  "use strict";
  var SO_MUC_TOI_THIEU = 8, DO_DAI_TEN = 60, dem = 0, dangMo = null;

  function boDau(s) {
    return (s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D")
      .toLowerCase().replace(/\s+/g, " ").trim();
  }

  function canTim(sel) {
    if (sel.multiple || sel.hasAttribute("data-khong-tim") || sel.closest(".chon-tim")) return false;
    if (sel.hasAttribute("data-tim")) return true;
    if (sel.options.length >= SO_MUC_TOI_THIEU) return true;
    for (var i = 0; i < sel.options.length; i++) if (sel.options[i].text.length > DO_DAI_TEN) return true;
    return false;
  }

  function lamMoi(sel) {
    if (!canTim(sel)) return;
    var id = "chon-tim-" + (++dem);
    var vo = document.createElement("div");
    vo.className = "chon-tim";
    sel.parentNode.insertBefore(vo, sel);
    vo.appendChild(sel);
    sel.classList.add("chon-tim-goc");
    sel.setAttribute("tabindex", "-1");
    sel.setAttribute("aria-hidden", "true");

    var nut = document.createElement("button");
    nut.type = "button";
    nut.className = "form-select chon-tim-nut" + (sel.classList.contains("form-select-sm") ? " form-select-sm" : "");
    nut.setAttribute("aria-haspopup", "listbox");
    nut.setAttribute("aria-expanded", "false");
    var nhan = sel.id ? document.querySelector('label[for="' + sel.id + '"]') : null;
    var tenO = sel.getAttribute("aria-label") || (nhan ? nhan.textContent.replace(/\s*\*\s*$/, "").trim() : "");
    if (sel.id) { nut.id = sel.id + "-nut"; if (nhan) nhan.setAttribute("for", nut.id); }
    vo.appendChild(nut);

    var bang = document.createElement("div");
    bang.className = "chon-tim-bang";
    bang.hidden = true;
    bang.innerHTML = '<div class="chon-tim-dau"><span class="chon-tim-tieu-de"></span>' +
      '<button type="button" class="btn-close" aria-label="Đóng"></button></div>' +
      '<input type="search" class="form-control chon-tim-o" autocomplete="off" spellcheck="false" role="combobox" ' +
      'aria-autocomplete="list" aria-expanded="true" placeholder="Gõ để tìm (mã, tên…), không cần dấu">' +
      '<div class="chon-tim-dem small text-muted" aria-live="polite"></div>' +
      '<ul class="chon-tim-ds" role="listbox" id="' + id + '"></ul>';
    vo.appendChild(bang);
    var o = bang.querySelector(".chon-tim-o"), ds = bang.querySelector(".chon-tim-ds"),
        demEl = bang.querySelector(".chon-tim-dem");
    bang.querySelector(".chon-tim-tieu-de").textContent = tenO || "Chọn";
    o.setAttribute("aria-controls", id);
    if (tenO) { o.setAttribute("aria-label", "Tìm trong " + tenO); ds.setAttribute("aria-label", tenO); }

    var muc = [], hien = [], chiSo = -1;

    function dungDs() {
      ds.innerHTML = ""; muc = [];
      Array.prototype.forEach.call(sel.options, function (op, i) {
        var nhom = op.parentNode.tagName === "OPTGROUP" ? op.parentNode.label : "";
        var li = document.createElement("li");
        li.className = "chon-tim-muc" + (op.disabled ? " bi-khoa" : "");
        li.id = id + "-" + i;
        li.setAttribute("role", "option");
        li.textContent = op.text;
        if (op.disabled) li.setAttribute("aria-disabled", "true");
        muc.push({ li: li, op: op, nhom: nhom, khoa: boDau(op.text + " " + nhom), trong: op.value === "" });
      });
      var nhomTruoc = null;
      muc.forEach(function (m) {
        if (m.nhom && m.nhom !== nhomTruoc) {
          var h = document.createElement("li");
          h.className = "chon-tim-nhom"; h.setAttribute("role", "presentation"); h.textContent = m.nhom;
          m.dauNhom = h; ds.appendChild(h);
        }
        nhomTruoc = m.nhom;
        ds.appendChild(m.li);
      });
    }

    function capNhatNut() {
      var op = sel.options[sel.selectedIndex];
      var chu = op ? op.text : "";
      nut.textContent = chu || "—";
      nut.classList.toggle("chua-chon", !op || op.value === "");
      nut.title = chu;
      nut.disabled = sel.disabled;
    }

    function loc() {
      var tu = boDau(o.value).split(" ").filter(Boolean);
      hien = [];
      var nhomCo = {};
      muc.forEach(function (m) {
        var khop = tu.every(function (t) { return m.khoa.indexOf(t) >= 0; }) && !(tu.length && m.trong);
        m.li.hidden = !khop;
        m.li.setAttribute("aria-selected", m.op.selected ? "true" : "false");
        if (khop) { if (!m.op.disabled) hien.push(m); if (m.nhom) nhomCo[m.nhom] = true; }
      });
      muc.forEach(function (m) { if (m.dauNhom) m.dauNhom.hidden = !nhomCo[m.nhom]; });
      var tong = muc.filter(function (m) { return !m.trong; }).length,
          so = hien.filter(function (m) { return !m.trong; }).length;
      demEl.textContent = tu.length ? (so ? "Tìm thấy " + so + "/" + tong + " mục" : "Không có mục nào khớp")
                                    : tong + " mục";
      var chon = -1;
      hien.forEach(function (m, i) { if (m.op.selected && chon < 0) chon = i; });
      danhDau(tu.length ? (hien.length ? 0 : -1) : chon, !tu.length);
    }

    function danhDau(i, giuaKhung) {
      if (chiSo >= 0 && hien[chiSo]) hien[chiSo].li.classList.remove("dang-tro");
      chiSo = i;
      if (i >= 0 && hien[i]) {
        hien[i].li.classList.add("dang-tro");
        o.setAttribute("aria-activedescendant", hien[i].li.id);
        var li = hien[i].li, top = li.offsetTop, h = ds.clientHeight;
        if (giuaKhung) ds.scrollTop = top - h / 2 + li.offsetHeight / 2;
        else if (top < ds.scrollTop) ds.scrollTop = top;
        else if (top + li.offsetHeight > ds.scrollTop + h) ds.scrollTop = top + li.offsetHeight - h;
      } else o.removeAttribute("aria-activedescendant");
    }

    function mo() {
      if (sel.disabled) return;
      if (dangMo && dangMo !== dong) dangMo(false);
      dungDs();
      bang.hidden = false;
      vo.classList.add("dang-mo");
      document.documentElement.classList.add("chon-tim-dang-mo");
      nut.setAttribute("aria-expanded", "true");
      o.value = "";
      loc();
      o.focus();
      dangMo = dong;
    }

    function dong(traFocus) {
      if (bang.hidden) return;
      bang.hidden = true;
      vo.classList.remove("dang-mo");
      document.documentElement.classList.remove("chon-tim-dang-mo");
      nut.setAttribute("aria-expanded", "false");
      if (dangMo === dong) dangMo = null;
      if (traFocus !== false) nut.focus();
    }

    function chon(m) {
      if (!m || m.op.disabled) return;
      var doi = !m.op.selected;
      sel.value = m.op.value;
      m.op.selected = true;
      capNhatNut();
      dong();
      if (doi) {
        sel.dispatchEvent(new Event("input", { bubbles: true }));
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      }
    }

    nut.addEventListener("click", function () { bang.hidden ? mo() : dong(); });
    nut.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "Enter" || e.key === " ") { e.preventDefault(); mo(); }
      else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) { mo(); o.value = e.key; loc(); e.preventDefault(); }
    });
    o.addEventListener("input", loc);
    o.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); danhDau(Math.min(chiSo + 1, hien.length - 1)); }
      else if (e.key === "ArrowUp") { e.preventDefault(); danhDau(Math.max(chiSo - 1, 0)); }
      else if (e.key === "Enter") { e.preventDefault(); chon(hien[chiSo]); }
      else if (e.key === "Escape") { e.preventDefault(); dong(); }
      else if (e.key === "Tab") dong(false);
    });
    bang.querySelector(".btn-close").addEventListener("click", function () { dong(); });
    ds.addEventListener("mousedown", function (e) { e.preventDefault(); });  // giữ focus ở ô tìm
    ds.addEventListener("click", function (e) {
      var li = e.target.closest(".chon-tim-muc");
      if (!li) return;
      for (var i = 0; i < muc.length; i++) if (muc[i].li === li) { chon(muc[i]); break; }
    });
    sel.addEventListener("change", capNhatNut);
    if (sel.form) sel.form.addEventListener("reset", function () { setTimeout(capNhatNut, 0); });
    // Trình duyệt báo "bắt buộc" trên ô gốc bị ẩn: chuyển sự chú ý sang nút.
    sel.addEventListener("invalid", function () { nut.classList.add("is-invalid"); nut.focus(); });
    sel.addEventListener("change", function () { nut.classList.remove("is-invalid"); });
    if (sel.classList.contains("is-invalid")) nut.classList.add("is-invalid");
    capNhatNut();
  }

  document.addEventListener("mousedown", function (e) {
    if (dangMo && !e.target.closest(".chon-tim.dang-mo")) dangMo(false);
  });
  document.addEventListener("touchstart", function (e) {
    if (dangMo && !e.target.closest(".chon-tim.dang-mo")) dangMo(false);
  }, { passive: true });

  function batDau() { document.querySelectorAll("select.form-select").forEach(lamMoi); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", batDau);
  else batDau();
  window.chonTim = { lamMoi: lamMoi, boDau: boDau };
})();
