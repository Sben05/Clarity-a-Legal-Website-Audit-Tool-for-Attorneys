/* Record the working browser demo, then add local synthetic narration.
   Dependencies: playwright and ffmpeg-static, resolvable through NODE_PATH.
   macOS voiceover uses the built-in `say` command; no recording is uploaded. */
const fs = require('fs');
const path = require('path');
const {execFileSync, spawnSync} = require('child_process');
const {chromium} = require('playwright');
const ffmpeg = require('ffmpeg-static');
const root = path.resolve(__dirname, '..');
const out = path.join(root, 'presentation', 'walkthrough');
fs.mkdirSync(out, {recursive: true});
const base = process.env.CLARITY_URL || 'http://127.0.0.1:8765';
const website = (process.env.CLARITY_DEMO_URL || new URL('/demo/',base).href);
const chapters = [
 ['Meet Clarity', 'A real workflow, using a fictional company', 'This is Clarity, an attorney-assist tool for reviewing potential red flags in a digital health company. In this walkthrough, we will review Lanternway Health, a fictional company with deliberately planted issues. The website works, but it provides no medical services.'],
 ['The demo website', 'Linked HTML pages that Clarity can capture', 'Lanternway has ordinary, linked pages for its services, pricing, clinicians, privacy policy, and terms. Its marketing contains statements that a reviewer should examine, including this claimed reduction in anxiety symptoms. These statements are sample review material, not real clinical claims.'],
 ['Try the assessment', 'Interactive demo; no appointment or data submission', 'The assessment also works. We can choose a care pathway and continue to the relevant information. This flow stays in the browser. It does not submit health information, collect payment, or book an appointment.'],
 ['Open Clarity', 'Dedicated demo client; existing work stays available', 'Now we open Clarity. Demo setup brings the fictional website and the recording steps into one place. Opening the dedicated demo client keeps this walkthrough separate from other client work and pre-fills the website address for the next check.'],
 ['Start a website check', 'Homepage, privacy policy, and care workflow', 'From the client dashboard, choose New check and submit the public website address. Clarity captures the site and reviews three key pages with its Generalist prompt. Identical inputs may reuse saved model answers. We are showing the actual review workflow, not a fabricated results animation.'],
 ['Review the findings', 'Potential issues, ranked by checklist severity', 'The completed review presents potential issues as severity-ranked cards. Each card includes the category, source page, model prompt that found it, quoted language, and review status. These are preliminary findings for an attorney to assess, not final legal conclusions.'],
 ['Organize the review', 'Category views, severity views, and filters', 'We can group findings by category or severity, then filter to the critical issues. This helps the reviewer focus the discussion. Clearing the filter returns the full set, and the same filtered selection is used when preparing an email draft or Word memo.'],
 ['Inspect a finding', 'Exact source language, rationale, suggested fix, and authority', 'Opening a finding shows its exact source paragraph, why the checklist considers it relevant, a suggested fix, and the checklist authority. Clarity checks model quotes against captured text. The legal authorities still require attorney verification, as the interface notes.'],
 ['Show the evidence', 'The finding highlighted on the captured page', 'Show on page takes us back to the captured website with the relevant words highlighted. The original page layout helps an attorney understand the statement in context. The side panel keeps the findings for this page alongside the evidence.'],
 ['Record attorney judgment', 'Save a comment and update the review status', 'Back in the finding, we can record a concrete follow-up: request the study supporting the advertised outcome. For this demonstration, we will mark the review item resolved and save it. Changing this status records a decision; it does not edit or remediate the client website.'],
 ['Prepare an email draft', 'Review the draft before sending', 'Email prepares a draft from the selected findings, including comments and statuses. The attorney can review, copy, or open the draft in a mail app. This demonstration does not send any email.'],
 ['Export a Word memo', 'A downloadable draft for attorney review', 'Download exports the currently visible findings as a Word document. This gives the team an editable draft for its review and client discussion. The memo remains preliminary and carries the same need for attorney judgment as the dashboard.'],
 ['Compare previous checks', 'Saved history and changes between reviews', 'Previous checks preserves completed reviews, so we can open an earlier check and return to the current one. The dashboard reports new and gone findings between checks. A status update is separate from whether the underlying language has changed.'],
 ['Ask a follow-up', 'A real Gemini answer using the stored checks', 'The question panel sends a follow-up to Gemini using the stored check data. Here we ask for two findings to discuss with the client. We will show the actual response. Unlike browsing saved results, a new answer requires the model connection to be available.'],
 ['Ready for a team demo', 'Capture, review, evidence, judgment, and export', 'That is the full workflow: open the fictional website, start a check, organize findings, inspect evidence, record attorney judgment, and prepare a deliverable. Lanternway has a public link. This recording uses the locally running Clarity app; its permanent hosted link is still pending. The voiceover you heard was synthesized.']
];
const sleep = ms => new Promise(r => setTimeout(r, ms));

