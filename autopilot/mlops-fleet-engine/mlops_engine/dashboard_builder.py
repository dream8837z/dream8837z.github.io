"""Revenue-First Operations & MLOps Command Center HTML Builder (Sidebar + 5 Tabs + Dark/Light)."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

ENGINE_DIR = Path(__file__).resolve().parent.parent
SITE_ROOT = ENGINE_DIR.parent.parent
DATA_DIR = ENGINE_DIR / "data"
DEFAULT_OUTPUT_HTML = SITE_ROOT / "mlops-hq" / "index.html"

SVG = {
    "brand": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2v20"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>',
    "revenue": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/></svg>',
    "globe": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/></svg>',
    "terminal": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="4 17 10 11 4 5"/><line x1="12" x2="20" y1="19" y2="19"/></svg>',
    "activity": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>',
    "dna": '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 15c6.667-6 13.333 0 20-6"/><path d="M9 22c1.798-1.998 2.518-3.995 2.807-5.993"/><path d="M15 2c-1.798 1.998-2.518 3.995-2.807 5.993"/><path d="m17 6-2.891-2.891"/><path d="m7 18 2.891 2.891"/></svg>',
    "sun": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/></svg>',
    "menu": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="4" x2="20" y1="6" y2="6"/><line x1="4" x2="20" y1="12" y2="12"/><line x1="4" x2="20" y1="18" y2="18"/></svg>',
    "external": '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>',
    "check": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',
    "alert": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/></svg>',
    "lock": '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>',
    "shield": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/></svg>',
}

HEALTH_META = {
    "HEALTHY": ("정상 가동", "badge-ok"),
    "DEGRADED_AUTH": ("인증 점검", "badge-warn"),
    "DEGRADED_NETWORK": ("네트워크 점검", "badge-danger"),
    "FAILING": ("실패 점검", "badge-danger"),
}


def _esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def _build_sparkline_svg(values: List[float], color: str = "var(--accent)", height: int = 58, width: int = 320) -> str:
    if len(values) < 2:
        return f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" aria-hidden="true"><line x1="0" y1="{height//2}" x2="{width}" y2="{height//2}" stroke="var(--border)" stroke-dasharray="4 4"/></svg>'
    lo = min(values)
    hi = max(values)
    span = (hi - lo) or 1.0
    pad = 6
    pts: List[str] = []
    for i, v in enumerate(values):
        x = pad + (i / (len(values) - 1)) * (width - pad * 2)
        y = height - pad - ((v - lo) / span) * (height - pad * 2)
        pts.append(f"{x:.1f},{y:.1f}")
    poly = " ".join(pts)
    area = f"{pad},{height-pad} {poly} {width-pad},{height-pad}"
    return (
        f'<svg class="sparkline" viewBox="0 0 {width} {height}" preserveAspectRatio="none" aria-hidden="true">'
        f'<polygon points="{area}" fill="{color}" fill-opacity="0.12" />'
        f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />'
        f'</svg>'
    )


def _render_portfolio_cards(repos: List[Dict[str, Any]], vembit: Optional[Dict[str, Any]]) -> str:
    cards: List[str] = []
    for r in repos:
        health = r.get("health") or "HEALTHY"
        label, cls = HEALTH_META.get(health, ("정상 가동", "badge-ok"))
        tags_html = "".join(f'<span class="tag">{_esc(t)}</span>' for t in (r.get("revenue_tags") or []))
        pass_pct = r.get("pass_rate_recent_pct")
        pass_str = f"{pass_pct:.0f}%" if isinstance(pass_pct, (int, float)) else "—"
        deploy_url = r.get("deploy_url") or r.get("html_url") or "#"
        cards.append(
            f"""
            <article class="card portfolio-card">
              <div class="card-top">
                <strong class="card-title">{_esc(r.get('display_name') or r.get('name'))}</strong>
                <span class="badge {cls}">{_esc(label)}</span>
              </div>
              <p class="card-desc">{_esc(r.get('role') or r.get('description') or '')}</p>
              <div class="tag-row">{tags_html}</div>
              <div class="card-foot">
                <span class="mono muted-sm">통과율 {pass_str}</span>
                <a class="link-btn" href="{_esc(deploy_url)}" target="_blank" rel="noopener noreferrer">
                  <span>바로 열기</span>{SVG['external']}
                </a>
              </div>
            </article>
            """
        )

    if vembit:
        price = float((vembit.get("ticker") or {}).get("price") or 0.0)
        mode = vembit.get("execution_mode") or "PAPER_FALLBACK"
        m_cls = "badge-ok" if mode == "LIVE_APPROVED" else "badge-warn"
        cards.append(
            f"""
            <article class="card portfolio-card">
              <div class="card-top">
                <strong class="card-title">Vembit BTCUSD 자율 트레이딩</strong>
                <span class="badge {m_cls} mono">{_esc(mode)}</span>
              </div>
              <p class="card-desc">1시간봉 EMA·RSI·ATR 자동매매 + 하드캡(≤5x / ≤$50 / SL·TP 필수) + 페이퍼 자가진화</p>
              <div class="tag-row"><span class="tag">BTCUSD ${price:,.0f}</span><span class="tag">Upbit · Binance 연동</span></div>
              <div class="card-foot">
                <span class="mono muted-sm">Gen {int((vembit.get('policy') or {}).get('generation', 0))}</span>
                <button type="button" class="link-btn tab-jump" data-jump="bitcoin">트레이딩 탭 보기</button>
              </div>
            </article>
            """
        )
    return "\n".join(cards)


def _render_deployment_rows(deployments: List[Dict[str, Any]]) -> str:
    rows: List[str] = []
    for d in deployments:
        ok = bool(d.get("ok"))
        code = int(d.get("status_code") or 0)
        lat = int(d.get("latency_ms") or 0)
        badge_cls = "badge-ok" if ok else "badge-danger"
        status_txt = f"HTTP {code} 정상" if ok else (d.get("error") or f"HTTP {code} 오류")
        tags = "".join(f'<span class="tag">{_esc(t)}</span>' for t in (d.get("revenue_tags") or []))
        rows.append(
            f"""
            <tr>
              <td>
                <div class="fw-600">{_esc(d.get('name'))}</div>
                <div class="mono muted-sm">{_esc(d.get('url'))}</div>
              </td>
              <td><span class="badge {badge_cls} mono">{_esc(status_txt)}</span></td>
              <td class="mono">{lat} ms</td>
              <td><div class="tag-row">{tags}</div></td>
              <td class="mono muted-sm">{_esc(d.get('repo'))}</td>
              <td>
                <a class="link-btn" href="{_esc(d.get('url'))}" target="_blank" rel="noopener noreferrer">
                  <span>방문</span>{SVG['external']}
                </a>
              </td>
            </tr>
            """
        )
    return "\n".join(rows)


def _render_workflow_rows(repos: List[Dict[str, Any]]) -> str:
    rows: List[str] = []
    for r in repos:
        health = r.get("health") or "HEALTHY"
        label, badge_cls = HEALTH_META.get(health, ("정상 가동", "badge-ok"))
        fgroup = "healthy" if health == "HEALTHY" else "attention"
        runs = r.get("recent_runs") or []
        latest = runs[0] if runs else {}
        wf_name = latest.get("name") or "Workflow"
        wf_time = (latest.get("created_at") or r.get("pushed_at") or "")[:16].replace("T", " ")
        wf_url = latest.get("html_url") or f"{r.get('html_url', '#')}/actions"

        # Recent run status dots (up to 6)
        dots: List[str] = []
        for run in runs[:6]:
            c = (run.get("conclusion") or "").lower()
            dot_cls = "dot-ok" if c == "success" else ("dot-bad" if c in ("failure", "timed_out") else "dot-warn")
            title = f"{run.get('name', '')}: {c or run.get('status', '')}"
            dots.append(f'<span class="run-dot {dot_cls}" title="{_esc(title)}"></span>')
        dots_html = "".join(dots) or '<span class="muted-sm">—</span>'

        # Job timeline pills from latest distinct runs
        job_pills: List[str] = []
        seen_jobs = set()
        for run in runs[:3]:
            for j in run.get("jobs") or []:
                jname = j.get("name") or "job"
                if jname in seen_jobs:
                    continue
                seen_jobs.add(jname)
                jc = (j.get("conclusion") or "").lower()
                jcls = "job-ok" if jc == "success" else ("job-bad" if jc == "failure" else "job-warn")
                dur = f" {j['duration_sec']}s" if j.get("duration_sec") is not None else ""
                job_pills.append(f'<span class="job-pill {jcls} mono">{_esc(jname)}{dur}</span>')
        jobs_html = "".join(job_pills[:4]) or '<span class="muted-sm">Job 기록 대기</span>'

        vis = "Private" if r.get("private") else "Public"
        pass_pct = r.get("pass_rate_recent_pct")
        pass_disp = f"{pass_pct:.0f}%" if isinstance(pass_pct, (int, float)) else "—"

        rows.append(
            f"""
            <tr data-group="{_esc(fgroup)}" data-name="{_esc((r.get('name','') + ' ' + r.get('display_name','')).lower())}">
              <td>
                <div class="card-top" style="justify-content:flex-start;gap:8px;">
                  <a class="repo-link" href="{_esc(r.get('html_url','#'))}" target="_blank" rel="noopener noreferrer">{_esc(r.get('name'))}</a>
                  <span class="tag">{_esc(vis)}</span>
                </div>
                <div class="muted-sm">{_esc(r.get('display_name'))}</div>
              </td>
              <td><span class="badge {badge_cls}">{_esc(label)}</span></td>
              <td>
                <div class="fw-600">{_esc(wf_name)}</div>
                <div class="mono muted-sm">{_esc(wf_time or '—')}</div>
                <div class="dot-strip">{dots_html}</div>
              </td>
              <td><div class="job-strip">{jobs_html}</div></td>
              <td class="mono fw-600">{pass_disp}</td>
              <td>
                <a class="link-btn" href="{_esc(wf_url)}" target="_blank" rel="noopener noreferrer">
                  <span>실행 로그</span>{SVG['external']}
                </a>
              </td>
            </tr>
            """
        )
    return "\n".join(rows)


def _render_diagnostics(diagnostics: List[Dict[str, Any]]) -> str:
    cards: List[str] = []
    for d in diagnostics:
        ok = d.get("status") == "OK"
        cls = "badge-ok" if ok else "badge-danger"
        icon = SVG["check"] if ok else SVG["alert"]
        cards.append(
            f"""
            <article class="card diag-card">
              <div class="card-top">
                <div class="inline-row">{icon}<strong>{_esc(d.get('repo'))}</strong></div>
                <span class="badge {cls} mono">{_esc(d.get('status'))}</span>
              </div>
              <div class="muted-sm mono">{_esc(d.get('workflow'))} · 실패 단계: {_esc(d.get('failed_step'))}</div>
              <p class="card-desc">{_esc(d.get('root_cause'))}</p>
              <div class="card-foot">
                <span class="muted-sm">{_esc(d.get('remediation'))}</span>
                <a class="link-btn" href="{_esc(d.get('actions_url'))}" target="_blank" rel="noopener noreferrer">
                  <span>Actions</span>{SVG['external']}
                </a>
              </div>
            </article>
            """
        )
    return "\n".join(cards)


def _render_kakao_reports(kakao_reports: List[Dict[str, Any]]) -> str:
    if not kakao_reports:
        return '<p class="muted">카카오톡 18:00 KST 리포트 실행 이력이 아직 없습니다.</p>'
    items: List[str] = []
    for k in kakao_reports:
        ok = (k.get("conclusion") or "").lower() == "success"
        cls = "badge-ok" if ok else "badge-warn"
        items.append(
            f"""
            <div class="kakao-row">
              <div>
                <div class="fw-600">{_esc(k.get('repo'))}</div>
                <div class="mono muted-sm">{_esc((k.get('created_at') or '')[:16].replace('T',' '))} UTC</div>
              </div>
              <span class="badge {cls} mono">{_esc((k.get('conclusion') or '').upper())}</span>
            </div>
            """
        )
    return "\n".join(items)


def _render_bitcoin_tab(vembit: Optional[Dict[str, Any]]) -> str:
    if not vembit:
        return '<div class="card"><p class="muted">Vembit BTCUSD 텔레메트리 수집 대기 중입니다.</p></div>'
    acct = vembit.get("account") or {}
    ticker = vembit.get("ticker") or {}
    sig = vembit.get("signal") or {}
    ind = sig.get("indicators") or {}
    limits = vembit.get("risk_limits") or {}
    paper = vembit.get("paper_stats") or {}
    pol = vembit.get("policy") or {}

    closes = [float(x) for x in (ticker.get("recent_closes") or []) if isinstance(x, (int, float))]
    spark_svg = _build_sparkline_svg(closes, color="var(--accent-2)", height=78, width=480)
    price = float(ticker.get("price") or 0.0)
    chg = float(ticker.get("change24h") or 0.0)
    chg_cls = "text-ok" if chg >= 0 else "text-bad"
    mode = vembit.get("execution_mode") or "PAPER_FALLBACK"
    mode_cls = "badge-ok" if mode == "LIVE_APPROVED" else "badge-warn"

    return f"""
    <div class="kpi-grid">
      <article class="card kpi">
        <div class="kpi-label">Vembit BTCUSD 현재가</div>
        <div class="kpi-value mono">${price:,.2f}</div>
        <div class="kpi-sub mono {chg_cls}">24h {'+' if chg>=0 else ''}{chg:.2f}% · 레짐 {_esc(sig.get('regime','—'))}</div>
      </article>
      <article class="card kpi">
        <div class="kpi-label">계좌 가용 잔고 (USD)</div>
        <div class="kpi-value mono">${float(acct.get('available', 0.0)):,.2f}</div>
        <div class="kpi-sub"><span class="badge {mode_cls} mono">{_esc(mode)}</span></div>
      </article>
      <article class="card kpi">
        <div class="kpi-label">1시간봉 AI 트레이딩 시그널</div>
        <div class="kpi-value mono text-accent">{_esc((sig.get('action') or 'hold').upper())}</div>
        <div class="kpi-sub mono">신뢰도 {float(sig.get('confidence', 0.0)):.2f} · R:R {float(sig.get('rr_ratio', 0.0)):.2f}</div>
      </article>
      <article class="card kpi">
        <div class="kpi-label">전략 세대 &amp; 페이퍼 누적</div>
        <div class="kpi-value mono">Gen {int(pol.get('generation', 0))}</div>
        <div class="kpi-sub mono">승 {int(paper.get('wins', 0))} / 패 {int(paper.get('losses', 0))} · PnL {float(paper.get('total_pnl_pct', 0.0)):+.2f}%</div>
      </article>
    </div>

    <div class="split-2">
      <article class="card">
        <div class="card-top">
          <h3>BTCUSD 24시간 1h 종가 추이 &amp; 기술적 지표</h3>
          <span class="mono muted-sm">{_esc((vembit.get('updated_at_kst') or '')[:19].replace('T',' '))} KST</span>
        </div>
        <div class="chart-box">{spark_svg}</div>
        <div class="metric-grid mono">
          <div><span class="muted-sm">EMA(9)</span><strong>${float(ind.get('ema_fast', 0)):,.2f}</strong></div>
          <div><span class="muted-sm">EMA(21)</span><strong>${float(ind.get('ema_slow', 0)):,.2f}</strong></div>
          <div><span class="muted-sm">RSI(14)</span><strong>{float(ind.get('rsi_14', 50)):.2f}</strong></div>
          <div><span class="muted-sm">ATR(14)</span><strong>${float(ind.get('atr_14', 0)):,.2f}</strong></div>
        </div>
        <p class="card-desc" style="margin-top:12px;">{_esc(sig.get('reason'))} · 진입=${_esc(sig.get('entry_price'))} · SL=${_esc(sig.get('sl_price') or '—')} · TP=${_esc(sig.get('tp_price') or '—')}</p>
      </article>

      <article class="card">
        <div class="card-top">
          <h3>하드 리스크 가드 &amp; 멀티 거래소 현황</h3>
          {SVG['shield']}
        </div>
        <p class="card-desc">{_esc(vembit.get('execution_reason'))}</p>
        <div class="guard-list mono">
          <div class="guard-row"><span>최대 레버리지 하드캡</span><strong>≤ {int(limits.get('hard_max_leverage', 5))}x (정책 {int(limits.get('policy_leverage', 3))}x)</strong></div>
          <div class="guard-row"><span>1회 증거금 상한</span><strong>≤ ${float(limits.get('hard_max_margin_usd', 50.0)):.0f} (계좌 10% 캡)</strong></div>
          <div class="guard-row"><span>SL / TP 의무화</span><strong>필수 (R:R ≥ 1.5)</strong></div>
          <div class="guard-row"><span>동시 오픈 포지션</span><strong>최대 1개 (현재 {int(acct.get('openPositions', 0))}개)</strong></div>
        </div>
        <div class="exchange-strip">
          <div class="ex-pill"><span class="badge badge-ok">LIVE API</span><strong>Vembit</strong></div>
          <a class="ex-pill" style="text-decoration:none;" href="https://quant.hanbin.space/" target="_blank" rel="noopener noreferrer"><span class="badge badge-ok">LIVE · quant.hanbin.space</span><strong>Upbit · Binance</strong>{SVG['external']}</a>
          <a class="link-btn" href="https://quant.hanbin.space/" target="_blank" rel="noopener noreferrer"><span>QUANT AUTOBOT v8.0 열기</span>{SVG['external']}</a>
        </div>
      </article>
    </div>
    """


def _render_weight_bars(weights: Dict[str, Any], max_val: float = 1.4) -> str:
    if not weights:
        return '<p class="muted">가중치 데이터 대기 중</p>'
    rows: List[str] = []
    for k, v in sorted(weights.items(), key=lambda kv: float(kv[1]), reverse=True):
        val = float(v)
        pct = min(100.0, max(10.0, (val / max_val) * 100.0))
        rows.append(
            f"""
            <div class="bar-row">
              <div class="bar-head mono"><span>{_esc(k)}</span><span class="text-accent">{val:.2f}x</span></div>
              <div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%"></div></div>
            </div>
            """
        )
    return "\n".join(rows)


def _render_yt_variants(variants: Dict[str, Any]) -> str:
    if not variants:
        return '<p class="muted">YouTube Shorts 변형 데이터 대기 중</p>'
    rows: List[str] = []
    for k, v in sorted(variants.items(), key=lambda kv: float((kv[1] or {}).get("avg_score", 0)), reverse=True):
        if not isinstance(v, dict):
            continue
        score = float(v.get("avg_score", 0.0))
        views = int(v.get("live_views", 0))
        runs = int(v.get("runs", 0))
        pct = min(100.0, max(8.0, score))
        rows.append(
            f"""
            <div class="bar-row">
              <div class="bar-head mono"><span>{_esc(k)} ({runs}회 · 조회 {views})</span><span class="text-accent">{score:.1f}점</span></div>
              <div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%"></div></div>
            </div>
            """
        )
    return "\n".join(rows)


def _render_ledger_rows(ledger: List[Dict[str, Any]]) -> str:
    if not ledger:
        return '<tr><td colspan="5" class="muted">진화 이력 대기 중</td></tr>'
    rows: List[str] = []
    for item in ledger[:8]:
        rows.append(
            f"""
            <tr>
              <td class="mono">Gen {int(item.get('generation', 0))}</td>
              <td class="mono">v{int(item.get('policy_version', 0))}</td>
              <td class="mono">{float(item.get('fleet_health_score', 0)):.1f}%</td>
              <td class="mono">{_esc((item.get('evolved_at_kst') or '')[:16].replace('T',' '))}</td>
              <td>{_esc(item.get('rationale', ''))}</td>
            </tr>
            """
        )
    return "\n".join(rows)


def build_dashboard(
    telemetry: Dict[str, Any],
    policy: Dict[str, Any],
    ledger: List[Dict[str, Any]],
    output_html: Optional[Path] = None,
) -> Path:
    """Build the multi-tab Revenue & MLOps Command Center HTML dashboard."""
    out_path = output_html or DEFAULT_OUTPUT_HTML
    out_path.parent.mkdir(parents=True, exist_ok=True)

    metrics = policy.get("last_metrics") or {}
    repos = telemetry.get("repos") or []
    deployments = telemetry.get("deployments") or []
    diagnostics = telemetry.get("diagnostics") or []
    kakao_reports = telemetry.get("kakao_reports") or []
    remediations = telemetry.get("remediations") or []
    rev = telemetry.get("revenue_summary") or {}
    learning = telemetry.get("learning_artifacts") or {}
    shortform_policy = learning.get("shortform_policy") or {}
    yt_variants = learning.get("youtube_shorts_variant_stats") or {}
    yt_gen = learning.get("youtube_shorts_generation") or 0

    vembit_btc = learning.get("vembit_btc")
    vembit_state_file = SITE_ROOT / "autopilot" / "vembit-btc-autopilot" / "data" / "vembit_state.json"
    if vembit_state_file.exists():
        try:
            vembit_btc = json.loads(vembit_state_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    collected_utc = telemetry.get("collected_at_utc") or ""
    collected_kst = (telemetry.get("collected_at_kst") or "").replace("T", " ")[:19]
    stale_hrs = int(policy.get("stale_threshold_hours", 12))

    live_dep_ok = sum(1 for d in deployments if d.get("ok"))
    live_dep_total = len(deployments)
    pass_rate = float(metrics.get("pass_rate_recent_pct", 0.0))
    health_score = float(metrics.get("fleet_health_score", 0.0))
    action_needed_cnt = sum(1 for d in diagnostics if d.get("status") != "OK")

    ledger_scores = [float(x.get("fleet_health_score", 0.0)) for x in reversed(ledger[:12])]
    health_spark = _build_sparkline_svg(ledger_scores, color="var(--accent)", height=56, width=360)

    html_doc = f"""<!DOCTYPE html>
