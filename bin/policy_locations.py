"""Build human page references without changing the evidence or its identifiers."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from os.path import relpath
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import quote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / 'data/policy-pages'
VERSION = 4


def compact(text):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD', text).casefold() if c.isalnum())


def render(files):
    PAGES.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ROOT/'work') as tmp:
        stage = Path(tmp)
        inputs = []
        for digest, source in files.items():
            if (PAGES / (digest+'.pdf')).is_file():
                continue
            data = source.read_bytes()
            if sha256(data).hexdigest() != digest:
                raise ValueError(f'Source changed: {source}')
            copy = stage / (digest + source.suffix)
            copy.write_bytes(data)
            inputs.append(copy)
        if inputs:
            subprocess.run(['soffice', '-env:UserInstallation='+(stage/'profile').as_uri(),
                            '--headless', '--convert-to', 'pdf:writer_pdf_Export:{"UseTaggedPDF":{"type":"boolean","value":"true"}}',
                            '--outdir', str(stage), *map(str, inputs)], check=True, timeout=600)
            for source in inputs:
                pdf = source.with_suffix('.pdf')
                subprocess.run(['pdfinfo', str(pdf)], check=True, stdout=subprocess.DEVNULL)
                pdf.rename(PAGES/pdf.name)


def table_headers(source):
    if source.suffix.lower() not in {'.docx', '.dotx', '.docm'}:
        return set()
    with ZipFile(source) as archive:
        tree = ET.fromstring(archive.read('word/document.xml'))
    w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    ids = {p:i for i,p in enumerate(tree.iter(w+'p'),1)}
    result = set()
    for table in tree.iter(w+'tbl'):
        row = table.find(w+'tr')
        if row is None:
            continue
        cells = [''.join(t.text or '' for t in c.iter(w+'t')).strip() for c in row.findall(w+'tc')]
        if row.find('.//'+w+'tblHeader') is not None or (
                len(cells)>1 and max(map(len,cells))<65 and any(
                    re.fullmatch(r'week|topics?|date|deadlines?|assignments?|readings?|grade|points', c, re.I) for c in cells)):
            result.update(ids[p] for p in row.iter(w+'p'))
    return result


def word_map(doc, pdf, source):
    pages = subprocess.check_output(['pdftotext','-raw',str(pdf),'-'],text=True).split('\f')
    text, starts = '', []
    for page in pages:
        starts.append(len(text))
        text += compact(page)
    blocks = [(si,bi,b) for si,s in enumerate(doc['sections']) for bi,b in enumerate(s['blocks'])
              if b.get('part')=='word/document.xml' and compact(b['text'])]
    headers = table_headers(source)
    cursor, counts, result = 0, Counter(), {}
    for si,bi,b in blocks:
        value = compact(b['text'])
        # Match in document order. Repeated text must not jump to a later page.
        pos = text.find(value,cursor,cursor+len(value)+950)
        end = pos + len(value)
        if pos<0 and len(value)>=12:
            # Page numbers, bullets and field results may interrupt a paragraph.
            anchors = []
            for off in sorted(set([0, max(0,len(value)-18), *range(0,len(value)-11,18)])):
                key = value[off:off+18]
                at = text.find(key,max(cursor,cursor+off-150),cursor+off+950)
                if at>=0:
                    anchors.append((at,off,len(key)))
            if anchors:
                pos = anchors[0][0]
                end = anchors[-1][0]+anchors[-1][2]
        if pos<0:
            continue
        cursor = end
        start_page, end_page = bisect_right(starts,pos),bisect_right(starts,end-1)
        heading = (bool(b.get('heading_level')) and not b['text'].strip().endswith(('.', '!', '?'))) or (
            b['paragraph'] in headers or is_heading(b['text']))
        points=[]
        for page in range(start_page,end_page+1):
            if not heading:
                counts[page]+=1
            points.append((page,None if heading else counts[page]))
        result[si,bi]=points
    return result


def is_heading(line):
    s=' '.join(line.split()).strip(': ')
    return bool(re.fullmatch(r'(?:generative )?(?:artificial intelligence|genai|AI)(?: \(gena[il]\))?(?: use| usage| policy)?|'
        r'attendance|[il]owa state policies|table [0-9]+[.:] .+|academic (?:honesty|dishonesty(?: policy)?|integrity|misconduct|integrity & consequences)|statement on the use of AI|'
        r'(?:important )?course policies(?: regarding the use of AI)?|student code of conduct|free expression|'
        r'what.s (?:not )?allowed.*|citing AI \(.*\)|privacy & data|accessibility statement|'
        r'statement on prep week|religious accommodations|mental health and wellbeing resources|'
        r'university (?:syllabus statements and standard|information|policies)|iowa state policies|'
        r'academic support services|non-discrimination|what (?:you should submit|I expect you to understand)|'
        r'stay within the scope of the course|use this opportunity to learn',s,re.I))


def pdf_map(text):
    """Map character offsets to page-local prose. Keep lines inside a paragraph together."""
    mapping, count, previous, offset = [],0,'',0
    grade = re.compile(r'(?i)^(?:grade\s+%|[A-Fa-f][c+−-]?\s+[<> ]*\d+(?:\.\d+)?\s*%)')
    for raw in text.splitlines(keepends=True):
        line = raw.strip()
        number = None
        if not line:
            previous=''
        elif re.match(r'^(?:\d+/\d+/\d+,|https?://\S+\s+\d+/\d+$|(?:page )?\d+(?:\s*(?:of|/)\s*\d+)?$)',line,re.I):
            previous=''
        elif grade.match(line):
            previous=''
        elif line.startswith('(http') and count and not previous:
            number=count
            previous=line
        elif is_heading(line) or (len(line)<65 and re.fullmatch(r'[A-Z][\w’\-]*(?: (?:[A-Z][\w’\-]*|and|the|on|to|of|in|&|for)){1,8}',line)):
            previous=''
        else:
            item = re.match(r'^(?:[•●▪◦\uf0b7]|\d{1,2}[.)])\s+',line)
            new = previous.endswith(('.','!','?')) and re.match('[A-Z]',line) and len(previous)<55
            if not previous or item or new:
                count+=1
            previous=line
            number=count
        mapping.append((offset,offset+len(raw),number,line))
        offset+=len(raw)
    return mapping


def locate_pdf(block,p):
    raw = block['ocr']['text'] if p['origin']=='ocr' else block['text']
    lines=pdf_map(raw)
    rows=[r for r in lines if r[0]<p['end'] and r[1]>p['start'] and r[3]]
    nums=[r[2] for r in rows if r[2]]
    if nums:
        return [(block['page'],n) for n in dict.fromkeys(nums)]
    if rows and all(re.match(r'^[A-Fa-f][c+−-]?\s+[<> ]*\d+',r[3]) for r in rows):
        return [(block['page'],'table')]
    return [(block['page'],None)]


def display(points):
    def point(page,n):
        if n=='table':
            return f'p{page}, table'
        return f'p{page}, para{n}' if n else f'p{page}, heading'
    if not points:
        return 'Location needs review'
    return point(*points[0]) + (' – '+point(*points[-1]) if len(points)>1 else '')


def reviewed_points(blocks,edit):
    """Verify each reviewed line range in reading order, excluding Canvas navigation."""
    points,lines=[],[]
    for page,first,last in edit['sourceLines']:
        rows=pdf_map(blocks[page]['text'])
        if not 1<=first<=last<=len(rows):
            raise ValueError('Invalid reviewed PDF range')
        for _,_,number,line in rows[first-1:last]:
            lines.append(line.removesuffix('\uf0ae').strip())
            if number and (page,number) not in points:
                points.append((page,number))
    if not points or ' '.join(' '.join(lines).split())!=' '.join(edit['text'].split()):
        raise ValueError('Reviewed text differs from PDF lines')
    return points


def build(report, reviews):
    data=json.loads(report.read_bytes())
    manifest=json.loads(Path(data['manifest']).read_bytes())
    intake,root=Path(manifest['intake']),Path(manifest['output'])
    docs=[d for d in data['results'] if d['passages']]
    files={d['id']:intake/d['source']['path'] for d in docs}
    render({d['id']:files[d['id']] for d in docs if d['format']!='.pdf'})
    index=['# Policy passage locations','',
           'Paragraphs restart on each page. Headings and blank lines do not count. A continued paragraph counts first on the next page. Word links open the paginated LibreOffice copy. PDF links open the source.','']
    records={}
    for d in sorted(docs,key=lambda d:d['course']):
        source=files[d['id']]
        if sha256(source.read_bytes()).hexdigest()!=d['id']:
            raise ValueError(f'Source changed: {source}')
        j=json.loads((root/d['canonical']).read_bytes())
        pdf=source if d['format']=='.pdf' else PAGES/(d['id']+'.pdf')
        word=word_map(j,pdf,source) if pdf!=source else {}
        index.extend(['## '+d['course'],'',f'[{source.name}]({quote(relpath(pdf,report.parent))})',''])
        for p in d['passages']:
            si,bi=p['si'],p['bi']
            b=j['sections'][si]['blocks'][bi]
            points=locate_pdf(b,p) if b.get('page') else word.get((si,bi),[])
            children=p.get('outcome',{}).get('subitems',[])
            for child in children:
                key=child['si'],child['bi']
                if j['sections'][key[0]]['blocks'][key[1]]['text'].rstrip()!=child['text'] or key not in word:
                    raise ValueError('Unverified list continuation')
                points.extend(word[key])
            decision,edit=reviews.get(p['id'],(None,{}))
            if edit.get('sourceLines'):
                blocks={b.get('page'):b for section in j['sections'] for b in section['blocks']}
                points=reviewed_points(blocks,edit)
            if edit.get('continuation'):
                page,line=edit['continuation']
                block=next(b for section in j['sections'] for b in section['blocks'] if b.get('page')==page)
                row=pdf_map(block['text'])[line-1]
                if not row[3] or row[3] not in edit['text']:
                    raise ValueError('Continuation differs from reviewed source')
                points.append((page,row[2]))
            loc=display(points)
            if p.get('scheduleRow'):
                row=p['scheduleRow']
                if row['text'] not in p['text'] or row['week'] not in row['text']:
                    raise ValueError('Schedule row missing from source')
                loc=f"p{b['page']}, table, {row['week']}"
                points=[(b['page'],'table')]
            records[p['id']]={'loc':loc,'points':points,'path':str(pdf.relative_to(ROOT))}
            for part in p['disclosure'].get('context',[]):
                block=j['sections'][part['si']]['blocks'][part['bi']]
                text=block['ocr']['text'] if part['origin']=='ocr' else block['text']
                # The excerpt is in the same UTF-16 coordinate system as the JS extractor.
                start=len(text.encode('utf-16-le')[:2*part['start']].decode('utf-16-le'))
                if not text.startswith(part['text'],start):
                    raise ValueError('Citation context differs from source')
                segment={**part,'start':start,'end':start+len(part['text'])}
                positions=locate_pdf(block,segment) if block.get('page') else word.get((part['si'],part['bi']),[])
                records[p['id']].setdefault('context',[]).append(display(positions))
            if not points:
                print('Check',d['course'],p['loc'],p['text'][:60])
            link=quote(relpath(pdf,report.parent))
            fragment=f'#page={points[0][0]}' if points else ''
            preview=edit.get('text',p.get('scheduleRow',{}).get('text',p.get('normalizedText',p['text'])))
            index.append(f'- [**{loc}**]({link}{fragment})  '+ ' '.join(preview.split())[:90])
        index.append('')
    return data,records,index


def publish(report):
    with sqlite3.connect(ROOT/'data/corpus.sqlite3') as db:
        reviews={key:(decision,json.loads(edit or '{}')) for key,decision,edit in
                 db.execute('SELECT id, decision, correction FROM policy_reviews')}
        data,records,index=build(report,reviews)
        db.execute("""CREATE TABLE IF NOT EXISTS policy_locations(
            run TEXT, id TEXT, location TEXT, details TEXT, version INTEGER, PRIMARY KEY(run,id))""")
        for key,record in records.items():
            db.execute('INSERT OR REPLACE INTO policy_locations VALUES(?,?,?,?,?)',
                       (data['run'],key,record['loc'],json.dumps(record),VERSION))
        actual=dict(db.execute('SELECT id,location FROM policy_locations WHERE run=?',(data['run'],)))
        if actual!={key:r['loc'] for key,r in records.items()}:
            raise ValueError('Location read-back mismatch')
    for suffix,body in [('.md','\n'.join(index)),('.json',json.dumps(records,indent=2))]:
        path=report.with_suffix('.locations'+suffix)
        tmp=path.with_suffix(suffix+'.tmp')
        tmp.write_text(body)
        if tmp.read_text()!=body:
            raise ValueError('Locator index read-back failed')
        tmp.replace(path)
    print('Locations',len(records),'missing',sum(not r['points'] for r in records.values()),file=sys.stderr)


if __name__=='__main__':
    publish(Path(sys.argv[1]))
