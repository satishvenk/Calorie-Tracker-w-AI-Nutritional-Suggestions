import Foundation
import Combine

@MainActor
class FoodSearchViewModel: ObservableObject {
    @Published var scannedFood: FoodItemResponse?
    @Published var isLoading = false
    @Published var errorMessage: String?
    @Published var addedIngredient: MealIngredientResponse?

    private let api = APIClient.shared

    func handleScan(_ barcode: String) async {
        isLoading = true
        errorMessage = nil
        scannedFood = nil

        do {
            print("[NutriTrack] Looking up barcode: \(barcode)")
            scannedFood = try await api.lookupBarcode(barcode)
            print("[NutriTrack] Found: \(scannedFood?.name ?? "nil")")
        } catch APIError.notFound {
            print("[NutriTrack] Barcode not found in OFF")
            errorMessage = "Product not found. Try searching by name instead."
        } catch {
            print("[NutriTrack] Error: \(error)")
            errorMessage = error.localizedDescription
        }

        isLoading = false
    }

    func addToMeal(mealId: Int, amountGrams: Double) async {
        guard let food = scannedFood else { return }

        isLoading = true
        errorMessage = nil

        do {
            let ingredient = MealIngredientCreate(foodItemId: food.id, amountG: amountGrams)
            addedIngredient = try await api.addIngredient(mealId: mealId, ingredient: ingredient)
        } catch {
            errorMessage = error.localizedDescription
        }

        isLoading = false
    }

    func reset() {
        scannedFood = nil
        errorMessage = nil
        addedIngredient = nil
    }
}
