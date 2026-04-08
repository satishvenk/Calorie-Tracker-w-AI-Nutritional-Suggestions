import Foundation

struct MealCreate: Codable {
    let name: String?
    let notes: String?
}

struct MealResponse: Codable, Identifiable {
    let id: Int
    let userId: Int
    let name: String?
    let loggedAt: String
    let notes: String?
    let ingredients: [MealIngredientResponse]
}

struct MealIngredientCreate: Codable {
    let foodItemId: Int
    let amountG: Double
}

struct MealIngredientResponse: Codable, Identifiable {
    let id: Int
    let mealId: Int
    let foodItemId: Int
    let amountG: Double
    let foodName: String?
    let calories: Double?
    let proteinG: Double?
    let carbsG: Double?
    let fatG: Double?
    let fiberG: Double?
    let sodiumMg: Double?
}
