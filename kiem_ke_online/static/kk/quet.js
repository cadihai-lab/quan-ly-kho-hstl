// Camera quét QR liên tục, đặt ngay trên trang (không che danh sách). Ảnh chỉ xử lý trên máy.
// Dùng BarcodeDetector nếu trình duyệt đọc được QR (Chrome Android), nếu không thì jsQR (iPhone).
(function (g) {
  "use strict";
  var luong = null, luot = 0, tieng = null;

  function tai(src) {
    return window.jsQR ? Promise.resolve(window.jsQR) : new Promise(function (ok, loi) {
      var s = document.createElement("script");
      s.src = src; s.onload = function () { ok(window.jsQR); }; s.onerror = function () { loi(new Error("jsQR")); };
      document.head.appendChild(s);
    });
  }
  function boDoc(video, duongJsqr) {
    var co = "BarcodeDetector" in window ? window.BarcodeDetector.getSupportedFormats().catch(function () { return []; }) : Promise.resolve([]);
    return co.then(function (ds) {
      if (ds.indexOf("qr_code") >= 0) {
        var bd = new window.BarcodeDetector({ formats: ["qr_code"] });
        return function () { return bd.detect(video).then(function (r) { return r.length ? r[0].rawValue : ""; }); };
      }
      return tai(duongJsqr).then(function (jsQR) {
        var cv = document.createElement("canvas"), c = cv.getContext("2d", { willReadFrequently: true });
        return function () {
          // Chỉ đọc hình vuông giữa khung: nhãn nhỏ được nhiều điểm ảnh hơn.
          var w = video.videoWidth, h = video.videoHeight, v = Math.min(w, h), n = Math.min(v, 640);
          if (!v) return Promise.resolve("");
          cv.width = cv.height = n;
          c.drawImage(video, (w - v) / 2, (h - v) / 2, v, v, 0, 0, n, n);
          var r = jsQR(c.getImageData(0, 0, n, n).data, n, n, { inversionAttempts: "dontInvert" });
          return Promise.resolve(r ? r.data : "");
        };
      });
    });
  }
  g.quet = {
    dangMo: function () { return !!luong; },
    // Gọi trong lúc người dùng bấm nút, để trình duyệt cho phát tiếng.
    mo: function (video, duongJsqr, nhanMa) {
      var nay = ++luot, truoc = "", luc = 0;
      try { tieng = tieng || new (window.AudioContext || window.webkitAudioContext)(); tieng.resume(); } catch (e) { tieng = null; }
      if (!window.isSecureContext || !navigator.mediaDevices) return Promise.reject(new Error("Trình duyệt này không cho mở camera. Mở trang bằng https:// trên Chrome hoặc Safari."));
      return navigator.mediaDevices.getUserMedia({ audio: false, video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } } })
        .then(function (l) {
          if (nay !== luot) { l.getTracks().forEach(function (t) { t.stop(); }); return; }
          luong = l; video.srcObject = l;
          return video.play().then(function () { return boDoc(video, duongJsqr); }).then(function (doc) {
            (function lap() {
              if (nay !== luot) return;
              doc().catch(function () { return ""; }).then(function (ma) {
                ma = (ma || "").trim(); var gio = Date.now();
                // Nhãn còn trong khung thì không đọc lặp; đưa ra rồi đưa lại sau 2,5 giây thì đọc lại.
                if (ma && ma === truoc && gio - luc < 2500) luc = gio;
                else if (ma && nay === luot) { truoc = ma; luc = gio; nhanMa(ma); }
                setTimeout(lap, 90);
              });
            })();
          });
        }, function (e) {
          throw new Error(e && e.name === "NotAllowedError" ? "Máy chưa cho trang này dùng camera. Mở cài đặt trang trên trình duyệt, cho phép Camera rồi bấm Quét lại."
            : "Không mở được camera. Đóng ứng dụng khác đang dùng camera rồi thử lại, hoặc gõ mã.");
        }).catch(function (e) { if (nay === luot) throw e; }); // lượt đã tắt thì lỗi của nó không còn ý nghĩa
    },
    tat: function (video) {
      luot++;
      if (luong) luong.getTracks().forEach(function (t) { t.stop(); });
      luong = null; video.srcObject = null;
    },
    coDen: function () { var t = luong && luong.getVideoTracks()[0]; return !!(t && t.getCapabilities && t.getCapabilities().torch); },
    den: function (bat) { var t = luong && luong.getVideoTracks()[0]; return t ? t.applyConstraints({ advanced: [{ torch: bat }] }) : Promise.resolve(); },
    // Báo bằng tiếng và rung để không phải nhìn màn hình sau mỗi lần quét.
    bao: function (tot) {
      if (navigator.vibrate) navigator.vibrate(tot ? 60 : [90, 60, 90]);
      if (!tieng || tieng.state !== "running") return;
      var o = tieng.createOscillator(), a = tieng.createGain(), t = tieng.currentTime;
      o.frequency.value = tot ? 1240 : 330; a.gain.setValueAtTime(0.15, t); a.gain.exponentialRampToValueAtTime(0.001, t + (tot ? 0.12 : 0.35));
      o.connect(a); a.connect(tieng.destination); o.start(t); o.stop(t + 0.4);
    }
  };
})(window.KK = window.KK || {});
