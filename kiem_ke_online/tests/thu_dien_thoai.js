// Thử cả vòng trên trình duyệt giả lập điện thoại. Dữ liệu tự đặt.
//   KK_DEBUG=1 python manage.py migrate && KK_DEBUG=1 python manage.py runserver 8099
//   node tests/thu_dien_thoai.js http://127.0.0.1:8099 [thư mục lưu hình]
const { chromium, devices } = require("playwright");
const assert = require("assert"), fs = require("fs"), os = require("os"), path = require("path");
const { execFileSync } = require("child_process");
const GOC = process.argv[2] || "http://127.0.0.1:8099", HINH = process.argv[3];
const ho = (id, ma, tieu_de, kw = {}) => ({ id, ma, tieu_de, so: null, don_vi: "Phòng Kế toán Ngân quỹ", thoi_gian: "15/03/2012",
  thoi_han: "20 năm", so_to: 120, dang_muon: false, ...kw });
const DU_LIEU = {
  dinh_dang: "kiem-ke/du-lieu-kho", phien_ban: 1, kho: { ma: "VH", ten: "Kho Vĩnh Hiệp", lay_luc: "2026-12-29T16:00:00+07:00" },
  hop: [
    { id: 1, ma: "VH-KTNQ-0001", vi_tri: "VH-D01-K01-T01 · Kho Vĩnh Hiệp › Dãy 1 › Kệ 1 › Tầng 1", de_roi: false, ho_so: [
      ho(11, "CTKT-2012-0001", "Chứng từ kế toán ngày 15/03/2012"), ho(12, "CTKT-2012-0002", "Chứng từ kế toán ngày 16/03/2012"),
      ho(13, "CTKT-2012-0003", "Chứng từ kế toán ngày 19/03/2012", { dang_muon: true }),
      ho(14, "", "<img src=x onerror=\"window.__hong=1\">Hồ sơ không có mã")] },
    { id: 2, ma: "VH-D01-K01-T02", vi_tri: "VH-D01-K01-T02 · Kho Vĩnh Hiệp › Dãy 1 › Kệ 1 › Tầng 2", de_roi: true, ho_so: [
      ho(21, "CTKT-2012-0101", "Chứng từ kế toán ngày 02/07/2012"), ho(22, "CTKT-2012-0102", "Chứng từ kế toán ngày 03/07/2012")] },
    { id: 3, ma: "VH-D01-K01-T03", vi_tri: "VH-D01-K01-T03 · Kho Vĩnh Hiệp › Dãy 1 › Kệ 1 › Tầng 3", de_roi: true,
      ho_so: [ho(31, "CTKT-2012-0201", "Chứng từ kế toán ngày 01/10/2012")] }] };

let so = 0;
const dat = (ten) => console.log("  đạt:", ten, ++so && "");
const hinh = (p, ten) => HINH && p.screenshot({ path: path.join(HINH, ten + ".png") });
const cho = async (f, mong, ten) => {
  let v; const het = Date.now() + 12000;
  do { v = await f(); try { assert.deepStrictEqual(v, mong); return; } catch (e) { await new Promise((r) => setTimeout(r, 100)); } } while (Date.now() < het);
  assert.deepStrictEqual(v, mong, ten);
};
const chu = (p, s) => p.locator(s).innerText();
const go = async (p, ma) => { const o = p.locator("[data-go-ma]:visible"); await o.fill(ma); await o.press("Enter"); };
const dong = (p, ma) => p.locator(".ho-so", { hasText: ma });

