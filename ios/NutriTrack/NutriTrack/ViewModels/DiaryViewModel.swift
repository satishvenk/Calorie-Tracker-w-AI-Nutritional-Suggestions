import Foundation
import Combine

@MainActor
class DiaryViewModel: ObservableObject {
    @Published var currentDate: Date = .now
    @Published var dayLog: DailyLogResponse?
    @Published var isLoading = false
    @Published var errorMessage: String?

    private let api = APIClient.shared

    var dateString: String {
        Self.apiFormatter.string(from: currentDate)
    }

    var displayDate: String {
        Self.displayFormatter.string(from: currentDate)
    }

    var isToday: Bool {
        Calendar.current.isDateInToday(currentDate)
    }

    private static let apiFormatter: DateFormatter = {
        let f = DateFormatter()
        f.dateFormat = "yyyy-MM-dd"
        return f
    }()

    private static let displayFormatter: DateFormatter = {
        let f = DateFormatter()
        f.dateStyle = .medium
        return f
    }()

    func goToPreviousDay() {
        currentDate = Calendar.current.date(byAdding: .day, value: -1, to: currentDate) ?? currentDate
        Task { await loadDay() }
    }

    func goToNextDay() {
        currentDate = Calendar.current.date(byAdding: .day, value: 1, to: currentDate) ?? currentDate
        Task { await loadDay() }
    }

    func goToToday() {
        currentDate = .now
        Task { await loadDay() }
    }

    func loadDay() async {
        isLoading = true
        errorMessage = nil

        do {
            dayLog = try await api.getDay(date: dateString)
        } catch {
            errorMessage = error.localizedDescription
        }

        isLoading = false
    }

    func addIngredients(mealType: MealType, ingredients: [DailyLogIngredientCreate]) async {
        do {
            dayLog = try await api.addIngredients(date: dateString, mealType: mealType, ingredients: ingredients)
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func addFromSavedMeal(mealType: MealType, savedMealId: Int) async {
        do {
            dayLog = try await api.addFromSavedMeal(date: dateString, mealType: mealType, savedMealId: savedMealId)
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func completeDay() async {
        do {
            dayLog = try await api.completeDay(date: dateString)
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func uncompleteDay() async {
        do {
            dayLog = try await api.uncompleteDay(date: dateString)
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func deleteEntry(entryId: Int) async {
        do {
            try await api.deleteLogEntry(entryId: entryId)
            await loadDay()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func deleteIngredient(ingredientId: Int) async {
        do {
            try await api.deleteLogIngredient(ingredientId: ingredientId)
            await loadDay()
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}
