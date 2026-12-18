import test from 'node:test';
import assert from 'node:assert/strict';
import {classify,extract} from '../bin/policy-evidence.mjs';

test('AI mentions and general integrity do not establish AI misconduct',()=>{
  for(const text of ['AI in Advertising','Reading: AI in society','Compare the outputs of two AI models.',
      'Plagiarism is a violation of academic integrity.','[[Example – Version 1: AI is prohibited.]]'])
    assert.equal(classify(text).policy,false,text);
  assert.deepEqual(classify('Academic misconduct includes plagiarism.').labels,['General academic integrity']);
  assert(!classify('AI use is prohibited.').labels.includes('AI-related misconduct'));
  const labels=classify('Unauthorized AI use constitutes academic misconduct.').labels;
  assert(labels.includes('AI-related misconduct')&&labels.includes('Conditional AI misconduct'));
});
test('different strengths of disclosure and explicit format',()=>{
  for(const [text,status] of [
    ['Students must disclose AI use.','Required'],
    ['Students should indicate how AI informed their work.','Recommended'],
    ['You may use AI.','Not stated'],
    ['You do not need to disclose AI use.','Not required'],
    ['Disclosure of AI use is not required.','Not required'],
    ['Assignment instructions may require you to identify the AI tool used.','Assignment dependent']
  ])assert.equal(classify(text).disclosure.status,status,text);
  const t='If you use AI, include an appendix with all prompts.';
  const d=classify(t).disclosure;
  assert(d.formats.includes('Appendix')&&d.methods.includes('Provide prompts'));
  assert.deepEqual(d.wording,[t]);
});
test('preserve native and OCR locations and stop at the next heading',()=>{
  const blocks=[{page:4,text:'AI Policy\n\nYou must disclose your use.\n\nStudent Code of Conduct\n\nStudents must attend class.',
    ocr:{text:'AI is prohibited.'}}];
  const doc={source:{sha256:'abc'},sections:[{blocks}]};
  const rows=extract(doc);
  assert.equal(rows.length,2);
  assert.equal(rows[0].text,'You must disclose your use.');
  assert.equal(rows[1].origin,'ocr');
  assert.equal(rows[1].page,4);
  assert.deepEqual(extract(doc),rows);
});
test('tracking parameters do not create policy evidence',()=>{
  const url='https://example.org/?utm_source=chatgpt.com';
  assert.deepEqual(extract({source:{sha256:'x'},sections:[{blocks:[{page:2,text:'Join class at '+url,links:[{url}]}]}]}),[]);
});
test('Resolving uncertainty requires an AI context and an action',()=>{
  const text='If you are unsure whether a particular use of AI is appropriate, ask the instructor before submitting the work.';
  assert(classify(text).labels.includes('Resolve uncertainty'));
  assert(!classify('If you are unsure about grades, ask the instructor.').labels.includes('Resolve uncertainty'));
  assert(!classify('We will discuss uncertainty in AI.').labels.includes('Resolve uncertainty'));
});
test('Moral appeals can explain a policy without declaring formal misconduct',()=>{
  const p=classify('Submitting AI-generated work as your own undermines the trust between classmates.');
  assert(p.policy&&p.labels.includes('Policy rationale')&&p.labels.includes('Moralizing'));
  assert(!p.labels.includes('AI-related misconduct'));
  const teaching=classify('AI is prohibited because this exercise develops writing skills.');
  assert(teaching.labels.includes('Policy rationale')&&!teaching.labels.includes('Moralizing'));
  assert(!classify('Unauthorized AI use is academic misconduct.').labels.includes('Moralizing'));
});
test('PDF tracking values wrapped after the equals sign do not hide real rules',()=>{
  const url='Class Meeting Link:\nhttps://example.org/meet?id=123&utm_source=\nchatgpt.com';
  const scan=text=>extract({source:{sha256:'wrapped'},sections:[{blocks:[{page:1,text}]}]});
  assert.deepEqual(scan(url),[]);
  const text=url+'\nYou must disclose AI use.';
  const [p]=scan(text);
  assert.equal(p.text,text);
  assert.equal(p.disclosure.status,'Required');
});
test('AI references to integrity policies are distinct from explicit misconduct',()=>{
  const ref='AI-related misconduct reference', explicit='AI-related misconduct';
  const text='AI tools may be used. Any permitted use must follow the university academic-misconduct policy.';
  const p=classify(text);
  assert(p.labels.includes(ref)&&!p.labels.includes(explicit));
  assert(!classify('Follow the academic misconduct policy.').labels.includes(ref));
  const both=classify(text+' Unauthorized AI use constitutes academic misconduct.');
  assert(both.labels.includes(ref)&&both.labels.includes(explicit));
});

