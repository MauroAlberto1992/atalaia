// Builds frontend/public/favicon.ico (16 and 32 px PNGs) from favicon.svg,
// with the Playwright/Chromium already used for the browser checks (no new dependency).
// Run once from the repository root: node scripts/make_favicon.cjs
const { chromium } = require("playwright");
const fs = require("fs");

(async () => {
  const svg = fs.readFileSync("frontend/public/favicon.svg", "utf8");
  const browser = await chromium.launch();
  const pngs = [];
  for (const size of [16, 32]) {
    const page = await browser.newPage({ viewport: { width: size, height: size } });
    await page.setContent(`<html><body style="margin:0;background:transparent">${svg.replace("<svg ", `<svg width="${size}" height="${size}" `)}</body></html>`);
    pngs.push({ size, data: await page.screenshot({ omitBackground: true }) });
    await page.close();
  }
  await browser.close();
  // ICO container: header, one directory entry per image, then the PNGs.
  const header = Buffer.alloc(6);
  header.writeUInt16LE(0, 0);
  header.writeUInt16LE(1, 2); // type: icon
  header.writeUInt16LE(pngs.length, 4);
  let offset = 6 + 16 * pngs.length;
  const entries = pngs.map(({ size, data }) => {
    const e = Buffer.alloc(16);
    e.writeUInt8(size, 0);
    e.writeUInt8(size, 1);
    e.writeUInt16LE(1, 4); // colour planes
    e.writeUInt16LE(32, 6); // bits per pixel
    e.writeUInt32LE(data.length, 8);
    e.writeUInt32LE(offset, 12);
    offset += data.length;
    return e;
  });
  fs.writeFileSync("frontend/public/favicon.ico", Buffer.concat([header, ...entries, ...pngs.map((p) => p.data)]));
  console.log("wrote frontend/public/favicon.ico");
})();
