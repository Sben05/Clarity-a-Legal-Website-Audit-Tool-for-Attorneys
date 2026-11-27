/* Record sentence-sized takes with matching captions and exact UI spotlights.
   NODE_PATH=/tmp/clarity-browser-qa/node_modules node scripts/record_walkthrough_v2.cjs
   Narration is generated separately from the user's authorized voice reference. */
const fs=require('fs'),path=require('path');
const {chromium}=require('playwright');
const root=path.resolve(__dirname,'..');
const out=process.env.CLARITY_RECORD_OUT||path.join(root,'presentation','walkthrough-v2');
fs.mkdirSync(out,{recursive:true});
const shots=JSON.parse(fs.readFileSync(path.join(__dirname,'walkthrough-v2.json'),'utf8'));
const base=process.env.CLARITY_URL||'http://127.0.0.1:8765';
const site=(process.env.CLARITY_DEMO_URL || new URL('/demo/',base).href);
const sleep=ms=>new Promise(r=>setTimeout(r,ms));

(async()=>{
 const browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 const context=await browser.newContext({viewport:{width:1600,height:900},recordVideo:{dir:out,size:{width:1600,height:900}},acceptDownloads:true});
 // Recording-only title card; the Python app serves unlisted extensions as downloads.
 await context.route(base+'/static/recording-title.html*',route=>route.fulfill({
  status:200,contentType:'text/html',body:fs.readFileSync(path.join(root,'static/recording-title.html'),'utf8')
 }));
 let cue={chapter:'Clarity',text:'',box:null};
 await context.exposeBinding('__walkCue',()=>cue);
 await context.addInitScript(()=>{
  if(window.top!==window)return;
  document.addEventListener('DOMContentLoaded',()=>{
   if(document.getElementById('v2-caption'))return;
   document.documentElement.style.scrollBehavior='auto';
   const style=document.createElement('style');
   style.textContent=`body{padding-top:30px!important;padding-bottom:190px!important}#v2-top,#v2-caption,#v2-spot,#v2-pointer{pointer-events:none!important;position:fixed!important;box-sizing:border-box!important;font-family:-apple-system,BlinkMacSystemFont,Arial,sans-serif!important}#v2-top{z-index:2147483647;top:0;left:0;right:0;padding:8px 22px;background:#062c36;color:#b3eee3;font-size:13px;font-weight:650;letter-spacing:.08em;text-transform:uppercase}#v2-caption{z-index:2147483647;left:0;right:0;bottom:0;min-height:114px;display:flex;align-items:center;justify-content:center;padding:18px 56px 22px;background:#06232c;color:white;font-size:25px;line-height:1.35;text-align:center;font-weight:500;border-top:2px solid #71cdbc}#v2-caption span{max-width:1420px}#v2-spot{z-index:2147483645;border:3px solid #48e7d0;border-radius:8px;box-shadow:0 0 0 9999px rgba(0,17,25,.46),0 0 20px #48e7d066;transition:left .24s,top .24s,width .24s,height .24s;display:none}#v2-pointer{z-index:2147483646;width:15px;height:15px;border:2px solid #006c7d;border-radius:50%;background:#fff;box-shadow:0 0 0 5px #72e3d750;left:-100px;top:-100px;transform:translate(-50%,-50%)}.chat{height:calc(100vh - 185px)!important;min-height:360px!important}`;
   document.head.append(style);
   const top=document.createElement('div');top.id='v2-top';
   const caption=document.createElement('div');caption.id='v2-caption';
   const words=document.createElement('span');caption.append(words);
   const spot=document.createElement('div');spot.id='v2-spot';
   const pointer=document.createElement('div');pointer.id='v2-pointer';
   document.addEventListener('mousemove',e=>{pointer.style.left=e.clientX+'px';pointer.style.top=e.clientY+'px';});
   const update=async()=>{
    const c=await window.__walkCue();const host=document.querySelector('dialog[open]')||document.body;
    for(const el of [spot,pointer,top,caption])if(el.parentNode!==host)host.append(el);
    top.textContent=c.chapter;words.textContent=c.text;
    if(c.box){const b=c.box;spot.style.display='block';spot.style.left=b.x+'px';spot.style.top=b.y+'px';spot.style.width=b.width+'px';spot.style.height=b.height+'px';}
    else spot.style.display='none';
   };
   update().catch(()=>{});setInterval(()=>update().catch(()=>{}),100);
  });
 });
 const page=await context.newPage(),video=page.video(),zero=Date.now(),takes=[];
 let clientUrl,issueUrl,rid,memoPath=path.join(root,'presentation/walkthrough-v2/Clarity-review-memo.docx');
 const go=async url=>{cue.box=null;await page.goto(url,{waitUntil:'networkidle'});await sleep(250);};
 const click=async locator=>{await locator.scrollIntoViewIfNeeded();const b=await locator.boundingBox();if(b)await page.mouse.move(b.x+b.width/2,b.y+b.height/2,{steps:18});await sleep(170);await locator.click();await sleep(300);cue.box=null;};
 const spotlight=async(locator,scroll=true)=>{
  await locator.waitFor({state:'visible'});
  if(scroll)await locator.evaluate(el=>el.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'}));
  await sleep(200);const b=await locator.boundingBox();if(!b)throw Error('Highlight target has no bounds');
  cue.box={x:Math.max(6,b.x-9),y:Math.max(36,b.y-8),width:Math.min(b.width+18,1588),height:b.height+16};
  await sleep(350);
 };
 const take=async(id,action)=>{
  if(process.env.CLARITY_ONLY_SHOT&&process.env.CLARITY_ONLY_SHOT!==id)return;
  const s=shots.find(s=>s.id===id);cue={chapter:s.chapter,text:s.text,box:null};
  const start=(Date.now()-zero)/1000;
  console.log('Recording:',id);
  await action();await sleep(1600);
  const filename=String(shots.indexOf(s)+1).padStart(2,'0')+'-'+id+'.png';
  await page.screenshot({path:path.join(out,filename)});
  takes.push({...s,start,end:(Date.now()-zero)/1000,screenshot:filename});
  fs.writeFileSync(path.join(out,'takes.json'),JSON.stringify({width:1600,height:900,clientUrl,rid,takes},null,2));
 };
 const titleCard=async closing=>{
  await go(base+'/static/recording-title.html'+(closing?'?closing=1':''));
 };
 try{
  await titleCard(false);
  await take('intro',async()=>{await spotlight(page.locator('h1'));});
  await take('purpose',async()=>{await spotlight(page.locator('.steps'));});
  await take('demo-company',async()=>{await go(site);await spotlight(page.locator('header .brand'),false);await sleep(1200);await spotlight(page.locator('.hero h1'),false);});
  await take('demo-claim',async()=>{await spotlight(page.locator('.hero p').filter({hasText:'clinically proven'}));});
  await take('demo-privacy',async()=>{await go(site+'privacy.html');await spotlight(page.locator('main p').filter({hasText:'advertising partners'}));});
  await take('assessment',async()=>{await go(site+'assessment.html');await spotlight(page.locator('fieldset'));await click(page.getByRole('radio',{name:'ADHD care',exact:true}));await click(page.getByRole('button',{name:'Continue',exact:true}));await spotlight(page.locator('#result'));});
  await take('open-app',async()=>{await go(base+'/rehearsal');await spotlight(page.getByRole('button',{name:'Get started',exact:true}));await click(page.getByRole('button',{name:'Get started',exact:true}));});
  await take('demo-client',async()=>{await spotlight(page.locator('#demo-url'));await sleep(800);const b=page.getByRole('button',{name:/Open demo client|Create demo client/});await spotlight(b);await click(b);clientUrl=page.url();});
  await take('new-check',async()=>{await spotlight(page.locator('#newcheck-open'));await click(page.locator('#newcheck-open'));});
  await take('website-url',async()=>{await page.locator('#url').fill(site);await spotlight(page.locator('#url'));await sleep(750);await spotlight(page.getByRole('button',{name:'Start check',exact:true}));await click(page.getByRole('button',{name:'Start check',exact:true}));await page.waitForFunction(()=>!document.querySelector('#running'),null,{timeout:150000});await page.locator('article.flag').first().waitFor();rid=await page.evaluate(()=>CL.rid);});
  await take('results',async()=>{await page.evaluate(()=>window.scrollTo(0,0));cue.box=null;await page.locator('article.flag').first().waitFor();});
  await take('severity',async()=>{await spotlight(page.locator('article.flag').first().locator('.sev'));});
  await take('quoted-language',async()=>{await spotlight(page.locator('article.flag').first().locator('.flag-quote'));});
  await take('categories',async()=>{await spotlight(page.getByRole('button',{name:'By category',exact:true}));await click(page.getByRole('button',{name:'By category',exact:true}));await spotlight(page.locator('#dash .group h3').first());});
  await take('critical-filter',async()=>{await click(page.getByRole('button',{name:'All',exact:true}));await spotlight(page.locator('select[data-f=sev]'));await page.locator('select[data-f=sev]').selectOption('Critical');await sleep(500);cue.box=null;});
  await take('open-finding',async()=>{await page.locator('select[data-f=sev]').selectOption('');await spotlight(page.locator('article.flag h3 a').first());await click(page.locator('article.flag h3 a').first());issueUrl=page.url();});
  await take('source-paragraph',async()=>{await spotlight(page.locator('.excerpt'));});
  await take('why',async()=>{await spotlight(page.locator('.flag-detail h2').filter({hasText:'Why it matters'}).locator('xpath=following-sibling::p[1]'));});
  await take('suggested-fix',async()=>{await spotlight(page.getByLabel('Attorney-entered fix (optional)',{exact:true}));await sleep(1000);await spotlight(page.locator('.flag-detail h2').filter({hasText:'Authority'}).locator('xpath=following-sibling::p[1]'));});
  await take('show-page',async()=>{await spotlight(page.getByRole('link',{name:'Show on page',exact:true}));await click(page.getByRole('link',{name:'Show on page',exact:true}));const target=page.frameLocator('#frame').locator('mark').first();await target.waitFor();await spotlight(target);});
  await take('page-list',async()=>{await spotlight(page.locator('.doclist'));});
  await take('privacy-finding',async()=>{const p=page.locator('.doclist a').filter({hasText:'privacy'});await spotlight(p);await click(p);const target=page.frameLocator('#frame').locator('mark').first();await target.waitFor();await spotlight(target);});
  await take('comment',async()=>{await go(issueUrl);const field=page.getByLabel('Comment',{exact:true});await spotlight(field);await field.fill('');await field.pressSequentially('Request the study supporting the advertised 60% outcome before approving this language.',{delay:28});await spotlight(field);});
  await take('status',async()=>{const field=page.getByRole('radio',{name:'Resolved',exact:true});await spotlight(field.locator('..'));await click(field);await spotlight(page.getByRole('button',{name:'Save and go back',exact:true}));await click(page.getByRole('button',{name:'Save and go back',exact:true}));});
  await take('saved-comment',async()=>{await spotlight(page.locator('article.flag').first());});
  await take('email',async()=>{await spotlight(page.locator('#email-all'));await click(page.locator('#email-all'));await spotlight(page.locator('#mail-body'));await sleep(1200);await click(page.getByRole('button',{name:'Close',exact:true}));});
  await take('download',async()=>{await spotlight(page.locator('#download'));const waiting=page.waitForEvent('download');await click(page.locator('#download'));memoPath=path.join(out,'Clarity-review-memo.docx');await(await waiting).saveAs(memoPath);});
  await take('memo',async()=>{
   const{execFileSync}=require('child_process');const text=execFileSync('python3',['-c','import zipfile,sys,xml.etree.ElementTree as E; z=zipfile.ZipFile(sys.argv[1]); r=E.fromstring(z.read("word/document.xml")); ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}; print("\\n".join("".join(p.itertext()) for p in r.findall(".//w:p",ns)))',memoPath],{encoding:'utf8'});
   await page.evaluate(text=>{document.querySelector('main').innerHTML='';const paper=document.createElement('article');paper.id='memo-preview';paper.style.cssText='max-width:1050px;margin:20px auto 200px;background:white;color:#142a31;padding:45px 65px;font:19px/1.7 Georgia,serif;box-shadow:0 10px 45px #0003';for(const line of text.split('\n')){const p=document.createElement('p');p.style.cssText='font:inherit;color:inherit;margin:.65rem 0';p.textContent=line;paper.append(p);}document.querySelector('main').append(paper);window.scrollTo(0,0);},text);
   cue.box=null;await sleep(700);
   await spotlight(page.locator('#memo-preview p').filter({hasText:'Language:'}).first());await sleep(1000);
   await spotlight(page.locator('#memo-preview p').filter({hasText:'Comment: Request the study'}).first());
  });
  await take('history',async()=>{await go(clientUrl);await spotlight(page.locator('.checks'));await sleep(1600);const checks=page.locator('.checks li a').filter({hasNotText:'Score'});if(await checks.count()>1){await click(checks.nth(1));await spotlight(page.locator('.notice'));await sleep(1000);await click(page.getByRole('link',{name:'Show the current check',exact:true}));}await spotlight(page.locator('.checks'));});
  await take('ask',async()=>{await page.evaluate(()=>window.scrollTo(0,0));const f=page.locator('#ask');await spotlight(f);await f.pressSequentially('Which two findings should we discuss with the client first? Answer in two short bullets.',{delay:25});await spotlight(page.locator('#chatform button'));await click(page.locator('#chatform button'));await page.waitForFunction(()=>{const m=document.querySelector('#chatlog .msg.model:last-child');return m&&!m.classList.contains('pending');},null,{timeout:120000});if(await page.locator('#chatlog .msg.model.err').count())throw Error('Model follow-up failed');});
  await take('answer',async()=>{await spotlight(page.locator('#chatlog .msg.model').last());});
  await take('closing',async()=>{await titleCard(true);await spotlight(page.locator('.steps'));});
 }finally{await context.close();await browser.close();}
 fs.writeFileSync(path.join(out,'takes.json'),JSON.stringify({width:1600,height:900,clientUrl,rid,raw:await video.path(),takes},null,2));
 console.log('Finished all',takes.length,'takes.');
})().catch(e=>{console.error(e);process.exitCode=1;});
