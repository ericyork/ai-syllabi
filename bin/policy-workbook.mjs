import {execFileSync} from 'node:child_process';
import {FileBlob,SpreadsheetFile,Workbook} from '@oai/artifact-tool';
import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
import {categories,loadEvidence} from './ai-categories.mjs';
import {join} from 'node:path';

const [input,customFolder]=process.argv.slice(2);
const archive='outputs/archive/F26';
if(!customFolder)await fs.mkdir(archive,{recursive:true});
const folder=customFolder??await fs.mkdtemp(join(archive,'review-'+new Date().toISOString().slice(0,10)+'-'));
const {results,version,run}=loadEvidence(input,true);
const book=Workbook.create({defaultFont:'Helvetica Neue'});
const sheets=[], all=results.flatMap(d=>d.passages.map(p=>({d,p})));
const order=(a,b)=>a.course.localeCompare(b.course);
const docs=results.toSorted(order);
const str=x=>Array.isArray(x)?x.join(', '):String(x??'');
const preview=t=>t.length>580?t.slice(0,577)+'…':t;
const pick=(l)=>all.filter(({p})=>p.tags?.includes(l));
const source=d=>[str(d.metadata.Section),d.level,d.source.filename,d.id];
const identity=['Section','Level','File','Source SHA-256'];
const key=d=>d.course.replaceAll(',',', ');
const title='Fall 2026';
function table(name,headers,rows,widths){
  if(!rows.length)return;
  const sheet=book.worksheets.add(name);
  const data=[headers,...rows].map(r=>r.map(x=>str(x).replace(/^=/,"'=")));
  const n=data.length,k=headers.length;
  assert(rows.length&&k===widths.length&&data.every(r=>r.length===k),name);
  const range=sheet.getRangeByIndexes(0,0,n,k);
  range.setNumberFormat('@');
  range.values=data;
  const t=sheet.tables.add(range,true,'Evidence'+sheets.length);
  t.style='TableStyleLight1';
  t.showFilterButton=true;
  t.showBandedRows=true;
  range.format.font={name:'Helvetica Neue',size:10,color:'#213746'};
  range.format.verticalAlignment='center';
  range.format.wrapText=true;
  const heading=sheet.getRangeByIndexes(0,0,1,k);
  heading.format.fill='#D9E5EB';
  heading.format.font={name:'Helvetica Neue',size:10,bold:true,color:'#15344A'};
  heading.format.horizontalAlignment='center';
  widths.forEach((w,i)=>sheet.getRangeByIndexes(0,i,n,1).format.columnWidthPx=w);
  data.forEach((row,i)=>{
    const lines=Math.max(...row.map((cell,c)=>cell.split('\n').reduce((total,line)=>
      total+Math.max(1,Math.ceil(line.length/Math.max(8,Math.floor((widths[c]-16)/7.8)))),0)));
    sheet.getRangeByIndexes(i,0,1,k).format.rowHeightPx=i?Math.min(520,Math.max(42,lines*19+13)):46;
  });
  sheet.freezePanes.freezeRows(1);
  sheets.push({name,data});
}
const summary=d=>[key(d),d.status,d.group,d.passages.some(p=>p.review)?'Yes':'',...source(d),d.canonical];
function directory(name,items){
  table(name,[title+' course','Original pilot result','Sampling group','Review flag',...identity,'Canonical JSON'],
    items.map(summary),[175,195,180,120,120,150,370,310,480]);
}
directory('Pilot',docs);
function evidence(name,items){
  table(name,['Course','Source location','Passage preview','Policy heading','Tags','Scope','Disclosure','Guidance','Review reason','Interpretation','Review note','Passage ID',...identity],
    items.map(({d,p})=>[key(d),p.loc,preview(p.text),p.policyHeading?[p.policyHeading.text,p.policyHeading.loc].join('\n'):'',p.tags,p.scope,p.policy?p.disclosure.status:'',p.guidance,p.review,p.interpretation,p.reviewNote,p.id,...source(d)]),
    [168,180,555,245,250,155,165,215,235,160,320,285,110,140,370,315]);
}
function index(name,items){
  table(name,['Course','AI-related Category','Source location','Passage preview','Note','Passage ID',...identity],
    items.map(({d,p,category})=>[key(d),category,p.loc,p.context==='General integrity'&&p.parts?p.text:preview(p.scheduleRow?.activity??p.text),p.scheduleRow?.deadline??(category===categories.policy?(p.review?'Needs review':p.policyDecision==='save'?'Saved':'Detected'):p.note??p.context),p.id,...source(d)]),
    [165,235,185,575,220,285,110,140,370,315]);
}
index('AI-related Categories',all.flatMap(({d,p})=>p.categories.map(category=>({d,p,category}))));
evidence('AI Policies',all.filter(({p})=>p.categories.includes(categories.policy)));
table('Disclosure',['Course','Requirement','Disclosure wording','Method','Choose one','Format or placement','Completeness','Condition or related instruction','Scope','Source location','Review reason','Passage ID',...identity],
  pick('AI disclosure').map(({d,p})=>[key(d),p.disclosure.status,preview(p.disclosure.wording.join('\n')),
    p.disclosure.methods.length?p.disclosure.methods:'None detected',
    p.disclosure.alternatives?.map(a=>a.options.join(' OR ')+(a.length?' ('+a.length+')':'')),
    p.disclosure.placement?'See '+p.disclosure.placement+' for placement':p.disclosure.formats.length?p.disclosure.formats:'None detected',
    p.disclosure.completeness,
    [p.disclosure.condition,...(p.disclosure.context??[]).map(t=>t.loc+' — '+t.text)].filter(Boolean).join('\n'),
    p.scope,p.loc,p.review,p.id,...source(d)]),[160,175,530,205,240,210,235,280,170,195,200,290,110,140,370,315]);
