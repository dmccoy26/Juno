#!/usr/bin/env bash
# check-source-only.sh — version 7 (2026-12-02)
# Blocks non-source files, oversized files, and likely secrets.
# Usage: check-source-only.sh [--all] [--repo-wide] [SCOPE_DIR ...]
#   Pre-commit mode (default): checks STAGED files and STAGED content.
#   CI / audit mode (--all):   checks every TRACKED file in the working tree.
#   SCOPE_DIR (relative to the Git root): limit the check to these folders.
#   Automatic scope: if this script lives in <project>/scripts/ and <project> is a subfolder
#     of the Git root (e.g. Juno inside /Users/dmccoy/Ai), the check is limited to <project>
#     by default, so sibling folders are never scanned. --repo-wide turns that off.
# Fails closed: if files can't be listed or read, the check fails.
# Binary files are scanned too: they can't skip secret checks, and example files must be plain text.
# Exceptions: reviewed path globs in .source-allowlist (one per line, # for comments).
#   In pre-commit mode the STAGED allowlist is used, so uncommitted exceptions never approve a commit.
#   Entries must name specific paths: no leading "*", no "**", and no bare patterns like "*.zip".
#   A commit that changes an allowlist is blocked unless SOURCE_ALLOWLIST_REVIEWED=1 is set
#   for that commit, after the owner has reviewed the change.
#   A plain glob exempts a path from the artifact and size checks (content is still scanned).
#   A "secret:" prefixed glob exempts a path from token-pattern checks (e.g. fake test tokens).
#   Private keys and the empty-value rule for example files can never be allowlisted.
#   Allowlists are read from the repo root and from each SCOPE_DIR; globs in a SCOPE_DIR
#   allowlist are relative to that folder.
# Placeholder files (.env.example, .env.sample, .env.template) are allowed but still scanned,
#   and every KEY= line in them must be empty (explain the value in a comment line above it).
# Findings never print secret values: only path, line number, and category.
# Bypass locally with: git commit --no-verify   (CI still runs this check.)

set -u
MODE="staged"; SCOPES=(); REPO_WIDE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --all) MODE="all" ;;
    --repo-wide) REPO_WIDE=1 ;;
    --) shift; SCOPES+=("$@"); break ;;
    -*) echo "ERROR: unknown option $1"; exit 2 ;;
    *) SCOPES+=("${1%/}") ;;
  esac
  shift
done
MAX_BYTES=5242880   # 5 MB

# Resolve this script's own folder before changing directories (needed for automatic scope)
SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd -P)" || { echo "ERROR: cannot locate this script."; exit 2; }

ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "ERROR: not a git repository."; exit 2; }
cd "$ROOT" || { echo "ERROR: cannot enter repository root."; exit 2; }

# Automatic scope: the project folder that contains this script, if it's below the Git root
if [ ${#SCOPES[@]} -eq 0 ] && [ $REPO_WIDE -eq 0 ]; then
  PROJ_DIR="$(cd "$SELF_DIR/.." && pwd -P)"
  ROOT_REAL="$(pwd -P)"
  case "$PROJ_DIR/" in
    "$ROOT_REAL/") : ;;                                   # standalone repo: no scope needed
    "$ROOT_REAL"/*) SCOPES=("${PROJ_DIR#"$ROOT_REAL"/}") ;; # project below the Git root
    *) : ;;                                               # script outside this repo: check whole repo
  esac
fi

for sc in "${SCOPES[@]+"${SCOPES[@]}"}"; do
  case "$sc" in
    ""|/*|..|../*|*/..|*/../*) echo "ERROR: scope must be a folder path relative to the Git root: '$sc'"; exit 2 ;;
  esac
  [ -d "$sc" ] || { echo "ERROR: scope folder not found: $sc"; exit 2; }
done
[ ${#SCOPES[@]} -gt 0 ] && echo "Scope: ${SCOPES[*]}" >&2

# Temp files stay inside the repo, under an ignored tmp/ folder (the project's, if one scope is given).
TMPBASE="$ROOT/tmp"; [ ${#SCOPES[@]} -eq 1 ] && TMPBASE="$ROOT/${SCOPES[0]}/tmp"
mkdir -p "$TMPBASE" 2>/dev/null || { echo "ERROR: cannot create $TMPBASE."; exit 2; }
WORK="$(mktemp -d "$TMPBASE/source-check.XXXXXX" 2>/dev/null)" || { echo "ERROR: cannot create temp folder under $TMPBASE."; exit 2; }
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

# Load allowlists (repo root, then each scope folder with its globs prefixed).
# Pre-commit mode reads the STAGED version; --all reads the checked-out version.
ALLOW=(); ALLOW_SECRET=(); ALLOWLIST_FILES=()
load_allowlist() { # $1=path from Git root $2=prefix
  local src="$WORK/allow.$RANDOM" line n=0 entry
  ALLOWLIST_FILES+=("$1")
  if [ "$MODE" = "staged" ]; then
    if git cat-file -e ":$1" 2>/dev/null; then
      git show ":$1" > "$src" 2>/dev/null || { echo "ERROR: can't read staged $1."; exit 2; }
    else
      [ -e "$1" ] && echo "NOTE: $1 isn't staged or committed, so its exceptions are ignored." >&2
      return 0
    fi
  else
    [ -e "$1" ] || return 0
    cat -- "$1" > "$src" 2>/dev/null || { echo "ERROR: $1 exists but can't be read."; exit 2; }
  fi
  while IFS= read -r line || [ -n "$line" ]; do
    n=$((n+1))
    line="${line%%#*}"; line="${line%"${line##*[![:space:]]}"}"; line="${line#"${line%%[![:space:]]*}"}"
    [ -z "$line" ] && continue
    entry="${line#secret:}"
    case "$entry" in
      ""|\**|*\*\**|/*|*..*) echo "ERROR: $1 line $n is too broad or invalid. Name a specific path."; exit 2 ;;
    esac
    case "$entry" in
      */*) : ;;
      *\**|*\?*|*\[*) echo "ERROR: $1 line $n is too broad (a bare pattern matches anywhere). Include the folder."; exit 2 ;;
    esac
    case "$line" in
      secret:*) ALLOW_SECRET+=("$2$entry") ;;
      *)        ALLOW+=("$2$entry") ;;
    esac
  done < "$src"
}

