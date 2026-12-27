import { chromium } from 'playwright';
import { createServer } from 'vite';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
import react from '@vitejs/plugin-react';
import tailwind from '@tailwindcss/vite';

const before = process.argv[2] === 'before';
const server = await createServer({
  configFile:false, root:resolve('client'), plugins:[react(),tailwind()],
  resolve:{alias:{'@':resolve('client')}},
  server:{host:'127.0.0.1', port:5191, strictPort:true, hmr:false},
  optimizeDeps:{entries:['save-probe.html']},
});
const browser = await chromium.launch();
try {
  await server.listen();
  for (const [width,theme] of [[390,'dark'],[950,'light']]) {
    const mobile = width === 390;
    const page = await browser.newPage({viewport:{width,height:580},hasTouch:mobile,isMobile:mobile});
    page.setDefaultTimeout(25000);
    const errors = [];
    let downloads=0;
    page.on('download',()=>downloads++);
    page.on('pageerror',err=>{errors.push(err.message);console.error(err.message)});
    await page.goto('http://127.0.0.1:5191/save-probe.html?'+theme);
    const button = page.getByRole('button',{name:'Download summary.md',exact:true});
    await button.waitFor();
    const status = () => button.evaluate(b=>[b.disabled, b.dataset.downloaded??null,
      !!b.querySelector('.lucide-download'), !!b.querySelector('.lucide-check')]);
    const idle=[false,null,true,false], saved=[false,'true',false,true];
    const click=async()=>{
      if(mobile) await button.tap();
      else { await button.focus(); await page.keyboard.press('Enter'); }
      await page.waitForFunction(()=>window.waitingForChoice);
      assert.deepEqual(await status(), [true,null,true,false]);
    };
    const finish=async state=>{
      await page.evaluate(s=>{window.waitingForChoice=false;window.respond(s)},state);
      await page.waitForFunction(()=>!document.querySelector('button').disabled);
    };
    const shot = async label=>{
      await page.screenshot({path:process.env.GITHUB_WORKSPACE+'/shots/'+process.argv[2]+'-'+theme+'-'+label+'.png',clip:{x:0,y:0,width,height:112}});
    };
    assert.deepEqual(await status(),idle);
    await click();
    await finish('cancelled');
    assert.deepEqual(await status(),before?saved:idle);
    await shot('cancel');
    assert.equal(await page.getByRole('alert').count(),0);
    await click();
    await finish('saved');
    assert.deepEqual(await status(),saved);
    await shot('saved');
    await page.waitForFunction(()=>!document.querySelector('button').hasAttribute('data-downloaded'));
    assert.deepEqual(await status(),idle);
    const r=await page.evaluate(()=>[window.dialogs,window.framesSent]);
    const expected=Buffer.from('Quarterly earnings\n');
    assert.deepEqual(r[1],Array(2).fill(expected.toString('base64')));
    assert.equal(r[0].length,2);
    assert.ok(r[0].every(s=>s.name==='summary.md' && s.size===expected.length && s.mime==='text/markdown'));
    assert.notEqual(r[0][0].id,r[0][1].id);
    assert.equal(downloads,0);
    assert.deepEqual(errors,[]);
    console.log(process.argv[2],width,theme,'cancel checkmark',before,'retry confirmed, bytes and name match, reset OK');
    await page.close();
  }
} finally {
  await browser.close();
  await server.close();
}
