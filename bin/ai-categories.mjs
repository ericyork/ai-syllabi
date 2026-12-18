import {restrictsData} from './policy-evidence.mjs';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync,writeFileSync,renameSync} from 'node:fs';
import assert from 'node:assert/strict';

export const categories={
  reading:'AI-related readings',assignment:'Assignments about or with AI',
  outcome:'AI as part of the course outcomes',policy:'AI Policies'
};
const routingVersion=5;
const contextLabels=new Set(['AI-related activity','AI-related reading','AI as subject matter',
  'Ambiguous AI mention','General academic integrity','Indirect language','Unused template instructions']);

export function route(raw,decision,edit={}){
  const p={...raw,...edit};
  const {text,labels}=p;
  const s=text.replace(/\s+/g,' ').trim();
  const roles=[];
  const discussion=/complete .{0,80}discussion and AI .{0,80}discussion/i.test(s);
  const scheduled=/calendar|schedule/i.test(p.heading??'');
  const task=/\b(?:essay|reflection|quiz|discussion|project|presentation|assignment|lab|exercise|workshop|writing|report|activity|debate|paper|journal|critique)\b/i;
  const ai=/\b(?:gen[- ]?)?AI\b|artificial intelligence|chatgpt/i;
  const taskTitle=s.length<240&&!labels.includes('AI-related reading')&&task.test(s)&&ai.test(s)&&(scheduled||/\bdue\b|\b(?:on|about|with|using) (?:generative )?AI\b/i.test(s))&&
    !/\b(?:may|must|prohibited|permitted|allowed|forbidden|policy|do not|cannot|should)\b/i.test(s);
  const assignment=edit.assignment===true||/\bstudents (?:may|will|must) (?:create|design|develop) an assessment that uses (?:generative )?AI\b/i.test(s)||taskTitle||discussion||labels.includes('AI-related activity')||
    /AI-supported data analysis|you will use AI to help|for the applied assignments, AI use is intentionally incorporated/i.test(s);
  if(assignment)roles.push(categories.assignment);
  if(!discussion&&labels.includes('AI-related reading'))roles.push(categories.reading);
  const introductory=/this course will \(re\)introduce you to generative AI/i.test(s);
  if(introductory||/^(?:\d+\. )?ability to .*AI-generated/i.test(s)||
    /(?:learning|course) (objectives|outcomes)/i.test(p.heading??'')&&/^(identify|recognize|describe|analyze|evaluate|explain|use|apply|understand|compare)\b/i.test(s))
    roles.push(categories.outcome);

  const general=labels.includes('General academic integrity');
  const linkOnly=labels.length===1&&labels.includes('External AI guidance')&&/^(?:[ABCDF][+-]? \d+%|.*Grade Range$)/.test(s);
  const topic=(scheduled&&s.length<65&&!/use AI|no AI|allow|permit|prohibit/i.test(s))||/\bgen[- ]Al\b/i.test(s);
  const possible=p.review&&!roles.length&&!general&&!topic&&!linkOnly;
  if(decision==='save'||(decision!=='remove'&&(p.policy||possible)))roles.push(categories.policy);
  const record={categories:roles};
  if(decision)record.policyDecision=decision;
  if(introductory)record.note='Course introduction. Learning outcome unconfirmed.';
  if(!roles.length)record.context=general?'General integrity':linkOnly?'Check link context':'Other mentions';
  if(roles.includes(categories.policy)){
    record.tags=edit.tags??labels.filter(l=>!contextLabels.has(l));
    const privacyTag='Data privacy and confidentiality';
    if(!decision&&p.policy&&!record.tags.includes(privacyTag)&&restrictsData(text))
      record.tags=[...record.tags,privacyTag];
    record.review=decision?'':p.review;
    record.policy=decision==='save'||p.policy;
    for(const k of ['scope','disclosure','guidance','reviewNote'])if(p[k]!=null)record[k]=p[k];
  }
  return record;
}

// Join only paired, reviewed fragments in the same source and retain both locators.
export function joinReviewed(passages){
  const rows=[];
  for(const p of passages){
    const first=rows.at(-1);
    if(!p.continues || first?.id!==p.continues || first?.continuedBy!==p.id ||
       first.policyDecision!=='save'||p.policyDecision!=='save'){
      rows.push(p);
      continue;
    }
    const parts=[first,p].map(({id,loc,si,bi,page,start,end,origin,text})=>
      ({id,loc,si,bi,page,start,end,origin,text}));
    rows[rows.length-1]={...first,parts,loc:first.loc+' – '+p.loc,
      text:first.text+'\n'+p.text,links:[...(first.links??[]),...(p.links??[])]};
  }
  return rows;
}

