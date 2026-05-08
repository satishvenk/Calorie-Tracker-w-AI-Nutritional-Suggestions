import Foundation
import Combine

@MainActor
class NutrientGapsViewModel: ObservableObject {
    @Published var response: NutrientGapsResponse?
    @Published var isLoading = false
    @Published var errorMessage: String?

    private let api = APIClient.shared

    func load() async {
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }
        do {
            response = try await api.fetchNutrientGaps()
        } catch is CancellationError {
            // SwiftUI cancelled the task on a view re-render; not a real error.
            return
        } catch let urlError as URLError where urlError.code == .cancelled {
            return
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}
