"""python3 -m unittest   (no network, no claude: both are faked)"""
import io
import json
import unittest
import urllib.parse

from agent_harness.runner import plan_card
from agent_harness.trello import Trello, TrelloError

LISTS = {"to_plan": "To plan", "planning": "Planning", "needs_you": "Needs you"}


class FakeTrelloAPI:
    """Answers like Trello and records every request."""

    def __init__(self, lists):
        self.lists = dict(lists)  # name -> id
        self.requests = []

    def __call__(self, req, timeout):
        url = urllib.parse.urlparse(req.full_url)
        params = dict(urllib.parse.parse_qsl(url.query or (req.data or b"").decode()))
        self.requests.append((req.get_method(), url.path.removeprefix("/1"), params, req.headers))
        path, method = url.path.removeprefix("/1"), req.get_method()
        if method == "GET" and path.endswith("/lists"):
            body = [{"id": i, "name": n} for n, i in self.lists.items()]
        elif method == "GET" and path.startswith("/boards/"):
            body = {"id": "board-id"}
        elif method == "POST" and path == "/lists":
            self.lists[params["name"]] = "new-" + params["name"]
            body = {"id": self.lists[params["name"]]}
        elif path.endswith("/cards"):
            body = [{"id": "c1", "name": "Add a map", "desc": "on the contact page", "shortUrl": "u"}]
        elif path.endswith("/checklists"):
            body = {"id": "cl1"}
        else:
            body = {}
        return io.BytesIO(json.dumps(body).encode())


class TrelloTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeTrelloAPI({"To plan": "L1", "Planning": "L2"})
        self.trello = Trello("KEY", "TOKEN", "b", LISTS, opener=self.api)

    def test_credentials_stay_out_of_urls(self):
        self.trello.tasks_in("to_plan")
        method, path, params, headers = self.api.requests[-1]
        self.assertEqual(path, "/lists/L1/cards")
        self.assertNotIn("TOKEN", json.dumps(params))
        self.assertIn('oauth_token="TOKEN"', headers["Authorization"])

    def test_ensure_lists_creates_only_missing(self):
        self.assertEqual(self.trello.ensure_lists(), ["Needs you"])
        self.assertEqual(self.trello.ensure_lists(), [])

    def test_unknown_list_explains_fix(self):
        with self.assertRaisesRegex(TrelloError, "setup-board"):
            self.trello.set_state("c1", "needs_you")


class FakeTracker:
    def __init__(self):
        self.log = []

    def set_state(self, card, state):
        self.log.append(("state", state))

    def comment(self, card, text):
        self.log.append(("comment", text))

    def add_checklist(self, card, name, items):
        self.log.append(("checklist", items))


CARD = {"id": "c1", "title": "Add a map", "description": "", "url": "u"}
PLAN = {"summary": "Add a map.", "size": "small", "plan": ["Add plugin"], "questions": ["Which address?"],
        "done_checks": [{"claim": "verify.py shows 0 failed", "checked_by": "command"}]}


class PlanCardTests(unittest.TestCase):
    def test_success_claims_then_hands_over(self):
        t = FakeTracker()
        self.assertTrue(plan_card(t, CARD, ".", claude=lambda *a: (PLAN, 0.4)))
        self.assertEqual(t.log[0], ("state", "planning"))
        self.assertEqual(t.log[1], ("checklist", ["[command] verify.py shows 0 failed"]))
        self.assertIn("Which address?", t.log[2][1])
        self.assertEqual(t.log[-1], ("state", "needs_you"))

    def test_failure_is_reported_on_the_card(self):
        def broken(*a):
            raise RuntimeError("budget exceeded")
        t = FakeTracker()
        self.assertFalse(plan_card(t, CARD, ".", claude=broken))
        self.assertIn("budget exceeded", t.log[1][1])
        self.assertEqual(t.log[-1], ("state", "needs_you"))


if __name__ == "__main__":
    unittest.main()