matches_any() { # $1=path, rest=globs
  local p="$1"; shift; local g
  for g in "$@"; do [[ "$p" == $g ]] && return 0; done
  return 1
}

fail=0
report() { echo "BLOCKED [$2]: $1"; fail=1; }

# Enumerate files (fail closed if git errors)
LIST="$WORK/list"
PATHS=("${SCOPES[@]+"${SCOPES[@]}"}")
if [ ${#SCOPES[@]} -eq 1 ] && [ "${SCOPES[0]}" = "Juno" ] && [ "$SELF_DIR" = "$ROOT/Juno/scripts" ]; then
  PATHS+=(".gitignore" "README.md" ".github/workflows/juno-source-checks.yml")
fi
if [ "$MODE" = "staged" ]; then
  git diff --cached --name-only -z --diff-filter=ACMR -- "${PATHS[@]+"${PATHS[@]}"}" > "$LIST" 2>"$WORK/err" \
    || { echo "ERROR: could not list staged files: $(head -1 "$WORK/err")"; exit 2; }
else
  git ls-files -z -- "${PATHS[@]+"${PATHS[@]}"}" > "$LIST" 2>"$WORK/err" \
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

load_allowlist ".source-allowlist" ""
for sc in "${SCOPES[@]+"${SCOPES[@]}"}"; do load_allowlist "$sc/.source-allowlist" "$sc/"; done

C="$WORK/content"
while IFS= read -r -d '' f; do
  # A changed allowlist needs the owner's review before it can be committed
  if [ "$MODE" = "staged" ] && [ "${SOURCE_ALLOWLIST_REVIEWED:-0}" != "1" ]; then
    for af in "${ALLOWLIST_FILES[@]}"; do
      [ "$f" = "$af" ] && report "$f" "allowlist changed — needs owner review (then commit with SOURCE_ALLOWLIST_REVIEWED=1)"
    done
  fi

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

  # Binary content (NUL byte in the first 8 KB): still scanned in full for secrets
  a=$(head -c 8000 "$C" | wc -c); b=$(head -c 8000 "$C" | LC_ALL=C tr -d '\000' | wc -c)
  if [ "$a" -ne "$b" ]; then
    [ $placeholder -eq 1 ] && { report "$f" "example file must be plain text"; continue; }
    LC_ALL=C grep -aqE -- "$PRIVATE_KEY" "$C" 2>/dev/null; rc=$?
    [ $rc -gt 1 ] && { report "$f" "could not scan content"; continue; }
    [ $rc -eq 0 ] && report "$f (binary file)" "private key — value not shown"
    matches_any "$f" "${ALLOW_SECRET[@]+"${ALLOW_SECRET[@]}"}" && continue
    for rule in "${TOKEN_RULES[@]}"; do
      name="${rule%%|*}"; pat="${rule#*|}"
      LC_ALL=C grep -aqiE -- "$pat" "$C" 2>/dev/null; rc=$?
      [ $rc -gt 1 ] && { report "$f" "could not scan content"; break; }
      [ $rc -eq 0 ] && report "$f (binary file)" "possible $name — value not shown"
    done
    continue
  fi

  # Private keys: never allowlisted
  lines=$(scan "$PRIVATE_KEY" "$C") || { report "$f" "could not scan content"; continue; }
  [ -n "$lines" ] && report "$f (line $lines)" "private key — value not shown"

  # Placeholder files: every assignment must be empty (never allowlisted)
  if [ $placeholder -eq 1 ]; then
    lines=$(scan "$NONEMPTY_ASSIGN" "$C") || { report "$f" "could not scan content"; continue; }
    [ -n "$lines" ] && report "$f (line $lines)" "example file has a non-empty value — leave it empty, explain in a comment"
  fi

  matches_any "$f" "${ALLOW_SECRET[@]+"${ALLOW_SECRET[@]}"}" && continue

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
