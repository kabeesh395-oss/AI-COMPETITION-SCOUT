import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {registerHooks} from 'node:module';
import {start} from '../site/scout.js';
import {catalogue,evaluate,registerActions} from '../site/site-actions.js';
import {registerActions as registerBridge} from '../site/bridge/bridge-actions.js';
const dir=new URL('../site/',import.meta.url);
const report=JSON.parse(await readFile(new URL('events.json',dir),'utf8'));
const judgeEnd=Date.parse('2027-01-19T01:00:00Z');
const origin='https://scout.test';
globalThis.location=new URL(origin);
registerHooks({resolve(id,ctx,next){
  if(id===origin+'/site-actions.js')return {url:new URL('site-actions.js',dir).href,shortCircuit:true};
  return next(id,ctx);
}});
async function asset(url,init){
  const u=new URL(url);
  assert.equal(init.credentials,'omit');
  assert.ok(!init.headers);
  if(u.origin===origin&&['/agent-manifest.json','/competition_scout.network.json','/links.json'].includes(u.pathname))
    return new Response(await readFile(new URL(u.pathname.slice(1),dir)));
  if(u.href===new URL('events.json',dir).href)return Response.json(report);
  throw Error('Unexpected request '+u.origin);
}
globalThis.fetch=asset;
test('only attributed, public future entries, ordered by instant',()=>{
  const rows=catalogue(report,judgeEnd);
  assert.ok(rows.length>=6);
  assert.ok(rows.every((r,i)=>r.time>judgeEnd&&(!i||r.time>=rows[i-1].time)));
  const r=report.opportunities[0];
  const bad=[{...r,url:'javascript:alert(1)'},{...r,url:'https://unstop.com.invalid/'},{...r,url:'https://user@unstop.com/'},{...r,deadline_iso:'2028-02-12T12:30:00'}];
  assert.equal(catalogue({...report,opportunities:[...bad,r,r]},0).length,1);
  assert.equal(catalogue(report,Infinity).length,0);
});
test('a deadline is exclusive and a short window gives no past milestones',()=>{
  const time=Date.parse(report.opportunities.find(e=>e.title.startsWith('FarmEdge')).deadline_iso);
  const plan=evaluate(report,'FarmEdge',true,time-1000);
  assert.equal(plan.steps.length,1);
  assert.match(plan.steps[0].by,/Now/);
  assert.equal(evaluate(report,'FarmEdge',false,time).events.length,0);
});
test('a nonunique plan asks for a choice',()=>{
  assert.match(evaluate(report,'AI',true,judgeEnd).problem,/Choose/);
});
test('bridge has exactly two read-only public operations, separate from local actions',()=>{
  for(const [register,availability] of [[registerActions,'local-only'],[registerBridge,'bridge']]){
    const defs=[];register({register:d=>defs.push(d)});
    assert.deepEqual(defs.map(d=>d.name),['find_events','make_plan']);
    assert.ok(defs.every(d=>d.effect==='read'&&d.availability===availability));
  }
});
test('real Engine executes local search and nested planning without a provider',async t=>{
  t.mock.method(Date,'now',()=>judgeEnd);
  const engine=await start(origin);
  assert.match(await engine.run('Find AI challenges'),/AI Agents for RAN/);
  const answer=await engine.run('Plan for FarmEdge');
  assert.match(answer,/FarmEdge TinyML/);assert.match(answer,/prototype/);
  assert.match(answer,/IST/);assert.match(answer,/https:\/\/zindi.africa/);
  assert.deepEqual(engine.trace.events.filter(e=>e.phase==='start'&&e.kind==='tool').map(e=>e.tool),['website_find_events','deadline_planner','website_make_plan']);
  assert.match(await engine.run('register me'),/No registration/);
  assert.match(await engine.run('Plan for xyz123'),/No matching/);
});
test('each Plan button resolves exactly one entry at the snapshot time',async t=>{
  t.mock.method(Date,'now',()=>Date.parse(report.scanned_at));
  const engine=await start(origin);
  for(const row of catalogue(report)) {
    const answer=await engine.run('Plan for '+row.title);
    assert.ok(answer.includes(row.title)&&answer.includes('Aim to submit early'),answer);
  }
});
test('provider transport sends a synthetic credential only to the declared router',async t=>{
  const token='test-only-'+crypto.randomUUID();
  let calls=0;
  t.mock.method(globalThis,'fetch',async (url,opts)=>{
    if(String(url).startsWith('https://api.otari.ai/')){
      assert.equal(String(url),'https://api.otari.ai/api/v1/chat/completions');
      assert.equal(new Headers(opts.headers).get('Authorization'),'Bearer '+token);
      assert.ok(!opts.body.includes(token));
      const body=JSON.parse(opts.body);
      assert.equal(body.model,'alibaba/qwen3.8-flash');
      const delta=++calls===1?{tool_calls:[{index:0,type:'function',id:'call1',function:{name:'website_find_events',arguments:'{"query":"FarmEdge"}'}}]}:{content:'Tool response received'};
      if(calls===2)assert.match(body.messages.at(-1).content,/FarmEdge TinyML/);
      return new Response('data: '+JSON.stringify({model:body.model,choices:[{delta}]})+'\n\ndata: [DONE]\n\n',{headers:{'content-type':'text/event-stream'}});
    }
    return asset(url,opts);
  });
  t.mock.method(Date,'now',()=>judgeEnd);
  const e=await start(origin,token);
  assert.equal(await e.run('Find FarmEdge'),'Tool response received');
  assert.equal(calls,2);assert.ok(!JSON.stringify(e.trace.export()).includes(token));
});
test('invalid graph fails before any tools run',async t=>{
  t.mock.method(globalThis,'fetch',(url,init)=>String(url).endsWith('network.json')?Response.json({tools:[]}):asset(url,init));
  await assert.rejects(start(origin));
});
