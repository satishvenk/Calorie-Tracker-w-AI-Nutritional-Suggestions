import Foundation

struct SavedMealIngredientCreate: Codable {
    let foodItemId: Int
    let amountG: Double
    let portionLabel: String?
    let portionQuantity: Double?
}

struct SavedMealIngredientResponse: Codable, Identifiable {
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

struct SavedMealCreate: Codable {
    let name: String
    let description: String?
    let ingredients: [SavedMealIngredientCreate]
}

struct SavedMealUpdate: Codable {
    let name: String?
    let description: String?
    let ingredients: [SavedMealIngredientCreate]?
}

struct SavedMealResponse: Codable, Identifiable {
    let id: Int
    let name: String
    let description: String?
    let createdAt: String
    let ingredients: [SavedMealIngredientResponse]

    var totalCalories: Double {
        ingredients.compactMap(\.calories).reduce(0, +)
    }

    var totalProtein: Double {
        ingredients.compactMap(\.proteinG).reduce(0, +)
    }

    var totalCarbs: Double {
        ingredients.compactMap(\.carbsG).reduce(0, +)
    }

    var totalFat: Double {
        ingredients.compactMap(\.fatG).reduce(0, +)
    }
}
