import argparse
import asyncio
import getpass
import os

from pymongo.errors import DuplicateKeyError

from rembly.auth.passwords import hash_password
from rembly.database import create_mongo_client, init_database
from rembly.expenses.services.defaults import seed_default_categories, seed_default_mileage_rates
from rembly.models.organization import (
    Organization,
    email_domain,
    new_organization,
    validate_organization_domain,
    validate_siren,
)
from rembly.models.team import Team
from rembly.models.user import Role, User


async def seed_company(
    *,
    siren: str,
    domain: str,
    organization_name: str,
    admin_email: str,
    admin_password: str,
    roles: list[Role],
) -> None:
    from rembly.config import get_settings

    settings = get_settings()
    client = create_mongo_client(settings)
    try:
        await init_database(client)
        organization = await Organization.find_one({"siren": siren})
        if organization is None:
            organization = new_organization(siren=siren, domain=domain, name=organization_name)
            await organization.insert()
        elif organization.name != organization_name:
            raise RuntimeError("organization SIREN already belongs to another company")

        if organization.id is None:
            raise RuntimeError("organization was not persisted")
        email = admin_email.casefold().strip()
        user = await User.find_one({"orgId": organization.id, "email": email})
        if user is None:
            user = User(
                orgId=organization.id,
                email=email,
                passwordHash=await hash_password(admin_password),
                roles=roles,
            )
            await user.insert()

        if user.id is None:
            raise RuntimeError("admin user was not persisted")
        team = await Team.find_one({"orgId": organization.id, "name": "Company"})
        if team is None:
            team = Team(
                orgId=organization.id,
                name="Company",
                memberIds=[user.id],
                managerIds=[user.id],
            )
            await team.insert()
            if team.id is not None:
                await user.set({"teamIds": [team.id]})
        from rembly.models.category import Category

        if await Category.find_one({"orgId": organization.id}) is None:
            await seed_default_categories(organization.id, organization.locale)
        from rembly.models.mileage import MileageRate

        if await MileageRate.find_one({"orgId": organization.id}) is None:
            await seed_default_mileage_rates(organization.id, organization.locale)
        print(f"Seeded organization {organization.siren} with admin {email}.")
    finally:
        await client.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m rembly.cli")
    subcommands = parser.add_subparsers(dest="command", required=True)
    seed = subcommands.add_parser("seed", help="Create the first company and administrator")
    seed.add_argument("--siren", required=True, help="9-digit SIREN of the company")
    seed.add_argument("--domain", required=True, help="Company email domain, e.g. acme.com")
    seed.add_argument("--organization-name", required=True)
    seed.add_argument("--admin-email", required=True)
    seed.add_argument(
        "--roles",
        nargs="+",
        choices=[role.value for role in Role],
        default=[Role.ADMIN.value],
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.command == "seed":
        password = os.environ.get("REMBLY_ADMIN_PASSWORD") or getpass.getpass(
            "Company administrator password: "
        )
        if len(password) < 12:
            raise SystemExit("The administrator password must contain at least 12 characters.")
        try:
            siren = validate_siren(args.siren.strip())
        except ValueError as error:
            raise SystemExit("The SIREN must be a valid 9-digit SIREN.") from error
        try:
            domain = validate_organization_domain(args.domain)
        except ValueError as error:
            raise SystemExit(str(error)) from error
        if email_domain(args.admin_email) != domain:
            raise SystemExit("The administrator email must use the company domain.")
        try:
            asyncio.run(
                seed_company(
                    siren=siren,
                    domain=domain,
                    organization_name=args.organization_name,
                    admin_email=args.admin_email,
                    admin_password=password,
                    roles=[Role(role) for role in args.roles],
                )
            )
        except DuplicateKeyError as error:
            raise SystemExit("A unique company or user record already exists.") from error


if __name__ == "__main__":
    main()
