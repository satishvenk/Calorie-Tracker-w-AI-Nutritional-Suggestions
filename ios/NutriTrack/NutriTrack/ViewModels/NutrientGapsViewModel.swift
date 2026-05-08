import Foundation

@MainActor
class NutrientGapsViewModel: ObservableObject {
    @Published var response: NutrientGapsResponse?
    @Published var isLoading = false
    @Published var errorMessage: String?

    private let api = APIClient.shared

    func load() async {
        isLoading = true
        errorMessage = nil
        do {
            response = try await api.fetchNutrientGaps()
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }
}
