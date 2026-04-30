import SwiftUI

struct FoodDetailView: View {
    let food: FoodItemResponse
    let mealType: MealType
    @ObservedObject var diaryViewModel: DiaryViewModel
    let onDismiss: () -> Void

    @State private var selectedPortionIndex: Int?
    @State private var quantity: Double = 1
    @State private var quantityText: String = "1"
    @State private var isEditingQuantity = false
    @State private var manualGrams: String = "100"
    @State private var useManualGrams = false
    @State private var isAdding = false

    private var amountG: Double {
        if useManualGrams {
            return Double(manualGrams) ?? 0
        }
        if let idx = selectedPortionIndex, idx < food.portions.count {
            return food.portions[idx].gramWeight * quantity
        }
        return Double(manualGrams) ?? 0
    }

    private var portionLabel: String? {
        if useManualGrams { return nil }
        guard let idx = selectedPortionIndex, idx < food.portions.count else { return nil }
        let portion = food.portions[idx]
        if quantity == 1 {
            return portion.label
        }
        return "\(formatQuantity(quantity)) x \(portion.label)"
    }

    var body: some View {
        Form {
            Section("Food") {
                LabeledContent("Name", value: food.name)
                if let brand = food.brand {
                    LabeledContent("Brand", value: brand)
                }
            }

            Section("Portion") {
                if !food.portions.isEmpty {
                    Picker("Portion", selection: portionBinding) {
                        ForEach(Array(food.portions.enumerated()), id: \.offset) { index, portion in
                            Text("\(portion.label) (\(Int(portion.gramWeight))g)")
                                .tag(index as Int?)
                        }
                        Text("Enter grams manually")
                            .tag(nil as Int?)
                    }

                    if !useManualGrams, selectedPortionIndex != nil {
                        HStack {
                            Text("Quantity")
                            Spacer()
                            Button {
                                isEditingQuantity = true
                                quantityText = formatQuantity(quantity)
                            } label: {
                                Text(formatQuantity(quantity))
                                    .foregroundColor(.accentColor)
                            }
                            Stepper("", value: $quantity, in: 1...99, step: 1)
                                .labelsHidden()
                                .onChange(of: quantity) { quantityText = formatQuantity($0) }
                        }
                        .alert("Enter Quantity", isPresented: $isEditingQuantity) {
                            TextField("Quantity", text: $quantityText)
                                .keyboardType(.decimalPad)
                            Button("OK") {
                                if let val = Double(quantityText), val > 0 {
                                    quantity = val
                                }
                            }
                            Button("Cancel", role: .cancel) {}
                        }
                    }
                }

                if useManualGrams || food.portions.isEmpty {
                    HStack {
                        TextField("Grams", text: $manualGrams)
                            .keyboardType(.decimalPad)
                        Text("g")
                            .foregroundColor(.secondary)
                    }
                }

                LabeledContent("Total weight", value: "\(Int(amountG))g")
                    .foregroundColor(.secondary)
            }

            nutritionSection

            if let error = diaryViewModel.errorMessage {
                Section {
                    Text(error).foregroundColor(.red)
                }
            }
        }
        .navigationTitle("Add to \(mealType.displayName)")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                if isAdding {
                    ProgressView()
                } else {
                    Button("Add") {
                        addToLog()
                    }
                    .disabled(amountG <= 0)
                }
            }
        }
        .onAppear {
            if !food.portions.isEmpty {
                selectedPortionIndex = 0
                useManualGrams = false
            } else {
                useManualGrams = true
            }
        }
    }

    // MARK: - Nutrition Section

    private var nutritionSection: some View {
        Section("Nutrition for \(Int(amountG))g") {
            if let cal = food.caloriesPer100g {
                LabeledContent("Calories", value: "\(Int(cal * amountG / 100)) kcal")
            }
            if let p = food.proteinPer100g {
                LabeledContent("Protein", value: String(format: "%.1fg", p * amountG / 100))
            }
            if let c = food.carbsPer100g {
                LabeledContent("Carbs", value: String(format: "%.1fg", c * amountG / 100))
            }
            if let f = food.fatPer100g {
                LabeledContent("Fat", value: String(format: "%.1fg", f * amountG / 100))
            }
            if let fi = food.fiberPer100g {
                LabeledContent("Fiber", value: String(format: "%.1fg", fi * amountG / 100))
            }
        }
    }

    // MARK: - Actions

    private var portionBinding: Binding<Int?> {
        Binding(
            get: { useManualGrams ? nil : selectedPortionIndex },
            set: { newValue in
                if let idx = newValue {
                    selectedPortionIndex = idx
                    useManualGrams = false
                    quantity = 1
                } else {
                    useManualGrams = true
                }
            }
        )
    }

    private func addToLog() {
        isAdding = true
        let ingredient = DailyLogIngredientCreate(
            foodItemId: food.id,
            amountG: amountG,
            portionLabel: portionLabel,
            portionQuantity: useManualGrams ? nil : quantity
        )
        Task {
            await diaryViewModel.addIngredients(mealType: mealType, ingredients: [ingredient])
            isAdding = false
            onDismiss()
        }
    }

    private func formatQuantity(_ q: Double) -> String {
        q.truncatingRemainder(dividingBy: 1) == 0
            ? String(format: "%.0f", q)
            : String(format: "%.2f", q)
    }
}
