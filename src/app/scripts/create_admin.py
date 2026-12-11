import asyncio
from getpass import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError

from app.core.security import hash_password
from app.modules.users import repository
from app.modules.users.models import UserRole
from app.database.connection import SessionLocal, engine

# Bootstrap method to create an admin account
async def create_admin():

    async with SessionLocal() as db:

        # Check existing admin account
        admin = await repository.get_admin_user(db)

        if admin:
            print("Admin account already exists")
            return

        # Get admin details
        first_name = input("Firstname: ").strip()
        last_name = input("Lastname: ").strip()

        try:
            email = TypeAdapter(EmailStr).validate_python(
                input("Email: ").strip()
            )
        except ValidationError:
            print("Invalid email address")
            return

        password = getpass("Password: ")
        confirm_password = getpass("Confirm Password: ")

        if not first_name or not last_name:
            print("Firstname and Lastname are required")
            return

        if len(password) < 8 or len(password) > 128:
            print("Password must contian 8 to 128 characters")
            return

        if password != confirm_password:
            print("Passwords do not match")
            return

        # Check whether email already exists
        existing_user = await repository.get_user_by_email(db, email)

        if existing_user:
            print("Email already registered")
            return

        # Create admin account
        await repository.create_user(
            db,
            first_name=first_name,
            last_name=last_name,
            email=email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN
        )

        print("Admin account created successfully")


async def main():
    try:
        await create_admin()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())