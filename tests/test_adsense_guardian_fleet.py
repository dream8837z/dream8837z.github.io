"""Tests for Tier-2 Domain-Wide FinToolLab AdSense Approval Guardian Sentinel."""

from __future__ import annotations

import copy
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import adsense_guardian_fleet as agf  # noqa: E402


class FakeAlertGH:
    def __init__(self, open_issues: list[dict] | None = None) -> None:
        self.open_issues = list(open_issues or [])
        self.posts: list[tuple[str, dict]] = []
        self.patches: list[tuple[str, dict]] = []

    def get(self, path: str):
        if path.startswith("/issues?"):
            return list(self.open_issues)
        raise AssertionError(f"Unexpected GET {path}")

    def post(self, path: str, body: dict):
        self.posts.append((path, body))
        if path == "/issues":
            self.open_issues.append({"number": 42, "title": body["title"], "labels": [{"name": agf.ISSUE_LABEL}]})
        return {"number": 42}

    def patch(self, path: str, body: dict):
        self.patches.append((path, body))
        if body.get("state") == "closed":
            self.open_issues = [it for it in self.open_issues if f"/issues/{it['number']}" != path]
        return {"state": "closed"}


def _build_mock_live_responses(*, corrupt_satellite: bool = False, http_500_target: str = "") -> dict[str, tuple[int, str, str]]:
    base = agf.BASE_URL
    robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
    sm_root = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    sm_hub = (ROOT / "sitemap-hub.xml").read_text(encoding="utf-8")
    ads_txt = (ROOT / "ads.txt").read_text(encoding="utf-8")
    llms_txt = (ROOT / "llms.txt").read_text(encoding="utf-8")
    sf_idx = (ROOT / "shortform-agency" / "index.html").read_text(encoding="utf-8")

    pseo_urls = [f"{base}/pseo-revenue-autopilot/index.html", f"{base}/pseo-revenue-autopilot/guides/index.html"]
    for i in range(1, 13):
        pseo_urls.append(f"{base}/pseo-revenue-autopilot/guides/guide-{i}.html")
    for i in range(1, 37):
        prefix = "deposit" if i == 1 else ("loan" if i == 2 else ("salary" if i == 3 else "tax"))
        pseo_urls.append(f"{base}/pseo-revenue-autopilot/{prefix}/tool-{i}.html")
    pseo_sm = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(f"  <url><loc>{u}</loc><lastmod>2026-12-06</lastmod></url>" for u in pseo_urls)
        + "\n</urlset>\n"
    )
    ok_pseo_html = (
        '<!DOCTYPE html><html lang="ko"><head><meta name="robots" content="index, follow"></head>'
        '<body><main><div class="ymyl-disclaimer">금융감독원 기준</div><span data-out="monthly">3,450,000원</span></main></body></html>'
    )
    ok_noindex_html = (
        '<!DOCTYPE html><html lang="ko"><head><meta name="robots" content="noindex, follow"></head>'
        '<body><main><aside class="variant-banner">대표 이동</aside></main></body></html>'
    )

    resp: dict[str, tuple[int, str, str]] = {
        f"{base}/": (200, (ROOT / "index.html").read_text(encoding="utf-8"), ""),
        f"{base}/about.html": (200, (ROOT / "about.html").read_text(encoding="utf-8"), ""),
        f"{base}/contact.html": (200, (ROOT / "contact.html").read_text(encoding="utf-8"), ""),
        f"{base}/privacy.html": (200, (ROOT / "privacy.html").read_text(encoding="utf-8"), ""),
        f"{base}/ads.txt": (200, ads_txt, ""),
        f"{base}/robots.txt": (200, robots, ""),
        f"{base}/sitemap.xml": (200, sm_root, ""),
        f"{base}/sitemap-hub.xml": (200, sm_hub, ""),
        f"{base}/llms.txt": (200, llms_txt, ""),
        f"{base}/shortform-agency/index.html": (200, sf_idx, ""),
        f"{base}/pseo-revenue-autopilot/sitemap.xml": (200, pseo_sm, ""),
        f"{base}/pseo-revenue-autopilot/en/index.html": (200, ok_noindex_html, ""),
        f"{base}/pseo-revenue-autopilot/deposit/deposit-1000man-12m.html": (200, ok_noindex_html, ""),
        f"{base}/passive-income-microsaas-autopilot/sitemap.xml": (200, '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>', ""),
        f"{base}/passive-income-microsaas-autopilot/index.html": (200, ok_noindex_html, ""),
        f"{base}/devtool-ai-utility-autopilot/sitemap.xml": (200, '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>', ""),
        f"{base}/devtool-ai-utility-autopilot/index.html": (200, ok_noindex_html, ""),
    }
    for u in pseo_urls:
        resp[u] = (200, ok_pseo_html, "")

    if corrupt_satellite:
        resp[f"{base}/passive-income-microsaas-autopilot/sitemap.xml"] = (
            200,
            f"<urlset><url><loc>{base}/passive-income-microsaas-autopilot/index.html</loc></url></urlset>",
            "",
        )
        resp[f"{base}/passive-income-microsaas-autopilot/index.html"] = (
            200,
            '<html><head><meta name="robots" content="index, follow"><script src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js"></script></head></html>',
            "",
        )
    if http_500_target:
        resp[http_500_target] = (500, "", "HTTP 500")
    return resp


