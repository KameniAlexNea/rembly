from pydantic import Field
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument
from rembly.money import Money


class MileageRate(TenantDocument):
    name: str = Field(min_length=1, max_length=80)
    rate_per_km: Money = Field(alias="ratePerKm")
    active: bool = True

    class Settings:
        name = "mileage_rates"
        indexes = [
            IndexModel(
                [("orgId", ASCENDING), ("name", ASCENDING)],
                unique=True,
                name="mileage_rates_org_name_unique",
            ),
        ]
