from beanie import PydanticObjectId

from rembly.models.category import Category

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
