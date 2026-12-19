import unittest
from inference import calculate_scores
class TestCF(unittest.TestCase):
    def test_combine(self):
        self.assertAlmostEqual(calculate_scores([({'id':1},1),({'id':2},.5)],[{'gid':1,'id':1,'cf_pakar':.6},{'gid':2,'id':1,'cf_pakar':.6}])[1],.72)
    def test_no_match(self):
        self.assertEqual(calculate_scores([({'id':1},1)],[]),{})
    def test_zero(self):
        self.assertEqual(calculate_scores([({'id':1},1)],[{'gid':1,'id':1,'cf_pakar':0}]),{})
if __name__=='__main__': unittest.main()
