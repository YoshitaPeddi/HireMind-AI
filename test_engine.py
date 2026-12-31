import os
import unittest
from unittest.mock import patch
import engine

class ReviewTests(unittest.TestCase):
    def test_wrong_topic(self):
        session=dict(track='Python',items=[dict(index=3,q='What is a constructor in Python?')],step=0,ai=True)
        score,note,follow=engine.review(session,'A dictionary maps unique keys to values. For example I look up a phone number by name.')
        self.assertEqual(score,0)
        self.assertIn('constructor',follow)

    def test_sql(self):
        for sql in ('delete from candidates','select randomblob(100)','attach database database1 as db'):
            self.assertEqual(engine.run_sql(sql,0)[0],0)
        self.assertEqual(engine.run_sql('select max(score) from candidates',1)[0],100)

    def test_context(self):
        self.assertEqual(engine.plan('Python','dictionary','')[0]['index'],1)

    @patch('local_ai.generate')
    def test_ai(self,post):
        post.return_value='{"score":80,"feedback":"Good.","followup":"Why?"}'
        session=dict(track='Python',items=engine.plan('Python','',''),step=0,context=['',''],ai=True)
        self.assertEqual(engine.review(session,'Lists are mutable.'),(80,'Good.',''))
        self.assertEqual(engine.review(session,'idk')[0],0)
        self.assertEqual(engine.review(session,'The sky is blue.')[0],0)

if __name__=='__main__':
    unittest.main()
