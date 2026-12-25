"""Table and column names for building parameterized statements.

The schema itself is defined by db/migrations only; nothing here creates tables.
"""

from sqlalchemy import Boolean, column, table

countries = table("countries", column("id"), column("code"), column("name"))


def _named(name: str, *extra: str):
    columns = ("id", "name", "normalized_name", *extra, "created_at", "updated_at")
    return table(name, *(column(item) for item in columns))


car_brands = _named("car_brands", "origin_country_id")
model_manufacturers = _named("model_manufacturers")
tags = _named("tags")

MODEL_FIELDS = (
    "car_brand_id",
    "model_manufacturer_id",
    "model_name",
    "generation",
    "vehicle_variant",
    "vehicle_year",
    "vehicle_year_end",
    "market_country_id",
    "vehicle_category",
    "tuner",
    "product_series",
    "product_code",
    "scale_denominator",
    "edition",
    "release_year",
    "color",
    "livery",
    "race_number",
    "is_customized",
    "customization_notes",
)
diecast_models = table(
    "diecast_models",
    column("id"),
    *(column(name, Boolean) if name == "is_customized" else column(name) for name in MODEL_FIELDS),
    column("identity_key"),
    column("revision"),
    column("created_at"),
    column("updated_at"),
)
collections = table(
    "collections",
    column("model_id"),
    column("owned_quantity"),
    column("preorder_quantity"),
    column("is_wishlist", Boolean),
    column("notes"),
)
diecast_model_tags = table("diecast_model_tags", column("model_id"), column("tag_id"))
model_covers = table(
    "model_covers",
    column("model_id"),
    column("content"),
    column("digest"),
    column("width"),
    column("height"),
    column("created_at"),
)
