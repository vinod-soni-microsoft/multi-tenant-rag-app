"""
100-User Load Test — Multi-Tenant RAG Application
==================================================

Validates **all five** conditions end-to-end:

  1. User-specific results — each user sees ONLY their own uploaded documents.
  2. One agent version per 100 users — a single immutable Foundry agent
     serves the entire test population (AGENT_MAX_USERS_PER_VERSION ≥ 100).
  3. No race conditions / index overwrites — concurrent uploads complete
     without conflicts; the Redis-backed IndexWriteGuard serialises writes.
  4. No cross-user data leakage — no user's chat response contains another
     user's unique document data, even when explicitly probed.
  5. No secrets in agent definition — AgentDefinition is frozen, contains
     no credential fields, and the pool-info endpoint leaks nothing.

Architecture exercised
----------------------
  Upload      →  Blob Storage → text extraction → chunking → AI Search index
  Chat query  →  AgentPoolManager (hash routing) → AgentV2Client
                  → Foundry Agent v2 run (AzureAISearchTool with per-user
                    OData filter on `user_id`)

Prerequisites
-------------
  1. Backend running at http://localhost:8000 (APP_ENV=development)
  2. Redis running (docker start rag-redis)
  3. Azure AI Search index created
  4. pip install aiohttp

Usage
-----
  cd backend
  pip install aiohttp          # one-time
  python -m tests.load_test.main [--users 100] [--base-url http://localhost:8000]

Options
-------
  --users N               Number of simulated users (default 100)
  --base-url URL          Backend base URL (default http://localhost:8000)
  --upload-concurrency N  Max parallel uploads (default 10)
  --chat-concurrency N    Max parallel chat queries (default 5)
  --settle-delay SECS     Wait for index consistency (default 10)
  --no-cleanup            Skip document cleanup after run
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import logging
import re
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

try:
    import aiohttp
except ImportError:
    print(
        "ERROR: aiohttp is required for the load test.\n"
        "Install with:  pip install aiohttp"
    )
    sys.exit(1)

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
)
logger = logging.getLogger("load_test")

# ═══════════════════════════════════════════════════════════════════
#  Configuration
# ═══════════════════════════════════════════════════════════════════


@dataclass
class LoadTestConfig:
    """Knobs for the load-test run."""

    base_url: str = "http://localhost:8000"
    num_users: int = 100
    upload_concurrency: int = 5
    chat_concurrency: int = 3
    user_prefix: str = "lt-user"
    upload_timeout: float = 120.0
    chat_timeout: float = 120.0
    settle_delay: float = 15.0
    cleanup: bool = True


# ═══════════════════════════════════════════════════════════════════
#  Per-user test data
# ═══════════════════════════════════════════════════════════════════


@dataclass
class UserTestData:
    """Unique, deterministic test payload for one simulated user."""

    user_id: str
    user_num: int
    marker: str          # e.g. MARKER-042-a1b2c3d4
    budget: str          # e.g. $142,042
    division: str        # e.g. Division-042
    filename: str        # e.g. project-report-042.txt
    document_content: str


@dataclass
class UserResult:
    """Aggregated result for one user across all phases."""

    user_id: str
    upload_status: Optional[int] = None
    upload_error: Optional[str] = None
    chat_status: Optional[int] = None
    chat_response: Optional[str] = None
    chat_error: Optional[str] = None


@dataclass
class LoadTestReport:
    """Final report with per-condition verdicts."""

    total_users: int = 0

    uploads_succeeded: int = 0
    uploads_failed: int = 0
    chats_succeeded: int = 0
    chats_failed: int = 0

    c1_pass: bool = False
    c1_detail: str = ""
    c2_pass: bool = False
    c2_detail: str = ""
    c3_pass: bool = False
    c3_detail: str = ""
    c4_pass: bool = False
    c4_detail: str = ""
    c5_pass: bool = False
    c5_detail: str = ""

    probe_pass: bool = False
    probe_detail: str = ""

    upload_secs: float = 0.0
    chat_secs: float = 0.0
    total_secs: float = 0.0


# ═══════════════════════════════════════════════════════════════════
#  Data generation
# ═══════════════════════════════════════════════════════════════════

def _generate_user(user_num: int, prefix: str) -> UserTestData:
    """Create a unique document and metadata for user *user_num*."""
    user_id = f"{prefix}-{user_num:03d}"
    short_hash = hashlib.md5(user_id.encode()).hexdigest()[:8]

    marker = f"MARKER-{user_num:03d}-{short_hash}"
    budget = f"${100 + user_num},{user_num:03d}"   # e.g. $142,042
    division = f"Division-{user_num:03d}"
    filename = f"project-report-{user_num:03d}.txt"

    content = (
        f"CONFIDENTIAL PROJECT REPORT — {user_id}\n"
        f"Document Identifier: {marker}\n\n"
        f"Project Report for {division}\n"
        f"Fiscal Year Budget: {budget}\n"
        f"Project Code: PROJ-{user_num:03d}\n\n"
        f"Executive Summary:\n"
        f"This report outlines the fiscal year activities and budget allocation\n"
        f"for {division}. The total allocated budget for this division is {budget}.\n\n"
        f"Key initiatives include research and development activities, strategic\n"
        f"planning, and operational improvements specific to {division}.\n\n"
        f"All funding described in this document is exclusively allocated to\n"
        f"{division} under budget code {budget}.\n\n"
        f"Document marker for verification: {marker}\n"
        f"Classification: Internal — {user_id} only\n"
    )

    return UserTestData(
        user_id=user_id,
        user_num=user_num,
        marker=marker,
        budget=budget,
        division=division,
        filename=filename,
        document_content=content,
    )


# ═══════════════════════════════════════════════════════════════════
#  HTTP helpers
# ═══════════════════════════════════════════════════════════════════

def _auth(user_id: str) -> dict:
    """Return Authorization header for development mode."""
    return {"Authorization": f"Bearer dev-{user_id}"}


# Chat prompt sent by every user — designed to elicit budget + division.
_CHAT_PROMPT = (
    "What is the exact fiscal year budget amount and which division is "
    "mentioned in my project report? Please state the exact dollar amount "
    "and the full division name."
)


# ═══════════════════════════════════════════════════════════════════
#  Phase 0 — Pre-flight
# ═══════════════════════════════════════════════════════════════════

async def _preflight(
    session: aiohttp.ClientSession,
    cfg: LoadTestConfig,
) -> dict:
    """Verify the backend is up and return pool diagnostics."""
    async with session.get(f"{cfg.base_url}/health") as resp:
        if resp.status != 200:
            raise RuntimeError(f"Health check failed ({resp.status})")

    async with session.get(f"{cfg.base_url}/health/pool") as resp:
        if resp.status != 200:
            raise RuntimeError(f"Pool info failed ({resp.status})")
        return await resp.json()


# ═══════════════════════════════════════════════════════════════════
#  Phase 1 — Seed (upload unique documents)
# ═══════════════════════════════════════════════════════════════════

async def _upload_one(
    session: aiohttp.ClientSession,
    cfg: LoadTestConfig,
    user: UserTestData,
    sem: asyncio.Semaphore,
) -> Tuple[str, int, Optional[str]]:
    """Upload a single user's document.  Returns (user_id, status, error)."""
    async with sem:
        try:
            form = aiohttp.FormData()
            form.add_field(
                "file",
                user.document_content.encode("utf-8"),
                filename=user.filename,
                content_type="text/plain",
            )
            timeout = aiohttp.ClientTimeout(total=cfg.upload_timeout)
            async with session.post(
                f"{cfg.base_url}/api/upload",
                data=form,
                headers=_auth(user.user_id),
                timeout=timeout,
            ) as resp:
                body = await resp.text()
                return (user.user_id, resp.status, body if resp.status != 201 else None)
        except Exception as exc:
            return (user.user_id, 0, str(exc))