evidence('AI misconduct',pick('AI-related misconduct'));
index('General integrity',all.filter(({p})=>p.context==='General integrity'));
evidence('Assignment rules',pick('Assignment-specific AI policy'));
index('Other mentions',all.filter(({p})=>p.context&&p.context!=='General integrity'));
table('External guidance',['Course','Retrieval','Reference preview','Possible destination','Source location','Passage ID',...identity],
  pick('External AI guidance').map(({d,p})=>[key(d),p.guidance,preview(p.text),preview(p.links.map(l=>l.url).join('\n')),p.loc,p.id,...source(d)]),
  [168,200,520,330,200,310,110,150,370,315]);
const pending=all.filter(({p})=>p.review).sort((a,b)=>order(a.d,b.d));
if(pending.length)evidence('Needs review',pending);
else table('Needs review',['Pilot','Pending passages','Review status'],
  [[title,'0','All queued passages reviewed. Full-document validation remains open.']],[165,165,470]);
directory('No policy detected',docs.filter(d=>d.status==='No policy detected'));
await fs.mkdir(folder,{recursive:true});
const path=join(folder,'Fall-2026-policy-pilot-v'+version+'-'+run.slice(0,8)+'.xlsx');
book.recalculate();
await (await SpreadsheetFile.exportXlsx(book)).save(path);
const saved=await SpreadsheetFile.importXlsx(await FileBlob.load(path));
for(const [i,{name,data}] of sheets.entries()){
  const sheet=saved.worksheets.getItemAt(i);
  assert.equal(sheet.name,name);
  const rows=sheet.getRangeByIndexes(0,0,data.length,data[0].length).values;
  for(const [r,row] of data.entries())for(const [c,value] of row.entries())
    assert.equal(rows[r][c]??'',value,name+' row '+r+' col '+c);
  const image=await saved.render({sheetName:name,range:'A1:D4',scale:0.65,format:'png'});
  await fs.writeFile('work/policy-build/view'+i+'.png',new Uint8Array(await image.arrayBuffer()));
}
console.log((await saved.inspect({kind:'table',range:'Pilot!A1:D3',tableMaxRows:3,tableMaxCols:4,maxChars:480})).ndjson);
if(!customFolder)execFileSync('.venv/bin/python',['-B','bin/organize_outputs.py','F26','--pilot',path]);
console.log(path);