<html lang="ko" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Revenue &amp; MLOps Command Center — 통합 수익화·자동화 관제</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;500;600;700&family=Fira+Sans:wght@400;500;600;700&family=Noto+Sans+KR:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    :root, [data-theme="dark"] {{
      --bg: #0B0F17;
      --sidebar: #0F1520;
      --surface: #131B26;
      --card: #16202E;
      --border: #253245;
      --text: #EDF2F7;
      --muted: #94A3B8;
      --accent: #10B981;
      --accent-2: #06B6D4;
      --warn: #F59E0B;
      --danger: #EF4444;
      --shadow: 0 8px 24px rgba(0, 0, 0, 0.28);
      color-scheme: dark;
    }}
    [data-theme="light"] {{
      --bg: #F4F7FB;
      --sidebar: #FFFFFF;
      --surface: #FFFFFF;
      --card: #F8FAFC;
      --border: #CBD5E1;
      --text: #0F172A;
      --muted: #475569;
      --accent: #059669;
      --accent-2: #0284C7;
      --warn: #D97706;
      --danger: #DC2626;
      --shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
      color-scheme: light;
    }}
    * {{ box-sizing: border-box; }}
    ::selection {{ background: rgba(16, 185, 129, 0.25); }}
    ::-webkit-scrollbar {{ width: 8px; height: 8px; }}
    ::-webkit-scrollbar-track {{ background: var(--bg); }}
    ::-webkit-scrollbar-thumb {{ background: var(--border); border-radius: 6px; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: 'Fira Sans', 'Pretendard', 'Noto Sans KR', -apple-system, sans-serif;
      font-size: 14.5px;
      line-height: 1.55;
      display: flex;
      min-height: 100vh;
    }}
    a {{ color: inherit; }}
    :focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
    .mono {{ font-family: 'Fira Code', ui-monospace, monospace; font-variant-numeric: tabular-nums; }}
    .fw-600 {{ font-weight: 600; }}
    .muted {{ color: var(--muted); font-size: 0.88rem; margin: 0 0 12px; }}
    .muted-sm {{ color: var(--muted); font-size: 0.78rem; }}
    .text-accent {{ color: var(--accent); }}
    .text-ok {{ color: var(--accent); }}
    .text-bad {{ color: var(--danger); }}

    .sidebar {{
      width: 260px;
      flex-shrink: 0;
      background: var(--sidebar);
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      padding: 22px 16px;
      position: sticky;
      top: 0;
      height: 100vh;
      z-index: 40;
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 4px 6px 18px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 16px;
    }}
    .brand-mark {{
      width: 36px;
      height: 36px;
      border-radius: 10px;
      display: grid;
      place-items: center;
      background: rgba(16, 185, 129, 0.14);
      border: 1px solid rgba(16, 185, 129, 0.4);
      color: var(--accent);
      flex-shrink: 0;
    }}
    .brand-title {{ font-weight: 700; font-size: 1rem; letter-spacing: -0.02em; }}
    .brand-sub {{ font-size: 0.75rem; color: var(--muted); }}
    .nav-list {{ display: flex; flex-direction: column; gap: 6px; }}
    .nav-btn {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      width: 100%;
      padding: 10px 12px;
      border-radius: 10px;
      border: 1px solid transparent;
      background: transparent;
      color: var(--muted);
      font-family: inherit;
      font-size: 0.88rem;
      font-weight: 600;
      cursor: pointer;
      text-align: left;
      transition: background 160ms ease, color 160ms ease, border-color 160ms ease;
    }}
    .nav-btn:hover {{ background: var(--card); color: var(--text); }}
    .nav-btn.active {{
      background: rgba(16, 185, 129, 0.12);
      color: var(--accent);
      border-color: rgba(16, 185, 129, 0.35);
    }}
    .nav-left {{ display: flex; align-items: center; gap: 9px; }}
    .nav-count {{
      font-size: 0.74rem;
      padding: 2px 7px;
      border-radius: 999px;
      background: var(--surface);
      border: 1px solid var(--border);
      color: var(--muted);
    }}
    .sidebar-foot {{
      display: flex;
      flex-direction: column;
      gap: 8px;
      padding-top: 14px;
      border-top: 1px solid var(--border);
    }}
    .theme-btn, .hub-link {{
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 9px 12px;
      border-radius: 9px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font-family: inherit;
      font-size: 0.83rem;
      font-weight: 600;
      text-decoration: none;
      cursor: pointer;
    }}
    .theme-btn:hover, .hub-link:hover {{ border-color: var(--accent); color: var(--accent); }}

    .main {{
      flex: 1;
      min-width: 0;
      padding: 24px 28px 64px;
      max-width: 1380px;
    }}
    .topbar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
      margin-bottom: 24px;
      padding-bottom: 16px;
      border-bottom: 1px solid var(--border);
    }}
    .topbar h1 {{ margin: 0; font-size: clamp(1.3rem, 2vw, 1.7rem); letter-spacing: -0.02em; }}
    .mobile-menu-btn {{
      display: none;
      align-items: center;
      justify-content: center;
      width: 40px;
      height: 40px;
      border-radius: 9px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      cursor: pointer;
    }}
    .freshness-pill {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 7px 12px;
      border-radius: 999px;
      background: var(--surface);
      border: 1px solid var(--border);
      font-size: 0.78rem;
    }}
    .dot {{ width: 8px; height: 8px; border-radius: 50%; background: var(--accent); }}
    .dot.stale {{ background: var(--warn); }}

    .tab-panel {{ display: none; }}
    .tab-panel.active {{ display: block; }}

    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin-bottom: 24px;
    }}
    .portfolio-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
      gap: 14px;
      margin-bottom: 24px;
    }}
    .split-2 {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
      margin-bottom: 24px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
      box-shadow: var(--shadow);
    }}
    .kpi-label {{ font-size: 0.8rem; color: var(--muted); font-weight: 500; }}
    .kpi-value {{ margin-top: 6px; font-size: 1.75rem; font-weight: 700; line-height: 1.2; }}
    .kpi-sub {{ margin-top: 6px; font-size: 0.78rem; color: var(--muted); }}
    .card-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; }}
    .card-title {{ font-size: 0.96rem; font-weight: 700; }}
    .card-desc {{ margin: 0 0 10px; font-size: 0.84rem; color: var(--muted); }}
    .card-foot {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-top: 12px; padding-top: 10px; border-top: 1px solid var(--border); }}
    .tag-row {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .tag {{
      font-size: 0.74rem;
      padding: 2px 8px;
      border-radius: 6px;
      background: var(--card);
      border: 1px solid var(--border);
      color: var(--muted);
    }}
    .badge {{
      display: inline-flex;
      align-items: center;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 0.75rem;
      font-weight: 600;
      white-space: nowrap;
      border: 1px solid transparent;
    }}
    .badge-ok {{ background: rgba(16, 185, 129, 0.14); color: var(--accent); border-color: rgba(16, 185, 129, 0.35); }}
    .badge-warn {{ background: rgba(245, 158, 11, 0.14); color: var(--warn); border-color: rgba(245, 158, 11, 0.35); }}
    .badge-danger {{ background: rgba(239, 68, 68, 0.14); color: var(--danger); border-color: rgba(239, 68, 68, 0.35); }}

    .link-btn {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 6px 10px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--card);
      color: var(--text);
      font-family: inherit;
      font-size: 0.78rem;
      font-weight: 600;
      text-decoration: none;
      cursor: pointer;
    }}
    .link-btn:hover {{ border-color: var(--accent); color: var(--accent); }}

    h2 {{ margin: 0 0 14px; font-size: 1.12rem; font-weight: 700; display: flex; align-items: center; gap: 8px; }}
    h3 {{ margin: 0 0 10px; font-size: 0.96rem; font-weight: 600; }}

    .table-panel {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
      overflow-x: auto;
      margin-bottom: 24px;
    }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; }}
    th, td {{ padding: 12px 14px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: middle; }}
    th {{ background: var(--card); color: var(--muted); font-weight: 600; font-size: 0.78rem; white-space: nowrap; }}
    tr:last-child td {{ border-bottom: none; }}
    .repo-link {{ font-weight: 700; text-decoration: none; }}
    .repo-link:hover {{ color: var(--accent); text-decoration: underline; }}

    .toolbar {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 14px; }}
    .filter-group {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .filter-btn {{
      padding: 7px 12px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--muted);
      font-family: inherit;
      font-size: 0.82rem;
      font-weight: 600;
      cursor: pointer;
    }}
    .filter-btn.active {{ background: rgba(16, 185, 129, 0.14); color: var(--accent); border-color: rgba(16, 185, 129, 0.4); }}
    .search-input {{
      padding: 8px 12px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      font-family: inherit;
      min-width: 220px;
    }}

    .dot-strip {{ display: flex; align-items: center; gap: 5px; margin-top: 6px; }}
    .run-dot {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; }}
    .dot-ok {{ background: var(--accent); }}
    .dot-warn {{ background: var(--warn); }}
    .dot-bad {{ background: var(--danger); }}
    .job-strip {{ display: flex; flex-wrap: wrap; gap: 5px; }}
    .job-pill {{ font-size: 0.72rem; padding: 3px 7px; border-radius: 6px; border: 1px solid var(--border); background: var(--card); }}
    .job-ok {{ border-color: rgba(16, 185, 129, 0.35); color: var(--accent); }}
    .job-bad {{ border-color: rgba(239, 68, 68, 0.4); color: var(--danger); }}

    .sim-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }}
    .sim-item {{ display: flex; flex-direction: column; gap: 4px; }}
    .sim-item label {{ display: flex; justify-content: space-between; font-size: 0.82rem; }}
    .sim-item input[type="range"] {{ width: 100%; accent-color: var(--accent); cursor: pointer; }}
    .sim-total {{
      margin-top: 14px;
      padding: 14px;
      border-radius: 10px;
      background: var(--card);
      border: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
    }}
    .bar-row {{ margin-bottom: 10px; }}
    .bar-head {{ display: flex; justify-content: space-between; font-size: 0.8rem; margin-bottom: 4px; }}
    .bar-track {{ height: 8px; border-radius: 999px; background: var(--card); border: 1px solid var(--border); overflow: hidden; }}
    .bar-fill {{ height: 100%; background: linear-gradient(90deg, var(--accent), var(--accent-2)); }}
    .sparkline {{ width: 100%; height: auto; display: block; }}
    .chart-box {{ padding: 8px 0 12px; }}
    .metric-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }}
    .metric-grid div {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; display: flex; flex-direction: column; gap: 2px; }}
    .guard-list {{ display: flex; flex-direction: column; gap: 8px; margin-bottom: 14px; }}
    .guard-row {{ display: flex; justify-content: space-between; gap: 8px; padding: 8px 10px; border-radius: 8px; background: var(--card); border: 1px solid var(--border); font-size: 0.8rem; }}
    .exchange-strip {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .ex-pill {{ display: inline-flex; align-items: center; gap: 8px; padding: 7px 11px; border-radius: 9px; background: var(--card); border: 1px solid var(--border); font-size: 0.82rem; }}
    .kakao-row {{ display: flex; justify-content: space-between; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--border); }}
    .kakao-row:last-child {{ border-bottom: none; }}
    .inline-row {{ display: flex; align-items: center; gap: 6px; }}

    @media (max-width: 1040px) {{
      .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .split-2, .sim-grid {{ grid-template-columns: 1fr; }}
    }}
    @media (max-width: 860px) {{
      .sidebar {{
        position: fixed;
        left: -270px;
        transition: left 200ms ease;
      }}
      .sidebar.open {{ left: 0; }}
      .mobile-menu-btn {{ display: inline-flex; }}
      .main {{ padding: 18px 16px 56px; }}
      .metric-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      *, *::before, *::after {{ transition-duration: 0.001ms !important; animation-duration: 0.001ms !important; }}
    }}
  </style>
