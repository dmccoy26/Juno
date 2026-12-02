#!/usr/bin/env bash
# check-source-only.sh — blocks non-source files, oversized files, and likely secrets.
#   Pre-commit mode (default): checks STAGED files and STAGED content.
#   CI / audit mode (--all):   checks every TRACKED file in the working tree.
# Fails closed: if files can't be listed or read, the check fails.
# Exceptions: reviewed path globs in .source-allowlist (one per line, # for comments).
#   A plain glob exempts a path from the artifact and size checks (content is still scanned).
#   A "secret:" prefixed glob exempts a path from token-pattern checks (e.g. fake test tokens).
#   Private keys can never be allowlisted.
# Placeholder files (.env.example, .env.sample, .env.template) are allowed but still scanned,
#   and every KEY= line in them must be empty (explain the value in a comment line above it).
# Findings never print secret values: only path, line number, and category.
# Bypass locally with: git commit --no-verify   (CI still runs this check.)

set -u
MODE="staged"
[ "${1:-}" = "--all" ] && MODE="all"
MAX_BYTES=5242880   # 5 MB

ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "ERROR: not a git repository."; exit 2; }
SCOPE="$(git rev-parse --show-prefix)"
# Resolve scope from the checker location, including hook invocations at the Git root.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
case "$SCRIPT_DIR/" in "$ROOT/"*) SCOPE="${SCRIPT_DIR#"$ROOT"}"; SCOPE="${SCOPE#/}";; esac
cd "$ROOT" || { echo "ERROR: cannot enter repository root."; exit 2; }

# Temp files stay inside the repo, under the ignored tmp/ folder.
mkdir -p "$SCRIPT_DIR/tmp" 2>/dev/null || { echo "ERROR: cannot create tmp/ in the repository."; exit 2; }
WORK="$(mktemp -d "$SCRIPT_DIR/tmp/source-check.XXXXXX" 2>/dev/null)" || { echo "ERROR: cannot create temp folder under tmp/."; exit 2; }
trap 'rm -rf "$WORK"' EXIT

# Path rules. Directory rules match ANY path component, so Foo.app/Contents/... is caught.
BLOCKED_DIRS='(^|/)(node_modules|DerivedData|\.build|build|dist|Pods|\.venv|venv|xcuserdata|__pycache__)(/|$)'
BLOCKED_BUNDLES='(^|/)[^/]+\.(app|xcarchive|dSYM)(/|$)'
BLOCKED_EXTS='\.(dmg|pkg|mpkg|ipa|exe|msi|apk|zip|tar|gz|tgz|7z|rar|p12|pfx|pem|key|mobileprovision|keystore|jks|sqlite|sqlite-wal|sqlite-shm|db|db-wal|db-shm|log)$'
BLOCKED_NAMES='(^|/)(\.env(\..+)?|\.DS_Store|id_rsa|id_ed25519|id_ecdsa)$'
PLACEHOLDER_NAMES='(^|/)\.env\.(example|sample|template)$'
NONEMPTY_ASSIGN='^[[:space:]]*(export[[:space:]]+)?[A-Za-z_][A-Za-z0-9_]*[[:space:]]*=[[:space:]]*[^[:space:]#]'

# Content rules (extended regex). "Category|pattern"
PRIVATE_KEY='-----BEGIN ([A-Z]+ )?PRIVATE KEY-----'
TOKEN_RULES=(
  'Anthropic/OpenAI-style key|sk-(ant-)?[A-Za-z0-9_-]{20,}'
  'AWS access key|AKIA[0-9A-Z]{16}'
  'GitHub token|gh[pousr]_[A-Za-z0-9]{30,}'
  'GitHub fine-grained token|github_pat_[A-Za-z0-9_]{22,}'
  'Slack token|xox[abposr]-[A-Za-z0-9-]{10,}'
  'Bearer token|[Bb]earer [A-Za-z0-9._~+/=-]{20,}'
  'Hard-coded credential|(api[_-]?key|secret|token|passw(or)?d)["'"'"']?[[:space:]]*[:=][[:space:]]*["'"'"'][^"'"'"'[:space:]]{8,}["'"'"']'
)

# Load allowlist
ALLOW=(); ALLOW_SECRET=()
if [ -e "$SCRIPT_DIR/.source-allowlist" ]; then
  [ -r "$SCRIPT_DIR/.source-allowlist" ] || { echo "ERROR: .source-allowlist exists but can't be read."; exit 2; }
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%%#*}"; line="${line%"${line##*[![:space:]]}"}"; line="${line#"${line%%[![:space:]]*}"}"
    [ -z "$line" ] && continue
    case "$line" in
      secret:*) ALLOW_SECRET+=("${line#secret:}") ;;
      *)        ALLOW+=("$line") ;;
    esac
  done < "$SCRIPT_DIR/.source-allowlist"
fi

