"""Seed a local agent-pool config (for development / testing).

Production agent pools are initialised at startup by AgentPoolManager.
This script just prints a deterministic user → agent-version mapping for
the first N users so you can verify the hashing is stable.

Usage:
    python scripts/seed_agent_pool.py [--users 20]
"""

import argparse
import hashlib

AGENT_MAX_USERS_PER_VERSION = 1000


def agent_version_for(user_id: str) -> int:
    digest = hashlib.sha256(user_id.encode()).hexdigest()
    return int(digest, 16) % AGENT_MAX_USERS_PER_VERSION


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, default=20)
    args = parser.parse_args()

    for i in range(1, args.users + 1):
        uid = f"user-{i}"
        version = agent_version_for(uid)
        print(f"{uid}  ->  agent-version {version}")


if __name__ == "__main__":
    main()