#!/usr/bin/env python3
"""Validate the machine-readable global engineering governance baseline."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "governance" / "zhixu-engineering-standard.json"
MATURITY_REGISTER = ROOT / "governance" / "module-maturity-register.json"
METRIC_CATALOG = ROOT / "governance" / "metric-catalog.json"
DOCS = {
    "global": ROOT / "docs" / "GLOBAL_ENGINEERING_GOVERNANCE.md",
    "maturity": ROOT / "docs" / "ENTERPRISE_EVOLUTION_MODEL.md",
    "operations": ROOT / "docs" / "PROJECT_OPERATING_SYSTEM.md",
    "pr_template": ROOT / ".github" / "pull_request_template.md",
}


def validate() -> list[str]:
    errors: list[str] = []
    try:
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception as exc:  # fail closed on malformed governance config
        return [f"invalid governance JSON: {exc}"]

    for key in ("standard_id", "version", "scope", "principles", "six_dimensions",
                "maturity_levels", "delivery_states", "release_gates", "prohibited_claims"):
        if key not in data:
            errors.append(f"missing config key: {key}")

    dimensions = data.get("six_dimensions", [])
    expected_dimensions = {
        "standardization", "normalization", "refinement",
        "informatization", "visualization", "intelligence",
    }
    actual_dimensions = {item.get("id") for item in dimensions if isinstance(item, dict)}
    if actual_dimensions != expected_dimensions:
        errors.append("six_dimensions must define exactly the six governance dimensions")

    levels = data.get("maturity_levels", [])
    if [item.get("level") for item in levels if isinstance(item, dict)] != list(range(1, 8)):
        errors.append("maturity_levels must define L1 through L7 in order")
    if any(not item.get("exit_gate") for item in levels if isinstance(item, dict)):
        errors.append("every maturity level must have at least one exit gate")

    for path, key in ((MATURITY_REGISTER, "modules"), (METRIC_CATALOG, "metrics")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            entries = payload.get(key, [])
            ids = [item.get("module_id" if key == "modules" else "metric_id") for item in entries]
            if not entries or any(not value for value in ids) or len(ids) != len(set(ids)):
                errors.append(f"{path.name} must contain non-empty entries with unique IDs")
            if key == "modules":
                allowed = {"not_assessed", "in_progress", "evidence_pending", "passed", "blocked"}
                for item in entries:
                    if item.get("assessment_status") not in allowed:
                        errors.append(f"invalid maturity status for {item.get('module_id')}")
                    if item.get("assessment_status") == "not_assessed" and item.get("current_level") is not None:
                        errors.append(f"unassessed module cannot claim current_level: {item.get('module_id')}")
            else:
                for item in entries:
                    if item.get("integration_status") != "integrated" and item.get("value") is not None:
                        errors.append(f"unintegrated metric cannot claim a value: {item.get('metric_id')}")
        except Exception as exc:
            errors.append(f"invalid {path.name}: {exc}")

    for name, path in DOCS.items():
        if not path.is_file() or not path.read_text(encoding="utf-8").strip():
            errors.append(f"missing or empty governance artifact: {path.relative_to(ROOT)}")

    if not errors:
        global_doc = DOCS["global"].read_text(encoding="utf-8")
        for phrase in ("标准化", "规范化", "精细化", "信息化", "可视化", "智能化",
                       "Definition of Ready", "Definition of Done", "安全、隐私与 AI"):
            if phrase not in global_doc:
                errors.append(f"global governance document missing required section: {phrase}")

        maturity_doc = DOCS["maturity"].read_text(encoding="utf-8")
        for phrase in ("标准化", "流程化", "信息化", "数字化", "数智化", "智能化", "AI 化"):
            if phrase not in maturity_doc:
                errors.append(f"maturity document missing stage: {phrase}")

        template = DOCS["pr_template"].read_text(encoding="utf-8")
        for phrase in ("标准化", "规范化", "精细化", "信息化", "可视化", "智能化",
                       "企业进化阶段", "验收与安全", "验证证据"):
            if phrase not in template:
                errors.append(f"PR template missing required review prompt: {phrase}")

    return errors


if __name__ == "__main__":
    failures = validate()
    if failures:
        for failure in failures:
            print("FAIL:", failure)
        raise SystemExit(1)
    print("Global engineering governance baseline: OK (six dimensions, seven maturity levels, module register, metric catalog, required artifacts).")
