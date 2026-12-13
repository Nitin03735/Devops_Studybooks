# Module 2 — Shell Scripting (Bash)

> Part of the **DevOps Interview Study Book & Fast-Track Runbook**
> Structure: Fast-Track Runbook → Real-World Code Snippets → Tiered Scenario-Based Q&A (Basic / Intermediate / Advanced).

---

## Table of Contents

1. [Fast-Track Runbook (Cheat Sheet)](#1-fast-track-runbook-cheat-sheet)
2. [Real-World Code Snippets](#2-real-world-code-snippets)
3. [Tiered Scenario-Based Interview Q&A](#3-tiered-scenario-based-interview-qa)

---

## 1. Fast-Track Runbook (Cheat Sheet)

### Shebang & Strict Mode (every production script starts like this)

```bash
#!/usr/bin/env bash
set -Eeuo pipefail            # E: ERR trap inherited | e: exit on error | u: unset var is error | o pipefail: pipe fails if ANY cmd fails
IFS=$'\n\t'                   # safer word splitting (no space surprises in for-loops)
umask 027                     # new files: owner rw, group r, world nothing
```

- `set -e` alone is **not enough** — pipelines and subshells can swallow errors. Always combine with `pipefail`.
- `set -u` catches typos like `$USR` instead of `$USER` before they wipe `/`.
- Use `|| true` to deliberately opt out for one command.

### Variables & Quoting (the #1 source of bugs)

```bash
name="jane doe"
echo "$name"        # jane doe        ✅ always quote variables
echo $name          # jane doe        ❌ word-split, globbed
echo '$name'        # $name            (single quotes: no expansion)
echo "${name^^}"    # JANE DOE         (uppercase)
```

Rule: **quote every variable and every command substitution** unless you specifically want splitting/globbing.

### Parameter Expansion (built-in string ops — no `sed` needed)

| Expression | Meaning | Example (`f="/var/log/app.log"`) |
|---|---|---|
| `${var}` | value | `/var/log/app.log` |
| `${var:-default}` | default if unset/empty | `${LOG:-/tmp/x}` |
| `${var:=default}` | assign default | `${LOG:=/tmp/x}` |
| `${var:?msg}` | abort if unset | `${API_KEY:?must set}` |
| `${#var}` | length | `17` |
| `${var#pat}` / `${var##pat}` | strip shortest / longest **prefix** | `${f##*/}` → `app.log` |
| `${var%pat}` / `${var%%pat}` | strip shortest / longest **suffix** | `${f%.log}` → `/var/log/app` |
| `${var/old/new}` / `${var//old/new}` | replace first / all | `${f//\//_}` → `_var_log_app.log` |
| `${var:offset:len}` | substring | `${f:5:3}` → `log` |
| `${var^^}` / `${var,,}` | upper / lower case | |

### Arrays

```bash
# Indexed
hosts=(web01 web02 web03)
echo "${hosts[0]}"           # web01
echo "${#hosts[@]}"          # 3  (count)
hosts+=(web04)               # append
for h in "${hosts[@]}"; do echo "$h"; done

# Associative (bash 4+)
declare -A region
region[us]="us-east-1"
region[eu]="eu-west-1"
echo "${region[us]}"
for k in "${!region[@]}"; do echo "$k=${region[$k]}"; done
```

### Control Flow

```bash
# if / elif / else — test with [[ ]] (bash) not [ ] (POSIX)
if [[ -f "$file" && -s "$file" ]]; then        # exists AND non-empty
  :
elif [[ "$env" =~ ^(prod|stage)$ ]]; then      # regex
  :
fi

# case — pattern matching
case "$1" in
  start|up)     start_svc ;;
  stop|down)    stop_svc ;;
  reload|-r)    kill -HUP "$pid" ;;
  *)            echo "usage: $0 {start|stop|reload}" >&2; exit 2 ;;
esac

# for over an array
for h in "${hosts[@]}"; do ssh "$h" uptime; done

# C-style
for ((i=0; i<10; i++)); do echo "$i"; done

# while reading a file (safest pattern)
while IFS= read -r line; do printf '%s\n' "$line"; done < "$file"
```

**`[[ ]]` test operators you must know:**

| Test | Meaning |
|---|---|
| `-f`, `-d`, `-e`, `-s`, `-r`, `-w`, `-x` | file/dir, exists, size>0, readable, writable, executable |
| `-z`, `-n` | string is empty / non-empty |
| `==`, `!=`, `=~` | string equal, not equal, regex |
| `-eq`, `-ne`, `-lt`, `-le`, `-gt`, `-ge` | integer compare |
| `&&`, `||`, `!` | logical |

### Functions

```bash
deploy() {
  local env="$1"              # always 'local' — avoid globals
  local -r app="${2:?app required}"
  echo "deploying $app to $env"
  return 0
}
deploy prod api
```

- All vars default to **global**. Use `local` / `declare -r` (readonly).
- Return codes are 0–255. Use `echo`/`printf` to return strings; capture via `$(fn)`.

### I/O Redirection

```bash
cmd > out.log 2> err.log          # separate stdout and stderr
cmd > combined.log 2>&1           # merge both into file (order matters)
cmd &> combined.log               # bash shortcut for both
cmd < input.txt                   # stdin from file
cmd << 'EOF'                      # heredoc (single-quoted EOF = no expansion)
raw $literal text
EOF
cmd <<< "one-line input"          # here-string
exec 3>>audit.log                 # open fd 3 for appending for the whole script
echo "event" >&3
```

### Process Substitution & Pipes

```bash
diff <(sort a.txt) <(sort b.txt)  # treat command output as a file
tee -a /var/log/run.log < <(./slow.sh)
```

- `|`  pipes stdout into next command's stdin.
- `|&` pipes **both** stdout + stderr (shortcut for `2>&1 |`).
- Each pipeline stage runs in its own subshell → variables set inside don't escape.

### Exit Codes & Error Handling

```bash
cmd
rc=$?                                # capture immediately (next cmd overwrites $?)
[[ $rc -eq 0 ]] || { echo "cmd failed: $rc" >&2; exit "$rc"; }

# trap on error, with context
err() {
  local line=$1 cmd=$2 rc=$3
  printf 'ERROR line %s (rc=%s): %s\n' "$line" "$rc" "$cmd" >&2
}
trap 'err "$LINENO" "$BASH_COMMAND" "$?"' ERR

# always-run cleanup
cleanup() { rm -rf "${TMPDIR:-}"; }
trap cleanup EXIT INT TERM
```

Standard exit code conventions:

| Code | Meaning |
|---|---|
| `0` | success |
| `1` | general error |
| `2` | misuse (bad args) |
| `126` | not executable |
| `127` | command not found |
| `128+N` | killed by signal N (`130` = SIGINT / Ctrl-C) |

### Argument Parsing with `getopts`

```bash
usage() { echo "usage: $0 -e <env> [-d] [-f file]" >&2; exit 2; }
env="" dry=0 file=""
while getopts ":e:df:h" opt; do
  case "$opt" in
    e) env=$OPTARG ;;
    d) dry=1 ;;
    f) file=$OPTARG ;;
    h) usage ;;
    :) echo "missing arg for -$OPTARG" >&2; usage ;;
    \?) echo "unknown opt -$OPTARG" >&2; usage ;;
  esac
done
shift $((OPTIND-1))
[[ -n "$env" ]] || usage
```

### Debugging

```bash
bash -x script.sh                 # trace every command
set -x; ... ; set +x              # trace a block
PS4='+ ${BASH_SOURCE##*/}:${LINENO}:${FUNCNAME[0]:-main}: '   # richer trace prefix
shellcheck script.sh              # lint — install and use ALWAYS
```

### Must-Know Idioms

```bash
# Script's own directory (symlink-safe)
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)"

# Temp file/dir that always cleans up
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

# Single-instance lock (prevent overlapping cron runs)
exec 9>/var/lock/backup.lock
flock -n 9 || { echo "already running"; exit 0; }

# Retry with backoff
retry() {
  local n=0 max=${RETRIES:-5} delay=${DELAY:-2}
  until "$@"; do
    (( ++n >= max )) && return 1
    sleep $(( delay * n ))
  done
}

# Fail fast on missing deps
need() { command -v "$1" >/dev/null || { echo "missing: $1" >&2; exit 127; }; }
need jq; need curl; need aws
```

---

## 2. Real-World Code Snippets

### 2.1  Universal production script template

```bash
#!/usr/bin/env bash
# deploy.sh — reusable template with strict mode, structured logging, traps, lock.
set -Eeuo pipefail
IFS=$'\n\t'
umask 027

SCRIPT_NAME=${0##*/}
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)"
LOG_FILE=${LOG_FILE:-/var/log/${SCRIPT_NAME%.sh}.log}
LOCK_FILE=${LOCK_FILE:-/var/lock/${SCRIPT_NAME%.sh}.lock}

# ---------- structured logging ----------
log()  { printf '%s [%s] [%s] %s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" "$$" "$1" "${*:2}" | tee -a "$LOG_FILE" >&2; }
info() { log INFO  "$@"; }
warn() { log WARN  "$@"; }
err()  { log ERROR "$@"; }

# ---------- trap handlers ----------
on_err() {
  local line=$1 cmd=$2 rc=$3
  err "line=$line rc=$rc cmd=[$cmd]"
}
on_exit() {
  local rc=$?
  info "exit rc=$rc duration=${SECONDS}s"
  [[ -n "${TMP_DIR:-}" && -d "$TMP_DIR" ]] && rm -rf -- "$TMP_DIR"
}
trap 'on_err "$LINENO" "$BASH_COMMAND" "$?"' ERR
trap on_exit EXIT INT TERM

# ---------- single-instance lock (no overlap even if cron re-fires) ----------
exec 9>"$LOCK_FILE"
flock -n 9 || { warn "already running; exiting"; exit 0; }

# ---------- guards ----------
need() { command -v "$1" >/dev/null || { err "missing: $1"; exit 127; }; }
need curl; need jq

TMP_DIR=$(mktemp -d)
info "start pid=$$ tmp=$TMP_DIR"

# ------------ actual work below ------------
info "doing the thing"
# ...
info "done"
```

### 2.2  Log rotation + compression + retention

```bash
#!/usr/bin/env bash
# rotate-logs.sh — rotate app logs older than N days, compress, retain M days.
set -Eeuo pipefail
LOG_DIR=${1:-/var/log/app}
KEEP_DAYS=${2:-30}
APP_PID_FILE=${3:-/run/app.pid}

ts=$(date -u +'%Y%m%dT%H%M%SZ')
cd "$LOG_DIR"

shopt -s nullglob
for f in *.log; do
  [[ -s "$f" ]] || continue                        # skip empty
  mv -- "$f" "${f%.log}-$ts.log"                   # atomic rename (inode preserved)
done

# tell the app to reopen its log fds (nginx, haproxy, rsyslog all honor SIGHUP/SIGUSR1)
if [[ -s "$APP_PID_FILE" ]]; then
  kill -HUP "$(cat "$APP_PID_FILE")" || true       # never crash the rotator if app is down
fi

# compress rotated files (-f forces, -k would keep original; here original is already renamed)
find . -maxdepth 1 -type f -name '*-*.log' -mmin +1 -print0 | xargs -0r gzip -f

# retention — delete gz older than KEEP_DAYS
find . -maxdepth 1 -type f -name '*.log.gz' -mtime +"$KEEP_DAYS" -print -delete
```

Why these choices:
- `mv` before `kill -HUP` so the app writes to the fresh `.log` after reopening.
- `nullglob` prevents the loop running literally with `*.log` when none exist.
- `find -print0 | xargs -0` is **space-safe** for filenames.
- `mtime` on the `.gz` means rotation time, not original write time — predictable retention.

### 2.3  Health check with timeouts, retries and exit codes a monitor can consume

```bash
#!/usr/bin/env bash
# healthz.sh — probe an HTTP endpoint and a TCP port; exit 0 healthy, 1 degraded, 2 critical.
set -Eeuo pipefail
URL=${URL:-http://127.0.0.1:8080/readyz}
HOST=${HOST:-127.0.0.1}
PORT=${PORT:-8080}
TIMEOUT=${TIMEOUT:-3}
RETRIES=${RETRIES:-3}
DELAY=${DELAY:-2}

probe_http() {
  local code
  code=$(curl -sS -o /dev/null -m "$TIMEOUT" -w '%{http_code}' "$URL" || echo 000)
  [[ "$code" == "200" ]]
}

probe_tcp() {
  # /dev/tcp is a bash built-in; no 'nc' dependency
  timeout "$TIMEOUT" bash -c ">/dev/tcp/$HOST/$PORT" 2>/dev/null
}

check() {
  local fn=$1 n=0
  until "$fn"; do
    (( ++n >= RETRIES )) && return 1
    sleep "$DELAY"
  done
}

http_ok=0 tcp_ok=0
check probe_http && http_ok=1 || true
check probe_tcp  && tcp_ok=1  || true

if   (( http_ok && tcp_ok )); then echo "OK";        exit 0
elif (( tcp_ok ));            then echo "DEGRADED";  exit 1
else                                echo "CRITICAL"; exit 2
fi
```

### 2.4  Backup to S3 with checksums, retention and dry-run

```bash
#!/usr/bin/env bash
# backup-to-s3.sh — tar a directory, checksum, upload to S3 with SSE, prune old objects.
set -Eeuo pipefail
SRC=${1:?src dir required}
BUCKET=${BUCKET:?S3 bucket required}
PREFIX=${PREFIX:-$(hostname -s)}
RETAIN_DAYS=${RETAIN_DAYS:-14}
DRY=${DRY_RUN:-0}

ts=$(date -u +'%Y-%m-%dT%H-%M-%SZ')
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

archive="$tmp/${PREFIX}-${ts}.tar.gz"
tar --warning=no-file-changed -czf "$archive" -C "$(dirname "$SRC")" "$(basename "$SRC")"

# integrity: store sha256 beside the object so any downstream can verify
sha=$(sha256sum "$archive" | awk '{print $1}')
echo "$sha  $(basename "$archive")" > "${archive}.sha256"

if (( DRY )); then
  echo "DRY: would upload $archive (sha=$sha) to s3://$BUCKET/$PREFIX/"
else
  aws s3 cp "$archive"          "s3://$BUCKET/$PREFIX/" --sse AES256 --only-show-errors
  aws s3 cp "${archive}.sha256" "s3://$BUCKET/$PREFIX/" --sse AES256 --only-show-errors
fi

# prune: list, filter by LastModified, delete
aws s3api list-objects-v2 --bucket "$BUCKET" --prefix "$PREFIX/" \
  --query "Contents[?LastModified<='$(date -u -d "$RETAIN_DAYS days ago" +%Y-%m-%dT%H:%M:%SZ)'].Key" \
  --output text | tr '\t' '\n' | grep -v '^$' | while read -r key; do
    (( DRY )) && echo "DRY: would delete s3://$BUCKET/$key" \
               || aws s3 rm "s3://$BUCKET/$key"
  done
```

### 2.5  API call with retry/backoff, JSON parsing, and secret-safe logging

```bash
#!/usr/bin/env bash
# notify-pd.sh — create a PagerDuty event with retry/backoff and jq-based response parsing.
set -Eeuo pipefail

: "${PD_TOKEN:?set PD_TOKEN}"              # fail loudly if unset
: "${PD_SERVICE:?set PD_SERVICE}"
SEVERITY=${1:-error}
SUMMARY=${2:-"unspecified alert"}

payload=$(jq -nc \
  --arg sev "$SEVERITY" \
  --arg sum "$SUMMARY" \
  --arg src "$(hostname -f)" \
  --arg key "$PD_SERVICE" \
  '{routing_key:$key, event_action:"trigger",
    payload:{summary:$sum, severity:$sev, source:$src}}')

post() {
  curl -sS -o /tmp/pd.resp -w '%{http_code}' \
       -H "Content-Type: application/json" \
       -X POST --max-time 10 \
       --data "$payload" \
       https://events.pagerduty.com/v2/enqueue
}

code=000
for i in 1 2 3 4 5; do
  code=$(post || echo 000)
  case "$code" in
    2*) break ;;                              # success
    4*) echo "client error $code"; cat /tmp/pd.resp; exit 1 ;;   # don't retry 4xx
    *)  sleep $((2 ** i)) ;;                  # exponential backoff for 5xx/network
  esac
done

[[ "$code" =~ ^2 ]] || { echo "giving up after retries, last code=$code"; exit 1; }

dedup=$(jq -r '.dedup_key // empty' /tmp/pd.resp)
echo "pd ok dedup=$dedup"

# NOTE: PD_TOKEN never printed, never passed on command line (which would show in `ps`)
```

### 2.6  Safe `while read` + parallelism with `xargs -P`

```bash
# sweep health checks across 500 hosts, 20 at a time, 5s timeout each
awk '{print $1}' hosts.txt | xargs -P 20 -I{} -n1 \
  bash -c 'timeout 5 bash -c ">/dev/tcp/$0/22" && echo "$0 ok" || echo "$0 DOWN"' {}
```

Why not a bash `for` loop? Sequential, slow, no concurrency. `xargs -P` parallelizes cleanly without pulling in GNU parallel.

---

## 3. Tiered Scenario-Based Interview Q&A

### Basic — Foundational (20 Questions)

**Q1. What does `#!/usr/bin/env bash` mean and why prefer it over `#!/bin/bash`?**
The shebang tells the kernel which interpreter to run. `env bash` searches `PATH` for bash — portable across macOS/Linux/Alpine where bash may live in different paths. `#!/bin/bash` hard-codes `/bin/bash`, which does not exist on NixOS and other minimal images.

**Q2. Difference between `' '` and `" "`?**
Single quotes are literal — no variable, command, or escape expansion. Double quotes allow `$var`, `$(cmd)`, and `\` escapes. Prefer single quotes for static text; use double quotes when you need expansion.

**Q3. What is the difference between `$*` and `$@`?**
Both represent all positional args. **Quoted**: `"$*"` joins them into one string separated by the first char of `IFS`; `"$@"` expands to separate quoted words — this is almost always what you want. Rule: `for a in "$@"` not `for a in "$*"`.

**Q4. How do you check if a variable is set?**
`[[ -v var ]]` (bash 4.2+) or `[[ -n "${var+x}" ]]` (POSIX). Using `[[ -z "$var" ]]` only tells you it's **empty**, not that it's unset.

**Q5. What does `$?` represent?**
The exit status of the last foreground command: `0` success, non-zero failure. Capture it into a variable immediately — the next command overwrites it.

**Q6. Explain `set -e`.**
Exit the script on the first command that returns non-zero (with several exceptions: commands in `if`/`while` conditions, in pipelines unless `pipefail`, with `||`/`&&`). Always combine with `-u -o pipefail`.

**Q7. What does `set -o pipefail` do?**
Makes a pipeline fail (return non-zero) if **any** command in it fails, not just the last one. Without it, `false | true` returns 0.

**Q8. What is the difference between `[ ]` and `[[ ]]`?**
`[ ]` is POSIX `test`, an external-looking builtin; needs quoting, uses `-a`/`-o`. `[[ ]]` is a bash keyword with saner syntax, regex (`=~`), pattern matching, and `&&`/`||`. Prefer `[[ ]]` in bash scripts.

**Q9. How do you make a variable read-only?**
`declare -r VAR=value` or `readonly VAR`.

**Q10. How do you comment out multiple lines in Bash?**
No native block comment. Use `#` on each line, or a false heredoc:

```bash
: <<'END'
anything in here is ignored
END
```

**Q11. What is the difference between `$(cmd)` and `` `cmd` ``?**
Both are command substitution. `$()` nests cleanly and is preferred. Backticks are legacy and hard to nest/escape.

**Q12. How do you pass arguments to a script?**
`./script.sh a b c` — inside: `$0` script name, `$1` first arg, `$#` count, `"$@"` all args, `shift` drops the first.

**Q13. What does `2>&1` mean?**
Redirect file descriptor 2 (stderr) to wherever fd 1 (stdout) currently points. Order matters: `cmd > file 2>&1` logs both to file; `cmd 2>&1 > file` sends stderr to the terminal and stdout to the file.

**Q14. What is a heredoc?**
Multi-line stdin block: `cmd <<EOF ... EOF`. Quoting the delimiter (`<<'EOF'`) suppresses variable expansion — crucial when the body contains `$` characters that are meant literally (e.g., writing a config file).

**Q15. How do you add two numbers in bash?**
`sum=$((a + b))` using arithmetic expansion. `expr` and `let` are older/slower. For floats, use `bc` or `awk`.

**Q16. What is the difference between a shell function and a script?**
A function runs in the current shell (can modify its variables, no fork). A script runs in a new process. Use functions for reusable pieces inside one script; scripts for standalone tools.

**Q17. What does `shift` do?**
Removes the first positional parameter; `$2` becomes `$1`, and `$#` decreases by one. Use in arg-parsing loops.

**Q18. How do you read a file line-by-line safely?**

```bash
while IFS= read -r line; do printf '%s\n' "$line"; done < "$file"
```

`IFS=` preserves leading/trailing whitespace; `-r` disables backslash escapes. Avoid `for line in $(cat file)` — that word-splits on spaces and globs.

**Q19. What does `trap` do?**
Registers a handler for signals or pseudo-signals (`EXIT`, `ERR`, `DEBUG`). Essential for cleanup (`trap 'rm -rf "$tmp"' EXIT`) and graceful shutdown.

**Q20. How do you check if a file exists and is non-empty?**
`[[ -s "$file" ]]` — true if file exists and size > 0. `[[ -e ]]` just existence, `[[ -f ]]` regular file, `[[ -d ]]` directory.

---

### Intermediate — Implementation, Security & Optimization (20 Questions)

**Q1. Why is `set -e` not enough on its own?**
It silently ignores failures inside pipelines, subshells, commands with `!`, and commands used as conditions. Combine with `-u` (unset vars) and `-o pipefail` (pipe failures), and add an `ERR` trap to log context.

**Q2. How do you prevent two instances of the same script from running concurrently?**
File lock via `flock`:

```bash
exec 9>/var/lock/myjob.lock
flock -n 9 || { echo "already running"; exit 0; }
```

The lock releases automatically when fd 9 closes (script exits). Safer than PID files, which don't survive crashes cleanly.

**Q3. How do you avoid leaking secrets passed on the command line?**
Anything in `argv` shows in `ps -ef`. Options: read from env vars, from stdin, or from a protected file (`chmod 600`). For curl, use `--data @file` or `-H "Authorization: Bearer $(cat tok)"` — the file path appears in `ps`, not the token.

**Q4. Explain the difference between `$( )` subshell and `( )` grouping.**
`$( )` runs and substitutes **output**. `( )` runs commands in a subshell for isolation (cd/env changes don't leak). `{ ... ; }` runs commands grouped in the **current** shell.

**Q5. How do you write a function that returns a value?**
Functions return an **exit code** (0–255). To return data: `echo`/`printf` to stdout and capture via `$(fn)`, or write into a nameref passed by caller:

```bash
get_ip() { local -n out=$1; out=$(dig +short "$2"); }
get_ip ip api.example.com; echo "$ip"
```

**Q6. What is the difference between `exec cmd` and just `cmd`?**
`exec cmd` **replaces** the current shell process with `cmd` — no new PID, no return. Useful at the end of wrapper scripts (preserves signals, avoids extra fork). `exec >file` without a command redirects all future output of the script.

**Q7. How do you make a script idempotent?**
- Check state before acting (`if ! grep -q "$line" "$file"; then echo "$line" >> "$file"; fi`).
- Use atomic operations (`mv` into place instead of writing in place).
- Use `mkdir -p`, `ln -sfn`, `install -D`.
- Verify end state matches intent at the end.

**Q8. How do you capture both stdout and stderr into different variables?**
Standard trick using fd swapping:

```bash
out=$({ err=$(cmd 2>&1 >&3 3>&-); } 3>&1); rc=$?
```

Easier alternative: write stderr to a temp file.

**Q9. What is the difference between `||` and `|`?**
`|` is a pipe (stdout → next stdin). `||` is logical OR — runs the right side only if the left returned non-zero (`cmd || fallback`).

**Q10. Explain `IFS` and why you'd change it.**
Internal Field Separator — default `" \t\n"` controls word-splitting and `read` parsing. Set `IFS=,` to split CSV: `IFS=, read -ra fields <<< "$line"`. Set `IFS=$'\n\t'` at the top of scripts to avoid surprises with spaces in filenames.

**Q11. How do you implement retry with exponential backoff?**

```bash
retry() {
  local n=0 max=${1:-5}; shift
  until "$@"; do
    (( ++n >= max )) && return 1
    sleep $(( 2 ** n ))
  done
}
retry 5 curl -fsS https://api/health
```

**Q12. How do you parse JSON in bash?**
Use `jq` — do not regex JSON.

```bash
version=$(jq -r '.app.version // "unknown"' config.json)
jq -r '.items[] | select(.active) | .id' data.json
```

`jq -e` returns non-zero on null/empty → scriptable.

**Q13. How do you escape a literal `$` in a heredoc?**
Either backslash (`\$`) in an unquoted heredoc, or quote the delimiter: `<<'EOF' ... EOF` — then **nothing** expands.

**Q14. How do you sort/unique/count log lines?**

```bash
awk '{print $7}' access.log | sort | uniq -c | sort -rn | head
```

`sort | uniq -c` is the canonical count-per-value idiom.

**Q15. Why avoid `cat file | grep x`?**
Useless use of cat; `grep x file` is faster and preserves filename in output. `grep` also handles multiple files directly.

**Q16. How do you write to multiple outputs at once?**
`cmd | tee a.log b.log` writes to both files and stdout. `tee -a` appends. Combine with process substitution: `cmd | tee >(gzip > out.gz) >(sha256sum > out.sha)`.

**Q17. How do you do math with floating-point in bash?**
Bash arithmetic is integer only. Use `bc -l` or `awk`:

```bash
pct=$(awk -v a="$done" -v b="$total" 'BEGIN{printf "%.2f", a/b*100}')
```

**Q18. What's the difference between `. script.sh` (or `source`) and `./script.sh`?**
`source` executes the file in the **current** shell (variables/functions persist; exits terminate your shell). `./script.sh` runs a child process in a new shell.

**Q19. How do you redirect stderr of only one command inside a pipeline?**

```bash
noisy 2>/dev/null | grep ok
# or keep stderr but pipe it separately:
noisy 2> >(logger -t noisy) | grep ok
```

**Q20. Why is `read ans < /dev/tty` sometimes needed?**
When a script is itself reading from a pipe (`echo foo | ./script.sh`), stdin is consumed; reading from `/dev/tty` forces interactive input from the actual terminal.

---

### Advanced — Troubleshooting & Architecture (20 Questions)

**Q1. A cron job runs fine interactively but fails under cron with "command not found". Why?**
Cron runs with a minimal `PATH` (usually `/usr/bin:/bin`) and no login shell, so `.bashrc`/`.profile` aren't sourced. Fixes: set `PATH=` explicitly in the crontab header, use absolute paths in the script, `source` any env file inside the script, and log stdout/stderr (`>> /var/log/job.log 2>&1`) so cron failures aren't invisible.

**Q2. `set -e` is on but your script keeps past a failing command. Why?**
`-e` is suppressed when the failing command is:
- In an `if`, `while`, `until`, or `&&`/`||` chain (except the final command).
- Part of a pipeline when `pipefail` is off.
- A function returning via `!` negation.

Fix: enable `-o pipefail`, avoid `cmd1 && cmd2` chains for critical steps, and explicitly check `$?` where needed.

**Q3. A backup script works for 29 days then fails on day 30 with "argument list too long". Root cause?**
`rm *` or similar expanded by the shell exceeded `ARG_MAX` (typically 2 MB). Fix: `find . -maxdepth 1 -type f -name '*.gz' -mtime +30 -delete`, or pipe to `xargs -0` with `-print0`. Never trust globbing for large directories.

**Q4. You see `$'\r': command not found` after copying a script from Windows. Cause and fix?**
Script has CRLF line endings. Bash sees `\r` as part of the command name. Fix: `sed -i 's/\r$//' script.sh` or `dos2unix script.sh`; add `.gitattributes` with `*.sh text eol=lf` to prevent recurrence.

**Q5. A script leaks temp files on signal. How do you fix it bulletproof?**

```bash
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT    # EXIT fires for normal exit AND after INT/TERM/ERR with -e
trap 'exit 130' INT          # ensure INT propagates so EXIT runs
trap 'exit 143' TERM
```

Key: the `EXIT` trap fires for every exit path. Don't try to handle each signal separately — route them all through EXIT.

**Q6. Your script deadlocks when reading from a command's stdout. Why?**
Classic subshell pipe trap: the right side of `cmd | while read` runs in a subshell, and if `cmd` doesn't close its pipe (buffered), `read` blocks forever. Also, variables set inside the `while` don't survive. Fix: use **process substitution** so the loop runs in the parent shell:

```bash
while read -r line; do count=$((count+1)); done < <(cmd)
echo "$count"
```

**Q7. A deploy script works locally but intermittently fails in CI with "No such file or directory" on existing files. Why?**
Likely a race: the previous step writes a file but hasn't flushed to the shared filesystem (e.g., EFS, cached artifact store). Or the file is on a different runner. Fix: add a `sync`, poll for the file (`until [[ -s "$f" ]]; do sleep 0.5; done`), pin steps to the same runner, or materialize the artifact through the CI's cache API.

**Q8. You have 10,000 hosts to run a command against. A `for` loop takes hours. Design a robust parallel approach.**

```bash
awk '{print $1}' hosts.txt | xargs -P 50 -I{} -n1 \
  timeout 10 ssh -o BatchMode=yes -o ConnectTimeout=3 {} 'uptime' \
  2> >(tee -a err.log >&2) | tee -a out.log
```

Add: concurrency cap tuned to SSH server capacity, `BatchMode=yes` to fail fast on auth prompts, `ConnectTimeout`, structured output with host prefix (`parallel --tag` or awk-prefix), and retries only for transient failures. For 10k+ hosts, prefer Ansible or SSM — bash is a fine 500-host tool.

**Q9. A log-rotation script with `cp + >file` loses lines. Why?**
Between `cp` and `>file` (truncate), the app continues writing. Those writes go into the new empty file at wrong offsets, appearing as gaps. Correct approaches:
1. **`mv` then `kill -HUP`** — the app keeps writing to the old (renamed) file until it reopens on HUP; no data loss.
2. **`logrotate copytruncate`** — tolerated when the app doesn't support HUP, but can lose in-flight writes.

**Q10. A script computes a checksum of its own output and writes both to a pipe, but the checksum is always empty. Why?**
Because `tee` and `sha256sum` run in parallel in separate processes; `sha256sum` reads from one `tee` fd while the pipe has already closed in the other, or the order of substitution matters. The correct way is process substitution:

```bash
cmd | tee >(sha256sum > out.sha) > out.dat
```

**Q11. `shellcheck` warns about `[ "$x" = "foo" ]` vs `[[ "$x" = "foo" ]]`. Why does it matter in production?**
`[` is a command; unquoted empty variables cause syntax errors (`[ = foo ]`). `[[` is a shell keyword that parses its operands differently — `$x` can be empty safely, and `=~` regex is supported. In production, `[[ ]]` prevents whole classes of injection and empty-var bugs.

**Q12. You need to run a critical maintenance script that survives SSH disconnect. Options?**
`nohup script.sh > out.log 2>&1 &` + `disown` for simple cases. Better: run inside `tmux`/`screen` for interactive retention. Best: submit to a job queue (systemd `--scope`, `at`, or a proper scheduler). Always write output to a file — SSH-attached stdout dies with the session.

**Q13. A build script is fast on your laptop (SSD) and slow on CI (network FS). Any bash-level fix?**
Reduce `fork/exec`: pipe through fewer processes (`awk` instead of `grep | cut | sed`). Prefer bash built-ins (parameter expansion) over external tools. Avoid loops that call `grep`/`sed` per line — process in one `awk` pass. Batch filesystem ops (one `find ... -exec cmd {} +` instead of per-file). Cache dependency installs on persistent volumes.

**Q14. Your script's `trap ... EXIT` does not fire when the user presses Ctrl-C. Why?**
Bash runs `EXIT` traps for the signal only when `exit` is actually called. If your trap for `INT` was replaced (or the default is reset to "ignore"), the shell may bypass it. Explicit fix:

```bash
trap 'rc=$?; cleanup; exit $rc' EXIT
trap 'exit 130' INT TERM
```

This guarantees EXIT runs on every termination path.

**Q15. Your script appends to a log concurrently from many instances; lines get interleaved and corrupt. How do you make writes atomic?**
POSIX guarantees atomicity for single `write()` calls up to `PIPE_BUF` (typically 4096 bytes) on pipes/files opened with `O_APPEND`. In practice: open with `>>` (append mode), write one line per `printf` (not multiple partial writes), and keep the line < 4096 bytes. For larger messages or safety, serialize writes with `flock`:

```bash
{ flock -x 200; printf '%s\n' "$msg" >> "$log"; } 200>>"$log.lock"
```

**Q16. A script's exit code is wrong because of `set -e` + pipeline. Demonstrate and fix.**

```bash
# Wrong: when cmd_a fails, pipefail off → script sees $? from tee, often 0.
cmd_a | tee out.log

# Fix:
set -o pipefail
cmd_a | tee out.log
# or examine PIPESTATUS: ${PIPESTATUS[0]} is cmd_a's exit, ${PIPESTATUS[1]} is tee's.
```

**Q17. How do you make a shell script reliably self-update from a Git repo?**
- `cd` into the repo, `git fetch`, `git reset --hard origin/main`.
- `exec "$0" "$@"` to re-execute the updated script in place.
- Guard with a `--updated` flag so you don't recurse endlessly.
- Verify a checksum or signed tag before executing new code.

```bash
if [[ "${1:-}" != "--updated" ]]; then
  git -C "$SCRIPT_DIR" fetch --quiet
  git -C "$SCRIPT_DIR" reset --hard origin/main --quiet
  exec "$0" --updated "$@"
fi
```

**Q18. Your 1000-line monolith script is unmaintainable. What's the refactor playbook?**
1. Split into functions, one responsibility each.
2. Extract shared helpers into a `lib/` sourced file (`source "$SCRIPT_DIR/lib/common.sh"`).
3. Centralize config via env vars + `${VAR:?}` guards at the top.
4. Add `shellcheck` and `bats` tests to CI.
5. Convert anything with complex data structures to Python/Go — bash is a glue language, not an app framework.

**Q19. You see random corrupted strings when reading from a process using `read -r`. Cause?**
The process is emitting bytes with embedded NULs or carriage returns, or using non-newline separators. Use `read -rd ''` for NUL-terminated streams (`find -print0 | while read -rd '' f`), or set `IFS` appropriately.

**Q20. Design a safe, resumable migration script moving 10 TB between buckets with validation.**
- **Idempotency**: skip files whose checksum already matches destination (`aws s3api head-object` + ETag or sha256 metadata).
- **Chunking**: list source in a stable order; shard by key prefix across workers (`xargs -P` or `parallel`).
- **State**: persist "done" keys to a local SQLite/file; on restart, resume by diffing source vs done.
- **Throttling**: use `--cli-read-timeout`, retry/backoff; monitor S3 throttling (`SlowDown` 503s) and reduce concurrency dynamically.
- **Validation**: at the end, `aws s3 ls --recursive` both sides, diff counts and sha lists; fail loud if mismatched.
- **Observability**: emit JSON progress lines to a log aggregator; one line per 10k keys for progress, one per failure.

---

**End of Module 2.** Reply **"Next"** to continue with Module 3 — Version Control & CI/CD (Git, GitHub Actions, Jenkins).
