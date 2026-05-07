import SwiftUI

struct AddFoodSheet: View {
    let mealType: MealType
    @ObservedObject var diaryViewModel: DiaryViewModel
    let onDismiss: () -> Void

    @StateObject private var searchVM = FoodSearchViewModel()
    @State private var showScanner = false
    @State private var showSavedMealPicker = false

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                // Search bar
                HStack {
                    Image(systemName: "magnifyingglass")
                        .foregroundColor(.secondary)
                    TextField("Search food...", text: $searchVM.query)
                        .textFieldStyle(.plain)
                        .autocorrectionDisabled()
                    if !searchVM.query.isEmpty {
                        Button { searchVM.query = "" } label: {
                            Image(systemName: "xmark.circle.fill")
                                .foregroundColor(.secondary)
                        }
                    }
                }
                .padding(10)
                .background(Color(.systemGray6))
                .cornerRadius(10)
                .padding(.horizontal)
                .padding(.top, 8)

                if searchVM.isLoading {
                    Spacer()
                    ProgressView()
                    Spacer()
                } else if let error = searchVM.errorMessage {
                    Spacer()
                    VStack(spacing: 8) {
                        Text(error).foregroundColor(.red)
                        Button("Retry") {
                            Task { await searchVM.search() }
                        }
                    }
                    Spacer()
                } else if searchVM.searchResults.isEmpty && !searchVM.query.isEmpty {
                    Spacer()
                    VStack(spacing: 4) {
                        Text("No results yet")
                            .foregroundColor(.secondary)
                        if searchVM.query.count < 4 {
                            Text("Keep typing for better results...")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    }
                    Spacer()
                } else {
                    List(searchVM.searchResults) { result in
                        Button {
                            Task { await searchVM.selectFood(result) }
                        } label: {
                            FoodSearchResultRow(result: result)
                        }
                    }
                    .listStyle(.plain)
                }
            }
            .navigationTitle("Add to \(mealType.displayName)")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { onDismiss() }
                }
                ToolbarItem(placement: .primaryAction) {
                    HStack {
                        Button {
                            showSavedMealPicker = true
                        } label: {
                            Image(systemName: "bookmark")
                        }
                        Button {
                            showScanner = true
                        } label: {
                            Image(systemName: "barcode.viewfinder")
                        }
                    }
                }
            }
            .navigationDestination(item: $searchVM.selectedFood) { food in
                FoodDetailView(
                    food: food,
                    mealType: mealType,
                    diaryViewModel: diaryViewModel,
                    onDismiss: onDismiss
                )
            }
            .navigationDestination(item: $searchVM.scannedFood) { food in
                FoodDetailView(
                    food: food,
                    mealType: mealType,
                    diaryViewModel: diaryViewModel,
                    onDismiss: onDismiss
                )
            }
            .sheet(isPresented: $showScanner) {
                BarcodeScannerSheet(searchVM: searchVM)
            }
            .sheet(isPresented: $showSavedMealPicker) {
                SavedMealPickerSheet(mealType: mealType, diaryViewModel: diaryViewModel) {
                    showSavedMealPicker = false
                    onDismiss()
                } onCancel: {
                    showSavedMealPicker = false
                }
            }
        }
    }
}

struct SavedMealPickerSheet: View {
    let mealType: MealType
    @ObservedObject var diaryViewModel: DiaryViewModel
    let onPicked: () -> Void
    let onCancel: () -> Void

    @StateObject private var viewModel = SavedMealsViewModel()

    var body: some View {
        NavigationStack {
            Group {
                if viewModel.isLoading && viewModel.meals.isEmpty {
                    ProgressView("Loading...")
                } else if viewModel.meals.isEmpty {
                    VStack(spacing: 12) {
                        Image(systemName: "bookmark")
                            .font(.system(size: 48))
                            .foregroundColor(.secondary)
                        Text("No saved meals yet")
                            .font(.headline)
                        Text("Create one from the Saved Meals tab to log it quickly here.")
                            .font(.subheadline)
                            .foregroundColor(.secondary)
                            .multilineTextAlignment(.center)
                            .padding(.horizontal)
                    }
                } else {
                    List(viewModel.meals) { meal in
                        Button {
                            Task {
                                await diaryViewModel.addFromSavedMeal(mealType: mealType, savedMealId: meal.id)
                                onPicked()
                            }
                        } label: {
                            VStack(alignment: .leading, spacing: 4) {
                                Text(meal.name).font(.headline)
                                HStack(spacing: 12) {
                                    Text("\(Int(meal.totalCalories)) kcal")
                                    Text("\(meal.ingredients.count) ingredient\(meal.ingredients.count == 1 ? "" : "s")")
                                }
                                .font(.caption)
                                .foregroundColor(.secondary)
                            }
                        }
                    }
                }
            }
            .navigationTitle("Add Saved Meal")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { onCancel() }
                }
            }
            .task {
                await viewModel.loadMeals()
            }
        }
    }
}

struct FoodSearchResultRow: View {
    let result: FoodSearchResult

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(result.name)
                .font(.subheadline)
                .foregroundColor(.primary)
            HStack(spacing: 12) {
                if let cal = result.caloriesPer100g {
                    Text("\(Int(cal)) kcal/100g")
                }
                if let p = result.proteinPer100g {
                    Text("P: \(String(format: "%.1f", p))g")
                }
                if let c = result.carbsPer100g {
                    Text("C: \(String(format: "%.1f", c))g")
                }
                if let f = result.fatPer100g {
                    Text("F: \(String(format: "%.1f", f))g")
                }
            }
            .font(.caption)
            .foregroundColor(.secondary)
        }
        .padding(.vertical, 2)
    }
}

struct BarcodeScannerSheet: View {
    @ObservedObject var searchVM: FoodSearchViewModel
    @Environment(\.dismiss) private var dismiss
    @State private var isScanning = true

    var body: some View {
        NavigationStack {
            ZStack {
                if isScanning {
                    BarcodeScannerView { barcode in
                        isScanning = false
                        Task {
                            await searchVM.handleScan(barcode)
                            if searchVM.scannedFood != nil {
                                dismiss()
                            } else {
                                isScanning = true
                            }
                        }
                    }
                    .ignoresSafeArea()

                    VStack {
                        Spacer()
                        Text("Point camera at a barcode")
                            .font(.headline)
                            .foregroundColor(.white)
                            .padding()
                            .background(Color.black.opacity(0.6))
                            .cornerRadius(8)
                            .padding(.bottom, 60)
                    }
                }

                if searchVM.isLoading {
                    Color.black.opacity(0.4).ignoresSafeArea()
                    ProgressView().tint(.white).scaleEffect(1.5)
                }

                if let error = searchVM.errorMessage {
                    VStack {
                        Spacer()
                        Text(error)
                            .foregroundColor(.white)
                            .padding()
                            .background(Color.red.opacity(0.85))
                            .cornerRadius(8)
                            .padding()
                    }
                }
            }
            .navigationTitle("Scan Barcode")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                }
            }
        }
    }
}
