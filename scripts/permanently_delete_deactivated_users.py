#!/usr/bin/env python3
"""CLI tool to safely inspect and permanently delete/anonymize deactivated users.

Defaults to --dry-run (NO database changes). To actually execute changes against
a database, you must explicitly pass BOTH --execute AND --confirm PERMANENT_DELETE.

Examples (run from backend/ with the appropriate ENV_FILE / DATABASE_URL):
    # Dry-run inspection of the 4 specified deactivated accounts:
    python ../scripts/permanently_delete_deactivated_users.py

    # Execute after reviewing dry-run output and taking a verified backup:
    python ../scripts/permanently_delete_deactivated_users.py \\
        --execute --confirm PERMANENT_DELETE
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import AsyncSessionLocal  # noqa: E402
from app.services.user_deletion_service import (  # noqa: E402
    DEFAULT_TARGET_EMAILS,
    permanently_delete_deactivated_users,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Safely inspect or permanently delete/anonymize deactivated Emmaus users."
    )
    parser.add_argument(
        "--emails",
        nargs="+",
        default=list(DEFAULT_TARGET_EMAILS),
        help="Exact email addresses to target (defaults to the 4 requested accounts).",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Perform the deletion/anonymization. Omit for read-only dry-run.",
    )
    parser.add_argument(
        "--confirm",
        default="",
        help="Required with --execute. Must equal: PERMANENT_DELETE",
    )
    parser.add_argument(
        "--actor-id",
        default=None,
        help="Optional SUPER_ADMIN user ID to record in audit_logs.actor_id.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON output.",
    )
    return parser.parse_args()


async def main() -> int:
    args = parse_args()
    dry_run = not args.execute

    if args.execute and args.confirm != "PERMANENT_DELETE":
        print(
            "ERROR: Refusing to execute without --confirm PERMANENT_DELETE.",
            file=sys.stderr,
        )
        return 2

    async with AsyncSessionLocal() as db:
        results = await permanently_delete_deactivated_users(
            db,
            args.emails,
            dry_run=dry_run,
            actor_id=args.actor_id,
        )

    if args.json:
        print(json.dumps([r.to_dict() for r in results], indent=2, ensure_ascii=False))
        return 0

    mode_label = "DRY RUN (no database changes made)" if dry_run else "EXECUTED"
    print(f"=== Emmaus Permanent User Deletion — {mode_label} ===")
    for r in results:
        print(f"\nEmail: {r.email_requested}")
        print(f"  Found:   {r.found}")
        print(f"  Outcome: {r.outcome}")
        if r.reason:
            print(f"  Detail:  {r.reason}")
        if r.report:
            rep = r.report
            print(f"  User ID: {rep.user_id}")
            print(f"  Status:  account_status={rep.account_status}, is_active={rep.is_active}")
            print(f"  Roles:   {', '.join(rep.roles) if rep.roles else '(none)'}")
            print(
                "  Historical (cascade-protected): "
                f"questions={rep.questions_sent}, messages={rep.question_messages_sent}, "
                f"consents={rep.consent_records}, assignments={rep.expert_assignments}, "
                f"answers={rep.expert_answers}"
            )
            print(
                "  Access/personal rows: "
                f"user_roles={rep.user_roles_count}, dept_members={rep.department_members_count}, "
                f"notifications={rep.notifications_count}, link_tokens={rep.expert_link_tokens_count}, "
                f"expert_specs={rep.expert_specializations_count}, expert_avail={rep.expert_availability_count}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
