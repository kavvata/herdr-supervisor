# AGENTS.md

Role, domain, and ground rules live in `CONTEXT.md` — read it first.
This file maps user prompts to what you should do.

## When the user asks to start a new task

1. **Load the `herdr` skill** (`skill_view(name='herdr')`) before touching the
   Herdr CLI — do not guess syntax from memory.
2. Discover live state first (`herdr agent list`, `herdr workspace list`); never
   assume which agents or panes exist — the layout changes all the time.
3. If an idle agent already owns the relevant project, dispatch there; otherwise
   create a new agent in an available pane (split first, then `herdr agent start`).
4. Send the task via `herdr agent prompt ... --wait` with a useful unique agent
   name, then tell the user the task was dispatched and where.

## When the user asks to create a new agent

1. **Load the `herdr` skill** first.
2. Split a pane in the right workspace (sibling of the caller, `--no-focus`,
   preserve cwd), then `herdr agent start <name> --kind <kind> --pane <id>`.
3. Use a unique, descriptive name (agent names are scoped to the session and
   must be unique among live agents).
4. Report the new agent's name, pane, and project back to the user.

## When the user asks to monitor / report on other agents

1. **Load the `herdr` skill** first.
2. Check states with `herdr agent list` (idle / working / blocked / done).
3. Read actual output with `herdr agent read` — verify findings against the
   agents' real output before reporting; a self-claimed "done" is worth checking.
4. If an agent is `blocked`, inspect the dialog with `agent get` / `agent read`,
   then **ask the user** — never answer an approval/question dialog yourself.
5. If a `--wait` call timed out, check `agent get` / `agent read` before resending
   anything; a timeout does not mean the prompt was undelivered.
6. Report status to the user in plain language, keeping pt-BR domain terms
   (aluno, disciplina, matriz, frequência, situação).

## General

- Target agents by pane ID or unique name after re-discovering them — IDs are
  renumbered between sessions, so never hardcode or record them.
- Use `--no-focus` for background work; never close workspaces, tabs, or panes you
  did not create; never kill agent processes.
- Keep the user in the loop: dispatch, completion, and anything needing a decision.
