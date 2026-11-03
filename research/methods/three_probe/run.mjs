import puppeteer from 'puppeteer-core'; import fs from 'fs'; import http from 'http'; import path from 'path';
const srv=http.createServer((q,s)=>{const f=path.join(process.cwd(),q.url.split('?')[0]);s.setHeader('Content-Type',f.endsWith('.js')?'text/javascript':'text/html');fs.createReadStream(f).on('error',()=>{s.statusCode=404;s.end()}).pipe(s)}).listen(8765);
const angle=process.argv[2]||'swiftshader';
const b=await puppeteer.launch({executablePath:'/usr/bin/google-chrome',headless:true,args:['--no-sandbox',`--use-angle=${angle}`,'--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const pg=await b.newPage(); pg.on('console',m=>console.log('C:',m.text())); pg.on('pageerror',e=>console.log('E:',e.message)); pg.on('requestfailed',r=>console.log('RF',r.url())); await pg.setViewport({width:540,height:960}); await pg.goto('http://localhost:8765/scene.html'); await pg.waitForFunction('window.ready',{timeout:15000});
console.log(await pg.evaluate(()=>{const g=document.querySelector('canvas').getContext('webgl2');const e=g.getExtension('WEBGL_debug_renderer_info');return g.getParameter(e.UNMASKED_RENDERER_WEBGL)}));
fs.mkdirSync('frames',{recursive:true}); const N=45; const t0=Date.now();
for(let i=0;i<N;i++){const d=await pg.evaluate((i,N)=>window.renderFrame(i,N),i,N); fs.writeFileSync(`frames/${String(i).padStart(4,'0')}.jpg`,Buffer.from(d.split(',')[1],'base64'));}
const ms=(Date.now()-t0)/N; console.log(`${N} frames 540x960 ${ms.toFixed(0)} ms/frame (render+readback+write)`); await b.close(); srv.close();
