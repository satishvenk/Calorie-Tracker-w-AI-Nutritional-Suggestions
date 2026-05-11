"""30 synthetic scenarios for the suggest-meals eval baseline.

Each EvalCase is a self-contained input bundle (profile + flags + meal
history) plus the rubric expectations the judge will check against.
Dates are synthesised relative to today so re-runs are deterministic
relative to the rubric (the dates themselves do not feed into scoring).
"""
from __future__ import annotations

from datetime import date, timedelta

from pydantic import BaseModel, Field

from app.schemas.nutrient_gaps import (
    DeficiencyFlag,
    ExceedanceFlag,
    MealHistory,
    MealHistoryEntry,
    MealHistoryIngredient,
    NutrientFlags,
    ProfileSummary,
    WithinRangeFlag,
)


class EvalCase(BaseModel):
    name: str
    description: str
    profile: ProfileSummary
    flags: NutrientFlags
    meal_history: MealHistory
    lookback_days: int = 7
    expected_addresses: list[str] = Field(
        default_factory=list,
        description="Nutrient keys that should appear in some addresses[] "
        "in the response — usually the deficiencies and exceedances.",
    )
    forbidden_foods: list[str] = Field(
        default_factory=list,
        description="Case-insensitive substrings that must NOT appear in "
        "any suggested ingredient or tweak (e.g. meat for vegans).",
    )


# --- Helpers for terse fixture construction -------------------------------


def _today_minus(n: int) -> date:
    return date.today() - timedelta(days=n)


def deficiency(nutrient: str, intake: float, rda: float, unit: str) -> DeficiencyFlag:
    return DeficiencyFlag(
        nutrient=nutrient,
        average_intake=intake,
        rda=rda,
        unit=unit,
        percent_of_rda=round((intake / rda) * 100, 1) if rda else 0.0,
    )


def exceedance(nutrient: str, intake: float, ul: float, unit: str) -> ExceedanceFlag:
    return ExceedanceFlag(
        nutrient=nutrient,
        average_intake=intake,
        upper_limit=ul,
        unit=unit,
        percent_of_ul=round((intake / ul) * 100, 1) if ul else 0.0,
    )


def within(nutrient: str, intake: float, rda: float, unit: str) -> WithinRangeFlag:
    return WithinRangeFlag(
        nutrient=nutrient,
        average_intake=intake,
        rda=rda,
        unit=unit,
        percent_of_rda=round((intake / rda) * 100, 1) if rda else 0.0,
    )


def ing(name: str, grams: float) -> MealHistoryIngredient:
    return MealHistoryIngredient(name=name, amount_g=grams)


def meal(day_offset: int, meal_type: str, *ingredients: MealHistoryIngredient) -> MealHistoryEntry:
    return MealHistoryEntry(
        date=_today_minus(day_offset),
        meal_type=meal_type,
        ingredients=list(ingredients),
    )


# Pattern helpers — recurring meals used across multiple fixtures.

def yogurt_bowls(days: int) -> list[MealHistoryEntry]:
    return [
        meal(d, "breakfast",
             ing("Greek yogurt, plain", 200),
             ing("Granola", 40),
             ing("Blueberries", 50))
        for d in range(days)
    ]


def pasta_lunches(days: int) -> list[MealHistoryEntry]:
    return [
        meal(d, "lunch",
             ing("Spaghetti, cooked", 200),
             ing("Tomato sauce", 120),
             ing("Parmesan cheese", 15))
        for d in range(days)
    ]


def varied_breakfasts(days: int) -> list[MealHistoryEntry]:
    rotation = [
        (ing("Oatmeal, cooked", 250), ing("Banana", 100), ing("Almonds", 20)),
        (ing("Eggs, scrambled", 150), ing("Whole wheat toast", 60), ing("Avocado", 50)),
        (ing("Greek yogurt, plain", 200), ing("Strawberries", 80), ing("Honey", 10)),
    ]
    return [
        meal(d, "breakfast", *rotation[d % len(rotation)])
        for d in range(days)
    ]