</head>
<body>
  <aside class="sidebar" id="sidebar" aria-label="주 메뉴">
    <div>
      <div class="brand">
        <div class="brand-mark">{SVG['brand']}</div>
        <div>
          <div class="brand-title">Revenue &amp; MLOps</div>
          <div class="brand-sub">무인 수익화 통합 커맨드 센터</div>
        </div>
      </div>
      <nav class="nav-list" role="tablist" aria-label="관제 섹션">
        <button type="button" class="nav-btn active" role="tab" aria-selected="true" data-tab="revenue">
          <span class="nav-left">{SVG['revenue']}<span>수익 총괄</span></span>
          <span class="nav-count mono">{len(repos)+1}</span>
        </button>
        <button type="button" class="nav-btn" role="tab" aria-selected="false" data-tab="deployments">
          <span class="nav-left">{SVG['globe']}<span>배포 현황</span></span>
          <span class="nav-count mono">{live_dep_ok}/{live_dep_total}</span>
        </button>
        <button type="button" class="nav-btn" role="tab" aria-selected="false" data-tab="workflows">
          <span class="nav-left">{SVG['terminal']}<span>워크플로우 · 디버깅</span></span>
          <span class="nav-count mono">{action_needed_cnt}</span>
        </button>
        <button type="button" class="nav-btn" role="tab" aria-selected="false" data-tab="bitcoin">
          <span class="nav-left">{SVG['activity']}<span>비트코인 · 트레이딩</span></span>
          <span class="nav-count mono">BTC</span>
        </button>
        <button type="button" class="nav-btn" role="tab" aria-selected="false" data-tab="evolution">
          <span class="nav-left">{SVG['dna']}<span>자가학습 · 진화</span></span>
          <span class="nav-count mono">G{int(policy.get('generation', 1))}</span>
        </button>
      </nav>
    </div>

    <div class="sidebar-foot">
      <button type="button" class="theme-btn" id="theme-toggle">{SVG['sun']}<span>라이트 / 다크 전환</span></button>
      <a class="hub-link" href="../index.html"><span>핀툴랩 메인 허브</span>{SVG['external']}</a>
    </div>
  </aside>

  <main class="main">
    <header class="topbar">
      <div class="inline-row" style="gap:12px;">
        <button type="button" class="mobile-menu-btn" id="mobile-menu-btn" aria-label="메뉴 열기">{SVG['menu']}</button>
        <div>
          <h1 id="page-title">수익화 파이프라인 총괄</h1>
          <div class="muted-sm">로컬·정적 저장소 제외 · 클라우드 자동 수익 엔진 {len(repos)}개 + Vembit BTC 연동</div>
        </div>
      </div>
      <div class="freshness-pill" id="freshness-pill" data-utc="{_esc(collected_utc)}" data-stale-hours="{stale_hrs}">
        <span class="dot" id="freshness-dot"></span>
        <span class="mono" id="freshness-label">{_esc(collected_kst)} KST</span>
      </div>
    </header>

    <section class="tab-panel active" id="tab-revenue" role="tabpanel">
      <div class="kpi-grid">
        <article class="card kpi">
          <div class="kpi-label">총 배포 수익 페이지</div>
          <div class="kpi-value mono text-accent">{int(rev.get('total_pseo_pages', 713))}+</div>
          <div class="kpi-sub mono">핀툴랩 505 · WealthStack 113 · ToolForge 95</div>
        </article>
        <article class="card kpi">
          <div class="kpi-label">라이브 배포 헬스체크</div>
          <div class="kpi-value mono">{live_dep_ok} / {live_dep_total}</div>
          <div class="kpi-sub mono">실시간 HTTP 200 정상 응답 사이트</div>
        </article>
        <article class="card kpi">
          <div class="kpi-label">클라우드 자동화 통과율</div>
          <div class="kpi-value mono">{pass_rate:.1f}%</div>
          <div class="kpi-sub mono">플릿 건강도 {health_score:.1f}% · Gen {int(policy.get('generation', 1))}</div>
        </article>
        <article class="card kpi">
          <div class="kpi-label">유튜브 쇼츠 누적 조회 · 채널</div>
          <div class="kpi-value mono">{int(rev.get('youtube_live_views', 0))}회</div>
          <div class="kpi-sub mono">AdSense · 쿠팡 { _esc(rev.get('coupang_id','AF9272027')) } · BTC</div>
        </article>
      </div>

      <h2><span>활성 수익 파이프라인 포트폴리오</span></h2>
      <div class="portfolio-grid">
        {_render_portfolio_cards(repos, vembit_btc)}
      </div>

      <div class="split-2">
        <article class="card">
          <h3>월간 예상 수익 시뮬레이터 (AdSense · 쿠팡 · YouTube · BTC)</h3>
          <p class="muted">트래픽·전환율 목표에 따른 예상 월 매출을 즉시 시뮬레이션합니다.</p>
          <div class="sim-grid">
            <div class="sim-item">
              <label for="sim-pv">일일 웹 페이지뷰 (713+ 페이지) <strong class="mono" id="val-pv">3,000</strong></label>
              <input id="sim-pv" type="range" min="500" max="50000" step="500" value="3000" />
            </div>
            <div class="sim-item">
              <label for="sim-rpm">AdSense 페이지 RPM (원) <strong class="mono" id="val-rpm">4,500</strong></label>
              <input id="sim-rpm" type="range" min="1500" max="15000" step="500" value="4500" />
            </div>
            <div class="sim-item">
              <label for="sim-coupang">일일 쿠팡 파트너스 매출 (원) <strong class="mono" id="val-coupang">450,000</strong></label>
              <input id="sim-coupang" type="range" min="0" max="3000000" step="50000" value="450000" />
            </div>
            <div class="sim-item">
              <label for="sim-yt">일일 유튜브 쇼츠 조회수 <strong class="mono" id="val-yt">5,000</strong></label>
              <input id="sim-yt" type="range" min="0" max="100000" step="1000" value="5000" />
            </div>
          </div>
          <div class="sim-total">
            <div>
              <div class="muted-sm">예상 월간 합산 매출 (AdSense + 쿠팡 3% + 쇼츠)</div>
              <div class="kpi-value mono text-accent" id="sim-krw">₩0</div>
            </div>
            <div class="mono muted-sm" id="sim-breakdown">AdSense ₩0 · 쿠팡 ₩0 · 쇼츠 ₩0</div>
          </div>
        </article>

        <article class="card">
          <h3>수익화 인프라 &amp; 18:00 카카오톡 리포트 현황</h3>
          <div class="guard-list mono" style="margin-bottom:14px;">
            <div class="guard-row"><span>Google AdSense</span><strong>{_esc(rev.get('adsense_pub_id', 'ca-pub-9014872001634608'))}</strong></div>
            <div class="guard-row"><span>GA4 트래킹</span><strong>{_esc(rev.get('ga4_id', 'G-J0Z7NXJMWJ'))}</strong></div>
            <div class="guard-row"><span>쿠팡 파트너스</span><strong>{_esc(rev.get('coupang_id', 'AF9272027'))}</strong></div>
            <div class="guard-row"><span>거래소 연동</span><strong>Vembit · Upbit · Binance</strong></div>
          </div>
          <h3>카카오톡 일일 CEO 리포트 발송 내역</h3>
          {_render_kakao_reports(kakao_reports)}
        </article>
      </div>
    </section>

    <section class="tab-panel" id="tab-deployments" role="tabpanel">
      <h2><span>라이브 배포 사이트 실시간 HTTP 헬스체크 ({live_dep_ok}/{live_dep_total} 정상)</span></h2>
      <div class="table-panel">
        <table>
          <thead>
            <tr>
              <th>서비스 / 배포 URL</th>
              <th>상태</th>
              <th>응답 속도</th>
              <th>수익화 채널</th>
              <th>원천 저장소</th>
              <th>이동</th>
            </tr>
          </thead>
          <tbody>
            {_render_deployment_rows(deployments)}
          </tbody>
        </table>
      </div>
    </section>

    <section class="tab-panel" id="tab-workflows" role="tabpanel">
      <h2><span>클라우드 워크플로우 실행 타임라인 &amp; Job 내역</span></h2>
      <div class="toolbar">
        <div class="filter-group" role="group" aria-label="파이프라인 상태 필터">
          <button type="button" class="filter-btn active" data-filter="all">전체 ({len(repos)})</button>
          <button type="button" class="filter-btn" data-filter="healthy">정상 ({int(metrics.get('healthy_pipelines', 0))})</button>
          <button type="button" class="filter-btn" data-filter="attention">점검 필요 ({int(metrics.get('attention_count', 0))})</button>
        </div>
        <input type="search" id="repo-search" class="search-input" placeholder="파이프라인 이름 검색..." aria-label="파이프라인 검색" />
      </div>
      <div class="table-panel">
        <table>
          <thead>
            <tr>
              <th>파이프라인</th>
              <th>상태</th>
              <th>최근 실행 · 히스토리</th>
              <th>Job별 실행 내역</th>
              <th>통과율</th>
              <th>로그</th>
            </tr>
          </thead>
          <tbody id="fleet-tbody">
            {_render_workflow_rows(repos)}
          </tbody>
        </table>
      </div>

      <h2><span>자체 디버깅 &amp; 자동 진단 엔진</span></h2>
      <div class="portfolio-grid">
        {_render_diagnostics(diagnostics)}
      </div>
    </section>

    <section class="tab-panel" id="tab-bitcoin" role="tabpanel">
      <h2><span>Vembit BTCUSD 자율 트레이딩 &amp; 멀티 거래소 관제</span></h2>
      {_render_bitcoin_tab(vembit_btc)}
    </section>

    <section class="tab-panel" id="tab-evolution" role="tabpanel">
      <h2><span>MLOps 자가학습 · 진화 체계 (Bounded Self-Evolution)</span></h2>
      <div class="split-2">
        <article class="card">
          <h3>플릿 건강도 진화 추세 (Gen {int(policy.get('generation', 1))})</h3>
          <p class="muted">{_esc(policy.get('last_rationale'))}</p>
          <div class="chart-box">{health_spark}</div>
          <div class="table-panel" style="margin-bottom:0;">
            <table>
              <thead>
                <tr><th>세대</th><th>버전</th><th>건강도</th><th>시각 (KST)</th><th>자율 조정</th></tr>
              </thead>
              <tbody>{_render_ledger_rows(ledger)}</tbody>
            </table>
          </div>
        </article>
        <div style="display:flex;flex-direction:column;gap:16px;">
          <article class="card">
            <h3>숏폼 에이전시 학습 가중치 (v{int(shortform_policy.get('policy_version', 0))})</h3>
            <p class="muted">{_esc(shortform_policy.get('last_expert_summary') or '')}</p>
            {_render_weight_bars(shortform_policy.get('hook_category_weights') or {})}
          </article>
          <article class="card">
            <h3>유튜브 쇼츠 자가진화 (Gen {int(yt_gen)})</h3>
            {_render_yt_variants(yt_variants)}
          </article>
        </div>
      </div>
    </section>
  </main>

  <script>
    (function () {{
      var root = document.documentElement;
      var savedTheme = localStorage.getItem('mlops_hq_theme');
      if (savedTheme === 'light' || savedTheme === 'dark') {{
        root.setAttribute('data-theme', savedTheme);
      }}
      var themeBtn = document.getElementById('theme-toggle');
      if (themeBtn) {{
        themeBtn.addEventListener('click', function () {{
          var next = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
          root.setAttribute('data-theme', next);
          localStorage.setItem('mlops_hq_theme', next);
        }});
      }}

      var titles = {{
        revenue: '수익화 파이프라인 총괄',
        deployments: '라이브 배포 현황 & 실시간 헬스체크',
        workflows: '워크플로우 실행 과정 & 자체 디버깅',
        bitcoin: '비트코인 자율 트레이딩 (Vembit · Upbit · Binance)',
        evolution: 'MLOps 자가학습 · 정책 진화 체계'
      }};
      var navBtns = Array.prototype.slice.call(document.querySelectorAll('.nav-btn'));
      var panels = Array.prototype.slice.call(document.querySelectorAll('.tab-panel'));
      var pageTitle = document.getElementById('page-title');
      var sidebar = document.getElementById('sidebar');

      function activateTab(tabId) {{
        if (!titles[tabId]) tabId = 'revenue';
        navBtns.forEach(function (b) {{
          var active = b.dataset.tab === tabId;
          b.classList.toggle('active', active);
          b.setAttribute('aria-selected', active ? 'true' : 'false');
        }});
        panels.forEach(function (p) {{
          p.classList.toggle('active', p.id === 'tab-' + tabId);
        }});
        if (pageTitle) pageTitle.textContent = titles[tabId];
        if (history.replaceState) history.replaceState(null, '', '#' + tabId);
        if (sidebar) sidebar.classList.remove('open');
      }}

      navBtns.forEach(function (btn) {{
        btn.addEventListener('click', function () {{ activateTab(btn.dataset.tab); }});
      }});
      Array.prototype.slice.call(document.querySelectorAll('.tab-jump')).forEach(function (el) {{
        el.addEventListener('click', function () {{ activateTab(el.dataset.jump); }});
      }});

      var hashTab = (window.location.hash || '').replace('#', '');
      if (titles[hashTab]) activateTab(hashTab);

      var tabOrder = ['revenue', 'deployments', 'workflows', 'bitcoin', 'evolution'];
      document.addEventListener('keydown', function (e) {{
        if (e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA')) return;
        var idx = Number(e.key) - 1;
        if (idx >= 0 && idx < tabOrder.length) activateTab(tabOrder[idx]);
      }});

      var mobileBtn = document.getElementById('mobile-menu-btn');
      if (mobileBtn && sidebar) {{
        mobileBtn.addEventListener('click', function () {{ sidebar.classList.toggle('open'); }});
      }}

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
            label.textContent += ' · STALE';
          }} else {{
            label.textContent += ' · LIVE';
          }}
        }}
      }}

      var activeFilter = 'all';
      var searchInput = document.getElementById('repo-search');
      var rows = Array.prototype.slice.call(document.querySelectorAll('#fleet-tbody tr'));
      var fBtns = Array.prototype.slice.call(document.querySelectorAll('.filter-btn'));
      function applyFilters() {{
        var q = (searchInput ? searchInput.value : '').trim().toLowerCase();
        rows.forEach(function (tr) {{
          var okG = activeFilter === 'all' || tr.dataset.group === activeFilter;
          var okQ = !q || (tr.dataset.name || '').indexOf(q) >= 0;
          tr.style.display = (okG && okQ) ? '' : 'none';
        }});
      }}
      fBtns.forEach(function (b) {{
        b.addEventListener('click', function () {{
          activeFilter = b.dataset.filter || 'all';
          fBtns.forEach(function (x) {{ x.classList.remove('active'); }});
          b.classList.add('active');
          applyFilters();
        }});
      }});
      if (searchInput) searchInput.addEventListener('input', applyFilters);

      var sPv = document.getElementById('sim-pv');
      var sRpm = document.getElementById('sim-rpm');
      var sCp = document.getElementById('sim-coupang');
      var sYt = document.getElementById('sim-yt');
      function updateSim() {{
        if (!sPv) return;
        var pv = Number(sPv.value), rpm = Number(sRpm.value), cp = Number(sCp.value), yt = Number(sYt.value);
        document.getElementById('val-pv').textContent = pv.toLocaleString();
        document.getElementById('val-rpm').textContent = rpm.toLocaleString();
        document.getElementById('val-coupang').textContent = cp.toLocaleString();
        document.getElementById('val-yt').textContent = yt.toLocaleString();
        var ads = Math.round((pv / 1000) * rpm * 30);
        var cpg = Math.round(cp * 0.03 * 30);
        var ytr = Math.round((yt / 1000) * 180 * 30);
        var tot = ads + cpg + ytr;
        document.getElementById('sim-krw').textContent = '₩' + tot.toLocaleString();
        document.getElementById('sim-breakdown').textContent =
          'AdSense ₩' + ads.toLocaleString() + ' · 쿠팡 ₩' + cpg.toLocaleString() + ' · 쇼츠 ₩' + ytr.toLocaleString();
      }}
      [sPv, sRpm, sCp, sYt].forEach(function (el) {{
        if (el) el.addEventListener('input', updateSim);
      }});
      updateSim();
    }})();
  </script>
</body>
</html>
"""
    out_path.write_text(html_doc, encoding="utf-8")
    return out_path
