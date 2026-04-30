import enum

from sqlalchemy import Enum


class MealType(str, enum.Enum):
    breakfast = "breakfast"
    lunch = "lunch"
    dinner = "dinner"
    snacks = "snacks"


# Shared SQLAlchemy enum type. name= controls the Postgres type name created
# by Alembic; create_type=True ensures the enum is created/dropped with migrations.
meal_type_enum = Enum(
    MealType,
    name="meal_type",
    create_type=True,
    values_callable=lambda e: [m.value for m in e],
)
