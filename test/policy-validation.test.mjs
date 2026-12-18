import assert from 'node:assert/strict';
import test from 'node:test';
import {classify,disclosure,extract} from '../bin/policy-evidence.mjs';
import {categories,route} from '../bin/ai-categories.mjs';

const doc=(blocks,heading)=>({source:{sha256:'fixture'},sections:[{heading,blocks}]});
const scanned=(page,text)=>({page,text:'',ocr:{text}});
test('disclosure alternatives have a length and a link to the placement instruction',()=>{
  const rows=extract(doc([{page:1,text:'AI Policy\n\nRequired disclosure at the end under the header “AI Use”:\n\nTools & date used: ChatGPT\nPrompts or summary of interactions: (1–3 lines)\nVerification: how you checked the result.'}]));
  const d=rows.at(-1).disclosure;
  assert.equal(d.status,'Required');
  assert.equal(d.placementId,rows.at(-2).id);
  assert.deepEqual(d.alternatives,[{options:['Provide prompts','Summarize interactions'],length:'1–3 lines'}]);
  assert(!d.methods.includes('Provide prompts'));
  assert(disclosure('Submit all prompts.').methods.includes('Provide prompts'));
});
test('an AI-specific citation condition keeps separate context about discussion posts',()=>{
  const rows=extract(doc([{page:1,text:'The posts do not need citations.'},
    {page:2,text:'If you quote or substantially paraphrase AI output, treat it like a source: identify the tool in a footnote.'}]));
  assert.equal(rows.length,1);
  const [p]=rows;
  assert(p.labels.includes('AI citation requirements'));
  assert.equal(p.disclosure.context[0].page,1);
  assert.equal(p.disclosure.status,'Required');
  assert.match(p.disclosure.condition,/paraphrase/);
});
test('numbered AI outcomes keep their subitems and bounded references',()=>{
  const item=(text,ilvl='0',numId='1')=>({text,list_numbering:{ilvl,numId}});
  const rows=extract(doc([item('Identify the relationship to AI, including:'),item('Their shared history.','1'),
    item('Identify biases in AI systems.'),item('Describe how these biases shape design.'),
    item('Articulate the effects of such systems.'),item('Describe these biases again.','0','2')],'Course Learning Objectives'));
  assert.equal(rows.length,4);
  assert.equal(rows[0].outcome.subitems[0].bi,1);
  assert.equal(rows[3].outcome.antecedent.bi,2);
  for(const p of rows)assert.deepEqual(route(p).categories,[categories.outcome]);
});
test('OCR repairs keep raw text and date links without promoting topics to policies',()=>{
  const rows=extract(doc([scanned(1,'Xu, J. (2026). Can an Al Agent replace examiners?'),
    scanned(2,'October 26, 28\n\nTasks in the gen-Al era\n\nXu et al., 2026\n\nNovember 2\n\nOther topics'),
    scanned(3,'Students may create an assessment that uses Al. Students should not use Al to write up the assignments.')]));
  assert.match(rows[0].text,/Al Agent/);
  assert.match(rows[0].normalizedText,/AI Agent/);
  assert.equal(rows[0].schedule[0].date,'October 26, 28');
  assert.deepEqual(route(rows[0]).categories,[categories.reading]);
  assert.deepEqual(route(rows[1]).categories,[]);
  assert.deepEqual(route(rows[2]).categories,[categories.assignment,categories.policy]);
  assert.equal(extract(doc([scanned(1,'Al Smith is the author.')])).length,0);
});
test('assignment instructions without URLs and the email subject do not imply external AI guidance',()=>{
  const p=classify('Gen AI is permitted on certain assignments. Specific instructions will be included with each assignment. Students should indicate how AI-generated citations were validated.');
  assert(p.assignmentReference&&p.labels.includes('AI verification'));
  assert(!p.labels.includes('External AI guidance'));
  assert.equal(p.disclosure.status,'Recommended');
  const text='Include the course title (Art and AI) in the email subject.';
  assert.deepEqual(route({text,...classify(text)}).categories,[]);
  assert(classify('AI is permitted. See the assignment instructions on Canvas.').labels.includes('External AI guidance'));
});
test('headings govern the immediately following AI list, and clarification is actionable',()=>{
  const rows=extract(doc([{page:1,text:'AI Policy\n\nWhat’s allowed (with disclosure)\n\nYou may use AI as a writing coach. You must implement and interpret yourself.\n\nWhat’s not allowed (prohibited)\n\nAI during online quizzes. You must disclose any assistance.\n\nPrivacy & data\n\nDo not upload sensitive data to AI tools.\n\nMisuse of AI is academic misconduct. When in doubt, ask before you submit.'}]));
  assert(rows.some(p=>p.labels.includes('Independent mastery')&&p.labels.includes('Examples of acceptable use')));
  assert(rows.some(p=>p.labels.includes('Examples of prohibited use')));
  assert(rows.some(p=>p.policyHeading?.text==='Privacy & data'));
  assert(rows.at(-1).labels.includes('Resolve uncertainty'));
});
test('a schedule row can be isolated without losing full table evidence',()=>{
  const [p]=extract(doc([{page:6,text:'Week Topic Readings\nWeek 14 No assignments\nReview Artificial Intelligence Week\nWeek 15 Complete discussion and AI exercise\nNote: see calendar.'}]));
  assert.equal(p.scheduleRow.week,'Week 15');
  assert(!p.scheduleRow.text.includes('Week 14'));
  assert(p.text.includes('Week 14'));
});

test('one reviewed figure retains both locations and applies only to the matching source',async()=>{
  const {attachReviewedFigures}=await import('../bin/ai-categories.mjs');
  const docs=[{id:'source',passages:[{id:'rule',loc:'p1, para1'}]},{id:'other',passages:[]}];
  const correction=JSON.stringify({sourceId:'source',tags:['Disclosure example'],
    figure:{locations:['p2, Figure 1','p4, Figure 1'],related:['rule'],caption:'Citation',example:'Example',annotations:['Date']}});
  const rows=[{id:'image',decision:'save',correction},{id:'excluded',decision:'remove',correction}];
  attachReviewedFigures(docs,rows);
  attachReviewedFigures(docs,rows);
  assert.equal(docs[1].passages.length,0);
  assert.equal(docs[0].passages.length,2);
  const p=docs[0].passages[1];
  assert.equal(p.loc,'p2, Figure 1 / p4, Figure 1');
  assert.match(p.reviewNote,/p1, para1/);
  assert.deepEqual(p.tags,['Disclosure example']);
});
