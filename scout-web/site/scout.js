import {Engine} from './runtime/engine.js';

// Local mode chooses tools using a small command grammar. The Engine still loads,
// validates and runs the actual graph and passes the registered action receipts back.
function summarize(payload) {
  if (payload.text) return payload.text;
  if (payload.status!=='succeeded'||!payload.result) throw Error('Site action failed');
  const {events,problem,event,steps,notice}=payload.result;
  if(event) return [event.title,'Deadline · '+event.deadline,...steps.map(s=>s.by+' — '+s.task),event.url,notice].join('\n');
  if(!events.length) return 'No matching future deadlines in this snapshot. Try “show all” or another title.';
  return [problem||events.length+' upcoming '+(events.length===1?'event':'events'),...events.map(e=>e.title+'\n'+e.deadline+' · '+e.url),notice].join('\n\n');
}
export const localRouter={
  baseUrl:'local:rules',
  async chat({messages,tools}) {
    const last=messages.at(-1);
    if(last.role==='tool') return {content:summarize(JSON.parse(last.content)),toolCalls:[]};
    const request=last.content.trim();
    const offered=tools.map(t=>t.function.name);
    const plan=/\b(plan|schedule|prepare)\b/i.test(request);
    if(!plan&&/\b(register|apply|pay|submit|email|contact)\b/i.test(request))
      return {content:'I can search and plan only. No registration, payment or message was sent.',toolCalls:[]};
    const name=offered.includes('website_make_plan')?'website_make_plan':plan?'deadline_planner':'website_find_events';
    if(!offered.includes(name)) throw Error('Missing network capability');
    const args=name==='deadline_planner'?{request}:{query:request};
    return {toolCalls:[{id:crypto.randomUUID(),type:'function',function:{name,arguments:JSON.stringify(args)}}]};
  }
};
export async function start(base,key='',model='alibaba/qwen3.8-flash') {
  if(key && (!model.trim()||key==='demo')) throw Error('Enter a model and provider key');
  const engine=new Engine({originUrl:base,byokKey:key,modelOverride:key?model.trim():''});
  await engine.loadTop();
  if(!key) engine.top.llm=localRouter;
  return engine;
}
