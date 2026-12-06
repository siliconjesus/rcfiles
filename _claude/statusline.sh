#!/usr/bin/env bash
# Claude Code status line: model, current dir, context-window usage, plan usage.
input=$(cat)

# Cache plan limits for the Stream Deck token monitor (StreamController plugin).
rl=$(jq -c '.rate_limits // empty' <<<"$input" 2>/dev/null)
if [[ -n "$rl" && "$rl" != "null" ]]; then
  printf '%s\n' "$rl" > ~/.claude/rate_limits.json.tmp && mv -f ~/.claude/rate_limits.json.tmp ~/.claude/rate_limits.json
fi

model=$(jq -r '.model.display_name // "Claude"' <<<"$input")
dir=$(jq -r '.workspace.current_dir // .cwd // ""' <<<"$input")
dir=${dir/#$HOME/\~}

DIM='\033[2m'; RST='\033[0m'; SEP=" ${DIM}│${RST} "

color() {  # pick color for an integer percentage
  if   (( $1 >= 80 )); then printf '\033[31m'
  elif (( $1 >= 50 )); then printf '\033[33m'
  else                      printf '\033[32m'; fi
}
fmt() { awk -v n="$1" 'BEGIN{ if (n>=1000000) printf "%.1fM", n/1e6; else if (n>=1000) printf "%.1fk", n/1e3; else printf "%d", n }'; }
until_reset() {  # epoch seconds -> "2h13m" / "3d4h"
  local s=$(( $1 - $(date +%s) )); (( s < 0 )) && s=0
  if (( s >= 86400 )); then printf '%dd%dh' $((s/86400)) $((s%86400/3600))
  elif (( s >= 3600 )); then printf '%dh%02dm' $((s/3600)) $((s%3600/60))
  else printf '%dm' $((s/60)); fi
}

# --- Context window ---------------------------------------------------------
size=$(jq -r '.context_window.context_window_size // empty' <<<"$input")
used=$(jq -r '.context_window.current_usage // empty
  | (.input_tokens // 0) + (.cache_creation_input_tokens // 0) + (.cache_read_input_tokens // 0)' <<<"$input" 2>/dev/null)
if [[ -z "$used" ]]; then   # fallback: last main-thread usage in the transcript
  transcript=$(jq -r '.transcript_path // empty' <<<"$input")
  [[ -f "$transcript" ]] && used=$(tac "$transcript" | jq -r 'select(.message.usage? and (.isSidechain|not)) | .message.usage
      | (.input_tokens // 0) + (.cache_creation_input_tokens // 0) + (.cache_read_input_tokens // 0)' 2>/dev/null | head -n1)
fi
size=${size:-200000}; used=${used:-0}
pct=$(( used * 100 / size ))
out="${model}${SEP}${dir}${SEP}$(color $pct)ctx $(fmt "$used")/$(fmt "$size") (${pct}%)${RST}"

# --- Plan usage (Pro/Max subscribers; absent until first response) ---------
for win in five_hour:5h seven_day:7d; do
  key=${win%%:*}; label=${win##*:}
  p=$(jq -r ".rate_limits.${key}.used_percentage // empty" <<<"$input")
  [[ -z "$p" ]] && continue
  r=$(jq -r ".rate_limits.${key}.resets_at // empty" <<<"$input")
  pi=$(printf '%.0f' "$p")
  seg="$(color "$pi")${label} ${pi}%${RST}"
  [[ -n "$r" ]] && seg+="${DIM} ↻$(until_reset "$r")${RST}"
  out+="${SEP}${seg}"
done

printf '%b' "$out"
