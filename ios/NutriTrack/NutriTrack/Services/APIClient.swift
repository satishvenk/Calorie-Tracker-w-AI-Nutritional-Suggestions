import Foundation

enum APIError: Error, LocalizedError {
    case notFound
    case serverError(Int)
    case decodingError(Error)
    case networkError(Error)

    var errorDescription: String? {
        switch self {
        case .notFound:
            return "Product not found"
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

    #if DEBUG
    private let baseURL = "http://172.20.10.6:8000/api/v1"
    #else
    private let baseURL = "https://your-production-server.com/api/v1"
    #endif

    private let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        return d
    }()

    private let encoder: JSONEncoder = {
        let e = JSONEncoder()
        e.keyEncodingStrategy = .convertToSnakeCase
        return e
    }()

    // MARK: - Food

    func lookupBarcode(_ barcode: String) async throws -> FoodItemResponse {
        try await get("/food/barcode/\(barcode)")
    }

    func getFood(id: Int) async throws -> FoodItemResponse {
        try await get("/food/\(id)")
    }

    // MARK: - Meals

    func createMeal(_ meal: MealCreate) async throws -> MealResponse {
        try await post("/meals", body: meal)
    }

    func getMeal(id: Int) async throws -> MealResponse {
        try await get("/meals/\(id)")
    }

    func addIngredient(mealId: Int, ingredient: MealIngredientCreate) async throws -> MealIngredientResponse {
        try await post("/meals/\(mealId)/ingredients", body: ingredient)
    }

    // MARK: - Private helpers

    private func get<T: Decodable>(_ path: String) async throws -> T {
        guard let url = URL(string: baseURL + path) else {
            throw APIError.networkError(URLError(.badURL))
        }

        let (data, response) = try await URLSession.shared.data(from: url)
        try validate(response: response)
        return try decode(data)
    }

    private func post<Body: Encodable, T: Decodable>(_ path: String, body: Body) async throws -> T {
        guard let url = URL(string: baseURL + path) else {
            throw APIError.networkError(URLError(.badURL))
        }

        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try encoder.encode(body)

        let (data, response) = try await URLSession.shared.data(for: request)
        try validate(response: response)
        return try decode(data)
    }

    private func validate(response: URLResponse) throws {
        guard let http = response as? HTTPURLResponse else { return }
        switch http.statusCode {
        case 200...299: break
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
