import Foundation

struct FoodPortion: Codable, Identifiable, Hashable {
    let id: Int
    let label: String
    let gramWeight: Double
    let sortOrder: Int
}

struct FoodItemResponse: Codable, Identifiable, Hashable {
    static func == (lhs: FoodItemResponse, rhs: FoodItemResponse) -> Bool {
        lhs.id == rhs.id
    }

    func hash(into hasher: inout Hasher) {
        hasher.combine(id)
    }

    let id: Int
    let name: String
    let brand: String?
    let barcode: String?
    let externalId: String?
    let source: String?
    let caloriesPer100g: Double?
    let proteinPer100g: Double?
    let carbsPer100g: Double?
    let fatPer100g: Double?
    let fiberPer100g: Double?
    let sugarPer100g: Double?
    let sodiumMg: Double?
    let potassiumMg: Double?
    let calciumMg: Double?
    let ironMg: Double?
    let magnesiumMg: Double?
    let vitaminCMg: Double?
    let vitaminDUg: Double?
    let vitaminB12Ug: Double?
    let folateUg: Double?
    let portions: [FoodPortion]
}

struct FoodSearchResult: Codable, Identifiable {
    let externalId: String
    let source: String
    let name: String
    let brand: String?
    let caloriesPer100g: Double?
    let proteinPer100g: Double?
    let carbsPer100g: Double?
    let fatPer100g: Double?

    var id: String { externalId }
}

struct FoodSearchResponse: Codable {
    let results: [FoodSearchResult]
    let total: Int
}
