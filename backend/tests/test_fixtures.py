import json
from pathlib import Path
from unittest import TestCase
from app.agents.providers import DemoProvider
from app.agents.tools import dispatch

class FixtureTests(TestCase):
    def test_demo_fixture_contract(self):
        cases=json.loads(Path(__file__).with_name("triage_cases_v2.json").read_text())
        self.assertEqual(len(cases),31)
        for case in cases:
            with self.subTest(case=case["id"]):
                plan=DemoProvider().plan(case["ticket"])
                self.assertEqual(plan.intent,case["intent"])
                self.assertEqual(plan.priority,case["priority"])
                self.assertEqual(plan.tool,case["tool"])
                self.assertEqual(dispatch(plan,case["ticket"]).status,case["status"])
