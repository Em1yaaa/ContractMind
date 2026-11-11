"""Create collaboration accounts from the command line.

Usage:
    python -m app.scripts.create_user --username li.business --role BUSINESS \
        --display-name "李经办"

The password is generated with ``secrets`` when ``--password`` is omitted and is
printed exactly once. No shared default password exists in the code base.
"""

import argparse
import secrets

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hasher
from app.core.workflow import ROLE_LABELS, ROLES
from app.models import User


def main() -> int:
    parser = argparse.ArgumentParser(description="创建 ContractMind 协同角色账号")
    parser.add_argument("--username", required=True)
    parser.add_argument("--role", required=True, choices=list(ROLES))
    parser.add_argument("--display-name", default="")
    parser.add_argument("--password", default="")
    args = parser.parse_args()

    password = args.password or secrets.token_urlsafe(12)
    if len(password) < 8:
        raise SystemExit("密码至少 8 位")
    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.username == args.username)):
            raise SystemExit(f"账号已存在: {args.username}")
        user = User(
            username=args.username,
            password_hash=hasher.hash(password),
            display_name=args.display_name or args.username,
            role=args.role,
            enabled=True,
        )
        db.add(user)
        db.commit()
        print(f"已创建 {args.username}（{ROLE_LABELS[args.role]}）")
        print(f"初始密码（仅显示一次）：{password}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
