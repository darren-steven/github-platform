#!/usr/bin/env python3
"""Audit and reconcile GitHub REST-only security & FinOps dials not in integrations/github v6.13.0.

Modes:
  --check : Read-only drift & FinOps posture audit (safe for CI pull requests / standing plan tokens).
  --apply : Dry-run preview while mutating PUT/POST/PATCH/DELETE calls remain commented out for safety.

Streams real-time, immediately flushed progress lines to stderr across all 7 audit stages and
each repository (`--quiet` suppresses incremental progress).

Metadata-only governance checks (--check & --apply never mutate these):
  - Entra ID `idp_group_id` declarations in `teams.yaml` vs `/orgs/{org}/teams/{slug}/external-groups`
  - Outside collaborators consuming GHEC seats (`/orgs/{org}/outside_collaborators`)
  - Missing `.github/CODEOWNERS` files when `require_code_owner_reviews: true`
"""

import argparse
from datetime import datetime, timezone
import glob
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

try:
    import yaml
except ImportError:
    print("ERROR: python3-yaml (PyYAML) is required.", file=sys.stderr)
    sys.exit(1)

REPO_ROOT = Path(__file__).resolve().parent.parent
OPTIONAL_HTTP_CODES = (400, 403, 404, 409, 422, 501)


def stderr_progress_logger(message: str) -> None:
    """Write a timestamped, immediately flushed progress line to stderr."""
    ts = datetime.now(timezone.utc).strftime("%H:%M:%SZ")
    print(f"[{ts}] {message}", file=sys.stderr, flush=True)


class GitHubRestClient:
    """Minimal GitHub REST API client supporting GET, PATCH, PUT, POST, DELETE."""

    def __init__(self, api_url="https://api.github.com", token=None):
        self.api_url = api_url.rstrip("/")
        self.token = token or self._discover_token()
        if not self.token:
            raise RuntimeError(
                "No GitHub token found. Set GITHUB_TOKEN / GH_TOKEN or authenticate with 'gh auth login'."
            )

    @staticmethod
    def _discover_token():
        for env_var in ("GITHUB_TOKEN", "GH_TOKEN"):
            val = os.environ.get(env_var, "").strip()
            if val:
                return val
        try:
            res = subprocess.run(
                ["gh", "auth", "token"],
                capture_output=True,
                text=True,
                check=True,
            )
            return res.stdout.strip()
        except Exception:
            return None

    def request_json(self, method, path, payload=None, params=None, allow_optional=False):
        url = f"{self.api_url}/{path.lstrip('/')}"
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "ghec-iac-rest-reconciler",
        }
        if body is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8").strip()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            if allow_optional and exc.code in OPTIONAL_HTTP_CODES:
                return None
            raise

    def get_paginated(self, path, list_key=None, allow_optional=True):
        items = []
        page = 1
        while True:
            data = self.request_json(
                "GET",
                path,
                params={"per_page": 100, "page": page},
                allow_optional=allow_optional,
            )
            if not data:
                break
            batch = data.get(list_key, []) if list_key and isinstance(data, dict) else data
            if not isinstance(batch, list) or not batch:
                break
            items.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return items


def load_yaml(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def resolve_org_config(repo_root: Path, org_slug: str) -> dict:
    """Load enterprise.yaml, org.yaml, teams.yaml, and effective repo configs for an org."""
    ent = load_yaml(repo_root / "config" / "enterprise.yaml")
    org_dir = repo_root / "config" / "orgs" / org_slug
    org = load_yaml(org_dir / "org.yaml")
    teams = load_yaml(org_dir / "teams.yaml")
    archetypes = ent.get("archetypes") or {}
    org_default_arch = (org.get("organization") or {}).get("default_archetype", "standard-microservice")
    org_retention = (org.get("actions_dials") or {}).get("artifact_retention_days", 14)

    repos = []
    for df in sorted(glob.glob(str(org_dir / "repos" / "*.yaml"))):
        doc = load_yaml(Path(df))
        defaults = doc.get("defaults") or {}
        dom_arch = defaults.get("archetype", org_default_arch)
        for r in doc.get("repositories") or []:
            eff_arch = r.get("archetype", dom_arch)
            arch_cfg = archetypes.get(eff_arch) or {}
            eff_sec = {**(arch_cfg.get("security") or {}), **(r.get("security") or {})}
            eff_bp = {**(arch_cfg.get("branch_protection") or {}), **(r.get("branch_protection") or {})}
            repos.append(
                {
                    "name": r["name"],
                    "archived": bool(r.get("archived", False)),
                    "default_branch": r.get("default_branch") or "main",
                    "artifact_retention_days": r.get("artifact_retention_days", org_retention),
                    "has_custom_retention": "artifact_retention_days" in r,
                    "code_scanning_default_setup": bool(eff_sec.get("code_scanning_default_setup", False)),
                    "require_code_owner_reviews": bool(eff_bp.get("require_code_owner_reviews", False)),
                }
            )
    return {
        "enterprise": ent,
        "org": org,
        "teams": teams.get("teams") or [],
        "repositories": repos,
    }


def days_since_iso(iso_ts: str | None, now_utc: datetime) -> int | None:
    if not iso_ts or not isinstance(iso_ts, str):
        return None
    try:
        cleaned = iso_ts.replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0, (now_utc - dt).days)
    except ValueError:
        return None


