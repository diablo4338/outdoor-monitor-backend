import argparse
import asyncio
from getpass import getpass

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from weather_backend.auth.password_hashing import hash_password
from weather_backend.storage.database import SessionLocal
from weather_backend.storage.models import User


def _normalize_username(username: str) -> str:
    return username.strip()


async def add_user(username: str, password: str) -> bool:
    async with SessionLocal() as session:
        session.add(User(username=username, password_hash=hash_password(password)))
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            print(f"User '{username}' already exists.")
            return False

    print(f"User '{username}' added.")
    return True


async def delete_user(username: str) -> bool:
    async with SessionLocal() as session:
        result = await session.execute(delete(User).where(User.username == username))
        await session.commit()

    if result.rowcount == 0:
        print(f"User '{username}' not found.")
        return False

    print(f"User '{username}' deleted.")
    return True


async def list_users() -> None:
    async with SessionLocal() as session:
        result = await session.execute(select(User).order_by(User.username))
        users = result.scalars().all()

    if not users:
        print("No users.")
        return

    for user in users:
        created_at = user.created_at.isoformat()
        print(f"{user.username}\tcreated_at={created_at}")


def _read_username(prompt: str = "Username: ") -> str | None:
    username = _normalize_username(input(prompt))
    if not username:
        print("Username cannot be empty.")
        return None
    return username


def _read_new_password() -> str | None:
    password = getpass("Password: ")
    if not password:
        print("Password cannot be empty.")
        return None

    confirmation = getpass("Repeat password: ")
    if password != confirmation:
        print("Passwords do not match.")
        return None

    return password


async def interactive_menu() -> None:
    while True:
        print()
        print("1. Add user")
        print("2. Delete user")
        print("3. List users")
        print("4. Exit")
        choice = input("> ").strip()

        if choice == "1":
            username = _read_username()
            password = _read_new_password() if username else None
            if username and password:
                await add_user(username, password)
        elif choice == "2":
            username = _read_username()
            if username:
                confirm = input(f"Delete '{username}'? [y/N]: ").strip().lower()
                if confirm == "y":
                    await delete_user(username)
        elif choice == "3":
            await list_users()
        elif choice == "4":
            return
        else:
            print("Choose 1, 2, 3, or 4.")


async def run_command(args: argparse.Namespace) -> int:
    if args.command == "add":
        username = _normalize_username(args.username)
        if not username:
            print("Username cannot be empty.")
            return 2
        password = args.password or _read_new_password()
        if not password:
            return 2
        return 0 if await add_user(username, password) else 1

    if args.command == "delete":
        username = _normalize_username(args.username)
        if not username:
            print("Username cannot be empty.")
            return 2
        return 0 if await delete_user(username) else 1

    if args.command == "list":
        await list_users()
        return 0

    await interactive_menu()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage password-auth users.")
    subparsers = parser.add_subparsers(dest="command")

    add_parser = subparsers.add_parser("add", help="Add a user")
    add_parser.add_argument("username")
    add_parser.add_argument("--password")

    delete_parser = subparsers.add_parser("delete", help="Delete a user")
    delete_parser.add_argument("username")

    subparsers.add_parser("list", help="List users")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run_command(args)))


if __name__ == "__main__":
    main()
