import SwiftUI

// MARK: - Local model for ingredients being built before save

struct RecipeIngredient: Identifiable {
    let id = UUID()
    let foodItemId: Int
    let foodName: String
    let amountG: Double
    let portionLabel: String?
    let portionQuantity: Double?
    let calories: Double?
    let proteinG: Double?
    let carbsG: Double?
    let fatG: Double?

    var toCreate: SavedMealIngredientCreate {
        SavedMealIngredientCreate(
            foodItemId: foodItemId,
            amountG: amountG,
            portionLabel: portionLabel,
            portionQuantity: portionQuantity
        )
    }
}

// MARK: - Saved Meals List

struct SavedMealsView: View {
    @StateObject private var viewModel = SavedMealsViewModel()
    @State private var showCreate = false

    var body: some View {
        NavigationStack {
            Group {
                if viewModel.isLoading && viewModel.meals.isEmpty {
                    ProgressView("Loading...")
                } else if viewModel.meals.isEmpty {
                    emptyState
                } else {
                    mealsList
                }
            }
            .navigationTitle("Saved Meals")
            .toolbar {
                ToolbarItem(placement: .primaryAction) {
                    Button {
                        showCreate = true
                    } label: {
                        Image(systemName: "plus")
                    }
                }
            }
            .task {
                await viewModel.loadMeals()
            }
            .sheet(isPresented: $showCreate) {
                CreateSavedMealSheet(viewModel: viewModel) {
                    showCreate = false
                }
            }
        }
    }

    private var emptyState: some View {
        VStack(spacing: 16) {
            Image(systemName: "bookmark")
                .font(.system(size: 60))
                .foregroundColor(.secondary)
            Text("No saved meals yet")
                .font(.headline)
            Text("Save meals you eat often for quick logging.")
                .font(.subheadline)
                .foregroundColor(.secondary)
                .multilineTextAlignment(.center)
            Button("Create Saved Meal") {
                showCreate = true
            }
            .buttonStyle(.borderedProminent)
        }
        .padding()
    }

    private var mealsList: some View {
        List {
            ForEach(viewModel.meals) { meal in
                NavigationLink {
                    SavedMealDetailView(meal: meal, viewModel: viewModel)
                } label: {
                    savedMealRow(meal)
                }
            }
            .onDelete { indexSet in
                for index in indexSet {
                    let meal = viewModel.meals[index]
                    Task { await viewModel.deleteMeal(id: meal.id) }
                }
            }
        }
        .refreshable {
            await viewModel.loadMeals()
        }
    }

    private func savedMealRow(_ meal: SavedMealResponse) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(meal.name)
                .font(.headline)
            if let desc = meal.description, !desc.isEmpty {
                Text(desc)
                    .font(.caption)
                    .foregroundColor(.secondary)
                    .lineLimit(1)
            }
            HStack(spacing: 12) {
                Text("\(Int(meal.totalCalories)) kcal")
                Text("\(meal.ingredients.count) ingredient\(meal.ingredients.count == 1 ? "" : "s")")
            }
            .font(.caption)
            .foregroundColor(.secondary)
        }
        .padding(.vertical, 2)
    }
}

// MARK: - Saved Meal Detail (view + edit)

struct SavedMealDetailView: View {
    let meal: SavedMealResponse
    @ObservedObject var viewModel: SavedMealsViewModel
    @Environment(\.dismiss) private var dismiss

    @State private var name: String = ""
    @State private var description: String = ""
    @State private var ingredients: [RecipeIngredient] = []
    @State private var isEditing = false
    @State private var showAddIngredient = false
    @State private var isSaving = false

