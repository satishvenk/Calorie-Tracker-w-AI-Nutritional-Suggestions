from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class UserProfileBase(BaseModel):
    daily_calorie_goal: int | None = None
    protein_goal_g: Decimal | None = None
    carb_goal_g: Decimal | None = None
    fat_goal_g: Decimal | None = None
    dietary_preferences: list[str] | None = None
    disliked_foods: list[str] | None = None
    health_goals: str | None = None


class UserProfileUpdate(UserProfileBase):
    pass


class UserProfileResponse(UserProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
