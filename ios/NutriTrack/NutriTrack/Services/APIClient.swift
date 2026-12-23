import Foundation

struct AnyCodingKey: CodingKey {
    var stringValue: String
    var intValue: Int?
    init(stringValue: String) { self.stringValue = stringValue }
    init?(intValue: Int) { self.intValue = intValue; self.stringValue = "\(intValue)" }
}

enum APIError: Error, LocalizedError {
    case notFound
    case unauthorized
    case serverError(Int)
    case decodingError(Error)
    case networkError(Error)

    var errorDescription: String? {
        switch self {
        case .notFound:
            return "Product not found"
        case .unauthorized:
            return "The server rejected the app's API key. Check APP_API_KEY in Secrets.xcconfig."
        case .serverError(let code):
            return "Server error (\(code))"
        case .decodingError(let error):
            return "Failed to decode response: \(error.localizedDescription)"
        case .networkError(let error):
            return "Network error: \(error.localizedDescription)"
        }
    }
}

class APIClient {
    static let shared = APIClient()

    /// The Local scheme sets BASE_URL. Otherwise the server comes from API_HOST
    /// in the git-ignored Secrets.xcconfig, or localhost when that is empty.
    private let baseURL: String = {
        if let url = ProcessInfo.processInfo.environment["BASE_URL"] {
            return url
        }
        if let host = Bundle.main.object(forInfoDictionaryKey: "API_HOST") as? String, !host.isEmpty {
            return "https://\(host)/api/v1"
        }
        return "http://localhost:8000/api/v1"
    }()

    /// Comes from the git-ignored Secrets.xcconfig, through Info.plist.
    private let apiKey = Bundle.main.object(forInfoDictionaryKey: "APP_API_KEY") as? String ?? ""

    private let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .custom { codingPath in
            let key = codingPath.last!.stringValue
            let parts = key.split(separator: "_")
            var result = ""
            for (i, p) in parts.enumerated() {
                if i == 0 {
                    result += p
                } else if let first = p.first, first.isLetter {
                    result += first.uppercased() + p.dropFirst()
                } else {
                    result += p
                }
            }
            return AnyCodingKey(stringValue: result)
        }
        return d
    }()

    private let encoder: JSONEncoder = {
        let e = JSONEncoder()
        e.keyEncodingStrategy = .convertToSnakeCase
        return e
    }()

    // MARK: - Food Search

    func searchFood(query: String, pageSize: Int = 25) async throws -> FoodSearchResponse {
        let q = query.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? query
        return try await get("/food/search?q=\(q)&page_size=\(pageSize)")
    }

    func getFood(id: Int) async throws -> FoodItemResponse {
        try await get("/food/\(id)")
    }

    func getFoodByExternalId(_ externalId: String) async throws -> FoodItemResponse {
        try await get("/food/external/\(externalId)")
    }

    func lookupBarcode(_ barcode: String) async throws -> FoodItemResponse {
        try await get("/food/barcode/\(barcode)")
    }

    // MARK: - Daily Log

    func getDay(date: String) async throws -> DailyLogResponse {
        try await get("/log/\(date)")
    }

    func addIngredients(date: String, mealType: MealType, ingredients: [DailyLogIngredientCreate]) async throws -> DailyLogResponse {
        let body = AddIngredientsRequest(ingredients: ingredients)
        return try await post("/log/\(date)/\(mealType.rawValue)", body: body)
    }

    func addFromSavedMeal(date: String, mealType: MealType, savedMealId: Int) async throws -> DailyLogResponse {
        try await postEmpty("/log/\(date)/\(mealType.rawValue)/from-saved-meal/\(savedMealId)")
    }

    func completeDay(date: String) async throws -> DailyLogResponse {
        try await postEmpty("/log/\(date)/complete")
    }

    func uncompleteDay(date: String) async throws -> DailyLogResponse {
        try await postEmpty("/log/\(date)/uncomplete")
    }

    func deleteLogEntry(entryId: Int) async throws {
        try await delete("/log/entries/\(entryId)")
    }

    func deleteLogIngredient(ingredientId: Int) async throws {
        try await delete("/log/ingredients/\(ingredientId)")
    }

    // MARK: - Saved Meals

    func listSavedMeals() async throws -> [SavedMealResponse] {
        try await get("/saved-meals")
    }

    func getSavedMeal(id: Int) async throws -> SavedMealResponse {
        try await get("/saved-meals/\(id)")
    }

    func createSavedMeal(_ meal: SavedMealCreate) async throws -> SavedMealResponse {
        try await post("/saved-meals", body: meal)
    }

    func updateSavedMeal(id: Int, update: SavedMealUpdate) async throws -> SavedMealResponse {
        try await put("/saved-meals/\(id)", body: update)
    }

    func deleteSavedMeal(id: Int) async throws {
        try await delete("/saved-meals/\(id)")
    }

    // MARK: - AI / Insights

    func fetchAnalysis(days: Int) async throws -> NutrientAnalysis {
        try await get("/nutrition/analysis?days=\(days)")
    }

    func fetchSuggestMeals(days: Int) async throws -> SuggestMealsResponse {
        try await postEmpty("/ai/suggest-meals?days=\(days)")
    }

    // MARK: - Private helpers

    private func makeRequest(_ path: String, method: String) throws -> URLRequest {
        guard let url = URL(string: baseURL + path) else {
            throw APIError.networkError(URLError(.badURL))
        }

        var request = URLRequest(url: url)
        request.httpMethod = method
        request.setValue(apiKey, forHTTPHeaderField: "X-API-Key")
        return request
    }

    private func get<T: Decodable>(_ path: String) async throws -> T {
        let request = try makeRequest(path, method: "GET")
        let (data, response) = try await URLSession.shared.data(for: request)
        try validate(response: response)
        return try decode(data)
    }

    private func post<Body: Encodable, T: Decodable>(_ path: String, body: Body) async throws -> T {
        var request = try makeRequest(path, method: "POST")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try encoder.encode(body)

        let (data, response) = try await URLSession.shared.data(for: request)
        try validate(response: response)
        return try decode(data)
    }

    private func postEmpty<T: Decodable>(_ path: String) async throws -> T {
        var request = try makeRequest(path, method: "POST")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")

        let (data, response) = try await URLSession.shared.data(for: request)
        try validate(response: response)
        return try decode(data)
    }

    private func put<Body: Encodable, T: Decodable>(_ path: String, body: Body) async throws -> T {
        var request = try makeRequest(path, method: "PUT")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try encoder.encode(body)

        let (data, response) = try await URLSession.shared.data(for: request)
        try validate(response: response)
        return try decode(data)
    }

    private func delete(_ path: String) async throws {
        let request = try makeRequest(path, method: "DELETE")

        let (_, response) = try await URLSession.shared.data(for: request)
        try validate(response: response)
    }

    private func validate(response: URLResponse) throws {
        guard let http = response as? HTTPURLResponse else { return }
        switch http.statusCode {
        case 200...299: break
        case 401: throw APIError.unauthorized
        case 404: throw APIError.notFound
        default: throw APIError.serverError(http.statusCode)
        }
    }

    private func decode<T: Decodable>(_ data: Data) throws -> T {
        do {
            return try decoder.decode(T.self, from: data)
        } catch {
            throw APIError.decodingError(error)
        }
    }
}