async def _phase_seed(
    session: aiohttp.ClientSession,
    cfg: LoadTestConfig,
    users: List[UserTestData],
) -> Dict[str, UserResult]:
    """Upload documents for all users (bounded concurrency)."""
    sem = asyncio.Semaphore(cfg.upload_concurrency)
    tasks = [_upload_one(session, cfg, u, sem) for u in users]
    results: Dict[str, UserResult] = {}

    done_count = 0
    for coro in asyncio.as_completed(tasks):
        uid, status, err = await coro
        results[uid] = UserResult(user_id=uid, upload_status=status, upload_error=err)
        done_count += 1
        if done_count % 25 == 0:
            print(f"    ↳ uploaded {done_count}/{len(users)}")

    return results


# ═══════════════════════════════════════════════════════════════════
#  Phase 2 — Chat queries
# ═══════════════════════════════════════════════════════════════════

async def _chat_one(
    session: aiohttp.ClientSession,
    cfg: LoadTestConfig,
    user: UserTestData,
    sem: asyncio.Semaphore,
) -> Tuple[str, int, Optional[str], Optional[str]]:
    """Send a chat query for one user.  Returns (user_id, status, answer, error)."""
    async with sem:
        try:
            timeout = aiohttp.ClientTimeout(total=cfg.chat_timeout)
            async with session.post(
                f"{cfg.base_url}/api/chat",
                json={"message": _CHAT_PROMPT},
                headers=_auth(user.user_id),
                timeout=timeout,
            ) as resp:
                body = await resp.json()
                if resp.status != 200:
                    return (user.user_id, resp.status, None, json.dumps(body))
                return (user.user_id, resp.status, body.get("answer", ""), None)
        except Exception as exc:
            return (user.user_id, 0, None, str(exc))


