# agent-harness

A harness that lets a coding agent work on any project, one task card at a time.
The harness is generic; each project only adds a small **adapter**: a `harness.json`, a `CLAUDE.md`
and one command that proves the project works.

**Stage 1 (now): planning.** Cards you put in **To plan** on a Trello board get a plan from a
read-only [Claude Code](https://claude.com/claude-code) agent: a checklist of **done checks**
(how we will prove the work is finished, and who checks each one: test, command, human or client),
the steps, and open questions. The card then moves to **Needs you**. Nothing is coded: you read,
edit, and decide. Later stages will build the approved cards and open pull requests.

## Install

Needs Python 3.10+ and Claude Code (`claude`) signed in.

```
pipx install git+https://github.com/SViarbitskaya/agent-harness
```

## Set up a project

1. Copy [`harness.example.json`](harness.example.json) to the project's root as `harness.json`,
   and put your Trello board's id in `board` (from its URL: `trello.com/b/<id>/...`).
2. Get a Trello API key: https://trello.com/apps/admin → new Power-Up → **API Key** tab → generate.
   On the same page, generate a **token** while signed in as the account the agent should act as
   (a separate bot account is best; invite it only to the boards it works on).
3. Store both outside any repository, in `~/.config/agent-harness/trello.env`, then `chmod 600` it:

   ```
   TRELLO_KEY=...
   TRELLO_TOKEN=...
   ```

4. From the project's root: `agent-harness setup-board` (creates the lists the harness uses).

The project's own `CLAUDE.md` tells the agent what the project is and how to verify it.

## Use

From the project's root:

```
agent-harness plan              # plan every card in "To plan", once
agent-harness plan --watch 10   # keep checking every 10 minutes
```

`planner` in `harness.json` sets the model and the spending cap per card.
If a card stays in **Planning**, the run was interrupted: move it back to **To plan**.

The planner can only read files and git history (`--permission-mode dontAsk` with a read-only
tool list). The Trello key and token are sent in a header, never in request URLs.

## Develop

```
python3 -m unittest   # Trello and Claude are faked: no network, no cost
```
