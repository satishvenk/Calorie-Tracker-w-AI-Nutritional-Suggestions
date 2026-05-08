import Foundation

struct DailyLogIngredientCreate: Codable {
    let foodItemId: Int
    let amountG: Double
    let portionLabel: String?
    let portionQuantity: Double?
}

struct DailyLogIngredientResponse: Codable, Identifiable {
    let id: Int
    let foodItemId: Int
    let foodName: String?
    let amountG: Double
    let portionLabel: String?
    let portionQuantity: Double?
    let calories: Double?
    let proteinG: Double?
    let carbsG: Double?
    let fatG: Double?
    let fiberG: Double?
    let sodiumMg: Double?
    let potassiumMg: Double?
    let vitaminCMg: Double?
    let vitaminDUg: Double?
    let ironMg: Double?
    let calciumMg: Double?
    let magnesiumMg: Double?
    let vitaminB12Ug: Double?
    let folateUg: Double?
}

struct MealBlockTotals: Codable {
    let calories: Double
    let proteinG: Double
    let carbsG: Double
    let fatG: Double
    let fiberG: Double
}

struct MealBlock: Codable, Identifiable {
    let mealType: MealType
    let entryId: Int?
    let ingredients: [DailyLogIngredientResponse]
    let totals: MealBlockTotals

    var id: String { mealType.rawValue }
}

struct DailyLogResponse: Codable {
    let date: String
    let blocks: [MealBlock]
    let totals: MealBlockTotals
    let completed: Bool
    let completedAt: String?
}

struct AddIngredientsRequest: Codable {
    let ingredients: [DailyLogIngredientCreate]
}
