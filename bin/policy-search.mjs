import {loadEvidence} from './ai-categories.mjs';
import {parseArgs} from 'node:util';

const {values,positionals}=parseArgs({
  allowPositionals:true,
  options:Object.fromEntries(['heading','category','tag','label','course','disclosure','method','format','text','limit','offset','id']
    .map(k=>[k,{type:'string'}]).concat([['full',{type:'boolean'}],['review',{type:'boolean'}]]))
});
if(positionals.length!==1)throw Error('Usage: node bin/policy-search.mjs REPORT.json [--course CODE] [--category CATEGORY] [--tag TAG] [--full]');
const limit=Number(values.limit??10), offset=Number(values.offset??0);
if(!Number.isSafeInteger(limit)||!Number.isSafeInteger(offset)||limit<1||offset<0)throw Error('Invalid page bounds');
const {results}=loadEvidence(positionals[0]);
const lower=s=>String(s??'').toLowerCase();
const matches=(list,q)=>!q||list?.some(v=>lower(v)===lower(q));
let seen=0;
documents: for(const d of results.toSorted((a,b)=>a.course.localeCompare(b.course))){
  for(const p of d.passages){
    if(values.review&&!p.review)continue;
    if(!matches(p.categories,values.category)||!matches(p.tags,values.tag??values.label)||
       !matches([p.disclosure?.status],values.disclosure))continue;
    const fields={course:d.course,heading:p.policyHeading?.text,text:[p.text,p.policyHeading?.text],id:[p.id,p.policyHeading?.id,...(p.parts??[]).map(part=>part.id)],method:p.disclosure?.methods,format:p.disclosure?.formats};
    if(Object.entries(fields).some(([k,v])=>values[k]&&!lower(v).includes(lower(values[k]))))continue;
    if(seen++<offset)continue;
    if(seen>offset+limit)break documents;
    else console.log(JSON.stringify(values.full?{course:d.course,document:d.metadata,source:d.source,...p}:
      {course:d.course,id:p.id.slice(0,16),location:p.loc,categories:p.categories,context:p.context,note:p.note,
       policyHeading:p.policyHeading,tags:p.tags,interpretation:p.interpretation,disclosure:p.disclosure?.status,preview:p.text.slice(0,240),review:p.review,policyDecision:p.policyDecision}));
  }
}
