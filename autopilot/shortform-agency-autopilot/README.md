# 숏폼랩 제작 엔진 (shortform-agency)

숏폼랩(`/shortform-agency/`) 공개 페이지와 제작용 내부 도구를 만드는 엔진입니다. 공개 페이지는 `agency_engine/site_templates.py`가 허브와 같은 템플릿으로 렌더링하고, 제작 결과물은 `output/`에 쌓이며 저장소에는 커밋하지 않습니다.

## 구성

1. `hooks_library.py`: 업종, 주제, 비교 대상을 넣으면 영상 첫 문장 후보를 골라 줍니다.
2. `script_planner.py`: 첫 문장, 궁금증, 핵심 설명, 문의 안내 순서로 대본 초안을 만듭니다.
3. `video_autocutter.py`: 무음 구간과 다시 찍은 구간을 찾아 컷 편집 초안, 자막 파일(`.srt`), CapCut·Premiere용 프로젝트 파일을 만듭니다. 최종본은 사람이 검수합니다.
4. `site_templates.py`: 랜딩, 업종별 점검표, 업종별 가이드(`data/topic_matrix.json`, 주 1~2회 게시), sitemap을 렌더링합니다. 게시 전 의료광고·변호사 광고 금지 표현과 공통 카피 규칙(`scripts/lint_copy.py`)을 검사합니다.
5. `promo_autopilot.py`: 채널별 게시 문구 초안과 UTM 링크를 만듭니다. 문구는 같은 카피 규칙을 따르고, 실제 게시는 `DRY_RUN`이 아닐 때만 합니다.

## 실행

```bash
cd autopilot/shortform-agency-autopilot
DRY_RUN=true .venv/bin/python -m agency_engine run
.venv/bin/python -m unittest discover -s tests -t . -v
```
