#!/usr/bin/env bash
# Plan 7.2 safe_push contract tests: bare origin + two clones, scenarios 1-12 + precious.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SP="$HERE/scripts/safe_push.sh"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); echo "ok   - $*"; }
bad()  { FAIL=$((FAIL+1)); echo "FAIL - $*"; }
check(){ local d="$1"; shift; if "$@"; then ok "$d"; else bad "$d"; fi; }

export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
export SAFE_PUSH_SLEEP_SCALE=0
printf '[push]\n\tnegotiate = false\n[commit]\n\tgpgsign = false\n[init]\n\tdefaultBranch = main\n' > "$T/gitconfig"
export GIT_CONFIG_GLOBAL="$T/gitconfig" GIT_CONFIG_NOSYSTEM=1
unset DRY_RUN REGENERATE_CMD GITHUB_STEP_SUMMARY || true

setup() { # fresh origin + clones a, b
  rm -rf "$T/w"; mkdir -p "$T/w"; cd "$T/w"
  git init -q --bare -b main origin.git
  git clone -q origin.git seed 2>/dev/null; cd seed
  mkdir -p scripts data out blog
  cp "$HERE/scripts/merge_ledger.py" scripts/
  cat > scripts/render.py <<'PY'
import glob, pathlib
parts = [pathlib.Path(p).read_text() for p in sorted(glob.glob("data/*.txt"))]
pathlib.Path("out/gen.txt").write_text("".join(parts))
posts = sorted(p for p in glob.glob("blog/*.html") if not p.endswith("index.html"))
pathlib.Path("blog/index.html").write_text("".join(f'<a href="{pathlib.Path(p).name}">x</a>\n' for p in posts))
PY
  printf 'render:out/gen.txt:python3 scripts/render.py\nrender:blog/index.html:python3 scripts/render.py\n' > scripts/regenerate_allowlist.txt
  printf 'ledger.json\nhist/\n' > scripts/ledgers.txt
  printf 'policy.json\n' > scripts/precious.txt
  echo base > data/0.txt; echo '{"seed":{"ts":"2026-01-01"}}' > ledger.json; echo '{"v":1}' > policy.json
  echo f > free.txt; python3 scripts/render.py
  git add -A; git commit -qm seed; git push -q origin HEAD:main
  cd ..; git clone -q origin.git a; git clone -q origin.git b
}
sp() { # dir paths [extra env...]
  local d="$1" p="$2"; shift 2
  ( cd "$T/w/$d" && env GITHUB_REF_NAME=main COMMIT_PATHS="$p" SAFE_PUSH_DROPS_FILE="$T/drops" "$@" bash "$SP" )
}
commit() { ( cd "$T/w/$1" && git add -A -- ${2} && git commit -qm "$3" ); }
originfile() { git -C "$T/w/origin.git" show "main:$1" 2>/dev/null; }
ahead0() { [ -z "$(git -C "$T/w/$1" rev-list origin/main..HEAD)" ]; }

# 1 different files pushed concurrently
setup; rm -f "$T/drops"
( cd a && echo A > data/a.txt && git add data && git commit -qm a )
( cd b && echo B > data/b.txt && git add data && git commit -qm b )
sp a "data" >/dev/null; sp b "data" >/dev/null
check "1 different files both pushed" bash -c "[ \"\$(git -C '$T/w/origin.git' show main:data/a.txt)\" = A ] && [ \"\$(git -C '$T/w/origin.git' show main:data/b.txt)\" = B ]"

# 2 same generated file conflict -> render -> success
setup
( cd a && echo A > data/a.txt && python3 scripts/render.py && git add -A && git commit -qm a )
( cd b && echo B > data/b.txt && python3 scripts/render.py && git add -A && git commit -qm b )
sp a "data out" >/dev/null; out="$(sp b "data out")"
check "2 generated conflict rendered (both inputs in gen)" bash -c "originfile(){ git -C '$T/w/origin.git' show main:\$1; }; originfile out/gen.txt | grep -q A && originfile out/gen.txt | grep -q B"

# 3 non-main ref -> no push, exit 0
setup; ( cd a && echo A > data/a.txt && git add -A && git commit -qm a )
out="$( cd a && env GITHUB_REF_NAME=feature COMMIT_PATHS=data bash "$SP" )"; rc=$?
check "3 non-main skip exit 0" bash -c "[ $rc -eq 0 ] && grep -q 'safe_push: skip' <<<'$out' && ! git -C '$T/w/origin.git' show main:data/a.txt >/dev/null 2>&1"

# 4 DRY_RUN -> no push
out="$(sp a data DRY_RUN=true)"
check "4 DRY_RUN no push" bash -c "grep -q 'skip' <<<'$out' && ! git -C '$T/w/origin.git' show main:data/a.txt >/dev/null 2>&1"

# 5 REGENERATE_CMD outside allowlist -> exit 1, no side effect
set +e; sp a data REGENERATE_CMD="touch $T/MARK" >/dev/null 2>&1; rc=$?; set -e
check "5 non-allowlisted cmd exit 1 and no marker" bash -c "[ $rc -eq 1 ] && [ ! -e '$T/MARK' ]"

# 6 no commit -> exit 0, no push
setup; before="$(git -C "$T/w/origin.git" rev-parse main)"
sp a data >/dev/null; rc=$?
check "6 nothing to push exit 0" bash -c "[ $rc -eq 0 ] && [ \"\$(git -C '$T/w/origin.git' rev-parse main)\" = '$before' ]"

