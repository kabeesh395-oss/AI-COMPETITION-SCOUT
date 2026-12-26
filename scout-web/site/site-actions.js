// The public bridge has access only to these same pure, read-only operations.
export const formatTime = ms => new Intl.DateTimeFormat('en-IN', {
  timeZone:'Asia/Kolkata',day:'numeric',month:'short',year:'numeric',
  hour:'numeric',minute:'2-digit',hour12:true
}).format(ms)+' IST';

export function catalogue(report, now=Date.now()) {
  if (!Array.isArray(report.opportunities) || !Number.isFinite(Date.parse(report.scanned_at)))
    throw Error('Invalid public report');
  const seen=new Set(), rows=[];
  for(const {title,url,deadline_iso} of report.opportunities) {
    const time=Date.parse(deadline_iso);
    if(typeof title!=='string'||!title.trim()||!Number.isFinite(time)||time<=now||
       !/(?:Z|[+-]\d\d:\d\d)$/.test(deadline_iso)||seen.has(url)) continue;
    let link;
    try {link=new URL(url)} catch {continue}
    if(!['https://unstop.com','https://zindi.africa'].includes(link.origin)||
       link.username||link.password||link.search||link.hash) continue;
    rows.push({title,url:link.href,time,deadline:formatTime(time)});
    seen.add(url);
  }
  return rows.sort((a,b)=>a.time-b.time);
}

export function search(rows, query='') {
  const words=query.toLowerCase().match(/[a-z0-9]+/g)||[];
  const ignore=new Set('show find me all the for a an of on make list my plan next upcoming competition competitions challenge challenges event events please give deadline deadlines what is when are open tell about any prepare schedule create'.split(' '));
  const tokens=words.filter(w=>!ignore.has(w)).map(w=>w==='hackathons'?'hackathon':w);
  return rows.filter(r=>tokens.every(t=>r.title.toLowerCase().includes(t)));
}

export function evaluate(report, query, plan, now=Date.now()){
  const found=search(catalogue(report,now),query);
  const info={snapshot:report.scanned_at,notice:'Check source rules, fees, eligibility and dates before applying.'};
  if(!plan) return {...info,events:found};
  if(found.length!==1) return {...info,problem:found.length?'Choose one event by name.':'No matching future deadline.',events:found};
  const event=found[0], hour=3600000;
  const tasks=[[168,'Check entry rules and rights'],[72,'Finish and test the prototype'],[24,'Record the demo and review the entry'],[2,'Aim to submit early']];
  const steps=tasks.filter(([h])=>event.time-h*hour>now)
    .map(([h,task])=>({task,by:formatTime(event.time-h*hour)}));
  const urgent=tasks.filter(([h])=>event.time-h*hour<=now).map(([,label])=>label);
  if(urgent.length) steps.unshift({task:urgent.join(' · '),by:'Now — short window'});
  return {...info,event,steps};
}

export async function readReport(){
  const response=await fetch(new URL('./events.json',import.meta.url),{credentials:'omit'});
  if(!response.ok) throw Error('Public report unavailable');
  return response.json();
}
export function registerPublic(actions,bridge=false) {
  for(const [name,description] of [
    ['find_events','Search future competition titles in the public Scout snapshot. Use an empty query to list all. Returns source links and IST deadlines.'],
    ['make_plan','Build a suggested preparation schedule for one named event. Use a unique title fragment such as FarmEdge.']
  ]) actions.register({
    name,description,effect:'read',availability:bridge?'bridge':'local-only',callerOrigins:bridge?['*']:[],
    inputSchema:{type:'object',properties:{query:{type:'string',description:'Event name or keyword'}},required:name==='make_plan'?['query']:[],additionalProperties:false},
    execute:async ({query=''})=>evaluate(await readReport(),query,name==='make_plan')
  });
}
export function registerActions(actions){registerPublic(actions)}
