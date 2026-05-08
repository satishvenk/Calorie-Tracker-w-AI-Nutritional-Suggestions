import SwiftUI

struct ContentView: View {
    @StateObject private var gapsViewModel = NutrientGapsViewModel()

    var body: some View {
        TabView {
            DiaryView()
                .tabItem {
                    Label("Diary", systemImage: "book.closed")
                }

            SavedMealsView()
                .tabItem {
                    Label("Saved Meals", systemImage: "bookmark")
                }

            NutrientGapsView(viewModel: gapsViewModel)
                .tabItem {
                    Label("Insights", systemImage: "sparkles")
                }
        }
    }
}

#Preview {
    ContentView()
}
