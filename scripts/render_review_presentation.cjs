/* Preview the shared drawing source. This is not a PowerPoint rendering engine. */
const fs=require('node:fs');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const puppeteer=require(process.argv[2] || 'puppeteer');
(async()=>{
  const docs=path.resolve(__dirname,'../docs');
  const dir=path.join(docs,'ppt预览');
  const files=fs.readdirSync(dir).filter(f=>/^slide-\d+\.svg$/.test(f)).sort();
  const browser=await puppeteer.launch({headless:true});
  try {
    const page=await browser.newPage();
    await page.setViewport({width:1600,height:900,deviceScaleFactor:1});
    for(const f of files){
      await page.goto(pathToFileURL(path.join(dir,f)).href,{waitUntil:'load'});
      await page.evaluate(()=>document.fonts.ready);
      await page.screenshot({path:path.join(dir,f.replace('.svg','.png'))});
    }
    const sheets=files.map((f,i)=>`<section><img alt="第 ${i+1} 页" src="data:image/svg+xml;base64,${fs.readFileSync(path.join(dir,f)).toString('base64')}"></section>`).join('\n');
    const html=`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>统计审评 PoC 演示文稿同源预览</title><style>@page{size:13.333333in 7.5in;margin:0}*{box-sizing:border-box}body{margin:0;background:#edf2ef}section{width:13.333333in;height:7.5in;break-after:page;background:white;margin:0 auto 20px}section img{display:block;width:100%;height:100%}@media print{section{margin:0}}</style>${sheets}</html>`;
    fs.writeFileSync(path.join(docs,'统计审评PoC演示文稿预览.html'),html);
    await page.goto(pathToFileURL(path.join(docs,'统计审评PoC演示文稿预览.html')).href,{waitUntil:'load'});
    await page.evaluate(()=>document.fonts.ready);
    await page.pdf({path:path.join(docs,'统计审评PoC演示文稿预览.pdf'),printBackground:true,preferCSSPageSize:true});
    console.log(`Rendered ${files.length} shared-source slides, HTML and PDF preview.`);
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