class TestAdSenseGuardianFleet(unittest.TestCase):
    def test_static_passes_on_built_site_and_repo_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site_out = Path(tmp) / "_site"
            r = subprocess.run(["bash", str(ROOT / "scripts/build_site.sh"), str(site_out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            rep_site = agf.run_fleet_audit(
                mode="static",
                site_dir=site_out,
                repo_root=ROOT,
                data_dir=Path(tmp) / "data_site",
                monetization_mode="adsense_review",
            )
            self.assertNotEqual(rep_site.verdict, "BLOCK_SUBMISSION_REMEDIATE", rep_site.findings)
            self.assertEqual(rep_site.critical_findings, [])
            self.assertEqual(rep_site.readiness_score, 100.0)
            self.assertTrue(rep_site.metrics["common_sha256_ok"])

            rep_root = agf.run_fleet_audit(
                mode="static",
                site_dir=ROOT,
                repo_root=ROOT,
                data_dir=Path(tmp) / "data_root",
                monetization_mode="adsense_review",
            )
            self.assertEqual(rep_root.critical_findings, [], rep_root.findings)

    def test_static_blocks_mutations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            site_dir = Path(tmp) / "_site"
            r = subprocess.run(["bash", str(ROOT / "scripts/build_site.sh"), str(site_dir)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            mutations = [
                ("index.html", lambda s: s + "<p>WealthStack promo</p>", "legacy_brand_leak"),
                ("index.html", lambda s: s.replace("</head>", '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js"></script></head>'), "hub_ad_script_detected"),
                ("about.html", lambda s: s.replace("</main>", '<aside class="aff-box">coupang.com</aside></main>'), "hub_affiliate_in_review"),
                ("ads.txt", lambda _s: "google.com, pub-0000000000000000, DIRECT, x\n", "hub_ads_txt_mismatch"),
                ("shortform-agency/index.html", lambda s: s.replace("noindex, follow", "index, follow"), "shortform_public_page_indexed"),
            ]
            for rel, mutate, expected_code in mutations:
                mut_dir = Path(tmp) / f"mut_{expected_code}"
                shutil.copytree(site_dir, mut_dir)
                target = mut_dir / rel
                target.write_text(mutate(target.read_text(encoding="utf-8")), encoding="utf-8")
                rep = agf.run_fleet_audit(
                    mode="static",
                    site_dir=mut_dir,
                    repo_root=None,
                    data_dir=Path(tmp) / f"data_{expected_code}",
                    monetization_mode="adsense_review",
                )
                self.assertEqual(rep.verdict, "BLOCK_SUBMISSION_REMEDIATE", (rel, expected_code, rep.findings))
                self.assertIn(expected_code, {f.code for f in rep.critical_findings})

    def test_workspace_mode_passes_across_mounted_repos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rep = agf.run_fleet_audit(
                mode="workspace",
                site_dir=ROOT,
                repo_root=ROOT,
                data_dir=Path(tmp) / "ws_data",
                monetization_mode="adsense_review",
            )
            self.assertEqual(rep.critical_findings, [], rep.findings)
            self.assertEqual(rep.metrics["css_sha_unique_count"], 1)
            # Sibling repos are only present in a full local workspace; in a
            # single-repo checkout (CI) standalone_defaults is empty. Every
            # mounted satellite must still be locked to False.
            self.assertTrue(all(v is False for v in rep.metrics["standalone_defaults"].values()))
            if len(rep.metrics["standalone_defaults"]) == 2:
                self.assertEqual(rep.metrics["standalone_defaults"], {"microsaas": False, "devtool": False})

    def test_live_mode_streak_alert_issue_recovery_and_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "live_data"
            clean_map = _build_mock_live_responses()
            fetcher_ok = lambda url: clean_map.get(url, (404, "", "Not Found"))

            # Runs 1 & 2 build streak -> MONITOR_HOLD; run 3 reaches READY_FOR_ADSENSE_SUBMISSION
            for step in (1, 2):
                rep = agf.run_fleet_audit(mode="live", data_dir=data_dir, fetcher=fetcher_ok)
                self.assertEqual(rep.verdict, "MONITOR_HOLD")
                self.assertEqual(rep.green_streak, step)
            rep3 = agf.run_fleet_audit(mode="live", data_dir=data_dir, fetcher=fetcher_ok)
            self.assertEqual(rep3.verdict, "READY_FOR_ADSENSE_SUBMISSION")
            self.assertEqual(rep3.green_streak, 3)

            # Satellite leak triggers BLOCK + resets streak + opens issue
            leak_map = _build_mock_live_responses(corrupt_satellite=True)
            rep_bad = agf.run_fleet_audit(mode="live", data_dir=data_dir, fetcher=lambda url: leak_map.get(url, (404, "", "NF")))
            self.assertEqual(rep_bad.verdict, "BLOCK_SUBMISSION_REMEDIATE")
            self.assertEqual(rep_bad.green_streak, 0)
            codes = {f.code for f in rep_bad.critical_findings}
            self.assertIn("live_satellite_sitemap_not_empty", codes)
            self.assertIn("live_satellite_indexed", codes)
            self.assertIn("live_satellite_ad_leak", codes)

            gh = FakeAlertGH()
            action1 = agf.upsert_or_close_alert_issue(
                gh,
                verdict=rep_bad.verdict,
                markdown_body=agf.render_fleet_markdown(rep_bad),
                critical_count=len(rep_bad.critical_findings),
            )
            self.assertEqual(action1, "created")
            self.assertEqual(len(gh.open_issues), 1)

            # Recovery closes open issue
            rep_rec = agf.run_fleet_audit(mode="live", data_dir=data_dir, fetcher=fetcher_ok)
            self.assertEqual(rep_rec.critical_findings, [])
            action2 = agf.upsert_or_close_alert_issue(
                gh,
                verdict=rep_rec.verdict,
                markdown_body=agf.render_fleet_markdown(rep_rec),
                critical_count=0,
            )
            self.assertEqual(action2, "closed")
            self.assertEqual(gh.open_issues, [])

            # HTTP 500 fails closed
            err_map = _build_mock_live_responses(http_500_target=f"{agf.BASE_URL}/ads.txt")
            rep_500 = agf.run_fleet_audit(mode="live", data_dir=data_dir, fetcher=lambda url: err_map.get(url, (404, "", "NF")))
            self.assertEqual(rep_500.verdict, "BLOCK_SUBMISSION_REMEDIATE")

    def test_fleet_rejection_learning_bounds_and_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "fleet"
            agf.save_fleet_policy(data_dir, copy.deepcopy(agf.DEFAULT_FLEET_POLICY))
            res = agf.learn_from_rejection(data_dir, "가치가 별로 없는 콘텐츠")
            self.assertEqual(res["classified_code"], "low_value_content")
            p1 = agf.load_fleet_policy(data_dir)
            self.assertEqual(p1["min_hub_chars"], 2700)

            for msg in ("가치가 별로 없는 콘텐츠", "대량 생성", "탐색 문제", "정책 위반") * 4:
                agf.learn_from_rejection(data_dir, msg)
            p_max = agf.load_fleet_policy(data_dir)
            agf.verify_fleet_policy_bounds(p_max)

            rb = agf.rollback_fleet_policy(data_dir, 1)
            self.assertTrue(rb["ok"])
            self.assertEqual(agf.load_fleet_policy(data_dir)["min_hub_chars"], 2700)

            bad = copy.deepcopy(agf.DEFAULT_FLEET_POLICY)
            bad["enforce_single_brand"] = False
            with self.assertRaises(ValueError):
                agf.verify_fleet_policy_bounds(bad)

    def test_workflows_satisfy_policy_constraints(self) -> None:
        node24_expected = {
            "actions/checkout@v7",
            "actions/setup-python@v7",
            "actions/cache/restore@v6",
            "actions/cache/save@v6",
            "actions/configure-pages@v6",
            "actions/upload-pages-artifact@v5",
            "actions/deploy-pages@v5",
        }
        for wf_name in ("adsense_guardian.yml", "pages_artifact_deploy.yml"):
            text = (ROOT / ".github" / "workflows" / wf_name).read_text(encoding="utf-8")
            self.assertIn("vars.AUTOPILOT_PAUSED != 'true'", text, wf_name)
            self.assertNotIn("KAKAO_", text, wf_name)
            self.assertIn("cancel-in-progress: false", text, wf_name)
            self.assertNotIn("upload-artifact", text, wf_name)
            self.assertNotRegex(text, r"run:.*\$\{\{ *(github\.event|inputs)", wf_name)
            for m in re.findall(r"uses:\s*([^\s#]+)", text):
                self.assertIn(m, node24_expected, (wf_name, m))
            for tm in re.findall(r"timeout-minutes:\s*(\d+)", text):
                self.assertLessEqual(int(tm), 90, wf_name)

        ag_text = (ROOT / ".github" / "workflows" / "adsense_guardian.yml").read_text(encoding="utf-8")
        crons = re.findall(r'cron:\s*"([^"]+)"', ag_text)
        self.assertTrue(crons)
        for expr in crons:
            minute = expr.split()[0]
            self.assertNotIn(minute, {"0", "00", "30", "*"}, expr)


if __name__ == "__main__":
    unittest.main()
