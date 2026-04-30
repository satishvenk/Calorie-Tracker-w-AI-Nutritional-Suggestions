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
        }
    }
}

#Preview {
    ContentView()
}
