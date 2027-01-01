# Agent profiles

This mod shows which login ("profile") each Claude Code and Codex session uses. It also has a
script that starts an agent with a chosen profile.

## What you see

The mod is a 0px block and shows nothing itself. The agents list and the status bar of the Plex
layout and the cards of the agent board show a badge with the profile name, for example `work`.
The badge is small text in the `dim` color, without a background.
A tooltip on the badge shows the start command, the login type and the organization. If the mod
cannot find the profile, the badge shows `?` and the tooltip shows the reason.

The status bar of the Plex layout shows the login of the focused tab and its usage limits before the
computer name, for example `personal · 5h 42% · week 18%`. The setup of this is in the section "Usage limits".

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
- Claude Code records in the conversation file which kinds of login the conversation used: a
  subscription login, an API key, or a token for a custom address. If the session sent a request
  since it started, the badge comes from this list. The script drops the logins that the process
  cannot use, for example an API key if its environment has no key. If one kind remains, the badge
  shows it. An API key shows the `api` profile and a token for a custom address shows the `air`
  profile, also if the session uses the folder of another profile.
- Before the first request, a session that has the usage limits of a subscription shows the
  subscription profile of its folder.
- Otherwise, before the first request and for Codex, the badge comes from the environment of the running
  agent. The script compares the folder with the profiles.
- If the login is not certain, the badge shows the last used login of the conversation, and the
  tooltip says that it is not certain. Without a recorded login, it shows the profile of the folder.
- The badge shows `?` only if no profile fits.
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

## Add a profile

These steps are for the person who uses the mod. The example adds a second Claude Code login with
the name `client`. If the profile is already in `python3 agent_profile.py list`, start with step 3.

1. Open `~/.config/agent-profiles/profiles.json` and add an entry to the list `profiles`. Put a
   comma between the entries.

   ```json
   { "tool": "claude", "name": "client", "dir": "~/.claude-client", "type": "subscription" }
   ```

   - `tool` is `claude` or `codex`.
   - `name` can contain letters, digits, `-` and `_`. The start command is `<tool>-<name>`.
   - `dir` is a folder that no other profile uses.
   - `type` is `subscription`, `api` or `air`.
   - `color` is optional, for example `"color": "#c98a3c"`.

2. Write the start command:

   ```sh
   cd ~/.config/herdr-app/mods/agent-profiles
   python3 agent_profile.py install
   ```

3. Make the folder of the profile, in the same folder as step 2:

   ```sh
   python3 agent_profile.py setup claude-client
   ```

4. Log in. This step depends on the tool and the type:

   | Profile | Login |
   |---|---|
   | Claude Code, `subscription` | Start `claude-client` and log in when Claude Code asks. |
   | Claude Code, `api` | Run the `security` command that `setup` prints. It asks for the key and saves it in the macOS Keychain. |
   | Claude Code, `air` | Run `air login` once. |
   | Codex, `subscription` | Run `codex-client login`. |
   | Codex, `api` | Run `codex-client login --with-api-key`. |

5. Start the agent with `claude-client` in any tab. If an open zsh terminal does not find or suggest
   the new command, run `rehash` there. The folder `~/.local/bin` must be on the `PATH`.

The first list from `init` has `codex-air` with the folder `~/.codex`. If Codex does not use Air in
that folder, change the `type` of this entry to `subscription`.

To remove a profile, delete its entry and its file in `~/.local/bin`. The folder of the profile
stays, with its login and its conversations.

## Usage limits

| Login | The status bar shows | Source |
|---|---|---|
| Claude Code, `subscription` | Used part of the 5-hour and the weekly limit | The status line data of Claude Code |
| Codex, `subscription` | Used part of each limit | `account/rateLimits/read` of `codex app-server` |
| `air` | Used and total credits of the period | `air limit --json` |
| Claude Code, `api` | Estimated cost of the session | The status line data of Claude Code |

A number is yellow from 80% and red from 95%. The tooltip shows when each limit resets, the time of
the numbers, and the limits of the other logins. If the badge is `?`, the bar shows no limits.

Air and Codex need no setup. Claude Code gives its numbers only to a status line command. To get
them, the person adds this to `~/.claude/settings.json`:

```json
"statusLine": {
  "type": "command",
  "command": "sh ~/.config/herdr-app/mods/agent-profiles/save-limits.sh"
}
```

- The other Claude Code profiles link to this file, so one entry is enough.
- The command saves the data and prints nothing. Claude Code still keeps one empty row for it under
  the input field.
- If there is already a status line script, it can send its input to `save-limits.sh` too.
- Claude Code starts the command after each reply. It takes about 6 ms of processor time. It sends
  no request and uses no tokens.
- The numbers of a Claude Code login change only when a session on this computer gets a reply.
- The mod asks Air and Codex every 5 minutes. It hides an answer that is older than one hour.
- The files are in `~/.local/state/agent-profiles`. Only the user can read them. The data of Claude
  Code contains the folder and the name of the session. The mod deletes a file after 8 days
  without a change.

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
- If the conversation also used another login, the script shows a warning and waits for Enter.
  Claude can refuse to continue a conversation in another organization: "403 This conversation
  can't be continued in this organization". Some conversations continue and some do not. The
  author does not know the exact rule.

`--from` does not work with Codex, because `codex resume` does not find conversations of another
`CODEX_HOME`.

## Built from

- `mods/agent-profiles/agent_profile.py` (Python 3, standard library only) contains the start
  commands and `detect`. The mods `agent-board`, `agent-snapshots` and `session-names` import it,
  if it is installed, to find the configuration folder of each agent.
- `mods/agent-profiles/main.js` runs `detect` when a program changes and every 30 seconds. It
  writes `{address: {name, color, tip}}` to the shared value `agent-profiles.badges`.
- `mods/agent-profiles/agent_limits.py` reads and asks for the usage limits. `main.js` writes
  `{address: {parts: [{label, value, level}], tip}}` to the shared value `agent-profiles.limits`.
- The layout block is:
  `{"id": "agent-profiles", "type": "block", "size": {"px": 0}, "resizable": false,
  "content": {"mod": "agent-profiles"}}`.

## Watch out

- Air gives its token to Claude Code on the command line. The scripts remove this argument before
  a snapshot uses the command line.
- `air` stays in front of the agent that it starts. The script finds the agent among the child
  processes of `air`. Herdr itself can show the program as `air`.
- If the person rejects an API key, a session that started earlier can still use it. Until the first
  request of such a session, the badge shows the last used login, which can be wrong. The limits
  next to it then belong to the wrong login too.
- Claude Code lists the logins in the order of their first use. If a conversation used more than one
  login, the last one in the list is probably the latest one, but not always.
- The list of logins in the conversation file has no documentation. A new Claude Code
  version can change it. Then the badge comes from the environment only.
- A token for a custom address can also belong to another service than Air.
- The mod does not show a badge for agents on other machines.
- The author tested the Codex limits only with a made-up answer, without a Codex subscription.
- The author tested the mod only on macOS.

## Done when

- `herdr-app check mods/agent-profiles` passes.
- `python3 mods/agent-profiles/agent_profile.py detect` prints a profile for each live agent.
