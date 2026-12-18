import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'bin'))
from policy_locations import display, locate_pdf, pdf_map, reviewed_points


class Locations(unittest.TestCase):
    def test_page_local(self):
        text = 'Attendance\nMandatory.\n\nGrade    %   Points\nA  92%   370\n\nGenerative AI Usage\nYou may use\nAI for planning.\n\nDisclose it.'
        self.assertEqual([n for _,_,n,line in pdf_map(text) if line], [None,1,None,None,None,2,2,3])
        self.assertEqual(display(locate_pdf({'page':5,'text':text},dict(start=text.index('You'),end=len(text),origin='native'))),'p5, para2 – p5, para3')
        self.assertEqual(display(locate_pdf({'page':6,'ocr':{'text':'AI is forbidden.'}},dict(start=0,end=16,origin='ocr'))),'p6, para1')

    def test_cross_page_and_headings(self):
        self.assertEqual(display([(14,7),(15,1)]),'p14, para7 – p15, para1')
        self.assertEqual(display([(4,None)]),'p4, heading')
        self.assertEqual([n for _,_,n,t in pdf_map('Academic Dishonesty\n\nFirst line\ncontinued.\n\n• One\n• Two') if t],[None,1,1,2,3])

    def test_academic_dishonesty_policy_heading(self):
        rows=pdf_map('ACADEMIC DISHONESTY POLICY\nFirst paragraph.\n\nSecond paragraph.')
        self.assertEqual([n for _,_,n,t in rows if t],[None,1,2])

    def test_reviewed_ranges(self):
        blocks={5:{'text':'First line\nLast words before\uf0ae'},6:{'text':'a page break.'}}
        edit={'sourceLines':[[5,2,2],[6,1,1]],'text':'Last words before a page break.'}
        self.assertEqual(display(reviewed_points(blocks,edit)),'p5, para1 – p6, para1')
        with self.assertRaises(ValueError):
            reviewed_points(blocks,{**edit,'text':'Missing words.'})
