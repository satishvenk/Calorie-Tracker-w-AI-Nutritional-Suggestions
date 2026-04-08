import SwiftUI

struct FoodConfirmationView: View {
    let food: FoodItemResponse
    let mealId: Int
    @ObservedObject var viewModel: FoodSearchViewModel

    @State private var amountText = "100"
    @Environment(\.dismiss) private var dismiss

    private var amount: Double {
        Double(amountText) ?? 0
    }

    private var scaledCalories: Double? {
        guard let cal = food.caloriesPer100g else { return nil }
        return cal * amount / 100
    }

    var body: some View {
        NavigationStack {
            Form {
                Section("Product") {
                    LabeledContent("Name", value: food.name)
                    if let brand = food.brand {
                        LabeledContent("Brand", value: brand)
                    }
                }

                Section("Amount") {
                    HStack {
                        TextField("Grams", text: $amountText)
                            .keyboardType(.decimalPad)
                        Text("g")
                            .foregroundColor(.secondary)
                    }
                }

                Section("Nutrition for \(amountText)g") {
                    if let cal = scaledCalories {
                        LabeledContent("Calories", value: String(format: "%.0f kcal", cal))
                    }
                    if let protein = food.proteinPer100g {
                        LabeledContent("Protein", value: String(format: "%.1f g", protein * amount / 100))
                    }
                    if let carbs = food.carbsPer100g {
                        LabeledContent("Carbs", value: String(format: "%.1f g", carbs * amount / 100))
                    }
                    if let fat = food.fatPer100g {
                        LabeledContent("Fat", value: String(format: "%.1f g", fat * amount / 100))
                    }
                }

                if let error = viewModel.errorMessage {
                    Section {
                        Text(error)
                            .foregroundColor(.red)
                    }
                }
            }
            .navigationTitle("Add to Meal")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    if viewModel.isLoading {
                        ProgressView()
                    } else {
                        Button("Add") {
                            Task {
                                await viewModel.addToMeal(mealId: mealId, amountGrams: amount)
                                if viewModel.addedIngredient != nil {
                                    dismiss()
                                }
                            }
                        }
                        .disabled(amount <= 0)
                    }
                }
            }
        }
    }
}
