#!/bin/sh
# The status line command of Claude Code. Claude Code starts it after each reply and sends it
# the state of the session, with the usage limits. It saves this text for agent_profile.py and
# prints nothing. It is plain sh because it runs often.
umask 077
input=$(cat)
id=${input#*\"session_id\":\"}
id=${id%%\"*}
case $id in "" | *[!0-9a-fA-F-]*) exit 0 ;; esac
dir=${AGENT_PROFILES_STATE:-$HOME/.local/state/agent-profiles}/sessions
[ -d "$dir" ] || mkdir -p "$dir" || exit 0
# A rename replaces the file in one step, so a reader never sees half of it.
printf '%s\n' "$input" >"$dir/$id.$$" && mv -f "$dir/$id.$$" "$dir/$id.json"
