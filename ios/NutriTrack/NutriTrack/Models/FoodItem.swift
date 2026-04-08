import Foundation

struct FoodItemResponse: Codable, Identifiable {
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
}
