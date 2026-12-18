import {createHash} from 'node:crypto';
export const hash = value=>createHash('sha256').update(value).digest('hex');
export const version=15;
const ai=/\b(?:a\.?i\.?|gen[- ]?a[il]|artificial intelligence|large language models?|llms?|chat[- ]?gpt|copilot|grammarly|gemini|claude|chatbots?|midjourney|quillbot|dall[- ]?e|generative (?:tools?|models?)|automated (?:writing|translation) tools?|text generators?)\b/i;
const integrity=/\b(?:academic[- ](?:integrity|misconduct|dishonesty|honesty|fraud)|plagiar\w*|cheating|unauthori[sz]ed assistance|scholastic dishonesty|honor code)\b/i;
const heading=/^(?:statement on (?:the )?use of AI|(?:generative )?(?:artificial intelligence|gen ?ai|ai)(?: \(gena[il]\))?(?: usage| use| policy| tools)?|ai use policy|use of (?:generative )?ai)\s*[:.]?$/i;
const boundary=/^(?:student code|academic support|distribution of|responsible employee|accessibility|accommodations|religious|disability|free expression|mental health|prep week|campus resources|statement on|attendance|contact information|safety|course schedule|grading policy|university policies|student accessibility|academic misconduct$)/i;
const obligation=/\b(?:may (?:also |only )?(?:use|be used|support|never)|allowed|prohibit\w*|not permitted|permitted|forbidden|cannot (?:be )?use|must|shall|should (?:use|indicate|identify|acknowledge)|unauthori[sz]ed|encouraged to use|do not use|not allowed|not acceptable|strictly|require[ds]?|responsible for|constitutes?|violation|not use|may not|can use|may be permitted|integrity violation|not to use|not be used|are expected to|no use of|never use)\b/i;
const discovery=/unauthori[sz]ed (?:assistance|tools|aid|resources)|(?:software|tools) that (?:generate|write|rewrite|paraphrase)|writing assistants?|machine translation|all (?:submitted )?work must be your own/i;
const external=/\b(?:see|refer to|check|follow|posted|provided|available|read|consult|review)\b.{0,105}\b(?:canvas|project guide|start here module|guidelines|directions|assignment (?:page|instructions)|policy (?:at|here)|link|website|syllabus supplement)\b|assignment-specific (?:instructions|guidelines)|(?:instructions|guidelines) (?:will be )?(?:included|provided) with/i;
const disclose=/\b(?:AI[- ]use statements?|disclosure|need not disclose|do not need to disclose|not required to disclose|no acknowledgment|disclose|AI record|(?:submit|submission of|provide) (?:all |your )?prompts|documenting AI use|include an appendix|identify how (?:gen(?:erative)? )?AI|disclos\w*|undisclosed|acknowledg\w*|attribut(?:e|ion)|document (?:your|the|how|any)|identif(?:y|ied) (?:any |the |all )?(?:AI|tool|use)|(?:indicate|explain|describe|state|report|specify|note|list|declare|share) (?:how|whether|what|which|your use|any use|the use|if)|tell (?:me|us)|include (?:a |it |an )?(?:short |brief )?(?:statement|in your references|AI statement)|cit(?:e|ing) (?:the |any )?(?:AI|chatgpt|tool)|properly cited|use statement|prompts? or summary|tools? & date)\b/i;
const flat=t=>t.replace(/\s+/g,' ').trim();
// Ignore wrapped tracking values for detection only. Keep the original source span.
const detectionText=text=>flat(text.replace(/\butm_\w+=[ \t]*\r?\n[ \t]*\S+/gi,''))
  .replace(/https?:\/\/\S+/gi,'');
const matches=(s,tests)=>tests.filter(([,r])=>r.test(s)).map(([key])=>key);

