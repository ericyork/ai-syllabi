import test from 'node:test';
import assert from 'node:assert/strict';
import {categories as c,route,joinReviewed,attachHeadings} from '../bin/ai-categories.mjs';

const candidate={text:'Writing ethically with AI (“Petit écrit”)',heading:'Course Calendar and Schedule of Assignments',
  labels:['Ambiguous AI mention'],policy:false,review:'Check applicability',disclosure:{status:'Not stated'}};
test('scheduled assignments stay searchable outside the policy queue even after removal',()=>{
  for(const text of [candidate.text,'Essay about AI due Friday','AI project due','Discussion on generative AI']){
    for(const decision of [undefined,'remove']){
      const r=route({...candidate,text},decision);
      assert.deepEqual(r.categories,[c.assignment]);
      for(const k of ['tags','disclosure','scope','review','policy'])assert.ok(!(k in r));
    }
  }
});
test('readings and learning objectives survive policy exclusions',()=>{
  assert.deepEqual(route({text:'Chapter 6: Argument Meets AI',labels:['AI-related reading']},'remove').categories,[c.reading]);
  assert.deepEqual(route({...candidate,heading:'Course Learning Objectives',text:'Identify AI risks.'}).categories,[c.outcome]);
  assert.deepEqual(route({...candidate,text:'Ethical use of AI for language learning'}).categories,[]);
});
test('assignment rules alone do not imply an assignment about AI',()=>{
  const rule={...candidate,policy:true,text:'AI is not permitted on this assignment.',labels:['AI use policy','AI prohibition']};
  assert.deepEqual(route(rule).categories,[c.policy]);
  const mixed={...rule,text:'For this assignment, you will use AI to help identify a dataset.'};
  const saved=route(mixed,'save',{labels:['AI use policy','Resolve uncertainty']});
  assert.deepEqual(saved.categories,[c.assignment,c.policy]);
  assert.deepEqual(saved.tags,['AI use policy','Resolve uncertainty']);
  assert.equal(saved.review,'');
  assert.deepEqual(route(mixed,'remove').categories,[c.assignment]);
});
test('general integrity remains comparison evidence',()=>{
  const r=route({text:'Academic honesty',labels:['General academic integrity'],review:'Verify OCR'},'remove');
  assert.deepEqual(r.categories,[]);
  assert.equal(r.context,'General integrity');
});

test('reviewed continuations keep both source IDs and page-local references',()=>{
  const a={id:'a',continuedBy:'b',loc:'p4, para7',text:'final product,',policyDecision:'save'};
  const b={id:'b',continues:'a',loc:'p5, para1',text:'including validation.',policyDecision:'save'};
  const rows=joinReviewed([a,b]);
  assert.equal(rows.length,1);
  assert.equal(rows[0].loc,'p4, para7 – p5, para1');
  assert.deepEqual(rows[0].parts.map(p=>p.id),['a','b']);
  assert.equal(rows[0].text,a.text+'\n'+b.text);
  assert.equal(joinReviewed([a,{...b,policyDecision:'remove'}]).length,2);
  assert.equal(joinReviewed([a,{...b,id:'other'}]).length,2);
});

test('policy headings attach to consecutive body evidence and stop at a new subsection',()=>{
  const h={id:'h',text:'Citing AI',loc:'p9, heading',categories:[c.policy]};
  const a={...h,id:'a',text:'Cite AI.',loc:'p9, para1',policy:true,nearby:[h]};
  const b={...a,id:'b',nearby:[{text:'Privacy & data'}]};
  const rows=attachHeadings([h,a,b]);
  assert.equal(rows.length,2);
  assert.equal(rows[0].policyHeading.id,h.id);
  assert.equal(rows[1].policyHeading,undefined);
  assert.deepEqual(attachHeadings([h]),[h]);
  const reviewed=attachHeadings([{...h,policyDecision:'save',headingFor:['b']},a,b]);
  assert.equal(reviewed[0].policyHeading,undefined);
  assert.equal(reviewed[1].policyHeading.text,h.text);
});

