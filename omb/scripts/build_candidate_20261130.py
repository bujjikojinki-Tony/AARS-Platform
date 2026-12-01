"""Build the OMB-003 development-review candidate ZIP with the current 344-test source.

This is a development-review-only artifact. It is not a formal release or a frozen
baseline. The script copies the current worktree into an ``omb/`` prefix, regenerates
the source/version/candidate manifests, imports the latest acceptance evidence, and
writes a SHA-256 verified archive under ``outputs/``.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path


WORK = Path(__file__).resolve().parents[1]
REPO_ROOT = WORK.parent.parent
OUTPUTS = REPO_ROOT / "outputs"
EVIDENCE = OUTPUTS / "OMB_003E_GATE_REVIEW"

ARCHIVE_NAME = "AARS_OMB_003_DEVELOPMENT_CANDIDATE_20261130.zip"
REGRESSION_TESTS = 344

# Directories/files that must never appear in a review candidate.
EXCLUDE_DIRS = {
    ".venv", ".devdata", ".test-tmp", "artifacts", "__pycache__",
    ".pytest_cache", "frozen_archive", ".git",
}
EXCLUDE_FILES = {".DS_Store"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def collect_files(src: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(src.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(src)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if rel.name in EXCLUDE_FILES:
            continue
        files.append(rel)
    return files


def write_json(path: Path, obj: dict) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    stage = WORK / ".candidate-stage-20261130"
    if stage.exists():
        shutil.rmtree(stage)
    omb = stage / "omb"
    omb.mkdir(parents=True)

    rel_files = collect_files(WORK)
    for rel in rel_files:
        dst = omb / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(WORK / rel, dst)

    # Import the latest acceptance evidence so the candidate is self-contained.
    evidence_dst = omb / "evidence" / "003e"
    evidence_dst.mkdir(parents=True, exist_ok=True)
    imported = 0
    for name in (
        "OMB_003_CLOSEOUT_20261128.md",
        "OMB_003_ACCEPTANCE_ADDENDUM.md",
        "OMB_003_DEVELOPMENT_CANDIDATE_20261129.md",
        "OMB_003_EVIDENCE_QUERY_REVIEW.md",
        "OMB_003_EVIDENCE_STDIO_RETEST.md",
        "OMB_003_LEGACY_ROLLBACK_REHEARSAL.md",
        "OMB_003_MCP_CONCURRENCY_RETEST.md",
        "OMB_003_NATIVE_OPERATOR_BRIDGE.md",
        "OMB_003_NATIVE_OPERATOR_SIGNER_REVIEW.md",
        "OMB_003_OPERATOR_PRESENCE_HOST_REVIEW.md",
        "OMB_003_OPERATOR_BRIDGE_PROTOCOL_RETEST.md",
        "OMB_003_OPERATOR_ISOLATION_RETEST.md",
        "OMB_003_ROLLBACK_RETEST.md",
        "OMB_003_RUNTIME_VERSION_RETEST.md",
        "OMB_003_DESKTOP_PRESENCE_TRIO_PASS.json",
        "OMB_003_DESKTOP_DECISIONS_20261130.json",
        "OMB_003_DESKTOP_APPROVAL_PASS.json",
        "OMB_003_OPERATOR_ISOLATION_REGRESSION.xml",
        "OMB_003_OPERATOR_BRIDGE_PROTOCOL_REGRESSION.xml",
        "OMB_003_CANDIDATE_REGRESSION_20261129.xml",
        "MCP_ACCEPTANCE.json",
        "REGRESSION_RESULTS.xml",
        "REVIEW_DECISION.json",
        "REVIEW_DECISION.md",
        "TM_MCP_03_APPROVAL.json",
    ):
        src_file = EVIDENCE / name
        if src_file.is_file():
            shutil.copy2(src_file, evidence_dst / name)
            imported += 1

    # Regenerate the per-file source manifest over the final stage tree.
    source_manifest_files: dict[str, dict] = {}
    for path in sorted((omb).rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(omb).as_posix()
        data = path.read_bytes()
        source_manifest_files[rel] = {"sha256": sha256(data), "bytes": len(data)}

    versions = {
        "current": {
            "version": "omb-003e-review",
            "local_source_base_commit": "e01610304dda467f2b15f2685b5435f09a35215a",
            "local_source_state": "includes operator-presence working tree changes",
            "status": "BLOCKED_REVIEW_CANDIDATE",
            "original_local_automated_tests_passed": REGRESSION_TESTS,
        },
        "history": [
            {
                "version": "omb-003e-review",
                "local_source_base_commit": "e01610304dda467f2b15f2685b5435f09a35215a",
                "local_source_state": "includes operator-presence working tree changes",
                "status": "BLOCKED_REVIEW_CANDIDATE",
                "original_local_automated_tests_passed": REGRESSION_TESTS,
            }
        ],
        "publication_scope": (
            "Source, tests, reviewed design contracts and synthetic fixture. "
            "The public tree has separate Git history and excludes local runtime evidence."
        ),
        "source_exception_accepted": True,
    }
    write_json(omb / "VERSIONS.json", versions)

    source_manifest = {
        "version": "omb-003e-review",
        "files": source_manifest_files,
        "regression_tests": REGRESSION_TESTS,
    }
    write_json(omb / "SOURCE_MANIFEST.json", source_manifest)

    # The candidate manifest lives at the archive root, outside the ``omb/`` tree.
    candidate_manifest = {
        "classification": "DEVELOPMENT_REVIEW_ONLY",
        "formal_release": "BLOCKED",
        "generated_at_utc": now_iso(),
        "source_snapshot_commit": "63d0a3af85f13171611ab7b2e9575dd0fbe98da5",
        "local_source_base_commit": "e01610304dda467f2b15f2685b5435f09a35215a",
        "regression": {
            "tests": REGRESSION_TESTS,
            "failures": 0,
            "errors": 0,
            "skipped": 0,
        },
        "evidence_imported": imported,
        "operator_presence": {
            "apple_signing_required": False,
            "desktop_approval": "PASS",
            "desktop_rejection": "PASS",
            "desktop_system_cancel": "PASS",
            "production_bot_isolation": "PENDING",
            "formal_freeze": "BLOCKED",
        },
    }
    write_json(stage / "CANDIDATE_MANIFEST.json", candidate_manifest)

    OUTPUTS.mkdir(exist_ok=True)
    archive = OUTPUTS / ARCHIVE_NAME
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(stage.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(stage).as_posix())

    with zipfile.ZipFile(archive) as zf:
        assert zf.testzip() is None, "archive integrity check failed"
        names = zf.namelist()
        assert len(names) == len(set(names)), "duplicate archive entries"
        for path in sorted(stage.rglob("*")):
            if path.is_file():
                rel = path.relative_to(stage).as_posix()
                assert sha256(zf.read(rel)) == sha256(path.read_bytes()), rel

    digest = sha256(archive.read_bytes())
    (OUTPUTS / (ARCHIVE_NAME + ".sha256")).write_text(digest + "  " + ARCHIVE_NAME + "\n")

    print(json.dumps({
        "archive": str(archive),
        "bytes": archive.stat().st_size,
        "sha256": digest,
        "entries": len(names),
        "regression_tests": REGRESSION_TESTS,
        "evidence_imported": imported,
        "decision": "BLOCKED",
    }, indent=2))

    shutil.rmtree(stage)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