# 7 paths outside COMMIT_PATHS ignored during conflict resolution
setup
( cd a && echo A > data/a.txt && python3 scripts/render.py && git add -A && git commit -qm a )
( cd b && echo B > data/b.txt && echo stray > stray.txt && python3 scripts/render.py && git add -A && git commit -qm b )
sp a "data out" >/dev/null; sp b "data out" >/dev/null
check "7 stray path not pushed" bash -c "! git -C '$T/w/origin.git' show main:stray.txt >/dev/null 2>&1 && git -C '$T/w/origin.git' show main:data/b.txt | grep -q B"

# 8 new post + index conflict -> post exists, index links both, 1 warning line
setup
( cd a && echo a > blog/2026-01-01-a.html && python3 scripts/render.py && git add -A && git commit -qm a )
( cd b && echo b > blog/2026-01-02-b.html && python3 scripts/render.py && git add -A && git commit -qm b )
sp a "blog" >/dev/null; out="$(sp b "blog")"
idx="$(originfile blog/index.html)"
check "8 new post kept, index links both, 1 warning" bash -c "git -C '$T/w/origin.git' show main:blog/2026-01-02-b.html >/dev/null && grep -q 2026-01-01-a.html <<<'$idx' && grep -q 2026-01-02-b.html <<<'$idx' && [ \$(grep -c '::warning' <<<'$out') -eq 1 ]"

# 9 both add same path -> upstream kept
setup
( cd a && echo UP > blog/same.html && git add -A && git commit -qm a )
( cd b && echo MINE > blog/same.html && git add -A && git commit -qm b )
sp a blog >/dev/null; out="$(sp b blog)"
check "9 same path added: upstream kept + warning" bash -c "[ \"\$(git -C '$T/w/origin.git' show main:blog/same.html)\" = UP ] && grep -q safe_push_upstream_kept <<<'$out'"

# 10 two clones append to same single-file ledger
setup
( cd a && echo '{"seed":{"ts":"2026-01-01"},"run-a":{"ts":"2026-01-02"}}' > ledger.json && git add -A && git commit -qm a )
( cd b && echo '{"seed":{"ts":"2026-01-01"},"run-b":{"ts":"2026-01-03"}}' > ledger.json && git add -A && git commit -qm b )
sp a ledger.json >/dev/null; sp b ledger.json >/dev/null
l="$(originfile ledger.json)"
check "10 ledger has both entries" bash -c "grep -q run-a <<<'$l' && grep -q run-b <<<'$l'"

# 11 untracked files present -> success, no stash left
setup
( cd b && echo B > data/b.txt && git add -A && git commit -qm b && echo junk > untracked.tmp && echo dirty >> free.txt )
sp b data >/dev/null; rc=$?
check "11 untracked ok, stash list empty" bash -c "[ $rc -eq 0 ] && git -C '$T/w/origin.git' show main:data/b.txt >/dev/null && [ -z \"\$(git -C '$T/w/b' stash list)\" ]"

# 12 drop counter: drop->0(+annotation, counter 1); drop->1; success->0(counter 0); drop->0
setup; rm -f "$T/drops"
( cd a && echo a1 > free.txt && git add -A && git commit -qm a1 ); sp a free.txt SAFE_PUSH_DROPS_FILE="$T/drops-a" >/dev/null
( cd b && echo b1 > free.txt && git add -A && git commit -qm b1 )
set +e; out="$(sp b free.txt)"; rc=$?; set -e
c1="$(cat "$T/drops")"
check "12a first drop exit 0, 1 annotation, counter 1" bash -c "[ $rc -eq 0 ] && [ \$(grep -c 'safe_push_dropped' <<<'$out') -eq 1 ] && [ '$c1' = 1 ]"
( cd a && git pull -q --rebase origin main && echo a2 > free.txt && git add -A && git commit -qm a2 ); sp a free.txt SAFE_PUSH_DROPS_FILE="$T/drops-a" >/dev/null
( cd b && echo b2 > free.txt && git add -A && git commit -qm b2 )
set +e; out12b="$(sp b free.txt 2>&1)"; rc=$?; set -e; [ -n "${DEBUG:-}" ] && echo "$out12b"
check "12b second consecutive drop exit 1" bash -c "[ $rc -eq 1 ]"
( cd b && git fetch -q && git reset -q --hard origin/main && echo ok > data/ok.txt && git add -A && git commit -qm ok )
set +e; sp b data >/dev/null; rc=$?; set -e
check "12c clean push resets counter to 0" bash -c "[ $rc -eq 0 ] && [ \"\$(cat '$T/drops')\" = 0 ]"
( cd a && git pull -q --rebase origin main && echo a3 > free.txt && git add -A && git commit -qm a3 ); sp a free.txt SAFE_PUSH_DROPS_FILE="$T/drops-a" >/dev/null
( cd b && echo b3 > free.txt && git add -A && git commit -qm b3 )
set +e; sp b free.txt >/dev/null; rc=$?; set -e
check "12d drop after reset exit 0" bash -c "[ $rc -eq 0 ]"

# precious conflict -> exit 1
setup
( cd a && echo '{"v":2}' > policy.json && git add -A && git commit -qm a ); sp a policy.json >/dev/null
( cd b && echo '{"v":3}' > policy.json && git add -A && git commit -qm b )
set +e; sp b policy.json >/dev/null 2>&1; rc=$?; set -e
check "precious conflict exit 1" bash -c "[ $rc -eq 1 ]"

echo "safe_push tests: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
