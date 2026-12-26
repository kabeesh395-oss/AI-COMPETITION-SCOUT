import {start} from './scout.js';
import {readReport,catalogue,formatTime} from './site-actions.js';
const $=id=>document.getElementById(id);
let engine,busy=false;
function lock(value){
  busy=value;
  for(const b of document.querySelectorAll('button')) b.disabled=value;
  $('send').disabled=value||!engine;
}
function show(text) {
  const target=$('answer');
  target.replaceChildren();
  for(const part of text.split(/(https:\/\/[^\s]+)/)){
    if(/^https:\/\/(unstop\.com|zindi\.africa)\/[a-zA-Z0-9/_-]+$/.test(part)){
      const a=document.createElement('a');
      a.href=part;a.textContent='Source ↗';a.rel='noopener noreferrer';a.target='_blank';target.append(a);
    }else target.append(document.createTextNode(part));
  }
}
async function setup(key=''){
  if(busy)return;
  lock(true);engine=null;
  $('key').value='';$('route').textContent='Opening network…';show('');
  try{
    engine=await start(new URL('./',import.meta.url).href,key,$('model').value);
    $('route').textContent=key?'OTARI · USER KEY ACTIVE':'LOCAL · KEYWORD SEARCH + PLANNING';
    if(key)document.querySelector('details').open=false;
  }catch{
    $('route').textContent='Setup failed. Clear settings to retry local mode.';
  }finally{lock(false)}
}
async function ask(text) {
  if(!engine||busy||!text.trim())return;
  lock(true);$('prompt').value='';show('Working…');
  const mode=engine.byokKey?'OTARI':'LOCAL';
  const offset=engine.trace.events.length;
  try{
    const reply=await engine.run(text.trim());
    const actions=engine.trace.events.slice(offset).filter(e=>e.phase==='start'&&e.kind==='tool').map(e=>e.tool.replace(/^website_/,'').replaceAll('_',' '));
    $('route').textContent=[mode,'Scout guide',...actions].join(' → ');
    show(reply||'No response. Try a different event.');
  }catch{
    show(engine.byokKey?'Model call failed. Check your key, model and quota, or switch to local mode.':'The public report or network could not be read. Reload to retry.');
  }finally{lock(false)}
}
$('ask').onsubmit=e=>{e.preventDefault();ask($('prompt').value)};
$('setup').onsubmit=e=>{e.preventDefault();const key=$('key').value.trim();if(key)setup(key)};
$('reset').onclick=()=>setup();
for(const b of document.querySelectorAll('.quick button')) b.onclick=()=>ask(b.textContent);
async function draw(){
  const report=await readReport();
  const rows=catalogue(report);
  $('asof').textContent='Snapshot from '+formatTime(Date.parse(report.scanned_at)).split(',')[0]+' · '+rows.length+' leads';
  if(!rows.length)$('list').textContent='No remaining deadlines. Refresh the public snapshot.';
  for(const r of rows){
    const item=document.createElement('article'),a=document.createElement('a'),d=document.createElement('small'),btn=document.createElement('button');
    a.href=r.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent=r.title+' ↗';
    d.textContent=r.deadline;btn.textContent='Plan';btn.setAttribute('aria-label','Plan for '+r.title);
    btn.onclick=()=>{ask('Plan for '+r.title);$('ask').scrollIntoView({block:'center'})};
    item.append(a,d,btn);$('list').append(item);
  }
}
await setup();
draw().catch(()=>{$('asof').textContent='Report unavailable. Reload to retry.'});
