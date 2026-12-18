import {readFileSync, writeFileSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';

const read = path => JSON.parse(readFileSync(path));
const [manifest, archive = '../ai-syllabi-pre-v10-archive'] = process.argv.slice(2);
const m = read(manifest);
const baseline = read(join(archive,'reports/template-comparison-12-12-26-verified.json'));
const reference = baseline.templateSource;
assert.equal(createHash('sha256').update(readFileSync(join(archive,reference.path))).digest('hex'),reference.sha256);
const previous = new Map(baseline.results.map(r=>[r.sha256,r]));
const pool = m.documents.filter(d=>d.include_in_statistics && d.syllabus_type!=='coverage_only').map(d=>{
  const id = d.source.sha256;
  const text = read(join(m.output,d.outputs.json.path)).sections.map(s=>s.text).join('\n').replace(/\s+/g,' ');
  const ai = /\b(?:AI|genAI|artificial intelligence|chatgpt|LLMs?|copilot|gemini|claude|grammarly|generative tools)\b/i.test(text);
  const integrity = /academic (?:misconduct|integrity|dishonesty)|plagiar|cheating/i.test(text);
  return {id,course:String(d.metadata.Course),level:d.academic_level,format:d.source.format,
    prior:previous.get(id),ai,integrity,text};
}).sort((a,b)=>a.id.localeCompare(b.id));

const sample=[], used=new Set();
function add(group,n,filter,priority=[]){
  const options=pool.filter(filter);
  const rank=d=>priority.includes(d.course)?priority.indexOf(d.course):priority.length;
  const picked=new Set();
  for(let i=0;i<n;i++){
    const score=d=>rank(d)*100 + (picked.has(d.prior?.example)?5:0)
      + sample.filter(x=>x.course.split(' ')[0]===d.course.split(' ')[0]).length
      + (d.format===(i%2?'.pdf':'.docx')?0:1);
    const d=options.filter(x=>!used.has(x.course)).sort((a,b)=>score(a)-score(b))[0];
    assert(d,'Too few candidates for '+group);
    used.add(d.course);picked.add(d.prior?.example);
    sample.push({group,id:d.id,course:d.course,level:d.level,format:d.format});
  }
}
// Historical matches are sampling hints only. They never enter the classifier.
add('Topic or activity',5,d=>d.ai && /AI in advertising|AI survey|AI in digital communications|AI in (?:journalism|society)|\bAI (?:activity|literacy|exercise)|(?:read|discuss|explore|examine).{0,40}\bAI\b/i.test(d.text),['ADVRT 3340','PR 3050','ENGL 2500']);
add('Indirect or linked',5,d=>d.ai && /AI Use section on each Canvas|AI.{0,45}see canvas|(?:AI|genai).{0,80}(?:provided separately|guidelines for|follow your instructor|see assignment)|(?:select|choose) one.{0,80}AI|https?:\S{1,90}(?:generative-ai|ai-policy)/i.test(d.text),['FRNCH 3010','MUSIC 3020']);
add('Possible edit',10,d=>d.prior?.match==='possible_edit',['ADVRT 4340','CHEM 1630L','MATH 1100,STAT 1100']);
add('Template candidate',10,d=>d.prior?.match==='exact');
add('Other wording',10,d=>d.prior?.match==='no_close_match'||(d.level==='graduate'&&d.ai),['ANTHR 5030','PSYCH 5600','STAT 5101']);
add('Integrity control',5,d=>!d.ai&&d.integrity);
add('Negative control',5,d=>!d.ai&&!d.integrity);
const path='reports/policy-sample-F26.json';
writeFileSync(path,JSON.stringify({manifest,reference,examples:baseline.referenceExamples,sample},null,2)+'\n',{flag:'wx'});
assert.deepEqual(read(path).sample,sample);
console.log(path);
