import {restrictsData} from './policy-evidence.mjs';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync,writeFileSync,renameSync} from 'node:fs';
import assert from 'node:assert/strict';

export const categories={
  reading:'AI-related readings',assignment:'Assignments about or with AI',
  outcome:'AI as part of the course outcomes',policy:'AI Policies'
};
const routingVersion=8;
const contextLabels=new Set(['AI-related activity','AI-related reading','AI as subject matter',
  'Ambiguous AI mention','General academic integrity','Indirect language','Unused template instructions']);

export function route(raw,decision,edit={}){
  const p={...raw,...edit};
  const {text,labels}=p;
  const s=(edit.text??p.normalizedText??text).replace(/\s+/g,' ').trim();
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
  if(p.outcome||introductory||/^(?:\d+\. )?ability to .*AI-generated/i.test(s)||
    /(?:learning|course) (objectives|outcomes)/i.test(p.heading??'')&&/^(identify|recognize|describe|analyze|evaluate|explain|use|apply|understand|compare)\b/i.test(s))
    if(!(decision==='save'&&edit.rubricCriterion===true))roles.push(categories.outcome);

  const general=labels.includes('General academic integrity');
  const linkOnly=labels.length===1&&labels.includes('External AI guidance')&&/^(?:[ABCDF][+-]? \d+%|.*Grade Range$)/.test(s);
  const topic=(scheduled&&s.length<65&&!/use AI|no AI|allow|permit|prohibit/i.test(s))||/\bgen[- ]Al\b/i.test(text);
  const possible=p.review&&!roles.length&&!general&&!topic&&!linkOnly;
  if(decision==='save'||(decision!=='remove'&&(p.policy||possible)))roles.push(categories.policy);
  const record={categories:roles};
  if(decision)record.policyDecision=decision;
  if(introductory)record.note='Course introduction. Learning outcome unconfirmed.';
  if(!roles.length)record.context=general?'General integrity':linkOnly?'Check link context':'Other mentions';
  if(roles.includes(categories.policy)){
    record.tags=edit.tags??labels.filter(l=>!contextLabels.has(l));
    // Keep explicit corrections and add newly recognized verification evidence.
    if(raw.assignmentReference&&raw.labels.includes('AI verification')&&!record.tags.includes('AI verification'))
      record.tags=[...record.tags,'AI verification'];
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
    const integrity=first?.context==='General integrity'&&p.context==='General integrity'&&
      first.policyDecision==='remove'&&p.policyDecision==='remove';
    if(!p.continues || first?.id!==p.continues || first?.continuedBy!==p.id ||
       (!integrity&&(first.policyDecision!=='save'||p.policyDecision!=='save'))){
      rows.push(p);
      continue;
    }
    const parts=[first,p].map(({id,loc,si,bi,page,start,end,origin,text})=>
      ({id,loc,si,bi,page,start,end,origin,text}));
    rows[rows.length-1]={...first,parts,loc:first.loc+' – '+p.loc,
      ...(p.tags?.includes('AI verification')?{tags:[...new Set([...first.tags,'AI verification'])]}:{}),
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

// An image can occur multiple times without a corresponding extracted text block.
export function attachReviewedFigures(results, decisions){
  const docs=new Map(results.map(d=>[d.id,d]));
  for(const {id,decision,correction} of decisions){
    if(decision!=='save'||!correction)continue;
    const {figure,sourceId,tags,disclosure,scope}=JSON.parse(correction);
    const doc=docs.get(sourceId);
    if(!figure||!doc||doc.passages.some(p=>p.id===id))continue;
    const related=doc.passages.filter(p=>figure.related.includes(p.id));
    doc.passages.push({id,figure,origin:'Reviewed figure',loc:figure.locations.join(' / '),
      text:[figure.caption,figure.example,...figure.annotations].join('\n'),
      categories:[categories.policy],policyDecision:'save',policy:true,tags,scope,disclosure,
      review:'',reviewNote:'Supporting example. Related instructions at '+(related.map(p=>p.loc).join(' and ')||'locations pending review')+'.',
      guidance:'No reference detected',links:[]});
  }
}

// Include approved integrity text omitted by detection without changing the frozen run.
export function attachReviewedIntegrity(results,decisions){
  const docs=new Map(results.map(d=>[d.id,d]));
  for(const {id,decision,correction} of decisions){
    if(decision!=='remove'||!correction)continue;
    const {sourceId,integrityPassage:p}=JSON.parse(correction);
    const doc=docs.get(sourceId);
    if(!doc||!p||doc.passages.some(q=>q.id===id||
      (q.context==='General integrity'&&q.si===p.si&&q.bi===p.bi&&q.text.includes(p.text))))continue;
    const at=doc.passages.findIndex(q=>q.si>p.si||q.si===p.si&&(q.bi>p.bi||q.bi===p.bi&&q.start>p.start));
    doc.passages.splice(at<0?doc.passages.length:at,0,{...p,id,categories:[],context:'General integrity',policyDecision:decision});
  }
}

// Keep reviewed supporting prose linked to one preceding passage or two surrounding passages.
export function attachReviewedContext(results,decisions){
  const docs=new Map(results.map(d=>[d.id,d]));
  for(const {id,decision,correction} of decisions){
    if(decision!=='save'||!correction)continue;
    const {sourceId,supportingPassage:p,tags}=JSON.parse(correction);
    const rows=docs.get(sourceId)?.passages;
    if(!p||!rows||rows.some(q=>q.id===id||q.si===p.si&&q.bi===p.bi&&q.text.includes(p.text)))continue;
    const [left,right]=p.related.map(key=>rows.findIndex(q=>q.id===key&&q.policy));
    if(left<0||!(p.related.length===1||p.related.length===2&&right===left+1))continue;
    rows.splice(left+1,0,{...p,id,tags,categories:[categories.policy],policy:true,policyDecision:decision,
      scope:'Supporting context',review:'',guidance:'No reference detected',
      disclosure:{status:'Not stated',methods:[],formats:[],wording:[]},
      reviewNote:'Supporting context for '+rows[left].loc+(right===undefined?'':' and '+rows[right].loc)+'.'});
  }
}

// Read the frozen run and overlay the latest human decisions without rewriting evidence.
export function loadEvidence(path,persist=false){
  const report=JSON.parse(readFileSync(path));
  const {run,results}=report;
  const db=new DatabaseSync('data/corpus.sqlite3',{readOnly:!persist});
  try{
    const decisions=new Map(db.prepare('SELECT id,decision,correction FROM policy_reviews').all().map(r=>[r.id,r]));
    const mapped=db.prepare('SELECT id,location,details FROM policy_locations WHERE run=?').all(run);
    const locations=new Map(mapped.map(r=>[r.id,r.location]));
    const details=new Map(mapped.map(r=>[r.id,JSON.parse(r.details)]));
    for(const d of results)d.passages=attachHeadings(joinReviewed(d.passages.map(raw=>{
      const row=decisions.get(raw.id),edit=JSON.parse(row?.correction??'{}');
      const {labels,policy,scope,disclosure,guidance,review,...common}={...raw,...edit};
      const loc=locations.get(raw.id)??'Location needs review';
      const p={...common,loc,...route(raw,row?.decision,edit)};
      if(!edit.text){
        if(raw.outcome?.subitems)p.text=[raw.text,...raw.outcome.subitems.map(t=>t.text)].join('\n');
        if(raw.normalizedText)p.text=raw.normalizedText;
        if(raw.scheduleRow)p.text=raw.scheduleRow.text;
        if(p.text!==raw.text)p.sourceText=raw.text;
      }
      if(raw.outcome?.antecedent)p.note='Refers to '+raw.outcome.antecedent.text;
      if(raw.scheduleRow?.activity)p.note=[raw.scheduleRow.activity,raw.scheduleRow.deadline].join('\n');
      if(raw.scheduleDate)p.note='Scheduled '+raw.scheduleDate;
      if(raw.schedule)p.note=raw.schedule.map(t=>'p'+t.page+', '+t.date+' — '+t.citation).join(' / ');
      if(p.disclosure?.context){
        const context=p.disclosure.context.map((part,i)=>({
          ...part,loc:details.get(raw.id)?.context?.[i]??'Location needs review'
        }));
        p.disclosure={...p.disclosure,context};
      }
      if(raw.disclosure.placementId&&p.disclosure){
        const placement=locations.get(raw.disclosure.placementId);
        if(placement)p.disclosure={...p.disclosure,placement};
      }
      return p;
    })));
    if(report.version>=15){
      attachReviewedIntegrity(results,decisions.values());
      attachReviewedContext(results,decisions.values());
      attachReviewedFigures(results,decisions.values());
    }
    report.routingVersion=report.version>=15?routingVersion:5;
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