export function disclosure(text){
  const lines=text.split(/(?<=[.!?])\s+(?=[A-Z•])/u).filter(t=>(disclose.test(flat(t)) ||
    (ai.test(t)&&/\b(?:must|be sure to|should|please) include .{0,60}\bin-text citations?\b/i.test(flat(t)))) &&
    !/acknowledging the sources of information|attribute an author|explain what (?:each|the) (?:substantive )?(?:command|line|term)|ideas and contributions of others must be appropriately acknowledged\.$/i.test(flat(t)) &&
    !/^(?:In all academic work|In all other academic work).*(?:others|contributors).*acknowledged\.$/i.test(flat(t)));
  const quote=lines.join('\n'), s=flat(quote);
  if(!s)return {status:'Not stated',methods:[],formats:[],wording:[]};
  const status=/may include (?:an? )?(?:appendix|statement|disclosure)/i.test(s)?'Optional':
    /(?:no (?:AI )?disclosure (?:is )?(?:required|necessary)|disclosure (?:of AI use )?is not required|no need to disclose)|(?:need not|do not (?:have|need) to|not required to) (?:disclose|acknowledge|cite)|disclosure is optional/i.test(s)?'Not required':
    /be prepared to (?:indicate|disclose|describe)|may require|when required|if required|depending on the assignment|when requested/i.test(s)?'Assignment dependent':
    /\b(?:be sure to include|submit all prompts|requirements for documenting|must|shall|required|always|need to|have to|with disclosure|failure to|undisclosed|expected to)\b|^(?:please )?(?:include|identify|indicate|disclose|cite|describe|acknowledge|list|provide|state|document)\b|,\s*(?:include|identify|indicate|disclose|cite|describe|acknowledge|list|provide|state|document|treat it like)\b/i.test(s)?'Required':
    /\b(?:should|encouraged|recommend\w*)\b/i.test(s)?'Recommended':'Unclear';
  const methods=matches(s,[
    ['Name tool',/identify (?:the )?(?:AI )?tool|tools? (?:&|and) date|(?:name|list) (?:the )?(?:AI )?tool/i],
    ['Identify generated material',/identify any AI-generated|which (?:parts|portions)/i],
    ['Describe use',/how .*?(?:use|informed|helped)|purpose|process and|how you used/i],
    ['Verify output',/validat|verif|fact-check/i],['Provide output',/exact information|actual response/i],['Provide prompts',/exact query|\bprompts?\b/i],
    ['Give date',/\bdate\b/i],['Cite tool',/citing AI|cite (?:the )?(?:AI|tool)|like a source|in your references/i]
  ]);
  const formats=matches(s,[
    ['Prompt log',/all prompts|AI record|submission of prompts/i],['In-text citation',/in-text citation/i],['Statement',/\b(?:statement|disclosure note)\b/i],['End of submission',/at the end/i],
    ['Named heading',/under the header|heading|section titled/i],['Footnote',/footnote/i],
    ['References',/\breferences\b|reference page|bibliography|works cited/i],['Appendix',/appendix/i],
    ['Transcript',/transcript|chat (?:log|history)/i],['Citation style',/\b(?:APA|MLA|Chicago style)\b/],
    ['Specified length',/\d\s*[-–]?\s*\d* (?:lines|words|sentences)/i]
  ]);
  const condition=s.match(/^(If you (?:quote or )?(?:substantially )?paraphrase AI output),/i);
  if(condition)return {status,methods,formats,wording:lines,condition:condition[1]};
  const choice=s.match(/\bprompts? or (?:a )?summary of interactions\b(?:\s*:\s*\(([^)]+)\))?/i);
  if(choice){
    const options=['Provide prompts','Summarize interactions'];
    return {status,methods:methods.filter(m=>m!=='Provide prompts'),formats,wording:lines,
      alternatives:[{options,length:choice[1]??null}]};
  }
  return {status,methods,formats,wording:lines};
}

