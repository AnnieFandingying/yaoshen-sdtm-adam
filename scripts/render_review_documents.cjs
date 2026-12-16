/* Render local proposal artifacts. Requires puppeteer (or a module path as argv[2]). */
const path = require('node:path');
const fs = require('node:fs');
const { pathToFileURL } = require('node:url');
const puppeteer = require(process.argv[2] || 'puppeteer');

(async () => {
  const docs = path.resolve(__dirname, '../docs');
  const browser = await puppeteer.launch({headless: true});
  try {
    for (const stem of ['统计审评PoC流程总览', '业务Agent工具链', '业务任务状态恢复', '模块方法持续改进']) {
      const page = await browser.newPage();
      await page.setViewport({width: 1600, height: 900, deviceScaleFactor: 2});
      await page.goto(pathToFileURL(path.join(docs, stem + '.svg')).href, {waitUntil: 'load'});
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({path: path.join(docs, stem + '.png'), fullPage: true});
      await page.close();
      process.stdout.write('PNG: ' + stem + '\n');
    }
    const page = await browser.newPage();
    await page.goto(pathToFileURL(path.join(docs, '统计审评PoC方案.html')).href, {waitUntil: 'load'});
    await page.evaluate(() => document.fonts.ready);
    await page.pdf({
      path: path.join(docs, '统计审评PoC方案.pdf'),
      format: 'A4', printBackground: true, preferCSSPageSize: true,
      displayHeaderFooter: true,
      headerTemplate: '<span></span>',
      footerTemplate: '<div style="font-family:Arial,sans-serif;font-size:9px;width:100%;text-align:right;color:#657a72;margin:0 17mm;">V3.0 · <span class="pageNumber"></span> / <span class="totalPages"></span></div>',
    });
    fs.copyFileSync(path.join(docs, '统计审评PoC方案.pdf'),
                    path.join(docs, '医院业务Agent统计审评方案.pdf'));
    process.stdout.write('PDF exported.\n');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
