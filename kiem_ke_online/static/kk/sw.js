// Giữ trang và mã chạy trên máy để mở được khi mất sóng. Dữ liệu hồ sơ không nằm ở đây (xem kho_may.js).
// Máy chủ thay __BAN__ bằng mã băm của các tệp giao diện. Mỗi bản tải trọn một lượt rồi mới dùng, nên trang và mã không
// bao giờ lẫn bản cũ với bản mới; có bản mới thì lần mở sau dùng.
const TEN = "kiem-ke-vo-__BAN__", VO = ["/", "/static/kk/kk.css", "/static/kk/gop.js", "/static/kk/kho_may.js", "/static/kk/quet.js",
  "/static/kk/ung_dung.js", "/static/jsqr/jsQR.js", "/static/kk/icon-180.png", "/static/kk/icon-192.png", "/static/kk/manifest.webmanifest"];
async function tai() {
  const tra = await Promise.all(VO.map((u) => fetch(new Request(u, { cache: "reload" }))));
  // Máy chủ đang thức dậy thì nơi đặt trang có thể trả trang chờ của họ: không nhận làm trang kiểm kê.
  if (!tra.every((r) => r.ok) || !tra[0].headers.has("Content-Security-Policy")) throw new Error("Chưa tải đủ");
  const c = await caches.open(TEN); await Promise.all(tra.map((r, i) => c.put(VO[i], r)));
  await self.skipWaiting();
}
self.addEventListener("install", (e) => e.waitUntil(tai()));
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ds) => Promise.all(ds.filter((t) => t !== TEN).map((t) => caches.delete(t)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || !VO.includes(u.pathname)) return;
  e.respondWith(caches.open(TEN).then((c) => c.match(u.pathname)).then((r) => r || fetch(e.request)));
});
