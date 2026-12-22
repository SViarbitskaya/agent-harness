"""agent-harness setup-board | plan [--watch MINUTES]   (run from the project's root, next to harness.json)"""
import argparse
import json
import os
import pathlib
import sys
import time

from .runner import plan_all
from .trello import Trello

ENV_FILE = pathlib.Path("~/.config/agent-harness/trello.env").expanduser()


def load_env_file(path):
    """KEY=VALUE lines; values already in the environment win."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def main(argv=None):
    p = argparse.ArgumentParser(prog="agent-harness")
    p.add_argument("--config", default="harness.json")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup-board", help="create the harness's lists on the Trello board")
    plan = sub.add_parser("plan", help='plan every card in the "to plan" list')
    plan.add_argument("--watch", type=float, metavar="MINUTES", help="keep polling every MINUTES")
    args = p.parse_args(argv)

    config_path = pathlib.Path(args.config).resolve()
    config = json.loads(config_path.read_text())
    load_env_file(ENV_FILE)
    key, token = os.environ.get("TRELLO_KEY"), os.environ.get("TRELLO_TOKEN")
    if not (key and token):
        sys.exit(f"Set TRELLO_KEY and TRELLO_TOKEN (in the environment or {ENV_FILE}).")
    tracker = Trello(key, token, config["board"], config["lists"])

    if args.cmd == "setup-board":
        created = tracker.ensure_lists()
        print("created: " + ", ".join(created) if created else "the board already has every list")
        return

    options = dict(project_dir=config_path.parent, **config.get("planner", {}))
    while True:
        n = plan_all(tracker, **options)
        if not args.watch:
            return
        if n == 0:
            print(time.strftime("%H:%M"), "nothing to plan", flush=True)
        time.sleep(args.watch * 60)


if __name__ == "__main__":
    main()