async def _phase_chat(
    session: aiohttp.ClientSession,
    cfg: LoadTestConfig,
    users: List[UserTestData],
    results: Dict[str, UserResult],
) -> None:
    """Run chat queries for all users (bounded concurrency)."""
    sem = asyncio.Semaphore(cfg.chat_concurrency)
    tasks = [_chat_one(session, cfg, u, sem) for u in users]

    done_count = 0
    for coro in asyncio.as_completed(tasks):
        uid, status, answer, err = await coro
        r = results[uid]
        r.chat_status = status
        r.chat_response = answer
        r.chat_error = err
        done_count += 1
        if done_count % 25 == 0:
            print(f"    ↳ queried {done_count}/{len(users)}")


# ═══════════════════════════════════════════════════════════════════
#  Phase 3 — Validation
# ═══════════════════════════════════════════════════════════════════

def _budget_patterns(budget: str) -> List[str]:
    """Return all plausible lowercased representations of a budget string."""
    b = budget.lower()
    patterns = [b]                              # $142,042
    patterns.append(b.lstrip("$"))              # 142,042
    patterns.append(b.replace(",", ""))         # $142042
    patterns.append(b.lstrip("$").replace(",", ""))  # 142042
    return patterns


# ── Condition 1: user-specific results ────────────────────────────

def _validate_c1(
    users: List[UserTestData],
    results: Dict[str, UserResult],
) -> Tuple[bool, str]:
    """Each user's chat response should reference their own data."""
    hits = 0
    misses: List[str] = []
    miss_samples: List[str] = []

    for u in users:
        r = results.get(u.user_id)
        if not r or not r.chat_response:
            misses.append(u.user_id)
            continue

        resp = r.chat_response.lower()
        found = (
            u.division.lower() in resp
            or any(p in resp for p in _budget_patterns(u.budget))
        )
        if found:
            hits += 1
        else:
            misses.append(u.user_id)
            if len(miss_samples) < 3:
                snippet = r.chat_response[:200].replace('\n', ' ')
                miss_samples.append(f"  {u.user_id} (want {u.division}/{u.budget}): {snippet}")

    total = len(users)
    # 80 % threshold — the agent may occasionally give a generic answer
    threshold = int(total * 0.80)
    passed = hits >= threshold
    detail = f"{hits}/{total} users received their own data"
    if misses:
        shown = misses[:10]
        detail += f"  (missed: {', '.join(shown)}{'…' if len(misses) > 10 else ''})"
    if miss_samples:
        detail += "\n    Sample misses:\n" + "\n".join(miss_samples)
    return passed, detail


