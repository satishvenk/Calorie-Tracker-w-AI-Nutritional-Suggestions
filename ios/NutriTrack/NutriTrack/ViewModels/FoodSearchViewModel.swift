import Foundation
import Combine

@MainActor
class FoodSearchViewModel: ObservableObject {
    @Published var query = ""
    @Published var searchResults: [FoodSearchResult] = []
    @Published var selectedFood: FoodItemResponse?
    @Published var scannedFood: FoodItemResponse?
    @Published var isLoading = false
    @Published var errorMessage: String?

    private let api = APIClient.shared
    private var searchCancellable: AnyCancellable?
    private var searchTask: Task<Void, Never>?

    init() {
        searchCancellable = $query
            .debounce(for: .milliseconds(500), scheduler: RunLoop.main)
            .removeDuplicates()
            .sink { [weak self] _ in
                self?.searchTask?.cancel()
                self?.searchTask = Task { [weak self] in
                    await self?.search()
                }
            }
    }

    func search() async {
        let trimmed = query.trimmingCharacters(in: .whitespaces)
        guard trimmed.count >= 2 else {
            searchResults = []
            return
        }

        isLoading = true
        errorMessage = nil

        do {
            let response = try await api.searchFood(query: trimmed)
            searchResults = response.results
        } catch {
            errorMessage = error.localizedDescription
        }

        isLoading = false
    }

    func selectFood(_ result: FoodSearchResult) async {
        isLoading = true
        errorMessage = nil

        do {
            selectedFood = try await api.getFoodByExternalId(result.externalId)
        } catch {
            errorMessage = error.localizedDescription
        }

        isLoading = false
    }

    func handleScan(_ barcode: String) async {
        isLoading = true
        errorMessage = nil
        scannedFood = nil

        do {
            scannedFood = try await api.lookupBarcode(barcode)
        } catch APIError.notFound {
            errorMessage = "Product not found. Try searching by name instead."
        } catch {
            errorMessage = error.localizedDescription
        }

        isLoading = false
    }

    func reset() {
        query = ""
        searchResults = []
        selectedFood = nil
        scannedFood = nil
        errorMessage = nil
        searchTask?.cancel()
    }
}
