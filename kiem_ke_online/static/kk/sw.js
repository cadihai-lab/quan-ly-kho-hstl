// Giữ trang và mã chạy trên máy để mở được khi mất sóng. Dữ liệu hồ sơ không nằm ở đây (xem kho_may.js).
const TEN = "kiem-ke-vo", VO = ["/", "/static/kk/kk.css", "/static/kk/gop.js", "/static/kk/kho_may.js", "/static/kk/quet.js",
  "/static/kk/ung_dung.js", "/static/jsqr/jsQR.js", "/static/img/favicon-64.png", "/static/img/icon-180.png", "/static/kk/manifest.webmanifest"];
self.addEventListener("install", (e) => e.waitUntil(caches.open(TEN).then((c) => c.addAll(VO.map((u) => new Request(u, { cache: "reload" })))).then(() => self.skipWaiting())));
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || !VO.includes(u.pathname)) return;
  // Lấy bản mới trên mạng; quá 4 giây hoặc mất mạng thì dùng bản trên máy.
  const may = () => caches.match(u.pathname);
  const mang = fetch(e.request).then((r) => {
    // Máy chủ đang thức dậy thì nơi đặt trang có thể trả trang chờ của họ: không nhận làm trang kiểm kê.
    if (u.pathname === "/" && !r.headers.has("Content-Security-Policy")) return may().then((m) => m || r);
    if (r.ok) { const b = r.clone(); e.waitUntil(caches.open(TEN).then((c) => c.put(u.pathname, b))); }
    return r;
  });
  e.respondWith(Promise.race([mang, new Promise((_, loi) => setTimeout(loi, 4000))]).catch(() => may().then((r) => r || mang)));
});