// A reviewed heading has explicit targets. For new sources use only contiguous
// policy evidence on the same page, stopping at gaps and intervening headings.
export function attachHeadings(rows){
  const links=new Map(), headings=new Set();
  for(const [i,h] of rows.entries()){
    const targets=[];
    if(h.headingFor&&h.policyDecision==='save'){
      for(const row of rows.slice(i+1)){
        if(h.headingFor.includes(row.id)&&row.categories.includes(categories.policy))targets.push(row);
      }
    }else if(!h.policyDecision&&h.loc.endsWith(', heading')&&h.categories.includes(categories.policy)){
      let prev=h;
      for(const row of rows.slice(i+1)){
        if(row.si!==h.si||row.origin!==h.origin||row.loc.includes('heading')||
          !row.policy||!row.nearby?.some(n=>n.text===prev.text))break;
        targets.push(row);
        prev=row;
      }
    }
    if(!targets.length)continue;
    headings.add(h.id);
    for(const row of targets)links.set(row.id,{id:h.id,text:h.text,loc:h.loc});
  }
  return rows.filter(row=>!headings.has(row.id)).map(row=>links.has(row.id)?
    {...row,policyHeading:links.get(row.id)}:row);
}

// Read the frozen run and overlay the latest human decisions without rewriting evidence.
export function loadEvidence(path,persist=false){
  const report=JSON.parse(readFileSync(path));
  const {run,results}=report;
  const db=new DatabaseSync('data/corpus.sqlite3',{readOnly:!persist});
  try{
    const decisions=new Map(db.prepare('SELECT id,decision,correction FROM policy_reviews').all().map(r=>[r.id,r]));
    const locations=new Map(db.prepare('SELECT id,location FROM policy_locations WHERE run=?').all(run).map(r=>[r.id,r.location]));
    for(const d of results)d.passages=attachHeadings(joinReviewed(d.passages.map(raw=>{
      const row=decisions.get(raw.id),edit=JSON.parse(row?.correction??'{}');
      const {labels,policy,scope,disclosure,guidance,review,...common}={...raw,...edit};
      return {...common,loc:locations.get(raw.id)??'Location needs review',...route(raw,row?.decision,edit)};
    })));
    report.routingVersion=routingVersion;
    if(persist){
      const file=path.replace(/\.json$/,'.categories.json');
      assert.notEqual(file,path);
      writeFileSync(file+'.tmp',JSON.stringify(report,null,2)+'\n');
      assert.deepEqual(JSON.parse(readFileSync(file+'.tmp')),report);
      db.exec(`BEGIN IMMEDIATE;
        CREATE TABLE IF NOT EXISTS ai_policy_headings(run TEXT,id TEXT,heading_id TEXT,PRIMARY KEY(run,id));
        CREATE TABLE IF NOT EXISTS ai_categories(run TEXT,id TEXT,category TEXT,PRIMARY KEY(run,id,category));
        CREATE TABLE IF NOT EXISTS ai_policy_tags(run TEXT,id TEXT,tag TEXT,PRIMARY KEY(run,id,tag));`);
      for(const [table,field,column] of [['ai_categories','categories','category'],['ai_policy_tags','tags','tag']]){
        db.prepare('DELETE FROM '+table+' WHERE run=?').run(run);
        const add=db.prepare('INSERT INTO '+table+' VALUES(?,?,?)');
        const expected=results.flatMap(d=>d.passages.flatMap(p=>(p[field]??[]).map(v=>[p.id,v])));
        for(const pair of expected)add.run(run,...pair);
        const saved=db.prepare('SELECT id,'+column+' FROM '+table+' WHERE run=?').all(run).map(Object.values);
        assert.deepEqual(saved.sort(),expected.sort());
      }
      const pairs=results.flatMap(d=>d.passages.filter(p=>p.policyHeading).map(p=>[p.id,p.policyHeading.id]));
      db.prepare('DELETE FROM ai_policy_headings WHERE run=?').run(run);
      const insert=db.prepare('INSERT INTO ai_policy_headings VALUES(?,?,?)');
      for(const pair of pairs)insert.run(run,...pair);
      assert.deepEqual(db.prepare('SELECT id,heading_id FROM ai_policy_headings WHERE run=?').all(run).map(Object.values).sort(),pairs.sort());
      db.exec('COMMIT');
      renameSync(file+'.tmp',file);
    }
    return report;
  }finally{db.close();}
}
if(import.meta.main)loadEvidence(process.argv[2],true);
