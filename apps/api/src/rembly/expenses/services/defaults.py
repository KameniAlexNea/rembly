from beanie import PydanticObjectId

from rembly.models.category import Category
from rembly.models.mileage import MileageRate
from rembly.money import parse_amount

DEFAULT_CATEGORIES: dict[str, tuple[tuple[str, str], ...]] = {
    "en": (
        ("Meals", "Restaurants, cafes, business lunches and dinners"),
        ("Transport", "Taxi, train, plane, fuel, tolls and public transport"),
        ("Lodging", "Hotels and overnight stays"),
        ("Office supplies", "Stationery, equipment and office consumables"),
        ("Other", "Miscellaneous expenses"),
    ),
    "fr": (
        ("Repas", "Restaurants, cafés, déjeuners et dîners professionnels"),
        ("Transport", "Taxi, train, avion, carburant, péage et transports en commun"),
        ("Hébergement", "Hôtels et nuitées"),
        ("Fournitures de bureau", "Papeterie, matériel et consommables de bureau"),
        ("Autre", "Dépenses diverses"),
    ),
}


async def seed_default_categories(
    organization_id: PydanticObjectId,
    locale: str = "en",
) -> None:
    entries = DEFAULT_CATEGORIES.get(locale, DEFAULT_CATEGORIES["en"])
    for name, description in entries:
        await Category(orgId=organization_id, name=name, description=description).insert()


DEFAULT_MILEAGE_RATES: dict[str, tuple[tuple[str, str], ...]] = {
    "en": (("Car", "0.40"), ("Motorcycle", "0.30"), ("Bicycle", "0.25")),
    "fr": (("Voiture", "0.40"), ("Moto", "0.30"), ("Vélo", "0.25")),
}


async def seed_default_mileage_rates(
    organization_id: PydanticObjectId,
    locale: str = "en",
) -> None:
    entries = DEFAULT_MILEAGE_RATES.get(locale, DEFAULT_MILEAGE_RATES["en"])
    for name, rate in entries:
        await MileageRate(
            orgId=organization_id,
            name=name,
            ratePerKm=parse_amount(rate),
        ).insert()
