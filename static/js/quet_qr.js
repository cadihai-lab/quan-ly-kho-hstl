// Quét mã QR bằng camera điện thoại cho các ô nhập có thuộc tính data-quet-qr.
// Đọc được mã thì điền vào ô và gửi biểu mẫu. Chạy hoàn toàn trên máy người dùng, không gửi ảnh đi đâu.
// Dùng BarcodeDetector của trình duyệt nếu có (Chrome Android); nếu không (iPhone) thì tải thư viện jsQR
// đóng gói sẵn trong static/vendor/jsqr (không cần Internet).
(function () {
  var o = document.querySelectorAll("input[data-quet-qr]");
  if (!o.length) return;
  var duongJsqr = (document.currentScript && document.currentScript.getAttribute("data-jsqr")) || "";

  function taiJsqr() {
    return new Promise(function (ok, loi) {
      if (window.jsQR) return ok(window.jsQR);
      var s = document.createElement("script");
      s.src = duongJsqr;
      s.onload = function () { window.jsQR ? ok(window.jsQR) : loi(new Error("jsQR")); };
      s.onerror = loi;
      document.head.appendChild(s);
    });
  }

  function moQuet(input) {
    var nen = document.createElement("div");
    nen.className = "quet-nen";
    nen.setAttribute("role", "dialog");
    nen.setAttribute("aria-label", "Quét mã QR");
    var khung = document.createElement("div"); khung.className = "quet-khung";
    var video = document.createElement("video");
    video.setAttribute("playsinline", ""); video.muted = true;
    var ngam = document.createElement("div"); ngam.className = "quet-ngam";
    var tb = document.createElement("div"); tb.className = "quet-tb"; tb.textContent = "Đang mở camera…";
    var dong = document.createElement("button"); dong.type = "button"; dong.className = "btn btn-light quet-dong";
    dong.textContent = "Đóng";
    khung.appendChild(video); khung.appendChild(ngam);
    nen.appendChild(khung); nen.appendChild(tb); nen.appendChild(dong);
    document.body.appendChild(nen);

    var luong = null, chay = true, canvas = document.createElement("canvas"), ctx = canvas.getContext("2d", { willReadFrequently: true });
    function tat() {
      chay = false;
      if (luong) luong.getTracks().forEach(function (t) { t.stop(); });
      nen.remove();
      input.focus();
    }
    dong.addEventListener("click", tat);
    document.addEventListener("keydown", function esc(e) { if (e.key === "Escape") { document.removeEventListener("keydown", esc); tat(); } });

    var lienTuc = input.hasAttribute("data-quet-qr-lien-tuc"), maTruoc = "", lucTruoc = 0;
    if (lienTuc) dong.textContent = "Xong";
    function xong(ma) {
      ma = (ma || "").trim();
      if (!ma) return false;
      if (lienTuc) {
        // Quét liên tục: báo từng mã cho trang xử lý, camera vẫn mở. Bỏ qua mã vừa quét trong 2,5 giây.
        var bay = Date.now();
        if (ma === maTruoc && bay - lucTruoc < 2500) return false;
        maTruoc = ma; lucTruoc = bay;
        if (navigator.vibrate) navigator.vibrate(60);
        input.value = ma;
        input.removeAttribute("data-ket-qua");
        input.dispatchEvent(new CustomEvent("quet-qr", { detail: { ma: ma } }));
        tb.textContent = input.getAttribute("data-ket-qua") || ma;
        return false;
      }
      if (navigator.vibrate) navigator.vibrate(80);
      tat();
      input.value = ma;
      if (input.form && !input.form.querySelector('input[name="qr"]')) {
        var an = document.createElement("input");
        an.type = "hidden"; an.name = "qr"; an.value = "1";
        input.form.appendChild(an);
      }
      if (input.form) { input.form.requestSubmit ? input.form.requestSubmit() : input.form.submit(); }
      return true;
    }

    if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      tb.textContent = "Trình duyệt không cho mở camera. Cần mở trang bằng https:// và cài chứng chỉ của máy chủ trên điện thoại.";
      return;
    }
    navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false })
      .then(function (s) {
        luong = s;
        if (!chay) { tat(); return; }
        video.srcObject = s;
        return video.play();
      })
      .then(function () {
        if (!chay) return;
        tb.textContent = "Đưa mã QR vào giữa khung";
        var docBang;
        if ("BarcodeDetector" in window) {
          var bd = new window.BarcodeDetector({ formats: ["qr_code"] });
          docBang = function () { return bd.detect(video).then(function (r) { return r.length ? r[0].rawValue : ""; }); };
          return docBang;
        }
        return taiJsqr().then(function (jsQR) {
          return function () {
            var w = video.videoWidth, h = video.videoHeight;
            if (!w || !h) return Promise.resolve("");
            var tl = Math.min(1, 640 / Math.max(w, h));
            canvas.width = Math.round(w * tl); canvas.height = Math.round(h * tl);
            ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
            var anh = ctx.getImageData(0, 0, canvas.width, canvas.height);
            var r = jsQR(anh.data, anh.width, anh.height, { inversionAttempts: "dontInvert" });
            return Promise.resolve(r ? r.data : "");
          };
        });
      })
      .then(function (doc) {
        if (!doc) return;
        (function vong() {
          if (!chay) return;
          doc().then(function (ma) { if (!xong(ma)) setTimeout(vong, 150); })
               .catch(function () { setTimeout(vong, 300); });
        })();
      })
      .catch(function (e) {
        if (!chay) return;
        tb.textContent = (e && e.name === "NotAllowedError")
          ? "Chưa cho phép dùng camera. Vào cài đặt trình duyệt, cho phép camera với trang này rồi thử lại."
          : "Không mở được camera trên thiết bị này. Có thể gõ mã vào ô hoặc dùng máy quét cầm tay.";
      });
  }

  o.forEach(function (input) {
    var nut = document.createElement("button");
    nut.type = "button";
    nut.className = "btn btn-outline-primary nut-quet" + (input.classList.contains("form-control-sm") ? " btn-sm" : "");
    // data-quet-qr-gon: chỉ hiện biểu tượng (nút nằm liền ô tìm kiếm), chữ đầy đủ ở aria-label/title.
    var gon = input.hasAttribute("data-quet-qr-gon");
    nut.innerHTML = '<svg class="bt" aria-hidden="true"><use href="#bt-camera"/></svg>' + (gon ? "" : " Quét bằng camera");
    if (gon) { nut.setAttribute("aria-label", "Quét mã QR bằng camera"); nut.title = "Quét mã QR bằng camera"; }
    nut.addEventListener("click", function () { moQuet(input); });
    var dich = input.getAttribute("data-quet-qr-sau");
    var cho = dich ? document.querySelector(dich) : null;
    if (cho) cho.appendChild(nut); else input.insertAdjacentElement("afterend", nut);
  });
})();