// Generate all narration before opening the recording context.
for (let i=0; i<chapters.length; i++) {
 const p = path.join(out, `narration-${String(i+1).padStart(2,'0')}`);
 fs.writeFileSync(p+'.txt', chapters[i][2]);
 execFileSync('/usr/bin/say',['-v','Samantha','-r','174','--file-format=WAVE','--data-format=LEI16@24000','-o',p+'.wav','-f',p+'.txt']);
 chapters[i].push(p+'.wav');
 const info=execFileSync('python3',['-c','import wave,sys; f=wave.open(sys.argv[1]); print(f.getnframes()/f.getframerate())',p+'.wav'],{encoding:'utf8'});
 chapters[i].push(Number(info.trim()));
}

(async()=>{
 let caption = {title:'',text:''};
 const timeline=[];
 const browser=await chromium.launch({executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 const context=await browser.newContext({viewport:{width:1440,height:1080},recordVideo:{dir:out,size:{width:1440,height:1080}},acceptDownloads:true});
 await context.exposeBinding('__walkthroughCaption',()=>caption);
 await context.addInitScript(()=>{
  if(window.top!==window)return;
  document.addEventListener('DOMContentLoaded',()=>{
   const style=document.createElement('style');
   style.textContent=`html{scroll-behavior:smooth}body{padding-bottom:110px!important}#walkthrough-caption{position:fixed;left:24px;right:24px;bottom:20px;z-index:2147483647;padding:17px 24px;border:1px solid #ffffff40;border-radius:12px;background:rgba(4,28,35,.96);color:#fff;font:17px/1.4 -apple-system,BlinkMacSystemFont,Arial,sans-serif;box-shadow:0 8px 30px #0004;pointer-events:none;display:flex;align-items:center;gap:25px}#walkthrough-caption strong{font-size:20px;color:#a9e6d8;min-width:225px}#walkthrough-caption span{font-size:17px}#walkthrough-cursor{position:fixed;z-index:2147483646;pointer-events:none;width:20px;height:20px;border:3px solid #007788;border-radius:50%;background:#ffffffa0;transform:translate(-50%,-50%);box-shadow:0 0 0 5px #5cc8bb40;left:-100px;top:-100px}`;
   document.head.append(style);
   const banner=document.createElement('div');banner.id='walkthrough-caption';
   const title=document.createElement('strong'), text=document.createElement('span'); banner.append(title,text);document.body.append(banner);
   const cursor=document.createElement('div');cursor.id='walkthrough-cursor';document.body.append(cursor);
   document.addEventListener('mousemove',event=>{cursor.style.left=event.clientX+'px';cursor.style.top=event.clientY+'px';});
   const update=()=>window.__walkthroughCaption().then(c=>{title.textContent=c.title;text.textContent=c.text;}).catch(()=>{});
   update();setInterval(update,180);
  });
 });
 const page=await context.newPage();
 const started=Date.now();
 const video=page.video();
 const click=async locator=>{await locator.scrollIntoViewIfNeeded();const box=await locator.boundingBox();if(box)await page.mouse.move(box.x+box.width/2,box.y+box.height/2,{steps:24});await sleep(450);await locator.click();await sleep(650);};
 const go=async url=>{await page.goto(url,{waitUntil:'networkidle'});await sleep(500);};
 const stage=async(i,action)=>{
  const chapter=chapters[i];caption={title:chapter[0],text:chapter[1]};
  await sleep(250);const start=(Date.now()-started)/1000;
  timeline.push({index:i,start,title:chapter[0],text:chapter[2],audio:chapter[3],duration:chapter[4]});
  console.log(`Chapter ${i+1}: ${chapter[0]}`);
  await action();
  await sleep(Math.max(1000,(start+chapter[4]+1.3)*1000-(Date.now()-started)));
 };
 let clientUrl, currentUrl, rid, issueUrl;
 try {
  await go(website);
  await stage(0,async()=>{await page.mouse.move(500,400,{steps:30});});
  await stage(1,async()=>{await page.evaluate(()=>window.scrollTo({top:430,behavior:'smooth'}));await sleep(2400);await page.evaluate(()=>window.scrollTo({top:0,behavior:'smooth'}));});
  await stage(2,async()=>{await click(page.getByRole('link',{name:'Get started',exact:true}));await click(page.getByRole('radio',{name:'ADHD care',exact:true}));await click(page.getByRole('button',{name:'Continue',exact:true}));await sleep(2500);await click(page.getByRole('link',{name:'Explore ADHD care',exact:true}));});
  await stage(3,async()=>{await go(base+'/rehearsal');await click(page.getByRole('button',{name:'Get started',exact:true}));await sleep(1600);await click(page.getByRole('button',{name:/Create demo client|Open demo client/}));clientUrl=page.url();});
  await stage(4,async()=>{
   await click(page.locator('#newcheck-open'));await sleep(2000);
   await click(page.getByRole('button',{name:'Start check',exact:true}));
   await page.waitForFunction(()=>!document.querySelector('#running'),null,{timeout:150000});
   await page.locator('article.flag').first().waitFor({timeout:10000});
   currentUrl=page.url();rid=await page.evaluate(()=>CL.rid);
   console.log('Review completed:',rid);
  });
  await stage(5,async()=>{await page.evaluate(()=>window.scrollTo({top:200,behavior:'smooth'}));await sleep(2800);await page.evaluate(()=>window.scrollTo({top:0,behavior:'smooth'}));});
  await stage(6,async()=>{await click(page.getByRole('button',{name:'By category',exact:true}));await sleep(1700);await click(page.getByRole('button',{name:'By severity',exact:true}));await sleep(1700);await click(page.getByRole('button',{name:'All',exact:true}));await page.locator('select[data-f="sev"]').selectOption('Critical');await sleep(2500);await page.locator('select[data-f="sev"]').selectOption('');});
  await stage(7,async()=>{await click(page.locator('article.flag h3 a').first());issueUrl=page.url();await sleep(3000);await page.evaluate(()=>window.scrollTo({top:470,behavior:'smooth'}));});
  await stage(8,async()=>{await page.evaluate(()=>window.scrollTo({top:0,behavior:'smooth'}));await click(page.getByRole('link',{name:'Show on page',exact:true}));await sleep(3000);const frame=page.frameLocator('#frame');await frame.locator('mark').first().waitFor();});
  await stage(9,async()=>{await go(issueUrl);await page.getByLabel('Comment',{exact:true}).pressSequentially('Request the study supporting the advertised 60% outcome before approving this language.',{delay:42});await click(page.getByRole('radio',{name:'Resolved',exact:true}));await click(page.getByRole('button',{name:'Save and go back',exact:true}));});
  await stage(10,async()=>{await click(page.locator('#email-all'));await page.locator('#mail[open]').waitFor();await page.locator('#mail-body').evaluate(el=>el.scrollTop=0);await sleep(6000);await click(page.getByRole('button',{name:'Close',exact:true}));});
  await stage(11,async()=>{const download=page.waitForEvent('download');await click(page.locator('#download'));await (await download).saveAs(path.join(out,'Clarity-walkthrough-memo.docx'));caption={title:chapters[11][0],text:'Word memo downloaded successfully · No email sent'};});
  await stage(12,async()=>{await page.getByRole('heading',{name:'Previous checks',exact:true}).scrollIntoViewIfNeeded();await sleep(2200);const checks=page.locator('.checks li a').filter({hasNotText:'Score'});if(await checks.count()>1){await click(checks.nth(1));await sleep(2400);await click(page.getByRole('link',{name:'Show the current check',exact:true}));}await page.evaluate(()=>window.scrollTo({top:0,behavior:'smooth'}));});
  await stage(13,async()=>{await page.locator('#ask').pressSequentially('What are the top two findings to discuss with the client? Keep your answer under 70 words.',{delay:38});await click(page.locator('#chatform button'));await page.waitForFunction(()=>{const m=document.querySelector('#chatlog .msg.model:last-child');return m&&!m.classList.contains('pending');},null,{timeout:120000});const text=await page.locator('#chatlog .msg.model').last().textContent();if(await page.locator('#chatlog .msg.model.err').count())throw Error('Chat failed: '+text);console.log('Real model follow-up answered.');await sleep(3500);});
  await stage(14,async()=>{await click(page.locator('#theme'));await sleep(2500);await click(page.locator('#theme'));});
  await page.screenshot({path:path.join(out,'walkthrough-poster.png')});
  fs.writeFileSync(path.join(out,'timeline.json'),JSON.stringify({started,clientUrl,rid,timeline},null,2));
 } finally {
  await context.close();await browser.close();
 }
 const raw=await video.path();
 fs.writeFileSync(path.join(out,'raw-video-path.txt'),raw);
 console.log('Browser recording saved:',raw);
 // Align narration with actual browser chapter timings, preserving real waiting time.
 const args=['-y','-i',raw];timeline.forEach(t=>args.push('-i',t.audio));
 const filters=timeline.map((t,i)=>`[${i+1}:a]adelay=${Math.round(t.start*1000)}:all=1[a${i}]`);
 filters.push(timeline.map((_,i)=>`[a${i}]`).join('')+`amix=inputs=${timeline.length}:duration=longest:normalize=0,apad[audio]`);
 const dest=path.join(out,'Clarity-full-walkthrough.mp4');
 args.push('-filter_complex',filters.join(';'),'-map','0:v:0','-map','[audio]','-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart','-shortest',dest);
 const encode=spawnSync(ffmpeg,args,{stdio:['ignore','ignore','pipe'],maxBuffer:20*1024*1024});
 if(encode.status!==0)throw Error(encode.stderr.toString());
 const stamp=s=>{const ms=Math.round(s*1000);return `${String(Math.floor(ms/3600000)).padStart(2,'0')}:${String(Math.floor(ms/60000)%60).padStart(2,'0')}:${String(Math.floor(ms/1000)%60).padStart(2,'0')},${String(ms%1000).padStart(3,'0')}`;};
 let cues=[];
 for(const t of timeline){const sentences=t.text.match(/[^.!?]+[.!?]+(?:\s|$)|[^.!?]+$/g)||[t.text];const weights=sentences.map(s=>s.length);let offset=0;
  sentences.forEach((s,i)=>{const duration=t.duration*weights[i]/weights.reduce((a,b)=>a+b,0);cues.push(`${cues.length+1}\n${stamp(t.start+offset)} --> ${stamp(t.start+offset+duration)}\n${s.trim()}\n`);offset+=duration;});}
 fs.writeFileSync(path.join(out,'Clarity-full-walkthrough.srt'),cues.join('\n'));
 fs.writeFileSync(path.join(out,'Narration-transcript.txt'),'Synthetic voice: macOS Samantha. Browser actions and model responses are real.\n\n'+timeline.map(t=>`${t.title}\n${t.text}`).join('\n\n'));
 console.log('Finished:',dest);
})().catch(e=>{console.error(e);process.exitCode=1;});
