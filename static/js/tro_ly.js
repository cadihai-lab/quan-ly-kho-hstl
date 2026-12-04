// Trợ lý lưu trữ: khung chat gửi câu hỏi tới /tro-ly/hoi/ và hiện câu trả lời.
// Nội dung từ máy chủ luôn được chèn bằng textContent (không innerHTML) để tránh chèn mã.
// Lịch sử chỉ giữ trong sessionStorage của tab này; đóng trình duyệt là mất, máy chủ không lưu.
(function () {
  var goc = document.getElementById("tro-ly");
  if (!goc) return;
  var URL_HOI = goc.dataset.url, CSRF = goc.dataset.csrf, KHOA = "tro-ly-" + goc.dataset.nguoi;
  var nut = document.getElementById("tro-ly-mo"), khung = document.getElementById("tro-ly-khung");
  var noi = document.getElementById("tro-ly-noi-dung"), form = document.getElementById("tro-ly-form");
  var o = document.getElementById("tro-ly-cau");
  var lich_su = [];

  // ---- Đọc to câu trả lời: giọng tiếng Việt cài sẵn trên máy (Windows "Microsoft An", Android...). Không gửi gì ra ngoài.
  var tts = window.speechSynthesis, nut_doc = document.getElementById("tro-ly-doc"), KHOA_DOC = "tro-ly-doc-to";
  var doc_to = false, giong = null;
  function tim_giong() {
    if (!tts) return null;
    var ds = tts.getVoices().filter(function (v) { return /^vi([-_]|$)/i.test(v.lang); });
    // Ưu tiên giọng cài trên máy (localService) để chắc chắn chạy offline.
    ds.sort(function (a, b) { return (b.localService ? 1 : 0) - (a.localService ? 1 : 0); });
    return ds[0] || null;
  }
  function cap_nhat_nut_doc() {
    if (!nut_doc) return;
    nut_doc.hidden = !tts;
    nut_doc.textContent = "Đọc to: " + (doc_to ? "bật" : "tắt");
    nut_doc.setAttribute("aria-pressed", doc_to ? "true" : "false");
  }
  function doc(kq) {
    if (!doc_to || !tts) return;
    tts.cancel();
    giong = giong || tim_giong();
    if (!giong) return;
    var chu = (kq.dong || []).join(". ").replace(/\*\*/g, "");
    (kq.ds || []).slice(0, 5).forEach(function (x) { chu += ". " + x.nhan + (x.phu ? ", " + x.phu : ""); });
    chu = chu.replace(/(\d)\.(\d{3})/g, "$1$2").replace(/·/g, ",");
    var u = new SpeechSynthesisUtterance(chu);
    u.voice = giong; u.lang = giong.lang; u.rate = 1;
    tts.speak(u);
  }
  if (tts) {
    try { doc_to = localStorage.getItem(KHOA_DOC) === "1"; } catch (e) { /* bỏ qua */ }
    giong = tim_giong();
    if ("onvoiceschanged" in tts) tts.addEventListener("voiceschanged", function () { giong = tim_giong(); });
  }
  cap_nhat_nut_doc();
  if (nut_doc) nut_doc.addEventListener("click", function () {
    doc_to = !doc_to;
    try { localStorage.setItem(KHOA_DOC, doc_to ? "1" : "0"); } catch (e) { /* bỏ qua */ }
    cap_nhat_nut_doc();
    if (!doc_to) { tts.cancel(); return; }
    giong = giong || tim_giong();
    if (!giong) {
      ve_tra_loi({ loai: "khong_hieu", dong: ["Máy này chưa có giọng đọc tiếng Việt. Trên Windows: Cài đặt > Thời gian và ngôn ngữ > Giọng nói > Thêm giọng nói > Tiếng Việt (Microsoft An), rồi tải lại trang."] });
      cuon();
    }
  });
  try { lich_su = JSON.parse(sessionStorage.getItem(KHOA) || "[]"); } catch (e) { lich_su = []; }

  function luu() {
    try { sessionStorage.setItem(KHOA, JSON.stringify(lich_su.slice(-40))); } catch (e) { /* bỏ qua */ }
  }
  function tao(tag, lop, chu) {
    var e = document.createElement(tag);
    if (lop) e.className = lop;
    if (chu != null) e.textContent = chu;
    return e;
  }
  // **đậm** -> <b>, còn lại là chữ thường (đã an toàn).
  function dong_chu(cha, chu) {
    var p = tao("p"), phan = String(chu).split("**");
    phan.forEach(function (x, i) { p.appendChild(i % 2 ? tao("b", null, x) : document.createTextNode(x)); });
    cha.appendChild(p);
  }
  function lien_ket(a, url) {
    if (url.indexOf("#hoi:") === 0) {
      a.href = "#";
      a.addEventListener("click", function (ev) { ev.preventDefault(); hoi(url.slice(5)); });
    } else if (url.charAt(0) === "/") {
      a.href = url;
    }
  }
  function ve_nguoi(chu) {
    noi.appendChild(tao("div", "tl-nguoi", chu));
  }
  function ve_tra_loi(kq) {
    var b = tao("div", "tl-tro-ly" + (kq.loai === "khong_hieu" ? " tl-khong-hieu" : ""));
    (kq.dong || []).forEach(function (d) { dong_chu(b, d); });
    if (kq.ds && kq.ds.length) {
      var ul = tao("ul", "tl-ds");
      kq.ds.forEach(function (x) {
        var li = tao("li"), a = tao("a");
        lien_ket(a, x.url);
        a.appendChild(tao("span", "tl-ds-nhan", x.nhan));
        if (x.phu) a.appendChild(tao("span", "tl-ds-phu", x.phu));
        li.appendChild(a); ul.appendChild(li);
      });
      b.appendChild(ul);
    }
    if (kq.nut && kq.nut.length) {
      var n = tao("div", "tl-nut");
      kq.nut.forEach(function (x) { var a = tao("a", "btn btn-sm btn-outline-success", x.nhan); lien_ket(a, x.url); n.appendChild(a); });
      b.appendChild(n);
    }
    if (kq.goi_y && kq.goi_y.length) {
      var g = tao("div", "tl-goi-y");
      kq.goi_y.forEach(function (c) {
        var bt = tao("button", null, c); bt.type = "button";
        bt.addEventListener("click", function () { hoi(c); });
        g.appendChild(bt);
      });
      b.appendChild(g);
    }
    noi.appendChild(b);
  }
  function cuon() { noi.scrollTop = noi.scrollHeight; }
  function ve_lai() {
    noi.textContent = "";
    lich_su.forEach(function (m) { m.ai === "nguoi" ? ve_nguoi(m.chu) : ve_tra_loi(m.kq); });
    cuon();
  }
  function gui(cau) {
    return fetch(URL_HOI, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": CSRF },
      body: JSON.stringify({ cau: cau })
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) return { loai: "loi", dong: [j.loi || "Có lỗi khi hỏi máy chủ (mã " + r.status + ")."] };
        return j;
      });
    }).catch(function () { return { loai: "loi", dong: ["Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại."] }; });
  }
  function hoi(cau) {
    cau = (cau || "").trim();
    if (cau) { lich_su.push({ ai: "nguoi", chu: cau }); ve_nguoi(cau); }
    var cho = tao("div", "tl-tro-ly tl-dang-nghi", "Đang tra cứu…");
    noi.appendChild(cho); cuon();
    gui(cau).then(function (kq) {
      cho.remove();
      lich_su.push({ ai: "tro_ly", kq: kq }); luu();
      ve_tra_loi(kq); cuon(); doc(kq);
    });
  }
  function mo(mo_ra) {
    if (!mo_ra && tts) tts.cancel();
    khung.hidden = !mo_ra;
    nut.setAttribute("aria-expanded", mo_ra ? "true" : "false");
    goc.classList.toggle("dang-mo", mo_ra);
    if (mo_ra) {
      if (!lich_su.length) hoi(""); else ve_lai();
      setTimeout(function () { o.focus(); }, 50);
    }
  }
  nut.addEventListener("click", function () { mo(khung.hidden); });
  document.getElementById("tro-ly-dong").addEventListener("click", function () { mo(false); nut.focus(); });
  document.getElementById("tro-ly-moi").addEventListener("click", function () {
    lich_su = []; luu(); noi.textContent = ""; hoi("");
  });
  khung.addEventListener("keydown", function (ev) { if (ev.key === "Escape") { mo(false); nut.focus(); } });
  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var c = o.value; o.value = "";
    if (c.trim()) hoi(c);
  });
})();
