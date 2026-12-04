# 일시정지와 롤백 절차 (계획 §7.6)

이 문서는 6개 저장소의 자동 실행을 멈추고, 문제가 된 머지를 되돌리고, 다시 배포한 뒤 확인하는 순서를 적은 것이다.
명령은 `gh`가 `dream8837z` 계정으로 로그인된 셸에서 실행한다(`gh auth status`로 먼저 확인).

> 주의(소유자 동결): hub의 `.github/workflows/vembit_btc_autopilot.yml`과 `.github/workflows/mlops_fleet_evolution.yml`은
> 이 절차의 대상이 아니다. 두 워크플로는 `AUTOPILOT_PAUSED`를 읽지 않으며, 아래 run 취소 루프도 두 워크플로의 run을
> 건드리지 않도록 워크플로 파일 경로로 제외한다. vembit를 멈춰야 할 때는 소유자가 직접 `AUTOPILOT_KILL`로 판단한다.
> 이 문서의 어떤 명령도 두 워크플로 파일과 `autopilot/vembit-btc-autopilot/**`, `autopilot/mlops-fleet-engine/**`,
> `mlops-hq/index.html`을 수정하거나 실행하지 않는다.

대상 저장소(6개):

```bash
REPOS="dream8837z.github.io pseo-revenue-autopilot devtool-ai-utility-autopilot passive-income-microsaas-autopilot youtube-shorts-autopilot shopping_shorts_automation"
# 동결 워크플로 파일(run 취소에서 제외). 워크플로 id는 파일 경로로 찾는다(hub에만 있다).
FROZEN_RE='^\.github/workflows/(vembit_btc_autopilot|mlops_fleet_evolution)\.yml$'
frozen_ids() {  # $1 = repo; prints a JSON array of frozen workflow ids ([] when none)
  gh api "repos/dream8837z/$1/actions/workflows?per_page=100" \
    | jq -c --arg re "$FROZEN_RE" '[.workflows[] | select(.path | test($re)) | .id]'
}
```

## ① 일시정지(킬스위치)

동결 워크플로 2개를 뺀 모든 자동 job에는 `if: vars.AUTOPILOT_PAUSED != 'true'`가 걸려 있다. 변수를 켜면 다음 실행부터 job이 건너뛰어진다.
이미 진행 중이거나 대기 중인 run은 변수와 상관없이 계속되므로 따로 취소한다.

```bash
for r in $REPOS; do
  gh variable set AUTOPILOT_PAUSED -b true -R "dream8837z/$r"
  for s in in_progress queued; do
    gh run list -R "dream8837z/$r" --status "$s" --limit 100 --json databaseId,status,workflowDatabaseId \
      | jq -r --argjson skip "$(frozen_ids "$r")" '.[] | select(.workflowDatabaseId as $w | $skip | index($w) | not) | .databaseId' \
      | xargs -r -n1 gh run cancel -R "dream8837z/$r"
  done
done
```

해제(원인을 고치고 ②·③을 마친 뒤):

```bash
for r in $REPOS; do gh variable set AUTOPILOT_PAUSED -b false -R "dream8837z/$r"; done
```

## ② 머지 되돌리기와 재배포

PR 머지 방식은 'Create a merge commit'이다(U-31). 되돌리기도 PR로 올리고 main에 직접 push하지 않는다.

```bash
r=<repo>                                   # 예: pseo-revenue-autopilot
git -C "$r" fetch origin main
git -C "$r" switch -c "revert/<merge-sha>" origin/main
git -C "$r" revert -m 1 <merge-sha>        # merge commit으로 머지된 경우
# git -C "$r" revert <sha>                 # squash로 머지된 경우(부모가 하나)
git -C "$r" push -u origin "revert/<merge-sha>"
gh pr create -R "dream8837z/$r" --base main --head "revert/<merge-sha>" --title "revert: <merge-sha>" --body "ROLLBACK.md ②"
gh pr merge -R "dream8837z/$r" --merge <pr-number>
```

재배포:

- hub(`dream8837z.github.io`), Pages가 'GitHub Actions'이고 `PAGES_ARTIFACT_ENABLED=true`일 때(H-20 전환 후):
  빌드 없이 이전 커밋의 `_site`를 다시 올리는 `rollback_deploy.yml`을 쓴다. 이 job도 `AUTOPILOT_PAUSED != 'true'`
  조건이 있으므로 hub만 먼저 해제하고 바로 실행한다.

  ```bash
  gh variable set AUTOPILOT_PAUSED -b false -R dream8837z/dream8837z.github.io
  gh workflow run rollback_deploy.yml -R dream8837z/dream8837z.github.io -f sha=<last-good-sha>
  ```

  H-20 전환 전(Pages가 main 브랜치에서 배포)에는 되돌리기 PR이 main에 머지되면 Pages가 그 상태로 다시 배포된다.
- pseo·devtool·microsaas: 배포 워크플로가 main push에서 돈다(`daily-pseo-deploy.yml`, `daily-toolforge-deploy.yml`,
  `daily-microsaas-deploy.yml`). 이 저장소들에는 아직 `rollback_deploy.yml`이 없으므로, 되돌리기 PR을 머지한 뒤
  해당 저장소의 `AUTOPILOT_PAUSED`를 해제하고 배포 워크플로를 한 번 실행한다.

  ```bash
  gh variable set AUTOPILOT_PAUSED -b false -R dream8837z/<repo>
  gh workflow run <deploy-workflow>.yml -R dream8837z/<repo> --ref main
  ```
- youtube-shorts·shopping_shorts: 배포 대상 페이지가 없다. 되돌리기 PR 머지로 끝난다.

## ③ 확인

```bash
# 변수 상태(일시정지 중이면 true, 해제 후 false)
for r in $REPOS; do printf '%s ' "$r"; gh variable get AUTOPILOT_PAUSED -R "dream8837z/$r"; done
# 동결 워크플로를 제외하고 진행·대기 중인 run이 0인지
for r in $REPOS; do
  n=$(gh run list -R "dream8837z/$r" --limit 100 --json databaseId,status,workflowDatabaseId \
      | jq --argjson skip "$(frozen_ids "$r")" '[.[] | select(.status=="in_progress" or .status=="queued") | select(.workflowDatabaseId as $w | $skip | index($w) | not)] | length')
  echo "$r active_runs=$n"
done
# 되돌리기가 main에 들어갔는지
git -C <repo> fetch origin main && git -C <repo> log --oneline -3 origin/main
# 재배포 run 결과
gh run list -R dream8837z/<repo> --workflow <deploy-workflow>.yml --limit 3 --json databaseId,status,conclusion,headSha
# 공개 페이지가 응답하는지
curl -sS -o /dev/null -w '%{http_code}\n' https://dream8837z.github.io/
```

관찰 기간(§7.6)에 실패, 변경 없는 실행 커밋, Pages 빌드 취소, `safe_push_dropped`가 하나라도 보이면 ①부터 다시 한다.