matches_any() { # $1=path, rest=globs
  local p="$1"; shift; local g
  for g in "$@"; do [[ "$p" == $g ]] && return 0; done
  return 1
}

fail=0
report() { echo "BLOCKED [$2]: $1"; fail=1; }

# Enumerate files (fail closed if git errors)
LIST="$WORK/list"
PATHS=("${SCOPE:-.}")
[ "$SCOPE" = "Juno" ] && PATHS+=(".github/workflows/juno-source-checks.yml")
if [ "$MODE" = "staged" ]; then
  git diff --cached --name-only -z --diff-filter=ACMR -- "${PATHS[@]}" > "$LIST" 2>"$WORK/err" \
    || { echo "ERROR: could not list staged files: $(head -1 "$WORK/err")"; exit 2; }
else
  git ls-files -z -- "${PATHS[@]}" > "$LIST" 2>"$WORK/err" \
    || { echo "ERROR: could not list tracked files: $(head -1 "$WORK/err")"; exit 2; }
fi

scan() { # $1=pattern $2=file [$3=i for case-insensitive]; prints line numbers; returns 2 on error
  local out rc flags="-nE"
  [ "${3:-}" = "i" ] && flags="-niE"
  out=$(LC_ALL=C grep $flags -- "$1" "$2" 2>/dev/null); rc=$?
  [ $rc -gt 1 ] && return 2
  printf '%s' "$out" | cut -d: -f1 | tr '\n' ',' | sed 's/,$//'
  return 0
}

C="$WORK/content"
while IFS= read -r -d '' f; do
  # Get the exact content being checked, once (fail closed on read errors)
  if [ "$MODE" = "staged" ]; then
    git show ":$f" > "$C" 2>/dev/null || { report "$f" "could not read staged content"; continue; }
  else
    [ -e "$f" ] || [ -L "$f" ] || continue          # tracked but deleted locally: nothing to check
    if [ -L "$f" ]; then printf '%s' "$(readlink "$f")" > "$C"
    else cat -- "$f" > "$C" 2>/dev/null || { report "$f" "could not read file"; continue; }; fi
  fi

  placeholder=0; echo "$f" | grep -Eq "$PLACEHOLDER_NAMES" && placeholder=1
  allowed=0; matches_any "$f" "${ALLOW[@]+"${ALLOW[@]}"}" && allowed=1

  if [ $allowed -eq 0 ]; then
    if   echo "$f" | grep -Eq "$BLOCKED_DIRS";    then report "$f" "build/dependency folder"; continue
    elif echo "$f" | grep -Eq "$BLOCKED_BUNDLES"; then report "$f" "packaged app/bundle"; continue
    elif [ $placeholder -eq 0 ] && echo "$f" | grep -Eq "$BLOCKED_NAMES"; then report "$f" "local/secret file"; continue
    elif echo "$f" | grep -Eiq "$BLOCKED_EXTS";   then report "$f" "non-source file type"; continue
    fi
    sz=$(wc -c < "$C" | tr -d ' ')
    if [ "${sz:-0}" -gt "$MAX_BYTES" ]; then report "$f" "over 5 MB"; continue; fi
  fi

  # Skip binary content (NUL byte in first 8 KB)
  a=$(head -c 8000 "$C" | wc -c); b=$(head -c 8000 "$C" | LC_ALL=C tr -d '\000' | wc -c)
  [ "$a" -ne "$b" ] && continue

  # Private keys: never allowlisted
  lines=$(scan "$PRIVATE_KEY" "$C") || { report "$f" "could not scan content"; continue; }
  [ -n "$lines" ] && report "$f (line $lines)" "private key — value not shown"

  matches_any "$f" "${ALLOW_SECRET[@]+"${ALLOW_SECRET[@]}"}" && continue

  # Placeholder files: every assignment must be empty
  if [ $placeholder -eq 1 ]; then
    lines=$(scan "$NONEMPTY_ASSIGN" "$C") || { report "$f" "could not scan content"; continue; }
    [ -n "$lines" ] && report "$f (line $lines)" "example file has a non-empty value — leave it empty, explain in a comment"
  fi

  for rule in "${TOKEN_RULES[@]}"; do
    name="${rule%%|*}"; pat="${rule#*|}"
    lines=$(scan "$pat" "$C" i) || { report "$f" "could not scan content"; break; }
    [ -n "$lines" ] && report "$f (line $lines)" "possible $name — value not shown"
  done
done < "$LIST"

if [ $fail -ne 0 ]; then
  echo ""
  echo "Check failed. Secret values are never printed."
  echo "- Non-source file: git restore --staged <file>, then add a pattern to .gitignore."
  echo "- Legitimate source asset: add a reviewed glob to .source-allowlist."
  echo "- Possible secret: remove it, then ask the owner about revoking/rotating it."
  echo "  Removing a secret from Git does NOT make it safe again."
  echo "- Read/list error: fix the cause. This check fails closed on purpose."
  exit 1
fi
exit 0
