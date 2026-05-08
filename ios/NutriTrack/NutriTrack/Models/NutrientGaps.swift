import Foundation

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

struct MealSuggestion: Codable, Identifiable {
    let name: String
    let description: String
    let addresses: [String]

    var id: String { name }
}

struct NutrientGapsResponse: Codable {
    let flags: NutrientFlags
    let summary: String
    let suggestions: [MealSuggestion]
    let completedDaysUsed: Int
    let recommendationsReady: Bool
    let disclaimer: String?
}