function units(doc){
  const list=[];
  doc.sections.forEach((section,si)=>section.blocks.forEach((block,bi)=>{
    const sources=[['native',block.text]];
    if(block.ocr?.text&&flat(block.ocr.text)!==flat(block.text))sources.push(['ocr',block.ocr.text]);
    for(const [origin,raw] of sources){
    const chunks=block.page?raw.matchAll(/\S[^\n]*(?:\n(?![ \t]*(?:\n|\d{1,2}[.)]\s))[^\n]+)*/g):raw.matchAll(/[\s\S]+/g);
    for(const hit of chunks){
      const text=hit[0].trimEnd();
      if(!text.trim())continue;
      const start=hit.index, end=start+text.length;
      const line=raw.slice(0,start).split('\n').length;
      const loc=block.page?'p. '+block.page+' lines '+line+'–'+(line+text.split('\n').length-1):
        (block.part||'Word')+' ¶'+(block.paragraph??(bi+1));
      const links=(block.links||[]).filter(l=>!block.page||text.includes(l.url)||/gen(?:erative)?[-_]?ai|ai-policy|use-of-ai|chatgpt/i.test(l.url?.split(/[?#]/)[0]||""));
      list.push({si,bi,start,end,text,origin,loc:origin==="ocr"?loc+" (OCR)":loc,links,heading:section.heading,part:block.part,page:block.page});
    }
    }
  }));
  return list;
}

export function restrictsData(text,context=false){
  return detectionText(text).split(/(?<=[.!?])\s+/).some(t=>
    (context||ai.test(t))&&
    /\b(?:client|personal|sensitive|confidential|private|proprietary|restricted|identifiable|protected)\b.{0,45}\b(?:data|information|materials|records|documents|details|files|code)\b/i.test(t)&&
    /\b(?:do not|must not|must never|never|cannot|may not|should not|prohibited|not allowed|not permitted|forbidden)\b/i.test(t)&&
    /\b(?:upload|enter|input|submit|share|paste|provide|send|disclose|include|feed|put|use)\w*\b/i.test(t));
}

// Require a concrete restricted activity, not just a tool name or a general ban.
export function prohibitedExamples(text,context=false){
  const action=/\b(?:summari[sz](?:e|ing)|brainstorm(?:ing)?|outlin(?:e|ing)|draft(?:ing|s)?|writ(?:e|ing)|edit(?:ing)?|translat(?:e|ing)|prepar(?:e|ing) (?:their |your )?presentations?|online quizzes|exams?|team projects?|generat(?:e|ing) (?:code|citations|answers))\b/i;
  return detectionText(text).split(/(?<=[.!?])\s+|[,;]?\s+(?:but|however|whereas)\s+/i).some(t=>{
    if((!context&&!ai.test(t))||!action.test(t))return false;
    return /\b(?:(?:should|must|may|can) not|cannot|do not|never) (?:be )?(?:use|used|ask|have|allow)\b|\b(?:prohibited|not allowed|not permitted|forbidden)\b/i.test(t)&&
      !/\b(?:not prohibited|not forbidden|except (?:for |to )?|unless|with the exception of)\b/i.test(t);
  });
}

export function classify(text,context=false,link=false){
  const s=detectionText(text), direct=ai.test(s), general=integrity.test(s);
  const labels=[];
  const result={labels,scope:'Unspecified',disclosure:disclosure(''),review:'',policy:false};
  const templateBan=/when content[- ]generating AI is not allowed/i;
  const templatePermission=/when content[- ]generating AI is (?:acceptable|allowed)/i;
  if(templateBan.test(s)&&templatePermission.test(s)){
    labels.push('Unresolved template language','Potentially conflicting instructions');
    result.review='Check which template options apply and compare assignment rules';
    result.interpretation='Unresolved';
    result.disclosure={...disclosure(text),status:'Unclear'};
    return result;
  }
  if(/\[\[?\s*Example.{0,60}(?:AI|version)|(?:select|choose|insert|delete) (?:one|a policy|the example).{0,80}(?:AI|polic)/i.test(s)){
    labels.push('Unused template instructions');result.review='Check for an adopted rule';return result;
  }
  if(!direct&&!context&&!link){
    if(general)labels.push('General academic integrity');
    if(discovery.test(s)){labels.push('Indirect language');result.review='Check for a connection to AI';}
    return result;
  }
  if(!obligation.test(s)&&/\b(?:email subject|subject line)\b/i.test(s)&&/course (?:title|number)/i.test(s)&&
     !ai.test(s.replace(/\([^()]+\)/g,''))){
    labels.push('AI as subject matter');return result;
  }
  if(/^\d+\. Ability to\b/i.test(s)&&!obligation.test(s)&&!disclose.test(s)){
    labels.push('AI as subject matter');return result;
  }
  if(/\bdoi\.org\//i.test(text)&&/\(\d{4}\)/.test(s)&&!obligation.test(s)&&!disclose.test(s)){
    labels.push('AI-related reading');return result;
  }
  const assignmentReference=/instructions will be included with each (?:of those )?assignments?/i.test(s);
  if(assignmentReference&&!link&&!/https?:\/\/|\b(?:canvas|website|project guide)\b/i.test(text)){
    result.assignmentReference=true;
  }else if(link||external.test(s))labels.push('External AI guidance');
  const disclosureInfo=disclosure(text);
  const examples=prohibitedExamples(text,context);
  const ban=examples||/\b(?:not (?:allowed|permitted|acceptable|authorized)|may (?:not|never)|cannot (?:use|be used)|prohibit\w*|forbid\w*|must not|do not (?:use|upload)|no (?:use of )?(?:gen ?)?AI\b|strictly forbidden|never be entered|not to use)\b/i.test(s);
  const misconduct=/\b(?:academic[- ](?:misconduct|dishonesty|fraud)|plagiar\w*|cheating|violat\w* (?:of )?(?:the )?(?:academic integrity|student code)|integrity violation)\b/i;
  const consequence=/\b(?:zero|grade of (?:0|F)|referral|referred|penalt\w*|failing grade|fail the|loss of credit)\b/i;
  const sentences=s.split(/(?<=[.!?])\s+/);
  const reference=/\bacademic[- ](?:misconduct|integrity|dishonesty) (?:policy|policies|rules|guidelines)\b|\bpolic(?:y|ies) on academic (?:misconduct|integrity|dishonesty)\b/i;
  const related=t=>ai.test(t)||context||/\b(?:this use|such use|any permitted use|doing so|this practice)\b/i.test(t);
  const refers=sentences.some(t=>related(t)&&reference.test(t));
  const tied=sentences.some(t=>related(t)&&misconduct.test(t.replace(new RegExp(reference,'gi'),'')));
  const topic=/^(?:lecture:|read(?:ing)?[: ]|week \d+|week topic|textbook readings|identify the relationship|identify the assumptions|describe the|discuss the|explore the|compare the|analyze the|understand the)/i.test(s);
  const assigned=/critical AI (?:project|assignment)|critique.s a contemporary AI system|\b(?:compare|evaluate|critique|experiment with|analyze) (?:the )?(?:outputs?|responses?|results?) (?:from|of)|AI survey|AI (?:activity|exercise)/i.test(s);
  const resolve=/\bwhen in doubt,? ask before you submit\b/i.test(s)||/\b(?:unsure|uncertain|unclear|in doubt|questions? about|does not address|is silent on)\b.{0,140}\b(?:ask|consult|contact|check with|reach out to|seek clarification from) (?:your |the |an )?(?:instructor|professor|teacher|me|us)\b/i.test(s);
  // A procedural misconduct rule alone does not establish a moral argument.
  const conduct=/\b(?:using|submitting|presenting|passing off|relying on|use of|unauthori[sz]ed|as your own|your work|students? who)\b/i.test(s);
  const moral=conduct&&/\b(?:(?:undermines?|erodes?|violates?|betrays?|damages?|breaks?) (?:the |our |mutual )?trust|(?:harms?|hurts?|damages?) (?:the |our )?(?:learning |academic |classroom )?community|misrepresents? (?:both )?your authorship|is (?:morally wrong|unethical|dishonest|unfair to (?:others|your classmates)))\b/i.test(s);
  // Require both an allowed use and a concrete practice in the same sentence.
  const studyExample=/\bmay use AI to help .{0,40}learn .{0,65}by discussing .{0,40}with (?:an? )?AI\b/i.test(s);
  const practices=sentences.filter(t=>related(t)&&
    /\b(?:may use|can use|is permitted|are permitted|is allowed|are allowed|acceptable uses?|using AI as a study tool|effective AI use looks like)\b/i.test(t)&&
    !/\b(?:not|never|prohibited|forbidden|no use|may not|cannot)\b/i.test(t)&&
    /\b(?:brainstorm\w*|outlin\w*|check(?:ing)? (?:your |my )?(?:grammar|understanding)|clarify(?:ing)?|get(?:ting)? feedback|concept development|practice questions|peer-editing|study tool|debug(?:ging)?|generat(?:e|ing) (?:practice|study))\b/i.test(t));
  const pedagogy=practices.some(t=>/\b(?:study tool|study partner|practice questions|check (?:your |my )?understanding|after you|before you draft|support (?:your )?learning|peer-editing|help you learn)\b/i.test(t));
  const rationale=/intended to support learning|such uses reduce the opportunities for students to learn|part of the purpose of these assignments is to learn/i.test(s)||(pedagogy&&/\bthe goal is to\b/i.test(s))||moral||((conduct||ban||obligation.test(s))&&/\b(?:(?<!simply )(?<!or )because|so that you can|in order to (?:develop|protect|preserve|ensure)|(?:hinders?|undermines?|supports) (?:your |the )?(?:deep )?learning)\b/i.test(s));
  const revision=sentences.some(t=>related(t)&&
    /\b(?:(?:would|will|may|might) consider|(?:am|are|is|I['’]m) open to|willing to consider) (?:altering|changing|revising|adjusting|reconsidering) (?:the |our |my |this |course |class )*(?:(?:generative |gen )?AI[- ](?:use |usage )?)?(?:policy|policies|guidelines|requirements|rules|restrictions)\b/i.test(t)&&
    !/\b(?:not|never|no longer) (?:open to|willing to|going to)\b/i.test(t));
  const privacy=restrictsData(text,context);
  const citation=/\b(?:quote|paraphrase) AI output, treat it like a source/i.test(s)||sentences.some(t=>ai.test(t)&&
    /\bcite (?:the |any |your |all )?(?:gen(?:erative)? )?(?:AI|ChatGPT|artificial intelligence)\b|\b(?:ChatGPT|GenAI|AI) reference\b|\battributing artificial intelligence as a source\b|\b(?:in-text citations?|reference page|APA 7 style|MLA style)\b/i.test(t)&&
    !/\b(?:no need to|need not|do not|not required to) cite\b/i.test(t));
  const limit=sentences.some(t=>ai.test(t)&&
    /\b(?:only|no more than|at most|up to|maximum of|limited to) (?:one|two|three|four|five|\d+(?:\.\d+)?%?)(?: of (?:those|these|the sources))? (?:can be |may be |of (?:the |your )?(?:work|paper|essay) (?:can|may) be )?(?:gen(?:erative)?[- ]?)?AI\b|\bAI (?:use |usage )?(?:is )?(?:limited to|capped at|must not exceed) \d+%/i.test(t));
  const detection=sentences.some(t=>
    /\bAI[- ]detect(?:ion|or)s?(?: tools?| software)? (?:will|may|can) be (?:used|employed)|\b(?:I|we|instructors?) (?:will |may )?(?:use|employ) (?:an? )?(?:generative )?AI[- ]detect(?:ion|or)s?\b|\b(?:will|may) (?:be )?(?:screen|scan|check)(?:ed)? .{0,48}for AI-generated/i.test(t));
  const mastery=/\b(?:explain and defend (?:everything you submit|(?:your|the) work)|without relying on AI|not to become dependent on AI|demonstrate (?:your )?understanding without AI)\b/i.test(s);
  const verification=sentences.some(t=>related(t)&&
    /how AI-generated citations were validated/i.test(t)&&!/\b(?:need not|not required to|do not need to)\b/i.test(t))||sentences.some(t=>related(t)&&
    /\b(?:critically evaluate|verify|validate|check the accuracy of)\b.{0,105}\b(?:AI|its work|output|responses?|results?|answers?|citations?)\b/i.test(t)&&
    !/\b(?:need not|not required to|do not need to)\b/i.test(t));
  const assessed=sentences.some(t=>ai.test(t)&&
    /\b(?:completeness of (?:the |your )?AI record|(?:AI use|use of AI|AI record|prompt log) (?:will be |is )?(?:graded|assessed|evaluated|worth|counts? toward)|(?:points? for|graded on) (?:your )?(?:AI use|use of AI|AI record|prompt log))\b/i.test(t));
  const rule=studyExample||mastery||verification||assessed||citation||limit||detection||privacy||practices.length>0||revision||refers||rationale||resolve||ban||tied||obligation.test(s)||disclosureInfo.status!=='Not stated'||/^(?:explain how you|verification:|tools? & date|what.s allowed)/i.test(s);
  if((direct||context)&&rule&&!((topic||assigned)&&!ban&&!tied&&!/you (?:must|may) use AI/i.test(s))&&!heading.test(s)){
    result.policy=true;
    labels.push('AI use policy');
    if(studyExample||practices.length)labels.push('Examples of acceptable use');
    if(studyExample||pedagogy)labels.push('Pedagogical guidance');
    if(revision){
      labels.push('Openness to policy revision');
      result.review='Check willingness to change AI rules';
    }
    if(mastery)labels.push('Independent mastery');
    if(verification)labels.push('AI verification');
    if(assessed)labels.push('AI use assessed');
    if(citation)labels.push('AI citation requirements');
    if(limit)labels.push('AI use limits');
    if(detection)labels.push('AI detection');
    if(privacy)labels.push('Data privacy and confidentiality');
    if(resolve)labels.push('Resolve uncertainty');
    if(rationale){
      labels.push('Policy rationale');
      if(moral)labels.push('Moralizing');
      result.review='Check the reason given for the policy';
    }
    result.disclosure=disclosureInfo;
    if(ban)labels.push('AI prohibition');
    if(examples)labels.push('Examples of prohibited use');
    if(refers)labels.push('AI-related misconduct reference');
    if(tied){
      labels.push('AI-related misconduct');
      if(/unauthori[sz]ed|undisclosed|without permission|misuse|unapproved/i.test(s))labels.push('Conditional AI misconduct');
    }
    if(consequence.test(s))labels.push('AI-related consequences');
    if(disclosureInfo.status!=='Not stated')labels.push('AI disclosure');
    if(/responsible|accountable|accuracy|verify|verification|validat/i.test(s))labels.push('AI responsibility');
    if(/(?:certain|some|each|specific|particular|this|these|writing|individual) assignments?|assignment-specific|unless .*assignment|on (?:the |this )?(?:exam|quiz|project)|project deliverable|team project|applied assignments|during the exams|these critiques|online quizzes|write up the assignments/i.test(s)){
      labels.push('Assignment-specific AI policy');result.scope='Assignment or task';
    }else if(/in this course|this course assumes|all (?:work|assignments)|any (?:assignment|coursework)/i.test(s))result.scope='Course';
    if(disclosureInfo.status==='Unclear')result.review='Check disclosure wording';
  }else if(assigned)labels.push('AI-related activity');
  else if(/\b(?:19|20)\d\d\)?\. (?:[“"]|[A-Z])|readings?|textbook|chapter \d|article/i.test(s))labels.push('AI-related reading');
  else if(topic||/AI in advertising|widespread use of AI|artificial intelligence .*syllabus|^full course title|ethical use of AI/i.test(s))labels.push('AI as subject matter');
  else if(!labels.length){labels.push('Ambiguous AI mention');result.review='Check applicability';}
  if(labels.includes('External AI guidance'))result.review='Check referenced guidance';
  return result;
}

// Only repair OCR in strong AI contexts. Keep the raw source string and offsets.
function ocrReading(text){
  return text.replace(/\bAl\b/g,(token,index)=>{
    const before=text.slice(Math.max(0,index-35),index);
    const after=text.slice(index+2,index+35);
    return /(?:\bgen[- ]|\buses? (?:of )?|\bwith an |\bon )$/i.test(before)||
      /^(?:-generated| agent\b| tools?\b)/i.test(after)?'AI':token;
  });
}

function outcomeContext(doc,spans,i){
  const u=spans[i];
  if(!/(?:learning|course) (?:objectives|outcomes)/i.test(u.heading??''))return;
  const number=v=>doc.sections[v.si].blocks[v.bi].list_numbering;
  const item=number(u);
  if(!item)return;
  const same=v=>v?.si===u.si&&v.origin===u.origin&&number(v)?.numId===item.numId;
  if(ai.test(u.text)&&/:\s*$/.test(u.text)){
    const subitems=[];
    for(let k=i+1;same(spans[k])&&+number(spans[k]).ilvl>+item.ilvl;k++){
      const {si,bi,text}=spans[k];
      subitems.push({si,bi,text});
    }
    if(subitems.length)return {subitems};
  }
  const indirect=t=>/^(?:describe|articulate|explain|identify|analyze|evaluate)\b.{0,90}\b(?:these|those|such) (?:biases|systems|tools|models|technologies)\b/i.test(flat(t));
  if(!ai.test(u.text)&&indirect(u.text)){
    for(let k=i-1;same(spans[k])&&number(spans[k]).ilvl===item.ilvl;k--){
      const {si,bi,text}=spans[k];
      if(ai.test(text))return {antecedent:{si,bi,text}};
      if(!indirect(text))break;
    }
  }
}

// Match an author-year reference only inside a dated schedule row on an AI topic.
function linkReadings(doc,rows){
  for(const topic of rows.filter(p=>p.origin==='ocr'&&/\bgen[- ]A[Il]\b/i.test(p.text)&&!p.policy)){
    const page=doc.sections[topic.si].blocks[topic.bi].ocr.text;
    const dates=[...page.matchAll(/^(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}(?:, \d{1,2})?/gm)];
    const date=dates.filter(d=>d.index<=topic.start).at(-1);
    if(!date)continue;
    const row=page.slice(date.index,dates.find(d=>d.index>topic.start)?.index);
    for(const reading of rows.filter(p=>p.labels.includes('AI-related reading'))){
      const ref=reading.text.match(/^([\p{L}’-]+),.*?\((\d{4})\)/u);
      if(!ref)continue;
      const citation=row.match(new RegExp('\\b'+ref[1]+'(?: et al\\.)?, '+ref[2]+'\\b'));
      if(citation) (reading.schedule??=[]).push({page:topic.page,date:date[0],citation:citation[0],topicId:topic.id});
    }
  }
}

function enrich(p,previous){
  const add=(...names)=>{p.labels=[...new Set([...p.labels,...names])];};
  if(/^what.s allowed \(with disclosure\)/i.test(previous)&&p.policy){
    add('Examples of acceptable use');
    if(/study support|writing coach/i.test(p.text))add('Pedagogical guidance');
    if(/must implement\s+and interpret yourself/i.test(p.text))add('Independent mastery');
  }
  if(/^what.s not allowed \(prohibited\)/i.test(previous)&&p.policy){
    add('AI prohibition','Examples of prohibited use');
    if(/uploading course materials to public AI tools when restricted/i.test(p.text))add('Data privacy and confidentiality');
  }
  if(/^privacy & data$/i.test(previous)&&p.policy)p.subheading=previous;
  if(!p.policy&&/^(?:week\s+topic|week\s+\d+)/i.test(p.text)){
    const lines=p.text.split('\n');
    // Wrapped table cells can begin one line above the week number.
    const i=lines.findIndex((t,k)=>/^Week \d+\s/i.test(t)&&ai.test(lines[k-1]??''));
    if(i>0){
      const end=lines.findIndex((t,k)=>k>i&&/^(?:Note:|Week \d+)/i.test(t));
      const row=lines.slice(i-1,end<0?undefined:end).join('\n');
      const rest=lines.slice(0,i-1).concat(end<0?[]:lines.slice(end)).join(' ');
      if(!ai.test(rest)&&/\b(?:discussion|assignment|project)\b/i.test(row)){
        p.scheduleRow={week:lines[i].match(/^Week \d+/i)[0],text:row};
        const start=lines[0].indexOf('Readings and Assignments'),stop=lines[0].indexOf('Deadlines');
        if(start>0&&stop>start){
          const column=(a,b)=>flat(row.split('\n').map(line=>line.slice(a,b)).join(' '));
          p.scheduleRow.activity=column(start,stop);
          p.scheduleRow.deadline=column(stop);
        }
        p.labels=['AI-related activity'];
      }
    }
  }
  if(p.labels.includes('AI-related activity')&&/^\d{1,2}\/\d{1,2}$/.test(previous))p.scheduleDate=previous;
}

export function extract(doc){
  const spans=units(doc),out=[];
  const evidenceId=u=>hash(JSON.stringify([doc.source.sha256,u.si,u.bi,u.origin,u.start,u.end,u.text]));
  let active=false;
  for(const [i,u] of spans.entries()){
    const normalized=u.origin==='ocr'?ocrReading(u.text):u.text;
    const s=detectionText(normalized);
    const outcome=outcomeContext(doc,spans,i);
    if(heading.test(s)&&!u.links.length){
      active=true;
      if(spans[i+1]&&!boundary.test(flat(spans[i+1].text)))continue;
    }
    if(boundary.test(s)||u.part!==spans[i-1]?.part||/^(?:\d+\/\d+\/\d+,|https?:\/\/)/.test(s))active=false;
    const link=u.links.some(l=>/gen(?:erative)?[-_]?ai|ai-policy|use-of-ai|chatgpt/i.test(l.url?.split(/[?#]/)[0]||""));
    const context=active;

    if(context&&/^\d+$/.test(s))continue;
    if(!outcome&&!ai.test(s)&&!integrity.test(s)&&!discovery.test(s)&&!link&&!context)continue;
    if(!outcome&&!ai.test(s)&&!integrity.test(s)&&!link&&!discovery.test(s)&&!obligation.test(s)&&!disclose.test(s)&&!/^explain how you/i.test(s))continue;
    const tags=classify(normalized,context,link);
    if(outcome){
      tags.outcome=outcome;
      if(!tags.labels.length)tags.labels.push('AI as subject matter');
    }
    if(normalized!==u.text){
      tags.normalizedText=normalized;
      // OCR substitutions preserve length. Quote the uncorrected source in raw evidence.
      tags.disclosure.wording=tags.disclosure.wording.map(t=>{
        const start=normalized.indexOf(t);
        return u.text.slice(start,start+t.length);
      });
    }

    if(/^tools? & date/i.test(s)&&out.at(-1)?.disclosure.status==='Required'){
      tags.disclosure.status='Required';
      tags.review='';
    }
    if(!tags.labels.length)continue;
    if(tags.policy&&/outside (?:of )?(?:your |the )?instructor.{0,40}guidelines/i.test(s)&&tags.labels.includes('AI-related misconduct')&&!tags.labels.includes('Conditional AI misconduct'))tags.labels.push('Conditional AI misconduct');
    if(tags.policy&&tags.disclosure.status==='Optional')tags.review='Check optional and required conditions';
    if(tags.policy&&!ai.test(s)&&!/^tools? & date/i.test(s))tags.review='Verify scope from nearby AI heading';
    if(tags.policy&&/^(?:including|and|or|explain how you)\b/i.test(s))tags.review='Check preceding passage';
    if(u.page&&u.text.length>1500)tags.review='Check PDF passage boundaries';
    if(u.origin==='ocr')tags.review='Check against scanned page';
    const id=evidenceId(u);
    const nearby=spans.slice(Math.max(i-1,0),i+2).filter(v=>v!==u).map(v=>({text:v.text,loc:v.loc}));
    const guidance=tags.assignmentReference?'Assignment instructions referenced without URL':tags.labels.includes('External AI guidance')?
      (u.links.length||/https?:\/\//i.test(s)?'Not fetched':'Reference without confirmed URL'):'No reference detected';
    const passage={...u,id,...tags,nearby,guidance};
    const before=spans[i-1];
    enrich(passage,before&&u.si===before.si&&before.origin===u.origin?flat(before.text):'');
    if(passage.subheading){
      passage.policyHeading={id:evidenceId(before),text:before.text,loc:before.page?'p'+before.page+', heading':'Section heading'};
      delete passage.subheading;
    }
    if(passage.scheduleRow&&passage.review==='Check PDF passage boundaries')passage.review='';
    const prior=out.at(-1);
    if(tags.disclosure.alternatives&&prior?.si===u.si&&prior.text===before?.text&&prior.disclosure.formats.includes('Named heading')){
      passage.disclosure.placementId=prior.id;
    }
    out.push(passage);
  }
  // A general citation instruction may coexist with a narrower AI citation rule.
  // Keep its source and scope separate. It never waives disclosure automatically.
  for(const p of out.filter(row=>row.disclosure.condition)){
    const related=[];
    for(const u of spans){
      const hit=u.text.match(/(?:the |discussion )?posts do not\s+need citations\./i);
      if(!hit)continue;
      const start=u.start+hit.index;
      related.push({page:u.page,si:u.si,bi:u.bi,start,end:start+hit[0].length,origin:u.origin,text:hit[0]});
    }
    if(related.length)p.disclosure.context=related;
  }
  linkReadings(doc,out);
  return out;
}
