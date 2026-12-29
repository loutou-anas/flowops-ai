import unittest
from compare_evaluations import compare

def report(wins=1):
    return {"fixture_sha256":"a"*64,"provider":{"provider":"ollama","mode":"local_llm","model":"fixture-model"},
            "summary":{"total":2,"intent":wins,"priority":wins,"tool":wins,"status":wins,"all":wins,"review_required":2,
                       "errors":0,"blocked":0,"mean_ms":1.2,"median_ms":1.2},
            "cases":[{"id":"a","match":wins>=1},{"id":"b","match":wins>=2}]}

class ComparisonTests(unittest.TestCase):
    def test_exact_fixtures(self):
        result=compare(report(1),report(2))
        self.assertEqual(result["metrics"]["all"]["difference_pp"],50.0)
        self.assertEqual(result["total"],2)
    def test_changed_hash_rejected(self):
        changed=report()
        changed["fixture_sha256"]="b"*64
        with self.assertRaises(ValueError): compare(report(),changed)
    def test_changed_ids_rejected(self):
        changed=report()
        changed["cases"][0]["id"]="c"
        with self.assertRaises(ValueError): compare(report(),changed)
    def test_invalid_counts_rejected(self):
        changed=report()
        changed["summary"]["all"]=2
        with self.assertRaises(ValueError): compare(report(),changed)

if __name__=="__main__": unittest.main()