def reconcile_organization(
    client: GitHubRestClient,
    resolved: dict,
    apply_changes: bool = False,
    now_utc: datetime | None = None,
    progress_callback=None,
) -> dict:
    """Audit (and optionally reconcile) all REST-backed governance dials for an organization."""
    def emit(msg: str) -> None:
        if progress_callback is not None:
            progress_callback(msg)

    now_utc = now_utc or datetime.now(timezone.utc)
    org_doc = resolved["org"]
    org_slug = org_doc["organization"]["slug"]
    sec_dials = org_doc.get("security_dials") or {}
    act_dials = org_doc.get("actions_dials") or {}
    cop_dials = org_doc.get("copilot_dials") or {}
    cs_dials = org_doc.get("codespaces_dials") or {}
    budgets = org_doc.get("billing_budgets") or []

    drifts = []
    applied = []
    warnings = []
    skipped = []

    # 1. Organization REST Security Locks (Tier 1 + Tier 2)
    emit(f"[1/7] Checking organization REST security locks for '{org_slug}'...")
    desired_org_fields = {
        "members_can_change_repo_visibility": False,  # Tier 1 locked
        "members_can_delete_repositories": False,  # Tier 1 locked
        "members_can_delete_issues": False,  # Tier 1 locked
        "members_can_invite_outside_collaborators": bool(
            sec_dials.get("members_can_invite_outside_collaborators", False)
        ),
        "deploy_keys_enabled_for_repositories": bool(
            sec_dials.get("deploy_keys_enabled_for_repositories", False)
        ),
        "secret_scanning_validity_checks_enabled": bool(
            sec_dials.get("secret_scanning_validity_checks_enabled", True)
        ),
    }
    live_org = client.request_json("GET", f"/orgs/{org_slug}", allow_optional=True) or {}
    org_patch = {}
    for field, target_val in desired_org_fields.items():
        if field in live_org and bool(live_org.get(field)) != target_val:
            drifts.append(
                {
                    "surface": "org_settings",
                    "target": f"org:{org_slug}.{field}",
                    "live": live_org.get(field),
                    "desired": target_val,
                }
            )
            org_patch[field] = target_val
            emit(f"  -> DRIFT org:{org_slug}.{field}: live={live_org.get(field)!r} desired={target_val!r}")
    if not org_patch:
        emit("  -> Organization REST security locks aligned (or unavailable to token).")
    if org_patch and apply_changes:
        # Safety lock: mutating PATCH commented out until Phase 2 write readiness is approved
        # client.request_json("PATCH", f"/orgs/{org_slug}", payload=org_patch)
        applied.append(f"[DRY-RUN] PATCH /orgs/{org_slug}: {sorted(org_patch.keys())}")

    # 2. Organization & Per-Repository Actions Artifact/Log Retention
    desired_org_ret = int(act_dials.get("artifact_retention_days", 14))
    emit(f"[2/7] Checking organization Actions artifact & log retention (desired: {desired_org_ret}d)...")
    live_ret = client.request_json(
        "GET", f"/orgs/{org_slug}/actions/permissions/artifact-and-log-retention", allow_optional=True
    )
    if isinstance(live_ret, dict) and "days" in live_ret:
        if int(live_ret["days"]) != desired_org_ret:
            drifts.append(
                {
                    "surface": "artifact_retention",
                    "target": f"org:{org_slug}.artifact_retention_days",
                    "live": int(live_ret["days"]),
                    "desired": desired_org_ret,
                }
            )
            emit(f"  -> DRIFT artifact_retention_days: live={int(live_ret['days'])}d desired={desired_org_ret}d")
            if apply_changes:
                # client.request_json(
                #     "PUT",
                #     f"/orgs/{org_slug}/actions/permissions/artifact-and-log-retention",
                #     payload={"days": desired_org_ret},
                # )
                applied.append(
                    f"[DRY-RUN] PUT /orgs/{org_slug}/actions/permissions/artifact-and-log-retention ({desired_org_ret}d)"
                )
        else:
            emit(f"  -> Aligned ({desired_org_ret}d).")
    else:
        skipped.append("org_artifact_retention (endpoint unavailable or insufficient token scope)")
        emit("  -> SKIP: org artifact retention endpoint unavailable or insufficient token scope.")

    # 3. Enhanced Billing Platform Budgets
    emit(f"[3/7] Checking Enhanced Billing Platform budgets ({len(budgets)} configured)...")
    live_budgets_resp = client.request_json(
        "GET", f"/organizations/{org_slug}/settings/billing/budgets", allow_optional=True
    )
    if isinstance(live_budgets_resp, dict) and isinstance(live_budgets_resp.get("budgets"), list):
        by_sku = {
            b.get("budget_product_sku") or b.get("product_sku"): b
            for b in live_budgets_resp["budgets"]
            if isinstance(b, dict)
        }
        for b in budgets:
            sku = b["product_sku"]
            amt = int(b["budget_amount_usd"])
            cap = bool(b.get("prevent_further_usage", True))
            live_b = by_sku.get(sku)
            live_amt = int(live_b.get("budget_amount", -1)) if live_b else None
            live_cap = bool(live_b.get("prevent_further_usage", False)) if live_b else None
            if live_b is None or live_amt != amt or live_cap != cap:
                drifts.append(
                    {
                        "surface": "billing_budgets",
                        "target": f"budget:{sku}",
                        "live": {"amount_usd": live_amt, "prevent_further_usage": live_cap} if live_b else None,
                        "desired": {"amount_usd": amt, "prevent_further_usage": cap},
                    }
                )
                emit(f"  -> DRIFT budget:{sku}: live={live_amt} desired=${amt} (cap={cap})")
                if apply_changes:
                    payload = {
                        "budget_type": "ProductPricing",
                        "budget_product_sku": sku,
                        "budget_amount": amt,
                        "prevent_further_usage": cap,
                        "budget_alerting": {
                            "will_alert": True,
                            "alert_recipients": b.get("alert_recipients", []),
                        },
                    }
                    if live_b and live_b.get("id"):
                        # client.request_json(
                        #     "PATCH",
                        #     f"/organizations/{org_slug}/settings/billing/budgets/{live_b['id']}",
                        #     payload=payload,
                        # )
                        applied.append(f"[DRY-RUN] PATCH billing budget '{sku}' (${amt}, keys={sorted(payload.keys())})")
                    else:
                        # client.request_json(
                        #     "POST",
                        #     f"/organizations/{org_slug}/settings/billing/budgets",
                        #     payload=payload,
                        # )
                        applied.append(f"[DRY-RUN] POST billing budget '{sku}' (${amt}, keys={sorted(payload.keys())})")
            else:
                emit(f"  -> Budget '{sku}' aligned (${amt}, prevent_further_usage={cap}).")
    else:
        skipped.append("billing_budgets (Enhanced Billing API unavailable or insufficient token scope)")
        emit("  -> SKIP: Enhanced Billing API unavailable or insufficient token scope.")

    # 4. GitHub Copilot Seat Allocation & Dormant Seat Audit
    if cop_dials.get("enabled") is True:
        reclaim_days = int(cop_dials.get("inactive_seat_reclamation_days", 30))
        emit(f"[4/7] Checking GitHub Copilot seats (idle reclamation threshold: {reclaim_days}d)...")
        seats = client.get_paginated(f"/orgs/{org_slug}/copilot/billing/seats", list_key="seats")
        idle_count = 0
        for seat in seats:
            if not isinstance(seat, dict):
                continue
            login = (seat.get("assignee") or {}).get("login")
            idle_days = days_since_iso(seat.get("last_activity_at") or seat.get("created_at"), now_utc)
            if login and idle_days is not None and idle_days >= reclaim_days:
                idle_count += 1
                warnings.append(
                    f"[FINOPS-COPILOT-IDLE] User '{login}' has been inactive on Copilot for {idle_days}d (threshold: {reclaim_days}d)."
                )
                if apply_changes and seat.get("assigning_team") is None:
                    # client.request_json(
                    #     "DELETE",
                    #     f"/orgs/{org_slug}/copilot/billing/selected_users",
                    #     payload={"selected_usernames": [login]},
                    #     allow_optional=True,
                    # )
                    applied.append(f"[DRY-RUN] Reclaim direct inactive Copilot seat for '{login}' ({idle_days}d idle)")
        emit(f"  -> Audited {len(seats)} Copilot seat(s); {idle_count} idle >= {reclaim_days}d.")
    else:
        emit("[4/7] GitHub Copilot disabled in org.yaml (skipping seat check).")

    # 5. GitHub Codespaces Organization Access Policy
    if cs_dials.get("enabled") is True:
        desired_vis = cs_dials.get("access_policy", "disabled")
        emit(f"[5/7] Checking GitHub Codespaces organization access policy (desired: {desired_vis})...")
        live_cs = client.request_json("GET", f"/orgs/{org_slug}/codespaces/access", allow_optional=True)
        if isinstance(live_cs, dict) and live_cs.get("visibility") != desired_vis:
            drifts.append(
                {
                    "surface": "codespaces_access",
                    "target": f"org:{org_slug}.codespaces_access",
                    "live": live_cs.get("visibility"),
                    "desired": desired_vis,
                }
            )
            emit(f"  -> DRIFT codespaces_access: live={live_cs.get('visibility')!r} desired={desired_vis!r}")
            if apply_changes:
                # client.request_json(
                #     "PUT",
                #     f"/orgs/{org_slug}/codespaces/access",
                #     payload={"visibility": desired_vis},
                # )
                applied.append(f"[DRY-RUN] PUT /orgs/{org_slug}/codespaces/access ({desired_vis})")
        else:
            emit("  -> Codespaces access policy aligned.")
    else:
        emit("[5/7] GitHub Codespaces disabled in org.yaml (skipping access check).")

    # 6. Per-Repository Checks (CodeQL Default Setup, Custom Retention, CODEOWNERS Audit)
    total_repos = len(resolved["repositories"])
    emit(f"[6/7] Auditing {total_repos} repository(ies) (CodeQL default setup, retention, CODEOWNERS)...")
    for idx, repo in enumerate(resolved["repositories"], start=1):
        rname = repo["name"]
        if repo["archived"]:
            emit(f"  [repo {idx}/{total_repos}] {rname} (archived - skipped)")
            continue

        repo_notes = []

        if repo["has_custom_retention"]:
            r_ret = client.request_json(
                "GET",
                f"/repos/{org_slug}/{rname}/actions/permissions/artifact-and-log-retention",
                allow_optional=True,
            )
            if isinstance(r_ret, dict) and "days" in r_ret and int(r_ret["days"]) != int(repo["artifact_retention_days"]):
                drifts.append(
                    {
                        "surface": "repo_artifact_retention",
                        "target": f"repo:{rname}.artifact_retention_days",
                        "live": int(r_ret["days"]),
                        "desired": int(repo["artifact_retention_days"]),
                    }
                )
                repo_notes.append(f"retention={r_ret['days']}d->{repo['artifact_retention_days']}d")
                if apply_changes:
                    # client.request_json(
                    #     "PUT",
                    #     f"/repos/{org_slug}/{rname}/actions/permissions/artifact-and-log-retention",
                    #     payload={"days": int(repo["artifact_retention_days"])},
                    # )
                    applied.append(f"[DRY-RUN] PUT /repos/{org_slug}/{rname} retention ({repo['artifact_retention_days']}d)")

        if repo["code_scanning_default_setup"]:
            cs_setup = client.request_json(
                "GET", f"/repos/{org_slug}/{rname}/code-scanning/default-setup", allow_optional=True
            )
            if isinstance(cs_setup, dict) and cs_setup.get("state") == "not-configured":
                drifts.append(
                    {
                        "surface": "code_scanning_default_setup",
                        "target": f"repo:{rname}.code_scanning_default_setup",
                        "live": "not-configured",
                        "desired": "configured",
                    }
                )
                repo_notes.append("codeql=not-configured")
                if apply_changes:
                    # res = client.request_json(
                    #     "PATCH",
                    #     f"/repos/{org_slug}/{rname}/code-scanning/default-setup",
                    #     payload={"state": "configured"},
                    #     allow_optional=True,
                    # )
                    applied.append(f"[DRY-RUN] PATCH /repos/{org_slug}/{rname}/code-scanning/default-setup (configured)")
            elif isinstance(cs_setup, dict) and cs_setup.get("state"):
                repo_notes.append(f"codeql={cs_setup.get('state')}")

        if repo["require_code_owner_reviews"]:
            co_found = False
            for candidate_path in (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"):
                co_resp = client.request_json(
                    "GET",
                    f"/repos/{org_slug}/{rname}/contents/{candidate_path}",
                    params={"ref": repo["default_branch"]},
                    allow_optional=True,
                )
                if isinstance(co_resp, dict) and co_resp.get("name") == "CODEOWNERS":
                    co_found = True
                    break
            if not co_found:
                warnings.append(
                    f"[REPO-CODEOWNERS-MISSING] Repository '{rname}' requires CODEOWNERS review but has no CODEOWNERS file on '{repo['default_branch']}'."
                )
                repo_notes.append("codeowners=missing")
            else:
                repo_notes.append("codeowners=ok")

        status_str = ", ".join(repo_notes) if repo_notes else "ok"
        emit(f"  [repo {idx}/{total_repos}] {rname} ({repo['default_branch']}) -> {status_str}")

    # 7. Read-Only Seat & Identity Metadata Audits (Never mutated)
    idp_teams = [t for t in resolved["teams"] if t.get("idp_group_id") and not t.get("parent_team")]
    emit(
        f"[7/7] Auditing outside collaborators & Entra ID team metadata ({len(idp_teams)} IdP-mapped team(s))..."
    )
    outside_collabs = client.get_paginated(f"/orgs/{org_slug}/outside_collaborators")
    if outside_collabs:
        warnings.append(
            f"[FINOPS-OUTSIDE-COLLABS] Organization '{org_slug}' has {len(outside_collabs)} outside collaborator(s) consuming GHEC license seats outside teams.yaml."
        )
        emit(f"  -> WARN: {len(outside_collabs)} outside collaborator(s) found.")
    else:
        emit("  -> 0 outside collaborators found.")

    for t_idx, team in enumerate(idp_teams, start=1):
        declared_idp = team.get("idp_group_id")
        tslug = team["slug"]
        ext = client.request_json(
            "GET", f"/orgs/{org_slug}/teams/{tslug}/external-groups", allow_optional=True
        )
        live_groups = (ext or {}).get("groups") or []
        live_group_id = str(live_groups[0].get("group_id")) if live_groups else None
        if live_group_id != str(declared_idp):
            warnings.append(
                f"[IDP-METADATA-DRIFT] Team '{tslug}' declares idp_group_id='{declared_idp}' in teams.yaml, but live GitHub reports '{live_group_id}'."
            )
            emit(f"  [idp-team {t_idx}/{len(idp_teams)}] {tslug} -> DRIFT (live={live_group_id})")
        else:
            emit(f"  [idp-team {t_idx}/{len(idp_teams)}] {tslug} -> ok")

    return {
        "organization": org_slug,
        "mode": "apply" if apply_changes else "check",
        "drifts": drifts,
        "applied": applied,
        "warnings": warnings,
        "skipped": skipped,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit (--check) or reconcile (--apply) GitHub REST-only security & FinOps dials."
    )
    parser.add_argument("--org", required=True, help="Managed GitHub Organization slug (e.g. taswater)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Read-only drift & FinOps audit")
    mode.add_argument("--apply", action="store_true", help="Preview/apply REST-only dials to GitHub")
    parser.add_argument("--fail-on-drift", action="store_true", help="Exit 1 when --check detects drift")
    parser.add_argument("--json-out", help="Optional path to write structured JSON report")
    parser.add_argument("--api-url", default=os.environ.get("GITHUB_API_URL", "https://api.github.com"))
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress incremental per-stage and per-repository progress output on stderr",
    )
    args = parser.parse_args()

    start_time = time.monotonic()
    progress_fn = None if args.quiet else stderr_progress_logger

    org_slug = args.org.strip().lower()
    if progress_fn:
        progress_fn(f"Loading local YAML configuration for organization '{org_slug}'...")
    resolved = resolve_org_config(REPO_ROOT, org_slug)
    if progress_fn:
        progress_fn(
            f"Loaded {len(resolved['teams'])} team(s) and {len(resolved['repositories'])} repository definition(s)."
        )

    client = GitHubRestClient(api_url=args.api_url)
    summary = reconcile_organization(
        client,
        resolved,
        apply_changes=args.apply,
        progress_callback=progress_fn,
    )

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    elapsed = time.monotonic() - start_time
    print(
        f"\nREST Governance Reconciler ({summary['mode']}): org='{org_slug}', "
        f"drifts={len(summary['drifts'])}, planned_or_applied={len(summary['applied'])}, "
        f"warnings={len(summary['warnings'])} (completed in {elapsed:.1f}s)",
        flush=True,
    )
    for d in summary["drifts"]:
        print(f"  DRIFT [{d['surface']}] {d['target']}: live={d['live']!r} -> desired={d['desired']!r}")
    for a in summary["applied"]:
        print(f"  APPLIED: {a}")
    for w in summary["warnings"]:
        print(f"  WARN: {w}")
    for s in summary["skipped"]:
        print(f"  SKIP: {s}")

    if args.check and args.fail_on_drift and summary["drifts"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
