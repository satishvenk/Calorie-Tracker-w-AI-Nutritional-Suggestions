import Foundation
import Combine

/// Cross-tab signal used by the Diary tab to invalidate the Insights tab's
/// cached response. Starts stale so the first visit always loads.
@MainActor
class InsightsRefreshSignal: ObservableObject {
    @Published private(set) var isStale: Bool = true

    func markStale() {
        isStale = true
    }

    /// Returns true once and clears the flag. Call from Insights' .task
    /// to decide whether to refetch.
    func consumeIfStale() -> Bool {
        guard isStale else { return false }
        isStale = false
        return true
    }
}
