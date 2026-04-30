import Foundation
import Combine

@MainActor
class SavedMealsViewModel: ObservableObject {
    @Published var meals: [SavedMealResponse] = []
    @Published var isLoading = false
    @Published var errorMessage: String?

    private let api = APIClient.shared

    func loadMeals() async {
        isLoading = true
        errorMessage = nil

        do {
            meals = try await api.listSavedMeals()
        } catch {
            errorMessage = error.localizedDescription
        }

        isLoading = false
    }

    func createMeal(_ meal: SavedMealCreate) async -> SavedMealResponse? {
        do {
            let created = try await api.createSavedMeal(meal)
            meals.insert(created, at: 0)
            return created
        } catch {
            errorMessage = error.localizedDescription
            return nil
        }
    }

    func updateMeal(id: Int, update: SavedMealUpdate) async -> SavedMealResponse? {
        do {
            let updated = try await api.updateSavedMeal(id: id, update: update)
            if let index = meals.firstIndex(where: { $0.id == id }) {
                meals[index] = updated
            }
            return updated
        } catch {
            errorMessage = error.localizedDescription
            return nil
        }
    }

    func deleteMeal(id: Int) async {
        do {
            try await api.deleteSavedMeal(id: id)
            meals.removeAll { $0.id == id }
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}