test('an assessment using AI and a rule can share one passage',()=>{
  const p={...candidate,heading:null,policy:true,text:'Students may create an assessment that uses AI. Do not use AI to write essays.'};
  assert.deepEqual(route(p,'save').categories,[c.assignment,c.policy]);
  assert.deepEqual(route(p,'remove').categories,[c.assignment]);
});

test('paired integrity fragments stay outside Policies after joining',()=>{
  const common={context:'General integrity',policyDecision:'remove',categories:[],links:[]};
  const a={...common,id:'a',continuedBy:'b',loc:'p1, para13',text:'Academic dishonesty: Follow'};
  const b={...common,id:'b',continues:'a',loc:'p2, para2',text:'course rules.'};
  const rows=joinReviewed([a,b]);
  assert.equal(rows.length,1);
  assert.equal(rows[0].context,'General integrity');
  assert.deepEqual(rows[0].categories,[]);
  assert.equal(rows[0].text,a.text+'\n'+b.text);
  assert.equal(rows[0].loc,'p1, para13 – p2, para2');
  assert.equal(joinReviewed([a,{...b,context:'Other mentions'}]).length,2);
});

test('supplemental integrity evidence stays source-specific, ordered and outside Policies',async()=>{
  const {attachReviewedIntegrity}=await import('../bin/ai-categories.mjs');
  const docs=[{id:'one',passages:[{id:'later',si:7}]},{id:'two',passages:[]}];
  const p={si:3,bi:0,start:10,end:20,text:'No sharing',loc:'p4, para6'};
  const rows=[{id:'added',decision:'remove',correction:JSON.stringify({sourceId:'one',integrityPassage:p})}];
  attachReviewedIntegrity(docs,rows);
  attachReviewedIntegrity(docs,rows);
  assert.deepEqual(docs[0].passages.map(q=>q.id),['added','later']);
  assert.equal(docs[0].passages[0].context,'General integrity');
  assert.deepEqual(docs[0].passages[0].categories,[]);
  assert.equal(docs[1].passages.length,0);
});

test('approved supporting text is searchable once between its two policy anchors',async()=>{
  const {attachReviewedContext}=await import('../bin/ai-categories.mjs');
  const rows=['a','b'].map(id=>({id,policy:true,loc:id}));
  const docs=[{id:'doc',passages:rows}];
  const correction=JSON.stringify({sourceId:'doc',tags:['Policy rationale'],
    supportingPassage:{related:['a','b'],si:1,bi:2,text:'Practice builds fluency.'}});
  const decisions=[{id:'c',decision:'save',correction}];
  attachReviewedContext(docs,decisions);
  attachReviewedContext(docs,decisions);
  assert.deepEqual(rows.map(p=>p.id),['a','c','b']);
  assert.deepEqual(rows[1].tags,['Policy rationale']);
  assert.equal(rows[1].scope,'Supporting context');
  assert.deepEqual(rows[1].categories,[c.policy]);
  const partial=[{id:'doc',passages:[rows[0]]}];
  attachReviewedContext(partial,decisions);
  assert.equal(partial[0].passages.length,1);
});

test('only an approved rubric correction suppresses an inferred outcome',()=>{
  const p={...candidate,text:'7. Ability to evaluate AI-generated answers;',heading:null,labels:[],review:''};
  assert.deepEqual(route(p).categories,[c.outcome]);
  assert.deepEqual(route(p,'save').categories,[c.outcome,c.policy]);
  assert.deepEqual(route(p,'save',{rubricCriterion:true}).categories,[c.policy]);
});
test('supporting prose can follow a single reviewed policy without linking the next section',async()=>{
  const {attachReviewedContext}=await import('../bin/ai-categories.mjs');
  const rows=['a','b'].map(id=>({id,policy:true,loc:id}));
  const correction=JSON.stringify({sourceId:'doc',tags:['Independent mastery'],
    supportingPassage:{related:['a'],si:2,bi:0,text:'Explain your work.'}});
  const decisions=[{id:'c',decision:'save',correction}];
  for(let i=0;i<2;i++)attachReviewedContext([{id:'doc',passages:rows}],decisions);
  assert.deepEqual(rows.map(p=>p.id),['a','c','b']);
  assert.equal(rows[1].reviewNote,'Supporting context for a.');
});
