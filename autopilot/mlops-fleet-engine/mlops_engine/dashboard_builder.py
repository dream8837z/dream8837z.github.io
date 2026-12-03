"""Operations HUD Dashboard Builder for MLOps Fleet HQ (ui-ux-pro-max + impeccable craft-floor)."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

ENGINE_DIR = Path(__file__).resolve().parent.parent
SITE_ROOT = ENGINE_DIR.parent.parent
DATA_DIR = ENGINE_DIR / "data"
DEFAULT_OUTPUT_HTML = SITE_ROOT / "mlops-hq" / "index.html"

SVG_ICONS = {
    "radar": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19.07 4.93A10 10 0 0 0 6.99 3.34"/><path d="M4 6h.01"/><path d="M2.29 9.62A10 10 0 1 0 21.31 8.35"/><path d="M16.24 7.76A6 6 0 1 0 8.23 16.67"/><path d="M12 18h.01"/><path d="M17.99 11.66A6 6 0 0 1 15.77 16.67"/><circle cx="12" cy="12" r="2"/><path d="m13.41 10.59 5.66-5.66"/></svg>',
    "check": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',
    "alert": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/></svg>',
    "lock": '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>',
    "globe": '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/></svg>',
    "external": '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>',
    "dna": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m10 16 1.5 1.5"/><path d="m14 8-1.5-1.5"/><path d="M15 2c-1.798 1.998-2.518 3.995-2.807 5.993"/><path d="m16.5 10.5 1 1"/><path d="m17 6-2.891-2.891"/><path d="M2 15c6.667-6 13.333 0 20-6"/><path d="m20 9 .891.891"/><path d="M3.109 14.109 4 15"/><path d="m6.5 12.5 1 1"/><path d="m7 18 2.891 2.891"/><path d="M9 22c1.798-1.998 2.518-3.995 2.807-5.993"/></svg>',
    "wrench": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>',
    "terminal": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="4 17 10 11 4 5"/><line x1="12" x2="20" y1="19" y2="19"/></svg>',
    "activity": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>',
}

HEALTH_META = {
    "HEALTHY": ("정상 가동", "badge-healthy"),
    "DEGRADED_AUTH": ("인증 갱신 필요", "badge-warn"),
    "DEGRADED_NETWORK": ("네트워크/차단 점검", "badge-danger"),
    "FAILING": ("실패 점검 필요", "badge-danger"),
    "STATIC_OR_LOCAL": ("로컬/정적 저장소", "badge-muted"),
}


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def _render_repo_rows(repos: List[Dict[str, Any]]) -> str:
    rows: List[str] = []
    for r in repos:
        health = r.get("health") or "STATIC_OR_LOCAL"
        label, badge_cls = HEALTH_META.get(health, ("상태 미상", "badge-muted"))
        filter_group = (
            "healthy"
            if health == "HEALTHY"
            else ("attention" if health in ("DEGRADED_AUTH", "DEGRADED_NETWORK", "FAILING") else "local")
        )
        vis_icon = SVG_ICONS["lock"] if r.get("private") else SVG_ICONS["globe"]
        vis_text = "Private" if r.get("private") else "Public"

        latest = r.get("latest_run") or {}
        wf_name = latest.get("name") or "GitHub Actions 없음"
        wf_conc = (latest.get("conclusion") or "none").upper()
        wf_time = (latest.get("created_at") or r.get("pushed_at") or "")[:16].replace("T", " ")
        wf_url = latest.get("html_url") or f"{r.get('html_url', '')}/actions"

        pass_pct = r.get("pass_rate_recent_pct")
        pass_display = f"{pass_pct:.0f}%" if isinstance(pass_pct, (int, float)) else "—"
        branch = r.get("default_branch") or "main"

        rows.append(
            f"""
            <tr data-group="{_esc(filter_group)}" data-name="{_esc(r.get('name', '').lower())}" data-desc="{_esc((r.get('description') or '').lower())}">
              <td>
                <div class="repo-cell">
                  <a class="repo-link" href="{_esc(r.get('html_url', '#'))}" target="_blank" rel="noopener noreferrer">{_esc(r.get('name', ''))}</a>
                  <span class="repo-vis">{vis_icon}<span>{_esc(vis_text)}</span></span>
                </div>
                <div class="repo-desc">{_esc((r.get('description') or '저장소 설명 없음')[:90])}</div>
              </td>
              <td><span class="badge {badge_cls}">{_esc(label)}</span></td>
              <td class="mono">{_esc(branch)}</td>
              <td>
                <div class="wf-name">{_esc(wf_name)}</div>
                <div class="mono muted-sm">{_esc(wf_conc)} · {_esc(wf_time or '—')}</div>
              </td>
              <td class="mono num-col">{_esc(pass_display)}</td>
              <td>
                <a class="action-link" href="{_esc(wf_url)}" target="_blank" rel="noopener noreferrer">
                  <span>로그 보기</span>{SVG_ICONS['external']}
                </a>
              </td>
            </tr>
            """
        )
    return "\n".join(rows)


def _render_weight_bars(shortform_policy: Dict[str, Any]) -> str:
    weights = shortform_policy.get("hook_category_weights") or {}
    if not weights:
        return '<p class="muted">학습된 훅 가중치 데이터가 아직 없습니다.</p>'
    items = sorted(weights.items(), key=lambda kv: kv[1], reverse=True)
    max_w = max((float(v) for _, v in items), default=1.35)
    bars: List[str] = []
    for k, v in items:
        pct = min(100.0, max(10.0, (float(v) / max(max_w, 1.0)) * 100.0))
        bars.append(
            f"""
            <div class="bar-row">
              <div class="bar-head">
                <span class="mono">{_esc(k)}</span>
                <span class="mono bar-val">{float(v):.2f}x</span>
              </div>
              <div class="bar-track" role="progressbar" aria-valuenow="{float(v):.2f}" aria-valuemin="0.8" aria-valuemax="1.4">
                <div class="bar-fill" style="width:{pct:.1f}%"></div>
              </div>
            </div>
            """
        )
    return "\n".join(bars)


def _render_ledger_rows(ledger: List[Dict[str, Any]]) -> str:
    if not ledger:
        return '<tr><td colspan="5" class="muted">진화 이력이 아직 없습니다.</td></tr>'
    rows: List[str] = []
    for item in ledger[:8]:
        rows.append(
            f"""
            <tr>
              <td class="mono">Gen {int(item.get('generation', 0))}</td>
              <td class="mono">v{int(item.get('policy_version', 0))}</td>
              <td class="mono">{float(item.get('fleet_health_score', 0)):.1f}%</td>
              <td class="mono">{_esc((item.get('evolved_at_kst') or '')[:16].replace('T', ' '))}</td>
              <td>{_esc(item.get('rationale', ''))}</td>
            </tr>
            """
        )
    return "\n".join(rows)


def _render_remediations(remediations: List[Dict[str, Any]]) -> str:
    if not remediations:
        return f"""
        <div class="remedy-empty">
          {SVG_ICONS['check']}
          <span>모든 클라우드 파이프라인 인증과 네트워크 상태가 정상입니다.</span>
        </div>
        """
    cards: List[str] = []
    for rem in remediations:
        sev = rem.get("severity") or "warn"
        badge_cls = "badge-danger" if sev == "danger" else "badge-warn"
        cards.append(
            f"""
            <article class="remedy-card">
              <div class="remedy-top">
                <div class="remedy-title">
                  {SVG_ICONS['alert']}
                  <strong>{_esc(rem.get('repo', ''))}</strong>
                </div>
                <span class="badge {badge_cls} mono">{_esc(rem.get('secret_name', ''))}</span>
              </div>
              <p class="remedy-summary">{_esc(rem.get('summary', ''))}</p>
              <p class="remedy-action">조치 방법: {_esc(rem.get('action', ''))}</p>
              <a class="btn-outline" href="{_esc(rem.get('secrets_url', '#'))}" target="_blank" rel="noopener noreferrer">
                <span>GitHub Secrets 바로 열기</span>{SVG_ICONS['external']}
              </a>
            </article>
            """
        )
    return "\n".join(cards)


def _render_vembit_panel(vembit: Optional[Dict[str, Any]]) -> str:
    if not vembit:
        return '<div class="panel"><p class="muted">Vembit BTCUSD 텔레메트리 대기 중입니다.</p></div>'

    acct = vembit.get("account") or {}
    ticker = vembit.get("ticker") or {}
    sig = vembit.get("signal") or {}
    limits = vembit.get("risk_limits") or {}
    paper = vembit.get("paper_stats") or {}
    pol = vembit.get("policy") or {}

    mode = vembit.get("execution_mode") or "PAPER_FALLBACK"
    mode_badge = "badge-healthy" if mode == "LIVE_APPROVED" else ("badge-danger" if mode == "BLOCKED" else "badge-warn")
    price = float(ticker.get("price") or 0.0)
    chg = float(ticker.get("change24h") or 0.0)
    chg_sign = "+" if chg >= 0 else ""

    return f"""
    <div class="kpi-grid" style="margin-bottom:14px;">
      <article class="kpi-card">
        <div class="kpi-label">Vembit BTCUSD 현재가</div>
        <div class="kpi-value mono">${price:,.2f}</div>
        <div class="kpi-sub mono">24h {chg_sign}{chg:.2f}% · 레짐 {_esc(sig.get('regime', '—'))}</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">실행 모드 &amp; 계좌 잔고</div>
        <div class="kpi-value mono">${float(acct.get('available', 0.0)):,.2f}</div>
        <div class="kpi-sub"><span class="badge {mode_badge} mono">{_esc(mode)}</span></div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">최신 1h AI 시그널</div>
        <div class="kpi-value accent mono">{_esc((sig.get('action') or 'hold').upper())}</div>
        <div class="kpi-sub mono">신뢰도 {float(sig.get('confidence', 0.0)):.2f} · R:R {float(sig.get('rr_ratio', 0.0)):.2f}</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">리스크 가드 &amp; 학습 세대</div>
        <div class="kpi-value mono">Gen {int(pol.get('generation', 0))}</div>
        <div class="kpi-sub mono">최대 {int(limits.get('policy_leverage', 3))}x · 한도 ${float(limits.get('policy_margin_usd', 10.0)):.0f} · 승 {int(paper.get('wins', 0))}/패 {int(paper.get('losses', 0))}</div>
      </article>
    </div>
    <div class="panel">
      <div class="remedy-top" style="margin-bottom:8px;">
        <strong>실시간 판단 근거 &amp; SL/TP 설정</strong>
        <span class="mono muted-sm">갱신: {_esc((vembit.get('updated_at_kst') or '')[:19].replace('T', ' '))} KST</span>
      </div>
      <p class="muted" style="margin-bottom:6px;">{_esc(vembit.get('execution_reason') or '')}</p>
      <p class="mono muted-sm" style="margin:0;">{_esc(sig.get('reason') or '')} · SL=${_esc(sig.get('sl_price') or '—')} · TP=${_esc(sig.get('tp_price') or '—')} · 하드캡(≤{int(limits.get('hard_max_leverage', 5))}x / ≤${float(limits.get('hard_max_margin_usd', 50.0)):.0f} / SL·TP 필수)</p>
    </div>
    """


def build_dashboard(
    telemetry: Dict[str, Any],
    policy: Dict[str, Any],
    ledger: List[Dict[str, Any]],
    output_html: Optional[Path] = None,
) -> Path:
    """Render the complete MLOps Operations HUD HTML page."""
    out_path = output_html or DEFAULT_OUTPUT_HTML
    out_path.parent.mkdir(parents=True, exist_ok=True)

    metrics = policy.get("last_metrics") or {}
    repos = telemetry.get("repos") or []
    remediations = telemetry.get("remediations") or []
    learning = telemetry.get("learning_artifacts") or {}
    shortform_policy = learning.get("shortform_policy") or {}
    vembit_btc = learning.get("vembit_btc")
    vembit_state_file = SITE_ROOT / "autopilot" / "vembit-btc-autopilot" / "data" / "vembit_state.json"
    if vembit_state_file.exists():
        try:
            vembit_btc = json.loads(vembit_state_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    collected_utc = telemetry.get("collected_at_utc") or ""
    collected_kst = (telemetry.get("collected_at_kst") or "").replace("T", " ")[:19]
    health_score = float(metrics.get("fleet_health_score", 0.0))
    pass_rate = float(metrics.get("pass_rate_recent_pct", 0.0))
    active_cloud = int(metrics.get("active_cloud_pipelines", 0))
    attention_cnt = int(metrics.get("attention_count", 0))
    stale_hrs = int(policy.get("stale_threshold_hours", 12))

    html_doc = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Autopilot MLOps HQ — 15개 프로젝트 통합 관제 및 자가진화</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;500;600;700&family=Fira+Sans:wght@400;500;600;700&family=Noto+Sans+KR:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --bg: #0D1117;
      --surface: #161B22;
      --card: #182424;
      --card-alt: #131B24;
      --border: #30363D;
      --text: #E6EDF3;
      --muted: #94A3B8;
      --primary: #00FF41;
      --healthy: #10B981;
      --warn: #F59E0B;
      --danger: #EF4444;
      --radius: 12px;
      --font-sans: 'Fira Sans', 'Pretendard', 'Noto Sans KR', -apple-system, BlinkMacSystemFont, sans-serif;
      --font-mono: 'Fira Code', ui-monospace, SFMono-Regular, Menlo, monospace;
    }}
    * {{ box-sizing: border-box; }}
    ::selection {{ background: rgba(0, 255, 65, 0.22); color: #E6EDF3; }}
    ::-webkit-scrollbar {{ width: 9px; height: 9px; }}
    ::-webkit-scrollbar-track {{ background: var(--bg); }}
    ::-webkit-scrollbar-thumb {{ background: var(--border); border-radius: 6px; }}
    ::-webkit-scrollbar-thumb:hover {{ background: #484F58; }}
    html {{ color-scheme: dark; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: var(--font-sans);
      line-height: 1.55;
      font-size: 15px;
      -webkit-font-smoothing: antialiased;
    }}
    a {{ color: inherit; }}
    :focus-visible {{
      outline: 2px solid var(--primary);
      outline-offset: 2px;
    }}
    .mono {{
      font-family: var(--font-mono);
      font-variant-numeric: tabular-nums;
    }}
    .wrap {{
      max-width: 1360px;
      margin: 0 auto;
      padding: 28px 20px 72px;
    }}
    .hud-header {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      padding-bottom: 20px;
      margin-bottom: 24px;
      border-bottom: 1px solid var(--border);
    }}
    .brand-row {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}
    .brand-icon {{
      width: 40px;
      height: 40px;
      display: grid;
      place-items: center;
      border-radius: 10px;
      background: rgba(0, 255, 65, 0.1);
      border: 1px solid rgba(0, 255, 65, 0.35);
      color: var(--primary);
      flex-shrink: 0;
    }}
    h1 {{
      margin: 0;
      font-size: clamp(1.35rem, 2.2vw, 1.8rem);
      font-weight: 700;
      letter-spacing: -0.02em;
    }}
    .subtitle {{
      margin: 4px 0 0;
      color: var(--muted);
      font-size: 0.9rem;
    }}
    .header-meta {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
    }}
    .freshness-pill {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 7px 12px;
      border-radius: 999px;
      background: var(--surface);
      border: 1px solid var(--border);
      font-size: 0.82rem;
      color: var(--text);
    }}
    .dot {{
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--primary);
      box-shadow: 0 0 8px rgba(0, 255, 65, 0.65);
    }}
    .dot.stale {{
      background: var(--warn);
      box-shadow: 0 0 8px rgba(245, 158, 11, 0.65);
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin-bottom: 28px;
    }}
    @media (max-width: 980px) {{
      .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    }}
    @media (max-width: 540px) {{
      .kpi-grid {{ grid-template-columns: 1fr; }}
    }}
    .kpi-card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px;
    }}
    .kpi-label {{
      font-size: 0.82rem;
      color: var(--muted);
      font-weight: 500;
    }}
    .kpi-value {{
      margin-top: 8px;
      font-size: 1.85rem;
      font-weight: 700;
      color: var(--text);
      line-height: 1.15;
    }}
    .kpi-value.accent {{ color: var(--primary); }}
    .kpi-sub {{
      margin-top: 6px;
      font-size: 0.82rem;
      color: var(--muted);
    }}
    section {{
      margin-top: 32px;
    }}
    h2 {{
      margin: 0 0 14px;
      font-size: 1.2rem;
      font-weight: 600;
      display: flex;
      align-items: center;
      gap: 8px;
    }}
    .toolbar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 14px;
    }}
    .filter-group {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .filter-btn {{
      cursor: pointer;
      background: var(--surface);
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 14px;
      font-size: 0.86rem;
      font-weight: 600;
      font-family: var(--font-sans);
      min-height: 40px;
      transition: border-color 180ms ease, color 180ms ease, background 180ms ease;
    }}
    .filter-btn:hover {{
      color: var(--text);
      border-color: #484F58;
    }}
    .filter-btn.active {{
      background: rgba(0, 255, 65, 0.12);
      color: var(--primary);
      border-color: rgba(0, 255, 65, 0.45);
    }}
    .search-input {{
      background: var(--surface);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 14px;
      min-height: 40px;
      min-width: 240px;
      font-size: 0.9rem;
      font-family: var(--font-sans);
    }}
    .search-input::placeholder {{ color: var(--muted); }}
    .table-panel {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      overflow-x: auto;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.88rem;
    }}
    th, td {{
      padding: 13px 16px;
      border-bottom: 1px solid var(--border);
      text-align: left;
      vertical-align: middle;
    }}
    th {{
      background: #12171D;
      color: var(--muted);
      font-weight: 600;
      font-size: 0.8rem;
      white-space: nowrap;
    }}
    tr:last-child td {{ border-bottom: none; }}
    tr:hover td {{ background: rgba(255, 255, 255, 0.02); }}
    .repo-cell {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }}
    .repo-link {{
      font-weight: 600;
      text-decoration: none;
      color: var(--text);
    }}
    .repo-link:hover {{ color: var(--primary); text-decoration: underline; text-underline-offset: 3px; }}
    .repo-vis {{
      display: inline-flex;
      align-items: center;
      gap: 4px;
      font-size: 0.76rem;
      color: var(--muted);
      padding: 2px 7px;
      border-radius: 999px;
      border: 1px solid var(--border);
    }}
    .repo-desc {{
      color: var(--muted);
      font-size: 0.8rem;
      margin-top: 3px;
      max-width: 48ch;
    }}
    .wf-name {{ font-weight: 500; }}
    .muted-sm {{ color: var(--muted); font-size: 0.78rem; margin-top: 2px; }}
    .num-col {{ white-space: nowrap; font-weight: 600; }}
    .badge {{
      display: inline-flex;
      align-items: center;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 600;
      white-space: nowrap;
      border: 1px solid transparent;
    }}
    .badge-healthy {{
      background: rgba(16, 185, 129, 0.14);
      color: #34D399;
      border-color: rgba(16, 185, 129, 0.35);
    }}
    .badge-warn {{
      background: rgba(245, 158, 11, 0.14);
      color: #FBBF24;
      border-color: rgba(245, 158, 11, 0.38);
    }}
    .badge-danger {{
      background: rgba(239, 68, 68, 0.14);
      color: #F87171;
      border-color: rgba(239, 68, 68, 0.38);
    }}
    .badge-muted {{
      background: rgba(148, 163, 184, 0.12);
      color: var(--muted);
      border-color: var(--border);
    }}
    .action-link {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 6px 10px;
      border-radius: 7px;
      border: 1px solid var(--border);
      text-decoration: none;
      font-size: 0.8rem;
      color: var(--text);
      white-space: nowrap;
      transition: border-color 180ms ease, color 180ms ease;
    }}
    .action-link:hover {{ border-color: var(--primary); color: var(--primary); }}
    .split-grid {{
      display: grid;
      grid-template-columns: 1fr 1.35fr;
      gap: 18px;
      align-items: start;
    }}
    @media (max-width: 960px) {{
      .split-grid {{ grid-template-columns: 1fr; }}
    }}
    .panel {{
      background: var(--card-alt);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px;
    }}
    .panel h3 {{
      margin: 0 0 10px;
      font-size: 1rem;
      font-weight: 600;
    }}
    .muted {{ color: var(--muted); font-size: 0.88rem; margin: 0 0 14px; }}
    .bar-row {{ margin-bottom: 12px; }}
    .bar-row:last-child {{ margin-bottom: 0; }}
    .bar-head {{
      display: flex;
      justify-content: space-between;
      font-size: 0.82rem;
      margin-bottom: 5px;
    }}
    .bar-val {{ color: var(--primary); font-weight: 600; }}
    .bar-track {{
      height: 8px;
      border-radius: 999px;
      background: #0B1017;
      border: 1px solid var(--border);
      overflow: hidden;
    }}
    .bar-fill {{
      height: 100%;
      background: linear-gradient(90deg, var(--healthy), var(--primary));
      border-radius: 999px;
    }}
    .remedy-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 14px;
    }}
    .remedy-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }}
    .remedy-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }}
    .remedy-title {{
      display: flex;
      align-items: center;
      gap: 8px;
      color: var(--text);
    }}
    .remedy-summary {{
      margin: 0;
      font-size: 0.88rem;
      color: var(--text);
    }}
    .remedy-action {{
      margin: 0;
      font-size: 0.83rem;
      color: var(--muted);
    }}
    .btn-outline {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      align-self: flex-start;
      padding: 8px 13px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--card-alt);
      text-decoration: none;
      font-size: 0.83rem;
      font-weight: 600;
      min-height: 40px;
      transition: border-color 180ms ease, color 180ms ease;
    }}
    .btn-outline:hover {{ border-color: var(--primary); color: var(--primary); }}
    .remedy-empty {{
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 16px;
      border-radius: var(--radius);
      background: rgba(16, 185, 129, 0.1);
      border: 1px solid rgba(16, 185, 129, 0.35);
      color: #34D399;
      font-weight: 500;
    }}
    .cli-box {{
      margin-top: 16px;
      padding: 14px 16px;
      border-radius: var(--radius);
      background: #090D13;
      border: 1px solid var(--border);
      font-size: 0.84rem;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }}
    @media (prefers-reduced-motion: reduce) {{
      *, *::before, *::after {{
        transition-duration: 0.001ms !important;
        animation-duration: 0.001ms !important;
      }}
    }}
  </style>
</head>
<body>
  <main class="wrap">
    <header class="hud-header">
      <div class="brand-row">
        <div class="brand-icon">{SVG_ICONS['radar']}</div>
        <div>
          <h1>Autopilot MLOps HQ</h1>
          <p class="subtitle">15개 복구 프로젝트 · 무인 클라우드 스케줄 · 자가진화 정책 관제</p>
        </div>
      </div>
      <div class="header-meta">
        <div class="freshness-pill" id="freshness-pill" data-utc="{_esc(collected_utc)}" data-stale-hours="{stale_hrs}">
          <span class="dot" id="freshness-dot"></span>
          <span class="mono" id="freshness-label">수집 시각: {_esc(collected_kst)} KST</span>
        </div>
        <a class="action-link" href="../index.html">메인 허브로 돌아가기</a>
      </div>
    </header>

    <section class="kpi-grid" aria-label="핵심 운영 지표">
      <article class="kpi-card">
        <div class="kpi-label">전체 플릿 건강도</div>
        <div class="kpi-value accent mono">{health_score:.1f}%</div>
        <div class="kpi-sub mono">목표 {float(policy.get('health_target_pct', 85.0)):.1f}% · 총 {len(repos)}개 저장소</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">활성 클라우드 파이프라인</div>
        <div class="kpi-value mono">{active_cloud} / {len(repos)}</div>
        <div class="kpi-sub mono">정상 {int(metrics.get('healthy_pipelines', 0))} · 로컬/정적 {int(metrics.get('static_or_local_count', 0))}</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">최근 워크플로우 통과율</div>
        <div class="kpi-value mono">{pass_rate:.1f}%</div>
        <div class="kpi-sub mono">최근 실행 {int(metrics.get('total_recent_runs_sampled', 0))}건 표본</div>
      </article>
      <article class="kpi-card">
        <div class="kpi-label">MLOps 자가진화 세대</div>
        <div class="kpi-value mono">Gen {int(policy.get('generation', 1))}</div>
        <div class="kpi-sub mono">조치 필요 {attention_cnt}건 · 주기 {int(policy.get('evolution_cadence_hours', 6))}h</div>
      </article>
    </section>

    <section aria-labelledby="fleet-heading">
      <h2 id="fleet-heading">{SVG_ICONS['terminal']}<span>전체 프로젝트 실시간 상태 매트릭스</span></h2>
      <div class="toolbar">
        <div class="filter-group" role="group" aria-label="상태별 필터">
          <button type="button" class="filter-btn active" data-filter="all">전체 ({len(repos)})</button>
          <button type="button" class="filter-btn" data-filter="healthy">정상 ({int(metrics.get('healthy_pipelines', 0))})</button>
          <button type="button" class="filter-btn" data-filter="attention">조치 필요 ({attention_cnt})</button>
          <button type="button" class="filter-btn" data-filter="local">로컬/정적 ({int(metrics.get('static_or_local_count', 0))})</button>
        </div>
        <input type="search" id="repo-search" class="search-input" placeholder="저장소 이름 또는 설명 검색..." aria-label="저장소 검색" />
      </div>
      <div class="table-panel">
        <table>
          <thead>
            <tr>
              <th>저장소</th>
              <th>상태</th>
              <th>브랜치</th>
              <th>최근 워크플로우</th>
              <th>통과율</th>
              <th>실행 로그</th>
            </tr>
          </thead>
          <tbody id="fleet-tbody">
            {_render_repo_rows(repos)}
          </tbody>
        </table>
      </div>
    </section>

    <section aria-labelledby="evolution-heading">
      <h2 id="evolution-heading">{SVG_ICONS['dna']}<span>자가학습 · 정책 진화 체계 (Bounded MLOps)</span></h2>
      <div class="split-grid">
        <div class="panel">
          <h3>숏폼 에이전시 학습 가중치 (v{int(shortform_policy.get('policy_version', 0))})</h3>
          <p class="muted">{_esc(shortform_policy.get('last_expert_summary') or '최근 진화 요약 대기 중')}</p>
          {_render_weight_bars(shortform_policy)}
        </div>
        <div class="panel">
          <h3>플릿 MLOps 진화 원장 (최근 세대)</h3>
          <p class="muted">{_esc(policy.get('last_rationale') or '')}</p>
          <div class="table-panel">
            <table>
              <thead>
                <tr>
                  <th>세대</th>
                  <th>버전</th>
                  <th>건강도</th>
                  <th>진화 시각 (KST)</th>
                  <th>자율 조정 내역</th>
                </tr>
              </thead>
              <tbody>
                {_render_ledger_rows(ledger)}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <section aria-labelledby="vembit-heading">
      <h2 id="vembit-heading">{SVG_ICONS['activity']}<span>Vembit BTCUSD 자율 트레이딩 &amp; 리스크 가드</span></h2>
      {_render_vembit_panel(vembit_btc)}
    </section>

    <section aria-labelledby="remedy-heading">
      <h2 id="remedy-heading">{SVG_ICONS['wrench']}<span>무인 자가진단 및 외부 Secret 복구 가이드</span></h2>
      <div class="remedy-grid">
        {_render_remediations(remediations)}
      </div>
      <div class="cli-box">
        <div>
          <strong>로컬 통합 제어 CLI</strong>
          <div class="muted-sm">전체 테스트·플릿 상태 동기화·대시보드 프리뷰를 한 줄로 실행합니다.</div>
        </div>
        <code class="mono">~/projects/autopilot-ctl.sh status</code>
      </div>
    </section>
  </main>

  <script>
    (function () {{
      var pill = document.getElementById('freshness-pill');
      var dot = document.getElementById('freshness-dot');
      var label = document.getElementById('freshness-label');
      if (pill && pill.dataset.utc) {{
        var ts = Date.parse(pill.dataset.utc);
        var limitHrs = Number(pill.dataset.staleHours || 12);
        if (!isNaN(ts)) {{
          var ageHrs = (Date.now() - ts) / 3600000;
          if (ageHrs > limitHrs) {{
            dot.classList.add('stale');
            label.textContent += ' · STALE (' + ageHrs.toFixed(1) + 'h 경과)';
          }} else {{
            label.textContent += ' · LIVE';
          }}
        }}
      }}

      var activeFilter = 'all';
      var searchInput = document.getElementById('repo-search');
      var rows = Array.prototype.slice.call(document.querySelectorAll('#fleet-tbody tr'));
      var buttons = Array.prototype.slice.call(document.querySelectorAll('.filter-btn'));

      function applyFilters() {{
        var q = (searchInput ? searchInput.value : '').trim().toLowerCase();
        rows.forEach(function (tr) {{
          var groupOk = activeFilter === 'all' || tr.dataset.group === activeFilter;
          var textOk = !q || (tr.dataset.name || '').indexOf(q) >= 0 || (tr.dataset.desc || '').indexOf(q) >= 0;
          tr.style.display = (groupOk && textOk) ? '' : 'none';
        }});
      }}

      buttons.forEach(function (btn) {{
        btn.addEventListener('click', function () {{
          activeFilter = btn.dataset.filter || 'all';
          buttons.forEach(function (b) {{ b.classList.remove('active'); }});
          btn.classList.add('active');
          applyFilters();
        }});
      }});

      if (searchInput) {{
        searchInput.addEventListener('input', applyFilters);
      }}
    }})();
  </script>
</body>
</html>
"""
    out_path.write_text(html_doc, encoding="utf-8")
    return out_path
