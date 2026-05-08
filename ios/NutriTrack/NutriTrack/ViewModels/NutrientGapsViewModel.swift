import Foundation
import Combine

@MainActor
class NutrientGapsViewModel: ObservableObject {
    @Published var lookbackDays: Int = 7
    @Published var analysis: NutrientAnalysis?
    @Published var suggestions: SuggestMealsResponse?
    @Published var isAnalysisLoading = false
    @Published var isSuggestionsLoading = false
    @Published var errorMessage: String?

    private let api = APIClient.shared

    /// Auto-loaded by the view; cheap, deterministic.
    func loadAnalysis() async {
        isAnalysisLoading = true
        errorMessage = nil
        defer { isAnalysisLoading = false }
        do {
            analysis = try await api.fetchAnalysis(days: lookbackDays)
        } catch is CancellationError {
            return
        } catch let urlError as URLError where urlError.code == .cancelled {
            return
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    /// Drop the cached analysis and refetch — used when the data is
    /// known to be stale (a day was just completed).
    func reanalyze() async {
        analysis = nil
        suggestions = nil  // suggestions were based on old flags
        await loadAnalysis()
    }

    /// User-triggered, slow LLM call.
    func fetchSuggestions() async {
        isSuggestionsLoading = true
        errorMessage = nil
        defer { isSuggestionsLoading = false }
        do {
            suggestions = try await api.fetchSuggestMeals(days: lookbackDays)
        } catch is CancellationError {
            return
        } catch let urlError as URLError where urlError.code == .cancelled {
            return
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    /// Update the lookback window. Triggers a fresh analysis and
    /// invalidates any cached suggestions — they were tied to the old
    /// window.
    func setLookback(_ days: Int) async {
        guard days != lookbackDays else { return }
        lookbackDays = days
        suggestions = nil
        analysis = nil
        await loadAnalysis()
    }
}