test('openness to policy revision requires willingness to change AI rules',()=>{
  const hasTag=text=>classify(text).labels.includes('Openness to policy revision');
  assert(hasTag("I'm very open to discussions about AI, and would consider altering AI usage requirements on course assignments."));
  assert(hasTag("I'm open to revising this AI policy."));
  for(const text of ['I am open to discussing AI.','I am not open to changing the AI policy.',
    'I would consider revising the attendance policy. AI is allowed.',
    'Students may use AI when revising drafts.','AI policy may change.'])
    assert(!hasTag(text),text);
});

test('acceptable examples and pedagogical guidance are distinct policy tags',()=>{
  const example='Examples of acceptable use',guidance='Pedagogical guidance';
  const allowed=classify('Limited AI use is permitted for certain tasks, such as brainstorming and checking grammar.');
  assert(allowed.labels.includes(example)&&!allowed.labels.includes(guidance));
  const learning=classify('You may use AI as a study tool to check your understanding after you try it yourself.');
  assert(learning.labels.includes(example)&&learning.labels.includes(guidance));
  for(const s of ['AI is not permitted for brainstorming.','AI tools such as ChatGPT are permitted.',
    'AI is permitted on some assignments. Brainstorming with AI is prohibited.','Lecture: AI as a study tool.']){
    assert(!classify(s).labels.some(l=>l===example||l===guidance),s);
  }
});

test('AI privacy restrictions require protected material and a restricted action',()=>{
  const tagged=s=>classify(s).labels.includes('Data privacy and confidentiality');
  assert(tagged('Client data must never be entered into a public gen AI tool.'));
  assert(tagged('Do not upload sensitive personal data or restricted course materials to public AI tools.'));
  assert(tagged('Never paste proprietary code into ChatGPT.'));
  assert(!tagged('AI tools are permitted. Never share client data on social media.'));
  assert(!tagged('We will discuss AI and confidential information.'));
  assert(!tagged('Do not upload AI-generated essays.'));
});

test('distinguish examples of prohibited use from a blanket ban or permitted example',()=>{
  const tagged=text=>classify(text).labels.includes('Examples of prohibited use');
  assert(tagged('Students should not use AI to summarize the readings, brainstorm ideas or write up assignments.'));
  assert(tagged('AI is prohibited on exams.'));
  assert(!tagged('Use of AI tools like ChatGPT is prohibited.'));
  assert(!tagged('You may use AI to brainstorm. Other uses are prohibited.'));
  assert(!tagged('AI is not prohibited for brainstorming.'));
  assert(!tagged('Do not use AI except for editing.'));
});

test('distinguish formal AI citation, quantitative limits and detection',()=>{
  const tagged=(s,tag)=>classify(s).labels.includes(tag);
  const citation='AI citation requirements',limit='AI use limits',detection='AI detection';
  const cite='If using sources including GenAI, be sure to include a reference page and in-text citations in APA 7 style.';
  assert(tagged(cite,citation));
  assert.equal(classify(cite).disclosure.status,'Required');
  assert(!tagged('You must describe how you validated AI-generated citations.',citation));
  assert(tagged('You need three resources, and only one of those can be GenAI.',limit));
  assert(tagged('AI use is capped at 20%.',limit));
  assert(!tagged('Describe your use of AI in at most two sentences.',limit));
  assert(tagged('AI DETECTION TOOLS will be used to check submissions.',detection));
  assert(!tagged('We will not use AI detection tools.',detection));
  assert(!tagged('Lecture: Reliability of AI detection tools.',detection));
});

test('opposing template options remain unresolved pending human interpretation',()=>{
  const a='When content generating AI is NOT allowed. AI use is prohibited.';
  const b='When content generating AI is acceptable. Students must indicate how AI tools informed their process.';
  for(const s of [a+' '+b,b+' '+a]){
    const p=classify(s);
    assert.deepEqual(p.labels,['Unresolved template language','Potentially conflicting instructions']);
    assert.equal(p.interpretation,'Unresolved');
    assert.equal(p.disclosure.status,'Unclear');
    assert.ok(p.review);
    assert.equal(p.policy,false);
  }
  for(const s of [a,b,'You may use AI for brainstorming. AI is prohibited for writing critiques.'])
    assert(!classify(s).labels.includes('Potentially conflicting instructions'));
});

test('independent mastery, verification and assessment capture separate requirements',()=>{
  assert(classify('If you use AI, you must explain and defend the work as your own.').labels.includes('Independent mastery'));
  assert(classify('When using AI, critically evaluate and verify its work.').labels.includes('AI verification'));
  assert(classify('10. Completeness of the AI record, including all prompts used in completing the assignment.').labels.includes('AI use assessed'));
  for(const t of ['Submit your AI record with all prompts.','Your use of AI will not be graded.'])
    assert(!classify(t).labels.includes('AI use assessed'));
  assert(!classify('You are responsible for AI output.').labels.includes('AI verification'));
});
