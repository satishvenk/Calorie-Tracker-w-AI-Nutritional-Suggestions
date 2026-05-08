import Foundation

// MARK: - Flags (deterministic, from /nutrition/analysis)

struct DeficiencyFlag: Codable, Identifiable {
    let nutrient: String
    let averageIntake: Double
    let rda: Double
    let unit: String
    let percentOfRda: Double

    var id: String { nutrient }
}

struct ExceedanceFlag: Codable, Identifiable {
    let nutrient: String
    let averageIntake: Double
    let upperLimit: Double
    let unit: String
    let percentOfUl: Double

    var id: String { nutrient }
}

struct WithinRangeFlag: Codable, Identifiable {
    let nutrient: String
    let averageIntake: Double
    let rda: Double
    let unit: String
    let percentOfRda: Double

    var id: String { nutrient }
}

struct NutrientFlags: Codable {
    let deficiencies: [DeficiencyFlag]
    let exceedances: [ExceedanceFlag]
    let withinRange: [WithinRangeFlag]
}

struct NutrientAnalysis: Codable {
    let flags: NutrientFlags
    let completedDaysUsed: Int
    let recommendationsReady: Bool
}

// MARK: - Suggestions (AI, from /ai/suggest-meals)

struct IngredientRef: Codable, Identifiable {
    let name: String
    let amountG: Double?

    var id: String { name }
}

struct EstimatedMacros: Codable {
    let calories: Double?
    let proteinG: Double?
    let carbsG: Double?
    let fatG: Double?
}

struct MealSuggestion: Codable, Identifiable {
    let name: String
    let description: String
    let addresses: [String]
    let ingredients: [IngredientRef]
    let estimatedMacros: EstimatedMacros?

    var id: String { name }
}

struct MealTweak: Codable, Identifiable {
    let change: String
    let addresses: [String]

    var id: String { change }
}

struct ExistingMealTweaks: Codable, Identifiable {
    let existingMealDescription: String
    let tweaks: [MealTweak]

    var id: String { existingMealDescription }
}

struct SuggestMealsResult: Codable {
    let summary: String
    let newMealSuggestions: [MealSuggestion]
    let mealTweaks: [ExistingMealTweaks]
}

struct SuggestMealsResponse: Codable {
    let result: SuggestMealsResult
    let completedDaysUsed: Int
    let recommendationsReady: Bool
    let disclaimer: String?
}
