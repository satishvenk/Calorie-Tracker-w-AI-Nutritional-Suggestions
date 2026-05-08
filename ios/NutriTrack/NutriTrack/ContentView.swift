import SwiftUI

struct ContentView: View {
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

            NutrientGapsView()
                .tabItem {
                    Label("Insights", systemImage: "sparkles")
                }
        }
    }
}

#Preview {
    ContentView()
}
