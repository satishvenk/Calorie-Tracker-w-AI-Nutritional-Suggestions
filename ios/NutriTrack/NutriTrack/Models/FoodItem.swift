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

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(Int.self, forKey: .id)
        name = try container.decode(String.self, forKey: .name)
        brand = try container.decodeIfPresent(String.self, forKey: .brand)
        barcode = try container.decodeIfPresent(String.self, forKey: .barcode)
        externalId = try container.decodeIfPresent(String.self, forKey: .externalId)
        source = try container.decodeIfPresent(String.self, forKey: .source)
        caloriesPer100g = try container.decodeIfPresent(Double.self, forKey: .caloriesPer100g)
        proteinPer100g = try container.decodeIfPresent(Double.self, forKey: .proteinPer100g)
        carbsPer100g = try container.decodeIfPresent(Double.self, forKey: .carbsPer100g)
        fatPer100g = try container.decodeIfPresent(Double.self, forKey: .fatPer100g)
        fiberPer100g = try container.decodeIfPresent(Double.self, forKey: .fiberPer100g)
        sugarPer100g = try container.decodeIfPresent(Double.self, forKey: .sugarPer100g)
        sodiumMg = try container.decodeIfPresent(Double.self, forKey: .sodiumMg)
        potassiumMg = try container.decodeIfPresent(Double.self, forKey: .potassiumMg)
        calciumMg = try container.decodeIfPresent(Double.self, forKey: .calciumMg)
        ironMg = try container.decodeIfPresent(Double.self, forKey: .ironMg)
        magnesiumMg = try container.decodeIfPresent(Double.self, forKey: .magnesiumMg)
        vitaminCMg = try container.decodeIfPresent(Double.self, forKey: .vitaminCMg)
        vitaminDUg = try container.decodeIfPresent(Double.self, forKey: .vitaminDUg)
        vitaminB12Ug = try container.decodeIfPresent(Double.self, forKey: .vitaminB12Ug)
        folateUg = try container.decodeIfPresent(Double.self, forKey: .folateUg)
        portions = try container.decodeIfPresent([FoodPortion].self, forKey: .portions) ?? []
    }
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
