# 사이트 점검 엔진 (ai-company)

허브와 계산기 사이트의 HTML, sitemap.xml, robots.txt, ads.txt, llms.txt, JSON-LD를 읽어 점검 결과와 개선 제안서를 만드는 내부 도구입니다. 공개 페이지가 아니며, 결과물은 `output/`에 쌓이고 저장소에는 커밋하지 않습니다.

## 구성

1. `workspace_bootstrapper.py`: 작업용 설정 파일 초안(`output/claude_starter_pack/`)을 만듭니다. 실제 설정 파일은 사람이 검토한 뒤에만 반영합니다.
2. `security_guard.py`: 부서별 읽기·쓰기 범위를 `permissions_policy.json`으로 제한하고, `.env`와 시크릿 파일 접근, 파괴적 명령을 막습니다.
3. `company_engine/departments/`: 기획(SEO 점검과 우선순위 목록), 개발(깨진 링크 점검, `<head>` 수정 제안서), 디자인(카드 이미지 초안), 문의 분류(사람 승인이 필요한 건 표시), 마케팅(게시 문구 초안) 작업을 나눠 처리합니다.
4. `master_verifier.py`: 각 작업 결과 파일을 다시 열어 존재 여부, 크기, 해시, JSON 형식, 이미지 크기를 확인하고, 확인되지 않은 결과는 `UNVERIFIED_REJECTED`로 표시합니다.
5. `economics_auditor.py`, `studio_builder.py`: 실행 비용 기록과 내부 현황 페이지(`output/studio/index.html`)를 만듭니다.

## 실행

```bash
cd autopilot/ai-company-autopilot
.venv/bin/python -m company_engine run      # 점검 전체 실행
.venv/bin/python -m company_engine verify   # 결과 재검증만 실행
.venv/bin/python -m unittest discover -s tests -t . -v
```
