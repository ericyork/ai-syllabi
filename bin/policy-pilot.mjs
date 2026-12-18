import {loadEvidence} from './ai-categories.mjs';
import {execFileSync} from 'node:child_process';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync,writeFileSync,renameSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
import {extract,hash,version} from './policy-evidence.mjs';

const read=p=>JSON.parse(readFileSync(p));
const [samplePath='reports/policy-sample-F26.json']=process.argv.slice(2);
const {manifest,sample,reference}=read(samplePath);
const m=read(manifest), docs=new Map(m.documents.map(d=>[d.source.sha256,d]));
assert.equal(new Set(sample.map(s=>s.id)).size,sample.length);
const rules=hash(readFileSync(new URL('./policy-evidence.mjs',import.meta.url)));
const run=hash(JSON.stringify([rules,hash(readFileSync(manifest)),sample]));
const results=sample.map(item=>{
  const d=docs.get(item.id);
  assert(d?.include_in_statistics&&d.syllabus_type!=='coverage_only'&&['saved','already_present'].includes(d.status));
  const a=d.outputs.json, bytes=readFileSync(join(m.output,a.path));
  assert.equal(hash(bytes),a.sha256);
  const j=JSON.parse(bytes);
  assert(j.include_in_statistics&&j.syllabus_type!=='coverage_only'&&j.source.sha256===item.id);
  const passages=extract(j);
  for(const p of passages){
    const block=j.sections[p.si].blocks[p.bi];
    assert.equal((p.origin==='ocr'?block.ocr.text:block.text).slice(p.start,p.end),p.text);
    for(const fragment of p.disclosure.wording)assert(p.text.includes(fragment));
  }
  const policy=passages.filter(p=>p.policy);
  const mentions=passages.some(p=>p.labels.some(l=>l!=='General academic integrity'));
  const status=policy.length?'Policy candidate':mentions?'Review possible evidence':
    j.review_flags.length?'Check source gap':'No policy detected';
  return {...item,metadata:j.metadata,source:j.source,canonical:a.path,flags:j.review_flags,
    status,passages};
});
mkdirSync('data',{recursive:true});
const db=new DatabaseSync('data/corpus.sqlite3');
db.exec('PRAGMA foreign_keys=ON; BEGIN IMMEDIATE');
try{
  db.exec('CREATE TABLE IF NOT EXISTS policy_runs(run TEXT PRIMARY KEY, manifest TEXT, version INTEGER, rules TEXT);'+
    'CREATE TABLE IF NOT EXISTS policy_documents(run TEXT REFERENCES policy_runs, source TEXT, course TEXT, status TEXT, metadata TEXT, PRIMARY KEY(run,source));'+
    'CREATE TABLE IF NOT EXISTS policy_passages(run TEXT, id TEXT, source TEXT, location TEXT, passage TEXT, policy INTEGER, scope TEXT, disclosure TEXT, methods TEXT, formats TEXT, wording TEXT, guidance TEXT, review TEXT, evidence TEXT, PRIMARY KEY(run,id), FOREIGN KEY(run,source) REFERENCES policy_documents);'+
    'CREATE TABLE IF NOT EXISTS policy_labels(run TEXT, id TEXT, label TEXT, PRIMARY KEY(run,id,label), FOREIGN KEY(run,id) REFERENCES policy_passages);'+
    'CREATE INDEX IF NOT EXISTS policy_by_label ON policy_labels(label,run,id);'+
    'CREATE TABLE IF NOT EXISTS policy_reviews(id TEXT PRIMARY KEY, decision TEXT, correction TEXT, reviewed_at TEXT);');
  db.prepare('INSERT OR IGNORE INTO policy_runs VALUES(?,?,?,?)').run(run,manifest,version,rules);
  const document=db.prepare('INSERT OR IGNORE INTO policy_documents VALUES(?,?,?,?,?)');
  const passage=db.prepare('INSERT OR IGNORE INTO policy_passages VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)');
  const label=db.prepare('INSERT OR IGNORE INTO policy_labels VALUES(?,?,?)');
  const verify=db.prepare('SELECT evidence FROM policy_passages WHERE run=? AND id=?');
  const labels=db.prepare('SELECT label FROM policy_labels WHERE run=? AND id=? ORDER BY label');
  for(const {passages,...d} of results){
    document.run(run,d.id,d.course,d.status,JSON.stringify(d));
    for(const p of passages){
      const f=p.disclosure;
      passage.run(run,p.id,d.id,p.loc,p.text,+p.policy,p.scope,f.status,JSON.stringify(f.methods),
        JSON.stringify(f.formats),JSON.stringify(f.wording),p.guidance,p.review,JSON.stringify(p));
      for(const l of p.labels)label.run(run,p.id,l);
      assert.equal(verify.get(run,p.id).evidence,JSON.stringify(p));
      assert.deepEqual(labels.all(run,p.id).map(x=>x.label),p.labels.toSorted());
    }
  }
  assert.equal(db.prepare('SELECT count(*) n FROM policy_documents WHERE run=?').get(run).n,results.length);
  db.exec('COMMIT');
}catch(e){db.exec('ROLLBACK');throw e;}finally{db.close();}
const output={run,version,rules,manifest,reference,results};
const folder=join('reports','policy',m.semester,run.slice(0,12));
mkdirSync(folder,{recursive:true});
const path=join(folder,'policy-pilot-'+m.semester+'-'+run.slice(0,12)+'.json');
writeFileSync(path+'.tmp',JSON.stringify(output,null,2)+'\n');
assert.deepEqual(read(path+'.tmp'),JSON.parse(JSON.stringify(output)));
renameSync(path+'.tmp',path);
execFileSync('.venv/bin/python',['-B','bin/policy_locations.py',path],{stdio:'inherit'});
loadEvidence(path,true);
console.log(path);