    var body: some View {
        List {
            Section("Meal Info") {
                if isEditing {
                    TextField("Name", text: $name)
                    TextField("Notes (optional)", text: $description)
                } else {
                    LabeledContent("Name", value: meal.name)
                    if let desc = meal.description, !desc.isEmpty {
                        LabeledContent("Notes", value: desc)
                    }
                }
            }

            Section("Nutrition") {
                let cal = isEditing ? ingredients.compactMap(\.calories).reduce(0, +) : meal.totalCalories
                let pro = isEditing ? ingredients.compactMap(\.proteinG).reduce(0, +) : meal.totalProtein
                let carb = isEditing ? ingredients.compactMap(\.carbsG).reduce(0, +) : meal.totalCarbs
                let fat = isEditing ? ingredients.compactMap(\.fatG).reduce(0, +) : meal.totalFat

                LabeledContent("Calories", value: "\(Int(cal)) kcal")
                LabeledContent("Protein", value: String(format: "%.1fg", pro))
                LabeledContent("Carbs", value: String(format: "%.1fg", carb))
                LabeledContent("Fat", value: String(format: "%.1fg", fat))
            }

            Section {
                if isEditing {
                    ForEach(ingredients) { ingredient in
                        ingredientRow(name: ingredient.foodName, label: ingredient.portionLabel, amountG: ingredient.amountG, calories: ingredient.calories)
                    }
                    .onDelete { indexSet in
                        ingredients.remove(atOffsets: indexSet)
                    }

                    Button {
                        showAddIngredient = true
                    } label: {
                        Label("Add Ingredient", systemImage: "plus")
                    }
                } else {
                    ForEach(meal.ingredients) { ingredient in
                        ingredientRow(name: ingredient.foodName, label: ingredient.portionLabel, amountG: ingredient.amountG, calories: ingredient.calories)
                    }
                }
            } header: {
                Text("Ingredients")
            }
        }
        .navigationTitle(isEditing ? "Edit Meal" : meal.name)
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            if isEditing {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") {
                        isEditing = false
                    }
                }
                ToolbarItem(placement: .confirmationAction) {
                    if isSaving {
                        ProgressView()
                    } else {
                        Button("Save") { saveEdits() }
                            .disabled(name.trimmingCharacters(in: .whitespaces).isEmpty)
                    }
                }
            } else {
                ToolbarItem(placement: .primaryAction) {
                    Button("Edit") { startEditing() }
                }
            }
        }
        .sheet(isPresented: $showAddIngredient) {
            RecipeIngredientPickerSheet { ingredient in
                ingredients.append(ingredient)
                showAddIngredient = false
            } onCancel: {
                showAddIngredient = false
            }
        }
    }

    private func ingredientRow(name: String?, label: String?, amountG: Double, calories: Double?) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            if let name = name {
                Text(name)
                    .font(.subheadline.bold())
            }
            Text(label ?? "\(Int(amountG))g")
                .font(.subheadline)
            if let cal = calories {
                Text("\(Int(cal)) kcal")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }
        }
    }

    private func startEditing() {
        name = meal.name
        description = meal.description ?? ""
        ingredients = meal.ingredients.map { ing in
            RecipeIngredient(
                foodItemId: ing.foodItemId,
                foodName: ing.foodName ?? ing.portionLabel ?? "\(Int(ing.amountG))g",
                amountG: ing.amountG,
                portionLabel: ing.portionLabel,
                portionQuantity: ing.portionQuantity,
                calories: ing.calories,
                proteinG: ing.proteinG,
                carbsG: ing.carbsG,
                fatG: ing.fatG
            )
        }
        isEditing = true
    }

    private func saveEdits() {
        isSaving = true
        let update = SavedMealUpdate(
            name: name.trimmingCharacters(in: .whitespaces),
            description: description.isEmpty ? nil : description,
            ingredients: ingredients.map(\.toCreate)
        )
        Task {
            if let _ = await viewModel.updateMeal(id: meal.id, update: update) {
                await viewModel.loadMeals()
                dismiss()
            }
            isSaving = false
        }
    }
}

// MARK: - Create Saved Meal

struct CreateSavedMealSheet: View {
    @ObservedObject var viewModel: SavedMealsViewModel
    let onDismiss: () -> Void

    @State private var name = ""
    @State private var description = ""
    @State private var ingredients: [RecipeIngredient] = []
    @State private var showAddIngredient = false
    @State private var isSaving = false

    private var totalCalories: Double {
        ingredients.compactMap(\.calories).reduce(0, +)
    }

    private var totalProtein: Double {
        ingredients.compactMap(\.proteinG).reduce(0, +)
    }

    private var totalCarbs: Double {
        ingredients.compactMap(\.carbsG).reduce(0, +)
    }

    private var totalFat: Double {
        ingredients.compactMap(\.fatG).reduce(0, +)
    }

