// Rebuild the public snapshot only from Scout's public-reports export.
import {readFile,writeFile} from 'node:fs/promises';
import {catalogue} from './site/site-actions.js';
const src=JSON.parse(await readFile(process.argv[2],'utf8'));
const rows=catalogue(src,Date.parse(src.scanned_at));
const urls=new Set(rows.map(r=>r.url));
const opportunities=[];
for(const {title,url,deadline_iso} of src.opportunities){
  if(!urls.has(url)||Date.parse(deadline_iso)<Date.parse('2027-01-01T00:00:00Z')||
     !/AI\b|Hackathon|TinyML|HackForge/i.test(title)||/Quiz/i.test(title))continue;
  if(!/^[^<>\r\n@]{1,170}$/.test(title)||!/^[\dTZ.:+-]+$/.test(deadline_iso))throw Error('Review the source record');
  opportunities.push({title,url,deadline_iso});
  urls.delete(url);
}
if(!opportunities.length)throw Error('No usable leads. Existing snapshot left intact.');
const report={scanned_at:new Date(src.scanned_at).toISOString(),opportunities};
await writeFile(new URL('./site/events.json',import.meta.url),JSON.stringify(report,null,2)+'\n');
console.log('Public entries:',opportunities.length);