(async () => {
  const tam = fs.mkdtempSync(path.join(os.tmpdir(), "kk-"));
  const tep = path.join(tam, "kiem-ke-VH.json"); fs.writeFileSync(tep, JSON.stringify(DU_LIEU));
  // Camera giả: một đoạn hình có mã QR thật của hồ sơ CTKT-2012-0001
  const cam = path.join(tam, "qr.y4m");
  execFileSync(process.env.PYTHON || "python3", ["-c", `
import segno,sys
q=[list(r) for r in segno.make_qr("CTKT-2012-0001",error="m").matrix]; n=len(q); W,H,k=640,480,8
y=bytearray([235])*(W*H); x0,y0=(W-n*k)//2,(H-n*k)//2
for i in range(n*k):
    for j in range(n*k):
        if q[i//k][j//k]: y[(y0+i)*W+x0+j]=16
f=open(sys.argv[1],"wb"); f.write(b"YUV4MPEG2 W640 H480 F10:1 Ip A1:1 C420jpeg\\n")
for _ in range(10): f.write(b"FRAME\\n"+bytes(y)+bytes([128])*(W*H//2))
`, cam]);
  const b = await chromium.launch({ args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-video-capture=${cam}`] });
  const loiTrang = [];
  const mo = async (tuy) => {
    const c = await b.newContext(tuy); c.setDefaultTimeout(8000); const p = await c.newPage();
    p.on("pageerror", (e) => loiTrang.push(String(e)));
    p.on("console", (m) => { if (/Content Security Policy/.test(m.text())) loiTrang.push(m.text()); });
    return p;
  };
  // ---- Quản lý mở đợt trên máy tính
  const ql = await mo({ viewport: { width: 1200, height: 900 }, deviceScaleFactor: 2, acceptDownloads: true });
  await ql.goto(GOC + "/quan-ly/"); await ql.fill("#mk", "quan-ly-thu-nghiem"); await ql.click("button.chinh");
  await ql.fill("#ten", "Kiểm kê kho Vĩnh Hiệp cuối năm 2026"); await ql.setInputFiles("#tep", tep); await ql.click("button.chinh");
  const ma = (await chu(ql, ".ma-dot")).trim(), trangDot = ql.url();
  assert.match(ma, /^[A-Z2-9]{10}$/); dat("mở đợt");

  // ---- Điện thoại 1 vào bằng mã QR (địa chỉ có #ma=), điện thoại 2 gõ mã
  const vao = async (p, ten, bangQr) => {
    await p.goto(GOC + "/" + (bangQr ? "#ma=" + ma : ""));
    if (!bangQr) await p.fill("#vao-ma", ma.toLowerCase());
    await p.fill("#vao-ten", ten); if (bangQr) await hinh(p, "1_vao_dot");
    await p.click("#vao .chinh"); await p.waitForSelector(".hop-dong");
  };
  const a = await mo({ ...devices["Pixel 7"], permissions: ["camera"] }), c = await mo(devices["iPhone 13"]);
  await vao(a, "Nguyễn Văn An", true); await vao(c, "Trần Thị Bình", false);
  assert.equal(new URL(a.url()).hash, ""); // mã đợt không nằm lại trên thanh địa chỉ
  assert.equal(await a.locator(".hop-dong").count(), 3); dat("hai điện thoại vào đợt");
  await a.click("[data-loc=het]"); await c.click("[data-loc=het]");

  // ---- Quét bằng camera thật (hình giả): đang ở danh sách, quét hồ sơ thì mở đúng hộp và ghi Có
  await a.click("[data-quet]");
  await cho(() => dong(a, "CTKT-2012-0001").locator("[data-kq=CO]").getAttribute("aria-pressed"), "true"); dat("camera đọc QR, ghi Có");
  await a.waitForTimeout(600); await hinh(a, "3_quet_lien_tuc");
  await a.click("[data-quet]"); // tắt camera

  // ---- Hồ sơ của hộp khác: phải hỏi, chọn ghi thừa
  await go(a, "ctkt-2012-0101");
  assert.match(await chu(a, "dialog[open]"), /VH-D01-K01-T02/); await hinh(a, "4_ho_so_cua_hop_khac");
  await a.click("dialog[open] >> text=Ghi thừa ở đây");
  await cho(() => a.locator(".thua-dong").count(), 1);
  assert.equal(await dong(a, "CTKT-2012-0101").count(), 0); dat("hồ sơ của hộp khác ghi thừa");
  // ---- Hư hỏng phải ghi tình trạng
  await dong(a, "CTKT-2012-0002").locator("[data-kq=HU_HONG]").click();
  await a.click("dialog[open] button.chinh"); assert.equal(await a.locator("dialog[open]").count(), 1);
  await a.fill("dialog[open] textarea", "Ẩm góc dưới"); await a.click("dialog[open] button.chinh");
  await cho(() => dong(a, "CTKT-2012-0002").locator("[data-kq=HU_HONG]").getAttribute("aria-pressed"), "true"); dat("hư hỏng có ghi chú");
  // ---- Quét lại hồ sơ đã ghi hư hỏng không được đè thành Có
  await go(a, "CTKT-2012-0002");
  assert.equal(await dong(a, "CTKT-2012-0002").locator("[data-kq=HU_HONG]").getAttribute("aria-pressed"), "true"); dat("quét lại không đè hư hỏng");
  // ---- Tiêu đề chứa HTML hiện nguyên văn
  assert.match(await chu(a, "#hop"), /<img src=x/); assert.equal(await a.evaluate(() => window.__hong), undefined); dat("không chạy HTML trong tiêu đề");
  // ---- Xong hộp khi còn hồ sơ chưa kiểm: phải chọn
  await hinh(a, "2_kiem_hop");
  await a.click("#nut-xong"); assert.match(await chu(a, "dialog[open]"), /Còn 2 hồ sơ/); await hinh(a, "5_xong_hop");
  await a.click("dialog[open] >> text=là Thiếu"); await a.waitForSelector("#ds:not([hidden])");
  await cho(() => c.locator(".hop-dong", { hasText: "VH-KTNQ-0001" }).getAttribute("data-xong"), "1");
  assert.match(await chu(c, ".hop-dong[data-xong='1']"), /Nguyễn Văn An/); dat("máy kia thấy kết quả");

  // ---- Mất mạng: vẫn mở lại trang, vẫn kiểm, có mạng thì gửi
  await c.evaluate(() => navigator.serviceWorker.ready); await c.reload(); await c.waitForSelector(".hop-dong");
  await c.context().setOffline(true);
  await go(c, "VH-D01-K01-T02"); await go(c, "CTKT-2012-0101"); await go(c, "CTKT-2012-0102"); await c.click("#nut-xong");
  await cho(() => chu(c, "#gui"), "3 chưa gửi"); await hinh(c, "6_mat_song");
  await c.reload(); await c.waitForSelector(".hop-dong");
  await cho(() => chu(c, "#gui"), "3 chưa gửi"); dat("mất mạng, tải lại trang không mất kết quả");
  await c.context().setOffline(false);
  await cho(() => chu(c, "#gui"), "Đã gửi hết");
  await cho(() => a.locator(".hop-dong", { hasText: "VH-D01-K01-T02" }).getAttribute("data-xong"), "1"); dat("có mạng tự gửi");

  // ---- Bỏ chọn, mã lạ, không tìm thấy hộp
  await go(a, "VH-D01-K01-T03"); await go(a, "LA-999");
  await a.fill("dialog[open] [name=mo_ta]", "Bìa xanh, không nhãn"); await a.click("dialog[open] button.chinh");
  await cho(() => a.locator(".thua-dong").count(), 1);
  await a.click(".thua-dong button"); await cho(() => a.locator(".thua-dong").count(), 0);
  const co31 = dong(a, "CTKT-2012-0201").locator("[data-kq=CO]"); await co31.click(); await co31.click();
  assert.equal(await co31.getAttribute("aria-pressed"), "false");
  await a.click("#nut-khac"); await a.check("dialog[open] [name=khong_tim_thay]"); await a.fill("dialog[open] [name=tinh_trang]", "Tầng trống");
  await a.click("dialog[open] button.chinh"); await a.waitForSelector("#ds:not([hidden])");
  await cho(() => chu(a, "#gui"), "Đã gửi hết"); dat("mã lạ, bỏ thừa, bỏ chọn, không tìm thấy");
  await hinh(a, "7_danh_sach");

  // ---- Đóng đợt khi máy c còn thao tác chưa gửi: báo rõ, mở lại thì gửi được
  await c.context().setOffline(true); await go(c, "VH-D01-K01-T02");
  await dong(c, "CTKT-2012-0102").locator("[data-kq=THIEU]").click();
  await ql.goto(trangDot); await hinh(ql, "8_quan_ly"); await ql.click("text=Đóng đợt");
  await cho(() => a.locator("#vao").isVisible(), true); assert.match(await chu(a, "#vao"), /đã đóng/);
  assert.equal(await a.evaluate(() => new Promise((r) => { const q = indexedDB.open("kiem-ke"); q.onsuccess = () => {
    const t = q.result.transaction("chung").objectStore("chung").count(); t.onsuccess = () => r(t.result); }; })), 0); dat("đóng đợt: máy xóa dữ liệu");
  await c.context().setOffline(false);
  await cho(async () => /1 thao tác chưa gửi/.test(await chu(c, "body")), true); dat("đóng đợt: báo thao tác chưa gửi");
  await ql.click("text=Mở lại đợt"); await c.click("dialog[open] button.chinh"); await cho(() => chu(c, "#gui"), "Đã gửi hết"); dat("mở lại đợt gửi tiếp được");

  // ---- Kết quả Excel
  await ql.goto(trangDot);
  const [t] = await Promise.all([ql.waitForEvent("download"), ql.click("text=Tải kết quả Excel")]);
  const x = path.join(tam, "kq.xlsx"); await t.saveAs(x); if (HINH) fs.copyFileSync(x, path.join(HINH, "ket_qua_vi_du.xlsx"));
  const kq = JSON.parse(execFileSync(process.env.PYTHON || "python3", ["-c", `
import json,sys;from openpyxl import load_workbook
w=load_workbook(sys.argv[1]);print(json.dumps([{r[0].value:r[1].value for r in w["Tổng hợp"].iter_rows() if r[0].value},[[c.value for c in r][0:4:3] for r in w["Chênh lệch"].iter_rows(min_row=2)]]))`, x]));
  assert.equal(kq[0]["Hộp, tầng kệ đã kiểm xong"], "3/3");
  assert.deepStrictEqual([kq[0]["Có"], kq[0]["Hư hỏng"], kq[0]["Thiếu"], kq[0]["Thiếu, đang cho mượn"], kq[0]["Thừa"], kq[0]["Chưa kiểm"]], [2, 1, 3, 1, 1, 0]);
  dat("Excel đúng số");
  assert.deepStrictEqual(loiTrang, []); dat("không lỗi JavaScript, không vi phạm CSP");
  await b.close(); fs.rmSync(tam, { recursive: true }); console.log(`Đạt ${so} bước.`);
})().catch((e) => { console.error("TRƯỢT:", e.message || e, e.stack); process.exit(1); });
