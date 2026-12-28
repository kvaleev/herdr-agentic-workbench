# Agent profiles

This mod shows which login ("profile") each Claude Code and Codex session uses. It also has a
script that starts an agent with a chosen profile.

## What you see

The mod is a 0px block and shows nothing itself. The agents list and the status bar of the Plex
layout and the cards of the agent board show a badge with the profile name, for example `work`.
The badge is small text in the `dim` color, without a background.
A tooltip on the badge shows the start command, the login type and the organization. If the mod
cannot find the profile, the badge shows `?` and the tooltip shows the reason.

## How it behaves

- A profile is a tool, a name, a configuration folder, a type (`subscription`, `air` or `api`)
  and an optional color for the badge text, for example `"color": "#c98a3c"`. The file `~/.config/agent-profiles/profiles.json` lists the profiles. It contains
  no keys.
- The start command of a profile is `<tool>-<name>`, for example `claude-work`. The command
  removes the login variables of Anthropic and OpenAI from the environment, sets
  `CLAUDE_CONFIG_DIR` or `CODEX_HOME`, and starts the agent.
- The programs that such a session starts do not receive the removed keys.
- `claude-air` starts Claude Code with `air agents run claude-code`.
- `claude-api` reads its key from the macOS Keychain.
- Plain `claude` and `codex` do not change.
- The badge comes from the environment of the running agent. The script compares the folder with
  the profiles. The badge shows `?` if the environment selects another login.
- Each profile has its own login and its own conversation history.

## Setup

```sh
cd ~/.config/herdr-app/mods/agent-profiles
python3 agent_profile.py init                # write the profiles file
python3 agent_profile.py setup claude-work   # make the folder; prints the login step
python3 agent_profile.py install             # write the start commands to ~/.local/bin
python3 agent_profile.py list
```

`setup` links `settings.json`, `CLAUDE.md`, `skills`, `plugins`, `agents` and `commands` to
`~/.claude`, so that the Claude Code profiles share them. It copies the MCP server list once. For
Codex, it copies `config.toml` once, without the Air provider. The copied files can contain
secrets of MCP servers. Only the user can read them.

## Another profile for an existing conversation

A running agent cannot change its profile. The person quits Claude Code, which prints the session
ID, and starts the other profile in the same tab and folder:

```sh
claude-work --from <session-id>
```

- `--from` must be the first argument. Other arguments can follow it.
- The script looks for the conversation in the folders of all Claude Code profiles. Then it
  starts Claude Code with `--resume <file> --fork-session`.
- Claude Code copies the conversation to the new profile with a new session ID. The old
  conversation does not change.
- The flags of the old session do not apply to the new one.

`--from` does not work with Codex, because `codex resume` does not find conversations of another
`CODEX_HOME`.

## Built from

- `mods/agent-profiles/agent_profile.py` (Python 3, standard library only) contains the start
  commands and `detect`. The mods `agent-board`, `agent-snapshots` and `session-names` import it,
  if it is installed, to find the configuration folder of each agent.
- `mods/agent-profiles/main.js` runs `detect` when a program changes and every 30 seconds. It
  writes `{address: {name, color, tip}}` to the shared value `agent-profiles.badges`.
- The layout block is:
  `{"id": "agent-profiles", "type": "block", "size": {"px": 0}, "resizable": false,
  "content": {"mod": "agent-profiles"}}`.

## Watch out

- Air gives its token to Claude Code on the command line. The scripts remove this argument before
  a snapshot uses the command line.
- `air` stays in front of the agent that it starts. The script finds the agent among the child
  processes of `air`. Herdr itself can show the program as `air`.
- If a session started with an API key and the person rejected that key later, the badge shows
  the subscription, because the script reads the current choice.
- The mod does not show a badge for agents on other machines.
- The author tested the mod only on macOS.

## Done when

- `herdr-app check mods/agent-profiles` passes.
- `python3 mods/agent-profiles/agent_profile.py detect` prints a profile for each live agent.
