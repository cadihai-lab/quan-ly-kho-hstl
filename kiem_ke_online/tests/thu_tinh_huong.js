// Các tình huống dễ mất hoặc sai kết quả: mở hai thẻ, đồng hồ lệch, hộp tìm lại được, đóng đợt lúc đang hỏi, hai hồ sơ
// cùng mã. Chạy như thu_dien_thoai.js:   node tests/thu_tinh_huong.js http://127.0.0.1:8099
const { chromium, devices } = require("playwright");
const assert = require("assert"), fs = require("fs"), os = require("os"), path = require("path"), { execFileSync } = require("child_process");
const GOC = process.argv[2] || "http://127.0.0.1:8099";
const ho = (id, ma, tieu_de) => ({ id, ma, tieu_de, so: null, don_vi: "Phòng A", thoi_gian: "2012", thoi_han: "", so_to: null, dang_muon: false });
const DU_LIEU = { dinh_dang: "kiem-ke/du-lieu-kho", phien_ban: 1, kho: { ma: "K", ten: "Kho thử", lay_luc: "2026-12-29T16:00:00+07:00" }, hop: [
  { id: 1, ma: "H-001", vi_tri: "K-T1 · Kho", de_roi: false, ho_so: [ho(11, "A-1", "Hồ sơ một"), ho(12, "A-2", "Hồ sơ hai")] },
  { id: 2, ma: "H-002", vi_tri: "K-T1 · Kho", de_roi: false, ho_so: [ho(21, "TRUNG", "Bản của phòng A"), ho(22, "TRUNG", "Bản của phòng B")] }] };
const ngu = (ms) => new Promise((r) => setTimeout(r, ms));
const cho = async (f, mong) => { let v; const het = Date.now() + 9000; do { v = await f(); if (v === mong) return; await ngu(80); } while (Date.now() < het); assert.strictEqual(v, mong); };
const go = async (p, ma) => { const o = p.locator("[data-go-ma]:visible"); await o.fill(ma); await o.press("Enter"); };
const nut = (p, id, kq) => p.locator(`.ho-so[data-id="${id}"] [data-kq=${kq}]`);
const gui = (p) => p.locator("#gui").innerText();

