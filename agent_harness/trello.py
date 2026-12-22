"""Trello tracker adapter: the few actions the harness needs, done the Trello way."""
import json
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.trello.com/1"


class TrelloError(RuntimeError):
    pass


class Trello:
    def __init__(self, key, token, board, lists, opener=None):
        self.auth = f'OAuth oauth_consumer_key="{key}", oauth_token="{token}"'
        self.board = board          # board id or the short id from its URL
        self.names = lists          # state -> list name, e.g. {"to_plan": "To plan"}
        self.opener = opener or urllib.request.urlopen
        self._list_ids = None

    def _call(self, method, path, **params):
        # The key and token go in a header, never in the URL, so they stay out of logs.
        url = API + path
        data = None
        if method == "GET":
            if params:
                url += "?" + urllib.parse.urlencode(params)
        else:
            data = urllib.parse.urlencode(params).encode()
        req = urllib.request.Request(url, data=data, method=method, headers={"Authorization": self.auth})
        try:
            with self.opener(req, timeout=30) as resp:
                body = resp.read()
        except urllib.error.HTTPError as e:
            raise TrelloError(f"{method} {path}: HTTP {e.code} {e.read()[:200]!r}") from None
        return json.loads(body) if body else None

    # board setup ------------------------------------------------------------
    def list_ids(self):
        if self._list_ids is None:
            lists = self._call("GET", f"/boards/{self.board}/lists", fields="name")
            self._list_ids = {l["name"]: l["id"] for l in lists}
        return self._list_ids

    def ensure_lists(self):
        """Create the lists the harness uses that the board does not have yet. Returns the names created."""
        have = self.list_ids()
        board_id = self._call("GET", f"/boards/{self.board}", fields="id")["id"]
        created = []
        for name in self.names.values():
            if name not in have:
                have[name] = self._call("POST", "/lists", name=name, idBoard=board_id, pos="bottom")["id"]
                created.append(name)
        return created

    def _list_id(self, state):
        name = self.names[state]
        try:
            return self.list_ids()[name]
        except KeyError:
            raise TrelloError(f'the board has no list "{name}": run `agent-harness setup-board`') from None

    # the actions the harness uses --------------------------------------------
    def tasks_in(self, state):
        cards = self._call("GET", f"/lists/{self._list_id(state)}/cards", fields="name,desc,shortUrl")
        return [{"id": c["id"], "title": c["name"], "description": c["desc"], "url": c["shortUrl"]} for c in cards]

    def set_state(self, task_id, state):
        self._call("PUT", f"/cards/{task_id}", idList=self._list_id(state), pos="top")

    def comment(self, task_id, text):
        self._call("POST", f"/cards/{task_id}/actions/comments", text=text[:16000])

    def add_checklist(self, task_id, name, items):
        checklist = self._call("POST", f"/cards/{task_id}/checklists", name=name)
        for item in items:
            self._call("POST", f"/checklists/{checklist['id']}/checkItems", name=item[:1000])