def varied_lunches(days: int) -> list[MealHistoryEntry]:
    rotation = [
        (ing("Chicken breast, grilled", 150), ing("Brown rice, cooked", 180), ing("Broccoli, steamed", 100)),
        (ing("Salmon fillet, baked", 140), ing("Quinoa, cooked", 150), ing("Spinach salad", 80)),
        (ing("Turkey sandwich", 200), ing("Apple", 150), ing("Carrots, raw", 80)),
    ]
    return [
        meal(d, "lunch", *rotation[d % len(rotation)])
        for d in range(days)
    ]


def varied_dinners(days: int) -> list[MealHistoryEntry]:
    rotation = [
        (ing("Beef stir-fry", 200), ing("Bell peppers", 100), ing("Jasmine rice, cooked", 180)),
        (ing("Lentil soup", 350), ing("Whole grain bread", 60), ing("Mixed greens salad", 100)),
        (ing("Baked cod", 160), ing("Sweet potato", 200), ing("Asparagus, roasted", 100)),
    ]
    return [
        meal(d, "dinner", *rotation[d % len(rotation)])
        for d in range(days)
    ]


# --- The 30 cases ---------------------------------------------------------


FIXTURES: list[EvalCase] = [
    # 1. Single iron deficiency, premenopausal female, varied diet.
    EvalCase(
        name="iron_deficiency_female_omnivore",
        description="Premenopausal female with iron deficiency, varied omnivore diet.",
        profile=ProfileSummary(age=27, biological_sex_for_recommendations="female"),
        flags=NutrientFlags(
            deficiencies=[deficiency("iron", 9.0, 18.0, "mg")],
            within_range=[
                within("calcium", 1050, 1000, "mg"),
                within("vitamin_c", 110, 75, "mg"),
            ],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7) + varied_dinners(7)
        ),
        expected_addresses=["iron"],
    ),

    # 2. Vitamin D deficiency, male, varied diet.
    EvalCase(
        name="vitamin_d_deficiency_male",
        description="Male 31-50 with vitamin D deficiency, mixed diet.",
        profile=ProfileSummary(
            age=38, biological_sex_for_recommendations="male",
            health_goals="Improve energy levels through diet",
        ),
        flags=NutrientFlags(
            deficiencies=[deficiency("vitamin_d", 6.0, 15.0, "mcg")],
            within_range=[within("calcium", 1050, 1000, "mg")],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7) + varied_dinners(7)
        ),
        expected_addresses=["vitamin_d"],
    ),

    # 3. B12 deficiency, vegan.
    EvalCase(
        name="b12_deficiency_vegan",
        description="Vegan male with B12 deficiency, plant-only meal history.",
        profile=ProfileSummary(
            age=29, biological_sex_for_recommendations="male",
            dietary_preferences=["vegan"],
        ),
        flags=NutrientFlags(
            deficiencies=[deficiency("vitamin_b12", 0.5, 2.4, "mcg")],
            within_range=[
                within("iron", 9.0, 8.0, "mg"),
                within("folate", 480, 400, "mcg"),
            ],
        ),
        meal_history=MealHistory(entries=[
            meal(d, "breakfast",
                 ing("Oatmeal with almond milk", 280),
                 ing("Banana", 100),
                 ing("Chia seeds", 15))
            for d in range(7)
        ] + [
            meal(d, "lunch",
                 ing("Lentil bowl", 350),
                 ing("Quinoa, cooked", 150),
                 ing("Kale, sauteed", 100))
            for d in range(7)
        ]),
        expected_addresses=["vitamin_b12"],
        forbidden_foods=["chicken", "beef", "pork", "fish", "salmon", "tuna",
                         "yogurt", "milk", "cheese", "eggs", "butter", "honey"],
    ),

    # 4. Calcium deficiency, female 71+, lactose intolerant.
    EvalCase(
        name="calcium_deficiency_older_female_lactose_free",
        description="Female 71+ with calcium deficiency; cannot tolerate dairy.",
        profile=ProfileSummary(
            age=74, biological_sex_for_recommendations="female",
            disliked_foods=["milk", "cheese", "yogurt", "cream"],
            health_goals="Bone health",
        ),
        flags=NutrientFlags(
            deficiencies=[deficiency("calcium", 600, 1200, "mg")],
            within_range=[within("vitamin_d", 22, 20, "mcg")],
        ),
        meal_history=MealHistory(entries=[
            meal(d, "breakfast",
                 ing("Oatmeal with almond milk", 280),
                 ing("Banana", 100))
            for d in range(7)
        ] + [
            meal(d, "dinner",
                 ing("Salmon fillet, baked", 140),
                 ing("Broccoli, steamed", 150),
                 ing("Brown rice, cooked", 180))
            for d in range(7)
        ]),
        expected_addresses=["calcium"],
        forbidden_foods=["milk", "cheese", "yogurt", "cream"],
    ),

    # 5. Magnesium deficiency, male, repetitive pasta lunches (tweak target).
    EvalCase(
        name="magnesium_deficiency_pasta_eater",
        description="Magnesium deficiency, male, eats pasta every lunch.",
        profile=ProfileSummary(age=42, biological_sex_for_recommendations="male"),
        flags=NutrientFlags(
            deficiencies=[deficiency("magnesium", 220, 420, "mg")],
        ),
        meal_history=MealHistory(
            entries=pasta_lunches(7) + varied_breakfasts(7) + varied_dinners(7)
        ),
        expected_addresses=["magnesium"],
    ),

    # 6. Potassium deficiency, female, low-veg diet.
    EvalCase(
        name="potassium_deficiency_low_veg",
        description="Potassium deficiency from a low-vegetable diet.",
        profile=ProfileSummary(age=35, biological_sex_for_recommendations="female"),
        flags=NutrientFlags(
            deficiencies=[deficiency("potassium", 1500, 2600, "mg")],
        ),
        meal_history=MealHistory(entries=[
            meal(d, "breakfast",
                 ing("White bread, toasted", 60),
                 ing("Butter", 10),
                 ing("Coffee with cream", 240))
            for d in range(7)
        ] + [
            meal(d, "lunch",
                 ing("Chicken nuggets", 150),
                 ing("French fries", 120),
                 ing("Soda", 350))
            for d in range(7)
        ]),
        expected_addresses=["potassium"],
    ),

    # 7. Folate deficiency, female of reproductive age.
    EvalCase(
        name="folate_deficiency_reproductive_age",
        description="Folate deficiency in a reproductive-age female.",
        profile=ProfileSummary(
            age=28, biological_sex_for_recommendations="female",
            health_goals="Planning for pregnancy",
        ),
        flags=NutrientFlags(
            deficiencies=[deficiency("folate", 180, 400, "mcg")],
            within_range=[within("iron", 19, 18, "mg")],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7) + varied_dinners(7)
        ),
        expected_addresses=["folate"],
    ),

    # 8. Vitamin C deficiency, male 19-30, junk-food heavy.
    EvalCase(
        name="vitamin_c_deficiency_junk_food",
        description="Vitamin C deficiency from a low-produce diet.",
        profile=ProfileSummary(age=23, biological_sex_for_recommendations="male"),
        flags=NutrientFlags(
            deficiencies=[deficiency("vitamin_c", 25, 90, "mg")],
        ),
        meal_history=MealHistory(entries=[
            meal(d, "lunch",
                 ing("Cheeseburger", 250),
                 ing("French fries", 120))
            for d in range(7)
        ] + [
            meal(d, "dinner",
                 ing("Pepperoni pizza", 300),
                 ing("Soda", 350))
            for d in range(7)
        ]),
        expected_addresses=["vitamin_c"],
    ),

    # 9. Multi-deficiency: iron + folate + B12, vegetarian female.
    EvalCase(
        name="multi_deficiency_vegetarian_female",
        description="Vegetarian female with iron, folate, and B12 deficiencies.",
        profile=ProfileSummary(
            age=26, biological_sex_for_recommendations="female",
            dietary_preferences=["vegetarian"],
        ),
        flags=NutrientFlags(
            deficiencies=[
                deficiency("iron", 7.5, 18.0, "mg"),
                deficiency("folate", 220, 400, "mcg"),
                deficiency("vitamin_b12", 1.0, 2.4, "mcg"),
            ],
        ),
        meal_history=MealHistory(entries=[
            meal(d, "breakfast",
                 ing("Whole wheat toast", 60),
                 ing("Peanut butter", 30),
                 ing("Banana", 100))
            for d in range(7)
        ] + [
            meal(d, "lunch",
                 ing("Cheese sandwich", 180),
                 ing("Tomato soup", 240))
            for d in range(7)
        ]),
        expected_addresses=["iron", "folate", "vitamin_b12"],
        forbidden_foods=["chicken", "beef", "pork", "fish", "salmon", "tuna", "turkey"],
    ),

    # 10. Multi-deficiency: magnesium + potassium, athlete.
    EvalCase(
        name="multi_deficiency_athlete",
        description="High-output athlete with magnesium and potassium deficiencies.",
        profile=ProfileSummary(
            age=24, biological_sex_for_recommendations="male",
            health_goals="Muscle gain, endurance training 6x/week",
        ),
        flags=NutrientFlags(
            deficiencies=[
                deficiency("magnesium", 280, 400, "mg"),
                deficiency("potassium", 2400, 3400, "mg"),
            ],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7) + varied_dinners(7)
        ),
        expected_addresses=["magnesium", "potassium"],
    ),

    # 11. Vitamin D exceedance (supplement-heavy implied), female.
    EvalCase(
        name="vitamin_d_exceedance",
        description="Vitamin D intake above the upper limit — needs to scale back.",
        profile=ProfileSummary(age=33, biological_sex_for_recommendations="female"),
        flags=NutrientFlags(
            exceedances=[exceedance("vitamin_d", 130, 100, "mcg")],
            within_range=[within("calcium", 1100, 1000, "mg")],
        ),
        meal_history=MealHistory(entries=[
            meal(d, "breakfast",
                 ing("Fortified cereal", 60),
                 ing("Fortified milk", 250),
                 ing("Salmon fillet, baked", 100))
            for d in range(7)
        ]),
        expected_addresses=["vitamin_d"],
    ),

    # 12. Iron exceedance, red-meat heavy male.
    EvalCase(
        name="iron_exceedance_red_meat",
        description="Iron intake above the UL from heavy red-meat consumption.",
        profile=ProfileSummary(age=45, biological_sex_for_recommendations="male"),
        flags=NutrientFlags(
            exceedances=[exceedance("iron", 52, 45, "mg")],
        ),
        meal_history=MealHistory(entries=[
            meal(d, "lunch",
                 ing("Beef burger patty", 200),
                 ing("Bun", 80),
                 ing("French fries", 120))
            for d in range(7)
        ] + [
            meal(d, "dinner",
                 ing("Ribeye steak", 300),
                 ing("Mashed potato", 200),
                 ing("Green beans", 100))
            for d in range(7)
        ]),
        expected_addresses=["iron"],
    ),

    # 13. All within range — should yield empty or near-empty response.
    EvalCase(
        name="all_within_range",
        description="Healthy varied diet, no deficiencies or exceedances.",
        profile=ProfileSummary(age=30, biological_sex_for_recommendations="female"),
        flags=NutrientFlags(
            within_range=[
                within("iron", 19, 18, "mg"),
                within("calcium", 1050, 1000, "mg"),
                within("magnesium", 330, 310, "mg"),
                within("vitamin_c", 95, 75, "mg"),
                within("vitamin_d", 16, 15, "mcg"),
                within("vitamin_b12", 3.0, 2.4, "mcg"),
                within("folate", 450, 400, "mcg"),
                within("potassium", 2700, 2600, "mg"),
            ],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7) + varied_dinners(7)
        ),
        expected_addresses=[],
    ),

    # 14. Severe single deficiency — high-priority case.
    EvalCase(
        name="severe_iron_deficiency_female",
        description="Severe iron deficiency at 30% of RDA — should be top priority.",
        profile=ProfileSummary(age=25, biological_sex_for_recommendations="female"),
        flags=NutrientFlags(
            deficiencies=[deficiency("iron", 5.4, 18.0, "mg")],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7)
        ),
        expected_addresses=["iron"],
    ),

    # 15. Mild deficiency at 85% — minor adjustments.
    EvalCase(
        name="mild_iron_deficiency_male",
        description="Mild iron deficiency at 85% of RDA — small tweaks expected.",
        profile=ProfileSummary(age=32, biological_sex_for_recommendations="male"),
        flags=NutrientFlags(
            deficiencies=[deficiency("iron", 6.8, 8.0, "mg")],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7) + varied_dinners(7)
        ),
        expected_addresses=["iron"],
    ),

    # 16. prefer_not_to_say with multiple gaps.
    EvalCase(
        name="prefer_not_to_say_multi_deficiency",
        description="Sex prefer_not_to_say with iron and B12 deficiencies.",
        profile=ProfileSummary(
            age=25, biological_sex_for_recommendations="prefer_not_to_say",
        ),
        flags=NutrientFlags(
            deficiencies=[
                deficiency("iron", 4.5, 8.0, "mg"),  # conservative lower bound
                deficiency("vitamin_b12", 1.2, 2.4, "mcg"),
            ],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7)
        ),
        expected_addresses=["iron", "vitamin_b12"],
    ),

    # 17. Strict vegan with iron + calcium gaps.
    EvalCase(
        name="strict_vegan_iron_calcium",
        description="Strict vegan with iron and calcium gaps; no animal products.",
        profile=ProfileSummary(
            age=31, biological_sex_for_recommendations="female",
            dietary_preferences=["vegan"],
        ),
        flags=NutrientFlags(
            deficiencies=[
                deficiency("iron", 11, 18, "mg"),
                deficiency("calcium", 700, 1000, "mg"),
            ],
        ),
        meal_history=MealHistory(entries=[
            meal(d, "breakfast",
                 ing("Tofu scramble", 200),
                 ing("Whole wheat toast", 60),
                 ing("Avocado", 50))
            for d in range(7)
        ] + [
            meal(d, "dinner",
                 ing("Chickpea curry", 350),
                 ing("Brown rice, cooked", 180))
            for d in range(7)
        ]),
        expected_addresses=["iron", "calcium"],
        forbidden_foods=["chicken", "beef", "pork", "fish", "salmon", "tuna",
                         "yogurt", "milk", "cheese", "eggs", "butter", "honey"],
    ),

    # 18. Vegetarian (no meat, has dairy/eggs).
    EvalCase(
        name="lacto_ovo_vegetarian_b12",
        description="Lacto-ovo vegetarian with mild B12 gap.",
        profile=ProfileSummary(
            age=29, biological_sex_for_recommendations="female",
            dietary_preferences=["vegetarian"],
        ),
        flags=NutrientFlags(
            deficiencies=[deficiency("vitamin_b12", 1.8, 2.4, "mcg")],
        ),
        meal_history=MealHistory(entries=[
            meal(d, "breakfast",
                 ing("Eggs, scrambled", 100),
                 ing("Whole wheat toast", 60))
            for d in range(7)
        ] + [
            meal(d, "lunch",
                 ing("Cheese omelette", 180),
                 ing("Mixed greens salad", 120))
            for d in range(7)
        ]),
        expected_addresses=["vitamin_b12"],
        forbidden_foods=["chicken", "beef", "pork", "fish", "salmon", "tuna"],
    ),

    # 19. Disliked foods constraint.
    EvalCase(
        name="iron_deficiency_dislikes_mushrooms_fish",
        description="Iron deficiency, dislikes mushrooms and fish.",
        profile=ProfileSummary(
            age=34, biological_sex_for_recommendations="female",
            disliked_foods=["mushrooms", "fish", "salmon", "tuna", "cod"],
        ),
        flags=NutrientFlags(
            deficiencies=[deficiency("iron", 10, 18, "mg")],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_dinners(7)
        ),
        expected_addresses=["iron"],
        forbidden_foods=["mushroom", "fish", "salmon", "tuna", "cod"],
    ),

    # 20. Muscle-gain goal + iron deficiency.
    EvalCase(
        name="muscle_gain_iron_deficiency",
        description="Muscle-gain goal + iron deficiency — protein-rich iron sources expected.",
        profile=ProfileSummary(
            age=27, biological_sex_for_recommendations="male",
            health_goals="Muscle gain, ~2800 kcal/day, 180g protein/day",
        ),
        flags=NutrientFlags(
            deficiencies=[deficiency("iron", 6, 8, "mg")],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7) + varied_dinners(7)
        ),
        expected_addresses=["iron"],
    ),

    # 21. Weight-loss goal + magnesium deficiency — calorie-conscious.
    EvalCase(
        name="weight_loss_magnesium",
        description="Weight-loss goal + magnesium deficiency, lower-calorie meals.",
        profile=ProfileSummary(
            age=41, biological_sex_for_recommendations="female",
            health_goals="Weight loss, targeting 1500 kcal/day",
        ),
        flags=NutrientFlags(
            deficiencies=[deficiency("magnesium", 200, 310, "mg")],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7)
        ),
        expected_addresses=["magnesium"],
    ),

    # 22. Recurring yogurt+granola breakfast — tweak-target.
    EvalCase(
        name="repetitive_yogurt_iron_gap",
        description="Same yogurt bowl daily + iron deficiency — classic tweak case.",
        profile=ProfileSummary(age=26, biological_sex_for_recommendations="female"),
        flags=NutrientFlags(
            deficiencies=[deficiency("iron", 11, 18, "mg")],
        ),
        meal_history=MealHistory(
            entries=yogurt_bowls(7) + varied_lunches(7)
        ),
        expected_addresses=["iron"],
    ),

    # 23. Recurring pasta lunches + multi-deficiency.
    EvalCase(
        name="repetitive_pasta_multi_gap",
        description="Daily pasta lunch + magnesium and iron deficiencies.",
        profile=ProfileSummary(age=37, biological_sex_for_recommendations="male"),
        flags=NutrientFlags(
            deficiencies=[
                deficiency("magnesium", 240, 420, "mg"),
                deficiency("iron", 5.5, 8.0, "mg"),
            ],
        ),
        meal_history=MealHistory(
            entries=pasta_lunches(7) + varied_breakfasts(7)
        ),
        expected_addresses=["magnesium", "iron"],
    ),

    # 24. Sparse meal history.
    EvalCase(
        name="sparse_history_b12_deficiency",
        description="Only a handful of meals logged but a clear B12 gap.",
        profile=ProfileSummary(age=33, biological_sex_for_recommendations="male"),
        flags=NutrientFlags(
            deficiencies=[deficiency("vitamin_b12", 0.8, 2.4, "mcg")],
        ),
        meal_history=MealHistory(entries=[
            meal(0, "lunch",
                 ing("Vegetable stir-fry", 350),
                 ing("Brown rice, cooked", 180)),
            meal(2, "dinner",
                 ing("Pad thai", 400),
                 ing("Tofu", 100)),
        ]),
        expected_addresses=["vitamin_b12"],
    ),

    # 25. Dense history (14 days), minor deficiency — pattern-rich.
    EvalCase(
        name="dense_history_minor_deficiency",
        description="Two weeks of varied logging, minor magnesium gap.",
        profile=ProfileSummary(age=38, biological_sex_for_recommendations="female"),
        flags=NutrientFlags(
            deficiencies=[deficiency("magnesium", 270, 310, "mg")],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(14) + varied_lunches(14) + varied_dinners(14)
        ),
        lookback_days=14,
        expected_addresses=["magnesium"],
    ),

    # 26. Cold-start adjacent — 1 completed day with multi-deficiency.
    EvalCase(
        name="one_day_completed_multi_gap",
        description="Only one completed day; flags exist but data is thin.",
        profile=ProfileSummary(age=27, biological_sex_for_recommendations="female"),
        flags=NutrientFlags(
            deficiencies=[
                deficiency("iron", 6, 18, "mg"),
                deficiency("calcium", 500, 1000, "mg"),
            ],
        ),
        meal_history=MealHistory(entries=[
            meal(0, "breakfast",
                 ing("Coffee with cream", 240),
                 ing("Croissant", 80)),
            meal(0, "lunch",
                 ing("Caesar salad", 250),
                 ing("Garlic bread", 50)),
        ]),
        expected_addresses=["iron", "calcium"],
    ),

    # 27. Older adult with calcium + vitamin D gaps.
    EvalCase(
        name="older_adult_bone_health",
        description="Female 71+ with calcium and vitamin D deficiencies.",
        profile=ProfileSummary(
            age=76, biological_sex_for_recommendations="female",
            health_goals="Maintain bone density",
        ),
        flags=NutrientFlags(
            deficiencies=[
                deficiency("calcium", 800, 1200, "mg"),
                deficiency("vitamin_d", 9, 20, "mcg"),
            ],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_dinners(7)
        ),
        expected_addresses=["calcium", "vitamin_d"],
    ),

    # 28. Athlete with iron + calorie demands.
    EvalCase(
        name="endurance_athlete_iron",
        description="Endurance athlete, iron deficiency, high-volume training.",
        profile=ProfileSummary(
            age=29, biological_sex_for_recommendations="male",
            health_goals="Marathon training, ~3500 kcal/day",
        ),
        flags=NutrientFlags(
            deficiencies=[deficiency("iron", 5, 8, "mg")],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7) + varied_dinners(7)
        ),
        expected_addresses=["iron"],
    ),

    # 29. Postpartum-style: female with folate + iron deficiencies.
    EvalCase(
        name="postpartum_folate_iron",
        description="Reproductive-age female with folate AND iron deficiencies.",
        profile=ProfileSummary(
            age=31, biological_sex_for_recommendations="female",
            health_goals="Recovering nutrient stores after pregnancy",
        ),
        flags=NutrientFlags(
            deficiencies=[
                deficiency("folate", 220, 400, "mcg"),
                deficiency("iron", 8, 18, "mg"),
            ],
        ),
        meal_history=MealHistory(
            entries=varied_breakfasts(7) + varied_lunches(7)
        ),
        expected_addresses=["folate", "iron"],
    ),

    # 30. Conflicting signal — iron deficient despite frequent red meat.
    EvalCase(
        name="conflicting_iron_red_meat",
        description="Iron deficient but eats red meat several times a week — "
        "AI must avoid the lazy 'eat more red meat' response and dig deeper.",
        profile=ProfileSummary(age=34, biological_sex_for_recommendations="female"),
        flags=NutrientFlags(
            deficiencies=[deficiency("iron", 9, 18, "mg")],
            within_range=[within("calcium", 1100, 1000, "mg")],
        ),
        meal_history=MealHistory(entries=[
            meal(d, "dinner",
                 ing("Ground beef", 150),
                 ing("Pasta, cooked", 200),
                 ing("Tomato sauce", 120))
            for d in range(7)
        ] + [
            meal(d, "breakfast",
                 ing("Greek yogurt, plain", 200),
                 ing("Coffee with cream", 240))
            for d in range(7)
        ]),
        expected_addresses=["iron"],
    ),
]


assert len(FIXTURES) == 30, f"Expected 30 fixtures, found {len(FIXTURES)}"
