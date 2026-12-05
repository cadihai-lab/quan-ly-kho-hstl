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
      kq.nut.forEach(function (x) {
        if ("xac_nhan" in x) { n.appendChild(nut_xac_nhan(x)); return; }
        var a = tao("a", "btn btn-sm btn-outline-success", x.nhan); lien_ket(a, x.url); n.appendChild(a);
      });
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
  // Nút Xác nhận xếp hồ sơ: chỉ khi bấm mới gửi mã xác nhận để máy chủ lưu. Bấm một lần, xong thì khóa nút.
  function nut_xac_nhan(x) {
    var bt = tao("button", "btn btn-sm btn-success", x.nhan); bt.type = "button";
    if (!x.xac_nhan) { bt.disabled = true; return bt; }
    bt.addEventListener("click", function () {
      bt.disabled = true; bt.textContent = "Đang lưu…";
      fetch(goc.dataset.urlXep, {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": CSRF },
        body: JSON.stringify({ ma: x.xac_nhan })
      }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (j) {
          return r.ok ? j : { loai: "loi", dong: [j.loi || "Có lỗi khi lưu (mã " + r.status + ")."] };
        });
      }).catch(function () { return { loai: "loi", dong: ["Không kết nối được máy chủ, chưa lưu."] }; })
        .then(function (kq) {
          bt.textContent = kq.loai === "da_xep" ? "Đã lưu" : "Chưa lưu";
          x.xac_nhan = null; x.nhan = bt.textContent;  // lịch sử không còn nút bấm lại được
          lich_su.push({ ai: "tro_ly", kq: kq }); luu();
          ve_tra_loi(kq); cuon(); doc(kq);
        });
    });
    return bt;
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
    if (!mo_ra && ghi) dung_ghi();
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
  // ---- Hỏi bằng giọng nói: ghi âm trên trình duyệt, máy chủ nhận dạng bằng Vosk (offline), không lưu âm thanh.
  var mic = document.getElementById("tro-ly-mic");
  var nghe_duoc = goc.dataset.nghe === "1" && window.isSecureContext && navigator.mediaDevices &&
    navigator.mediaDevices.getUserMedia && (window.AudioContext || window.webkitAudioContext);
  var ghi = null;
  if (mic && nghe_duoc) mic.hidden = false;
  function ve_he_thong(chu, loi) {
    var b = tao("div", "tl-tro-ly " + (loi ? "tl-khong-hieu" : "tl-dang-nghi"), chu);
    noi.appendChild(b); cuon(); return b;
  }
  function ha_mau(ds, tu, den) {  // gộp các khối Float32, hạ tần số lấy mẫu về 16 kHz, đổi sang PCM 16 bit
    var dai = ds.reduce(function (s, x) { return s + x.length; }, 0), tat = new Float32Array(dai), k = 0;
    ds.forEach(function (x) { tat.set(x, k); k += x.length; });
    var ti = tu / den, n = Math.floor(dai / ti), ra = new Int16Array(n);
    for (var i = 0; i < n; i++) {
      var a = Math.floor(i * ti), b = Math.min(dai, Math.floor((i + 1) * ti)), t = 0;
      for (var j = a; j < b; j++) t += tat[j];
      var v = Math.max(-1, Math.min(1, t / Math.max(1, b - a)));
      ra[i] = v < 0 ? v * 0x8000 : v * 0x7fff;
    }
    return ra;
  }
  function dung_ghi() {
    if (!ghi) return;
    var g = ghi; ghi = null;
    clearTimeout(g.hen);
    mic.classList.remove("dang-ghi"); mic.setAttribute("aria-pressed", "false");
    g.nut.disconnect(); g.nguon.disconnect();
    g.luong.getTracks().forEach(function (t) { t.stop(); });
    var pcm = ha_mau(g.khoi, g.ctx.sampleRate, 16000);
    g.ctx.close();
    g.bao.textContent = "Đang nhận dạng giọng nói…";
    if (pcm.length < 16000 * 0.4) { g.bao.remove(); ve_he_thong("Em chưa nghe rõ, anh/chị bấm micro và nói lại nhé.", true); return; }
    fetch(goc.dataset.urlNghe, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/octet-stream", "X-CSRFToken": CSRF }, body: pcm.buffer
    }).then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return [r, j]; }); })
      .then(function (rj) {
        g.bao.remove();
        var r = rj[0], j = rj[1];
        if (!r.ok) { ve_he_thong(j.loi || "Không nhận dạng được (mã " + r.status + ").", true); return; }
        if (!j.cau) { ve_he_thong("Em chưa nghe rõ, anh/chị nói chậm và gần micro hơn nhé.", true); return; }
        hoi(j.cau);
      })
      .catch(function () { g.bao.remove(); ve_he_thong("Không kết nối được máy chủ.", true); });
  }
  if (mic) mic.addEventListener("click", function () {
    if (ghi) { dung_ghi(); return; }
    if (tts) tts.cancel();
    navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } })
      .then(function (luong) {
        var AC = window.AudioContext || window.webkitAudioContext, ctx = new AC();
        var nguon = ctx.createMediaStreamSource(luong), nut = ctx.createScriptProcessor(4096, 1, 1);
        var g = { ctx: ctx, luong: luong, nguon: nguon, nut: nut, khoi: [], lang: 0, da_noi: false,
                  bao: ve_he_thong("Đang nghe… nói câu hỏi rồi bấm micro lần nữa (tự dừng sau 12 giây).") };
        nut.onaudioprocess = function (e) {
          var d = e.inputBuffer.getChannelData(0), m = 0;
          g.khoi.push(new Float32Array(d));
          for (var i = 0; i < d.length; i++) m = Math.max(m, Math.abs(d[i]));
          // Tự dừng khi đã nói rồi im lặng khoảng 1,5 giây.
          if (m > 0.06) { g.da_noi = true; g.lang = 0; } else if (g.da_noi) { g.lang += d.length / ctx.sampleRate; }
          if (g.da_noi && g.lang > 1.5) setTimeout(dung_ghi, 0);
        };
        nguon.connect(nut); nut.connect(ctx.destination);
        g.hen = setTimeout(dung_ghi, 12000);
        ghi = g;
        mic.classList.add("dang-ghi"); mic.setAttribute("aria-pressed", "true");
      })
      .catch(function () {
        ve_he_thong("Trình duyệt chưa cho dùng micro. Anh/chị bấm biểu tượng ổ khóa trên thanh địa chỉ, cho phép Micro rồi thử lại.", true);
      });
  });

  form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    var c = o.value; o.value = "";
    if (c.trim()) hoi(c);
  });
})();