    var body: some View {
        NavigationStack {
            List {
                Section("Meal Info") {
                    TextField("Meal name", text: $name)
                    TextField("Notes (optional)", text: $description)
                }

                if !ingredients.isEmpty {
                    Section("Nutrition") {
                        LabeledContent("Calories", value: "\(Int(totalCalories)) kcal")
                        LabeledContent("Protein", value: String(format: "%.1fg", totalProtein))
                        LabeledContent("Carbs", value: String(format: "%.1fg", totalCarbs))
                        LabeledContent("Fat", value: String(format: "%.1fg", totalFat))
                    }
                }

                Section("Ingredients") {
                    ForEach(ingredients) { ingredient in
                        VStack(alignment: .leading, spacing: 2) {
                            Text(ingredient.foodName)
                                .font(.subheadline.bold())
                            Text(ingredient.portionLabel ?? "\(Int(ingredient.amountG))g")
                                .font(.subheadline)
                            HStack(spacing: 8) {
                                if let cal = ingredient.calories {
                                    Text("\(Int(cal)) kcal")
                                }
                                if let p = ingredient.proteinG {
                                    Text("P: \(String(format: "%.1f", p))g")
                                }
                                if let c = ingredient.carbsG {
                                    Text("C: \(String(format: "%.1f", c))g")
                                }
                                if let f = ingredient.fatG {
                                    Text("F: \(String(format: "%.1f", f))g")
                                }
                            }
                            .font(.caption)
                            .foregroundColor(.secondary)
                        }
                    }
                    .onDelete { indexSet in
                        ingredients.remove(atOffsets: indexSet)
                    }

                    Button {
                        showAddIngredient = true
                    } label: {
                        Label("Add Ingredient", systemImage: "plus")
                    }
                }
            }
            .navigationTitle("New Saved Meal")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { onDismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    if isSaving {
                        ProgressView()
                    } else {
                        Button("Save") { save() }
                            .disabled(name.trimmingCharacters(in: .whitespaces).isEmpty)
                    }
                }
            }
            .sheet(isPresented: $showAddIngredient) {
                RecipeIngredientPickerSheet { ingredient in
                    ingredients.append(ingredient)
                    showAddIngredient = false
                } onCancel: {
                    showAddIngredient = false
                }
            }
        }
    }

    private func save() {
        isSaving = true
        let meal = SavedMealCreate(
            name: name.trimmingCharacters(in: .whitespaces),
            description: description.isEmpty ? nil : description,
            ingredients: ingredients.map(\.toCreate)
        )
        Task {
            let _ = await viewModel.createMeal(meal)
            isSaving = false
            onDismiss()
        }
    }
}

// MARK: - Recipe Ingredient Picker (search → portion → callback)

struct RecipeIngredientPickerSheet: View {
    let onAdd: (RecipeIngredient) -> Void
    let onCancel: () -> Void

    @StateObject private var searchVM = FoodSearchViewModel()
    @State private var showScanner = false

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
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
            .navigationTitle("Add Ingredient")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { onCancel() }
                }
                ToolbarItem(placement: .primaryAction) {
                    Button {
                        showScanner = true
                    } label: {
                        Image(systemName: "barcode.viewfinder")
                    }
                }
            }
            .navigationDestination(item: $searchVM.selectedFood) { food in
                RecipePortionPickerView(food: food, onAdd: onAdd)
            }
            .navigationDestination(item: $searchVM.scannedFood) { food in
                RecipePortionPickerView(food: food, onAdd: onAdd)
            }
            .sheet(isPresented: $showScanner) {
                BarcodeScannerSheet(searchVM: searchVM)
            }
        }
    }
}

// MARK: - Portion picker for recipe builder (returns ingredient, doesn't post)

struct RecipePortionPickerView: View {
    let food: FoodItemResponse
    let onAdd: (RecipeIngredient) -> Void

    @State private var selectedPortionIndex: Int?
    @State private var quantity: Double = 1
    @State private var quantityText: String = "1"
    @State private var isEditingQuantity = false
    @State private var manualGrams: String = "100"
    @State private var useManualGrams = false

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
        if quantity == 1 { return portion.label }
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
            }
        }
        .navigationTitle("Add to Recipe")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button("Add") { addIngredient() }
                    .disabled(amountG <= 0)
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

    private func addIngredient() {
        let scale = amountG / 100
        let ingredient = RecipeIngredient(
            foodItemId: food.id,
            foodName: food.name,
            amountG: amountG,
            portionLabel: portionLabel,
            portionQuantity: useManualGrams ? nil : quantity,
            calories: food.caloriesPer100g.map { $0 * scale },
            proteinG: food.proteinPer100g.map { $0 * scale },
            carbsG: food.carbsPer100g.map { $0 * scale },
            fatG: food.fatPer100g.map { $0 * scale }
        )
        onAdd(ingredient)
    }

    private func formatQuantity(_ q: Double) -> String {
        q.truncatingRemainder(dividingBy: 1) == 0
            ? String(format: "%.0f", q)
            : String(format: "%.2f", q)
    }
}

#Preview {
    SavedMealsView()
}