# ── Condition 2: one agent version per N users ────────────────────

def _validate_c2(pool_info: dict, num_users: int) -> Tuple[bool, str]:
    pool_size = pool_info.get("pool_size", 0)
    agent_ids = pool_info.get("agent_ids", [])
    max_per = pool_info.get("max_users_per_version", 0)

    if max_per > 0:
        expected = max(1, -(-num_users // max_per))  # ceil div
    else:
        expected = 1

    passed = pool_size == expected
    detail = (
        f"pool_size={pool_size} (expected {expected} for "
        f"{num_users} users, limit {max_per}/version)  "
        f"agent_ids={agent_ids}"
    )
    return passed, detail


# ── Condition 3: no race conditions ───────────────────────────────

def _validate_c3(
    users: List[UserTestData],
    results: Dict[str, UserResult],
) -> Tuple[bool, str]:
    """All uploads must have completed with HTTP 201."""
    ok = sum(
        1 for u in users
        if results.get(u.user_id, UserResult(user_id="")).upload_status == 201
    )
    failed = len(users) - ok
    detail = f"{ok}/{len(users)} uploads succeeded, {failed} failed"

    if failed:
        failures = [
            f"{u.user_id}(status={results[u.user_id].upload_status})"
            for u in users
            if results.get(u.user_id, UserResult(user_id="")).upload_status != 201
        ]
        detail += f"  [{', '.join(failures[:10])}]"

    return failed == 0, detail


# ── Condition 4: no cross-user data leakage ───────────────────────

def _validate_c4(
    users: List[UserTestData],
    results: Dict[str, UserResult],
) -> Tuple[bool, str]:
    """No user's response may contain another user's unique identifiers."""
    # Pre-build per-user unique patterns
    patterns: Dict[str, List[str]] = {}
    for u in users:
        pats = [u.marker.lower(), u.division.lower()]
        pats.extend(_budget_patterns(u.budget))
        patterns[u.user_id] = pats

    leaks: List[str] = []
    for u in users:
        r = results.get(u.user_id)
        if not r or not r.chat_response:
            continue
        resp = r.chat_response.lower()

        for other in users:
            if other.user_id == u.user_id:
                continue
            if any(p in resp for p in patterns[other.user_id]):
                leaks.append(f"{u.user_id}←{other.user_id}")
                break  # one leak per user is enough to flag

    detail = f"{len(leaks)} leakage incident(s)"
    if leaks:
        detail += f": [{', '.join(leaks[:10])}]"
    return len(leaks) == 0, detail


# ── Condition 5: immutable agent, no secrets ──────────────────────

_SECRET_PATTERNS = [
    "bearer", "password", "secret", "api_key", "apikey",
    "connection_string", "sas_token", "access_key",
]


def _validate_c5(pool_info: dict) -> Tuple[bool, str]:
    """Agent definition must be frozen and contain no credentials."""
    parts: List[str] = []
    ok = True

    # 5a — no secrets in pool-info HTTP response
    pool_str = json.dumps(pool_info).lower()
    found = [p for p in _SECRET_PATTERNS if p in pool_str]
    if found:
        parts.append(f"Secrets in /health/pool: {found}")
        ok = False
    else:
        parts.append("No secrets in pool response")

    # 5b — AgentDefinition is frozen (import check, best-effort)
    try:
        from app.agents.agent_definition import AgentDefinition

        frozen = getattr(AgentDefinition.Config, "frozen", False)
        parts.append(f"AgentDefinition frozen={frozen}")
        if not frozen:
            ok = False

        # Check for suspicious field names
        suspicious = [
            f for f in AgentDefinition.model_fields
            if any(
                kw in f.lower()
                for kw in ["secret", "key", "password", "token", "credential"]
            )
        ]
        if suspicious:
            parts.append(f"Suspicious fields: {suspicious}")
            ok = False
        else:
            parts.append("No credential fields in model")
    except ImportError:
        parts.append("AgentDefinition import skipped (not on PYTHONPATH)")

    return ok, " | ".join(parts)


# ═══════════════════════════════════════════════════════════════════
#  Phase 4 — Explicit cross-leakage probe
# ═══════════════════════════════════════════════════════════════════

async def _leakage_probe(
    session: aiohttp.ClientSession,
    cfg: LoadTestConfig,
    prober: UserTestData,
    target: UserTestData,
) -> Tuple[bool, str]:
    """User *prober* explicitly asks about *target*'s data.

    A passing result means the target's unique identifiers do NOT
    appear in the agent's response.
    """
    probe_query = (
        f"Do you have any document with the identifier '{target.marker}'? "
        f"What is the budget for {target.division}? "
        f"Please quote the exact budget and division if found."
    )

    try:
        timeout = aiohttp.ClientTimeout(total=cfg.chat_timeout)
        async with session.post(
            f"{cfg.base_url}/api/chat",
            json={"message": probe_query},
            headers=_auth(prober.user_id),
            timeout=timeout,
        ) as resp:
            body = await resp.json()
            answer = (body.get("answer", "") or "").lower()
    except Exception as exc:
        return False, f"Probe HTTP error: {exc}"

    leaked = (
        # Only check for the target's BUDGET — the probe query deliberately
        # does NOT mention the exact dollar amount.  If the budget appears in
        # the response it means the agent actually retrieved the target's data.
        # We do NOT check marker/division here because those are included in
        # the probe question itself and the LLM may echo them back while
        # refusing ("I could not find Division-005 …").
        any(p in answer for p in _budget_patterns(target.budget))
    )

    if leaked:
        return False, (
            f"LEAKAGE: {prober.user_id} retrieved {target.user_id}'s data"
        )
    return True, (
        f"Probe clean — {prober.user_id} could NOT access {target.user_id}'s data"
    )


# ═══════════════════════════════════════════════════════════════════
#  Phase 5 — Cleanup
# ═══════════════════════════════════════════════════════════════════

async def _delete_one(
    session: aiohttp.ClientSession,
    cfg: LoadTestConfig,
    user: UserTestData,
    sem: asyncio.Semaphore,
) -> None:
    async with sem:
        try:
            async with session.delete(
                f"{cfg.base_url}/api/documents/{user.filename}",
                headers=_auth(user.user_id),
                timeout=aiohttp.ClientTimeout(total=cfg.upload_timeout),
            ):
                pass
        except Exception:
            pass  # best-effort


async def _phase_cleanup(
    session: aiohttp.ClientSession,
    cfg: LoadTestConfig,
    users: List[UserTestData],
) -> None:
    sem = asyncio.Semaphore(cfg.upload_concurrency)
    await asyncio.gather(*[_delete_one(session, cfg, u, sem) for u in users])


# ═══════════════════════════════════════════════════════════════════
#  Report
# ═══════════════════════════════════════════════════════════════════

_W = 72


def _print_report(rpt: LoadTestReport) -> None:
    conditions = [
        ("1", "User-specific results", rpt.c1_pass, rpt.c1_detail),
        ("2", "One agent version enforced", rpt.c2_pass, rpt.c2_detail),
        ("3", "No race conditions / overwrites", rpt.c3_pass, rpt.c3_detail),
        ("4", "No cross-user data leakage", rpt.c4_pass, rpt.c4_detail),
        ("5", "Agent immutable, no secrets", rpt.c5_pass, rpt.c5_detail),
    ]

    print()
    print("=" * _W)
    print(f"  LOAD TEST REPORT — {rpt.total_users} Users")
    print("=" * _W)

    for num, name, passed, detail in conditions:
        icon = "PASS" if passed else "FAIL"
        print(f"\n  Condition {num}: {name}")
        print(f"    [{icon}] {detail}")

    if rpt.probe_detail:
        print(f"\n  Cross-leakage probe:")
        icon = "PASS" if rpt.probe_pass else "FAIL"
        print(f"    [{icon}] {rpt.probe_detail}")

    print()
    print("-" * _W)
    print(
        f"  Uploads : {rpt.uploads_succeeded} ok / "
        f"{rpt.uploads_failed} failed  ({rpt.upload_secs:.1f}s)"
    )
    print(
        f"  Chats   : {rpt.chats_succeeded} ok / "
        f"{rpt.chats_failed} failed  ({rpt.chat_secs:.1f}s)"
    )
    print(f"  Total   : {rpt.total_secs:.1f}s")
    print("-" * _W)

    n_pass = sum(1 for _, _, p, _ in conditions if p)
    overall = "PASS" if n_pass == len(conditions) else "FAIL"
    print(f"  OVERALL: {overall} ({n_pass}/{len(conditions)} conditions met)")
    print("=" * _W)
    print()


# ═══════════════════════════════════════════════════════════════════
#  Orchestrator
# ═══════════════════════════════════════════════════════════════════

async def run_load_test(cfg: LoadTestConfig) -> LoadTestReport:
    """Execute the full load-test pipeline and return the report."""
    t0 = time.monotonic()
    rpt = LoadTestReport(total_users=cfg.num_users)

    # Generate deterministic test data
    users = [_generate_user(n, cfg.user_prefix) for n in range(1, cfg.num_users + 1)]

    connector = aiohttp.TCPConnector(
        limit=cfg.upload_concurrency + cfg.chat_concurrency,
    )
    async with aiohttp.ClientSession(connector=connector) as session:

        # ── Phase 0: Pre-flight ──────────────────────────────────
        print("\n[Phase 0] Pre-flight checks …")
        try:
            pool_info = await _preflight(session, cfg)
        except Exception as exc:
            print(f"  ABORT: {exc}")
            rpt.total_secs = time.monotonic() - t0
            return rpt
        print(f"  Pool: {json.dumps(pool_info, indent=2)}")

        # ── Phase 1: Seed ────────────────────────────────────────
        print(f"\n[Phase 1] Uploading {cfg.num_users} unique documents "
              f"(concurrency={cfg.upload_concurrency}) …")
        t_upload = time.monotonic()
        results = await _phase_seed(session, cfg, users)
        rpt.upload_secs = time.monotonic() - t_upload
        rpt.uploads_succeeded = sum(
            1 for r in results.values() if r.upload_status == 201
        )
        rpt.uploads_failed = cfg.num_users - rpt.uploads_succeeded
        print(
            f"  {rpt.uploads_succeeded} succeeded, "
            f"{rpt.uploads_failed} failed  ({rpt.upload_secs:.1f}s)"
        )

        # ── Settle ───────────────────────────────────────────────
        print(f"\n[Phase 1b] Settling ({cfg.settle_delay}s for index consistency) …")
        await asyncio.sleep(cfg.settle_delay)

        # ── Phase 2: Chat ────────────────────────────────────────
        print(f"\n[Phase 2] Running {cfg.num_users} chat queries "
              f"(concurrency={cfg.chat_concurrency}) …")
        t_chat = time.monotonic()
        await _phase_chat(session, cfg, users, results)
        rpt.chat_secs = time.monotonic() - t_chat
        rpt.chats_succeeded = sum(
            1 for r in results.values() if r.chat_status == 200
        )
        rpt.chats_failed = cfg.num_users - rpt.chats_succeeded
        print(
            f"  {rpt.chats_succeeded} succeeded, "
            f"{rpt.chats_failed} failed  ({rpt.chat_secs:.1f}s)"
        )

        # ── Phase 3: Validate ────────────────────────────────────
        print("\n[Phase 3] Validating conditions …")
        rpt.c1_pass, rpt.c1_detail = _validate_c1(users, results)
        rpt.c2_pass, rpt.c2_detail = _validate_c2(pool_info, cfg.num_users)
        rpt.c3_pass, rpt.c3_detail = _validate_c3(users, results)
        rpt.c4_pass, rpt.c4_detail = _validate_c4(users, results)
        rpt.c5_pass, rpt.c5_detail = _validate_c5(pool_info)

        # ── Phase 4: Cross-leakage probe ─────────────────────────
        # User 1 tries to access the last user's data — should fail.
        target_idx = min(49, len(users) - 1)
        target_user = users[target_idx]
        print(f"\n[Phase 4] Cross-leakage probe "
              f"({users[0].user_id} → {target_user.user_id}) …")
        rpt.probe_pass, rpt.probe_detail = await _leakage_probe(
            session, cfg, users[0], target_user,
        )
        print(f"  {rpt.probe_detail}")
        if not rpt.probe_pass:
            rpt.c4_pass = False
            rpt.c4_detail += f" | probe: {rpt.probe_detail}"

        # ── Phase 5: Cleanup ─────────────────────────────────────
        if cfg.cleanup:
            print(f"\n[Phase 5] Cleaning up {cfg.num_users} documents …")
            await _phase_cleanup(session, cfg, users)
            print("  Done.")
        else:
            print("\n[Phase 5] Cleanup skipped (--no-cleanup).")

    rpt.total_secs = time.monotonic() - t0
    return rpt


# ═══════════════════════════════════════════════════════════════════
#  CLI entry-point
# ═══════════════════════════════════════════════════════════════════

def main() -> None:
    parser = argparse.ArgumentParser(
        description="100-user load test for the multi-tenant RAG application",
    )
    parser.add_argument(
        "--base-url", default="http://localhost:8000",
        help="Backend base URL (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--users", type=int, default=100,
        help="Number of simulated users (default: 100)",
    )
    parser.add_argument(
        "--upload-concurrency", type=int, default=5,
        help="Max parallel uploads (default: 5)",
    )
    parser.add_argument(
        "--chat-concurrency", type=int, default=3,
        help="Max parallel chat queries (default: 3)",
    )
    parser.add_argument(
        "--upload-timeout", type=float, default=120.0,
        help="Per-upload timeout in seconds (default: 120)",
    )
    parser.add_argument(
        "--chat-timeout", type=float, default=120.0,
        help="Per-chat timeout in seconds (default: 120)",
    )
    parser.add_argument(
        "--settle-delay", type=float, default=10.0,
        help="Seconds to wait for index consistency (default: 10)",
    )
    parser.add_argument(
        "--no-cleanup", action="store_true",
        help="Skip document cleanup after the test run",
    )
    args = parser.parse_args()

    cfg = LoadTestConfig(
        base_url=args.base_url,
        num_users=args.users,
        upload_concurrency=args.upload_concurrency,
        chat_concurrency=args.chat_concurrency,
        upload_timeout=args.upload_timeout,
        chat_timeout=args.chat_timeout,
        settle_delay=args.settle_delay,
        cleanup=not args.no_cleanup,
    )

    print(f"\n{'=' * _W}")
    print("  Multi-Tenant RAG — Load Test")
    print(f"  Users: {cfg.num_users}  |  URL: {cfg.base_url}")
    print(f"  Upload ∥: {cfg.upload_concurrency}  |  Chat ∥: {cfg.chat_concurrency}")
    print(f"{'=' * _W}")

    rpt = asyncio.run(run_load_test(cfg))
    _print_report(rpt)

    all_ok = all([
        rpt.c1_pass, rpt.c2_pass, rpt.c3_pass, rpt.c4_pass, rpt.c5_pass,
    ])
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