(async () => {
  const b = await chromium.launch(), loi = [];
  const nguCanh = async (tuy) => { const c = await b.newContext(tuy); c.setDefaultTimeout(8000); c.on("weberror", (e) => loi.push(String(e.error()))); return c; };
  const ql = await (await nguCanh()).newPage();
  await ql.goto(GOC + "/quan-ly/"); await ql.fill("#mk", "quan-ly-thu-nghiem"); await ql.click("button.chinh");
  const moDot = async (ten) => {
    await ql.goto(GOC + "/quan-ly/"); await ql.fill("#ten", ten);
    await ql.setInputFiles("#tep", { name: "a.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(DU_LIEU)) });
    await ql.click("button.chinh"); return { ma: (await ql.innerText(".ma-dot")).trim(), url: ql.url() };
  };
  const vao = async (c, ma, ten) => { const p = await c.newPage(); await p.goto(GOC + "/#ma=" + ma); await p.waitForSelector("#vao:not([hidden])"); await p.fill("#vao-ten", ten); await p.click("#vao .chinh"); await p.waitForSelector(".hop-dong"); await cho(() => gui(p), "Đã gửi hết"); return p; };
  const bang = async (d) => { await ql.goto(d.url); return ql.innerText("table"); };

  { // Thẻ cũ còn ở đợt 1, thẻ mới vào đợt 2: đóng đợt 1 không được đụng tới đợt 2
    const c = await nguCanh(devices["Pixel 7"]), d1 = await moDot("Một"), d2 = await moDot("Hai");
    const t1 = await vao(c, d1.ma, "An"), t2 = await vao(c, d2.ma, "An");
    await c.setOffline(true); await go(t2, "H-001"); await go(t2, "A-1"); await go(t2, "A-2"); await cho(() => gui(t2), "2 chưa gửi");
    await ql.goto(d1.url); await ql.click("text=Đóng đợt"); await c.route("**/api/dong-bo/", (r) => (r.request().frame().page() === t2 ? r.abort() : r.continue()));
    await c.setOffline(false); await ngu(1500);
    await cho(() => t1.locator("#nghi").isVisible(), true);
    await t2.reload(); await cho(() => gui(t2), "2 chưa gửi"); await c.unroute("**/api/dong-bo/");
    await cho(() => gui(t2), "Đã gửi hết"); assert.match(await bang(d2), /H-001[\s\S]*2\/2/);
    await t1.click("#nghi button"); await t1.waitForSelector(".hop-dong"); assert.equal(await t1.innerText("#ten-dot"), "Hai");
    await cho(() => t2.locator("#nghi").isVisible(), true); console.log("  đạt: hai thẻ, hai đợt"); await c.close();
  }
  { // Hộp ghi không tìm thấy, sau đó tìm được
    const c = await nguCanh(devices["Pixel 7"]), d = await moDot("Ba"), p = await vao(c, d.ma, "Bình");
    await go(p, "H-001"); await go(p, "A-1"); await p.click("#nut-khac"); await p.check("[name=khong_tim_thay]"); await p.click("dialog[open] .chinh"); await cho(() => gui(p), "Đã gửi hết");
    assert.match(await bang(d), /H-001[\s\S]*Không tìm thấy/);
    await go(p, "H-001"); assert.match(await p.innerText("#hop-dem"), /không tìm thấy/);
    await go(p, "A-1"); await go(p, "A-2"); await p.click("#nut-xong"); await cho(() => gui(p), "Đã gửi hết");
    const s = await bang(d); assert.match(s, /H-001[\s\S]*2\/2 · xong/); assert.doesNotMatch(s, /Không tìm thấy/); console.log("  đạt: hộp tìm lại được");
    // Hai hồ sơ cùng mã trong một hộp: phải hỏi
    await go(p, "H-002"); await go(p, "TRUNG"); await p.click("dialog[open] >> text=Bản của phòng B");
    await cho(() => nut(p, 22, "CO").getAttribute("aria-pressed"), "true"); assert.equal(await nut(p, 21, "CO").getAttribute("aria-pressed"), "false"); console.log("  đạt: hai hồ sơ cùng mã");
    await c.close();
  }
  { // Đồng hồ chậm 1 giờ, mất mạng, tải lại trang rồi sửa: kết quả sửa phải có hiệu lực
    const c = await nguCanh(devices["iPhone 13"]); await c.addInitScript(() => { const g = Date.now; Date.now = () => g() - 3600000; });
    const d = await moDot("Bốn"), p = await vao(c, d.ma, "Chi");
    await go(p, "H-001"); await go(p, "A-1"); await cho(() => gui(p), "Đã gửi hết"); await p.evaluate(() => navigator.serviceWorker.ready); await p.reload(); await p.waitForSelector(".hop-dong");
    await c.setOffline(true); await p.reload(); await go(p, "H-001"); await nut(p, 11, "THIEU").click();
    assert.equal(await nut(p, 11, "THIEU").getAttribute("aria-pressed"), "true"); await c.setOffline(false); await cho(() => gui(p), "Đã gửi hết");
    await p.reload(); await go(p, "H-001"); assert.equal(await nut(p, 11, "THIEU").getAttribute("aria-pressed"), "true"); console.log("  đạt: đồng hồ chậm"); await c.close();
  }
  { // Đóng đợt đúng lúc đang mở hộp hỏi và còn thao tác chưa gửi: báo một lần, không gọi máy chủ dồn dập
    const c = await nguCanh(devices["Pixel 7"]), d = await moDot("Năm"), p = await vao(c, d.ma, "Dũng"); let n = 0;
    await go(p, "H-001"); await c.setOffline(true); await go(p, "A-1"); await nut(p, 12, "HU_HONG").click(); await p.waitForSelector("dialog[open] textarea");
    await ql.goto(d.url); await ql.click("text=Đóng đợt"); p.on("request", (r) => { if (/dong-bo/.test(r.url())) n++; });
    await c.setOffline(false); await cho(async () => /Đợt đã đóng/.test(await p.innerText("body")), true); await ngu(2500);
    assert.ok(n <= 3, n + " lượt gọi"); assert.match(await p.innerText("dialog[open]"), /Đợt đã đóng/);
    await ql.click("text=Mở lại đợt"); await p.click("dialog[open] .chinh"); await cho(() => gui(p), "Đã gửi hết"); assert.equal(await p.locator("dialog[open]").count(), 0);
    console.log("  đạt: đóng đợt lúc đang hỏi"); await c.close();
  }
  { // Cài như ứng dụng trên Android và iPhone
    const c = await nguCanh(devices["Pixel 7"]), p = await c.newPage(); await p.goto(GOC); await p.evaluate(() => navigator.serviceWorker.ready);
    const s = await c.newCDPSession(p), e = await s.send("Page.getInstallabilityErrors"); // ngữ cảnh ẩn danh của bộ thử luôn có lỗi in-incognito
    assert.deepStrictEqual(e.installabilityErrors.map((x) => x.errorId).filter((x) => x !== "in-incognito"), []);
    await p.evaluate(() => { const e = new Event("beforeinstallprompt", { cancelable: true }); e.prompt = () => { window.__cai = 1; return Promise.resolve(); }; window.dispatchEvent(e); });
    await p.click("#nut-cai"); assert.equal(await p.evaluate(() => window.__cai), 1); await c.close();
    const i = await nguCanh(devices["iPhone 13"]), q = await i.newPage(); await q.goto(GOC); assert.match(await q.innerText("#cai"), /Thêm vào MH chính/);
    const m = await i.newPage(); await m.addInitScript(() => { navigator.standalone = true; }); await m.goto(GOC); await m.waitForSelector("#vao:not([hidden])"); assert.equal(await m.locator("#cai").isVisible(), false);
    console.log("  đạt: cài như ứng dụng"); await i.close();
  }
  { // Mở từ biểu tượng thì không có mã sẵn: quét mã QR của đợt ngay trong ứng dụng
    const d = await moDot("Sáu"), tam = fs.mkdtempSync(path.join(os.tmpdir(), "kk-")), tep = path.join(tam, "qr.y4m");
    execFileSync(process.env.PYTHON || "python3", ["-c", `
import segno,sys
q=[list(r) for r in segno.make_qr(sys.argv[2],error="m").matrix]; n=len(q); W,H,k=640,480,8
y=bytearray([235])*(W*H); x0,y0=(W-n*k)//2,(H-n*k)//2
for i in range(n*k):
    for j in range(n*k):
        if q[i//k][j//k]: y[(y0+i)*W+x0+j]=16
f=open(sys.argv[1],"wb"); f.write(b"YUV4MPEG2 W640 H480 F10:1 Ip A1:1 C420jpeg\\n")
for _ in range(10): f.write(b"FRAME\\n"+bytes(y)+bytes([128])*(W*H//2))
`, tep, GOC + "/#ma=" + d.ma]);
    const b2 = await chromium.launch({ args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-video-capture=${tep}`] });
    const c = await b2.newContext({ ...devices["Pixel 7"], permissions: ["camera"] }), p = await c.newPage(); c.setDefaultTimeout(8000);
    await p.goto(GOC); await p.click("#quet-vao"); await cho(() => p.inputValue("#vao-ma"), d.ma); assert.equal(await p.locator("#cam-vao").isVisible(), false);
    await p.fill("#vao-ten", "Giang"); await p.click("#vao .chinh"); await p.waitForSelector(".hop-dong"); console.log("  đạt: quét mã vào đợt trong ứng dụng");
    await b2.close(); fs.rmSync(tam, { recursive: true });
  }
  assert.deepStrictEqual(loi, []); await b.close(); console.log("Đạt.");
})().catch((e) => { console.error("TRƯỢT:", e.stack || e); process.exit(1); });
