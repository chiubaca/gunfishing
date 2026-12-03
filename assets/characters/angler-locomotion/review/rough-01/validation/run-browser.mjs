import puppeteer from 'puppeteer-core';
import {writeFile} from 'node:fs/promises';
const browser=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox','--allow-file-access-from-files']});
try {
 console.log(await browser.version());
 const page=await browser.newPage();
 page.on('console',m=>console.log('browser',m.type(),m.text()));
 page.on('pageerror',m=>console.error('page error',m));
 await page.goto(new URL('./playback.html',import.meta.url).href);
 await page.waitForFunction(()=>window.result||window.failed,{timeout:120000});
 const result=await page.evaluate(()=>({result:window.result,failed:window.failed}));
 if(result.failed) throw new Error(result.failed);
 await writeFile(new URL('./runtime-data.json',import.meta.url),JSON.stringify(result.result)+'\n');
 console.log('Completed browser probe');
} finally {await browser.close()}
