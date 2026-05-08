import SwiftUI

struct NutrientGapsView: View {
    @ObservedObject var viewModel: NutrientGapsViewModel
    @EnvironmentObject private var refreshSignal: InsightsRefreshSignal

    private let lookbackOptions = [7, 14, 21, 30]

    var body: some View {
        NavigationStack {
            Group {
                if viewModel.analysis == nil && viewModel.isAnalysisLoading {
                    ProgressView("Analyzing your last \(viewModel.lookbackDays) days...")
                } else if let error = viewModel.errorMessage, viewModel.analysis == nil {
                    errorView(error)
                } else if let analysis = viewModel.analysis {
                    content(analysis)
                        .overlay(alignment: .top) {
                            if viewModel.isAnalysisLoading {
                                updatingBanner
                            }
                        }
                } else {
                    ProgressView()
                }
            }
            .navigationTitle("Insights")
            .toolbar {
                ToolbarItem(placement: .primaryAction) {
                    Button {
                        Task { await viewModel.loadAnalysis() }
                    } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                    .disabled(viewModel.isAnalysisLoading)
                }
            }
            .task {
                if refreshSignal.consumeIfStale() {
                    await viewModel.reanalyze()
                } else if viewModel.analysis == nil {
                    await viewModel.loadAnalysis()
                }
            }
        }
    }

    @ViewBuilder
    private func content(_ analysis: NutrientAnalysis) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                lookbackPicker

                if let disclaimer = disclaimerForAnalysis(analysis) {
                    disclaimerBanner(disclaimer)
                }

                summaryCard(analysis)

                if !analysis.flags.deficiencies.isEmpty {
                    flagsSection(
                        title: "Deficiencies",
                        systemImage: "arrow.down.circle.fill",
                        color: .orange,
                        items: analysis.flags.deficiencies.map { d in
                            FlagRow(
                                nutrient: d.nutrient,
                                detail: "\(format(d.averageIntake)) \(d.unit) / \(format(d.rda)) \(d.unit)",
                                percent: d.percentOfRda,
                                percentLabel: "of RDA"
                            )
                        }
                    )
                }

                if !analysis.flags.exceedances.isEmpty {
                    flagsSection(
                        title: "Exceedances",
                        systemImage: "exclamationmark.triangle.fill",
                        color: .red,
                        items: analysis.flags.exceedances.map { e in
                            FlagRow(
                                nutrient: e.nutrient,
                                detail: "\(format(e.averageIntake)) \(e.unit) / \(format(e.upperLimit)) \(e.unit) UL",
                                percent: e.percentOfUl,
                                percentLabel: "of UL"
                            )
                        }
                    )
                }

                if !analysis.flags.withinRange.isEmpty {
                    flagsSection(
                        title: "Within Range",
                        systemImage: "checkmark.circle.fill",
                        color: .green,
                        items: analysis.flags.withinRange.map { w in
                            FlagRow(
                                nutrient: w.nutrient,
                                detail: "\(format(w.averageIntake)) \(w.unit) / \(format(w.rda)) \(w.unit)",
                                percent: w.percentOfRda,
                                percentLabel: "of RDA"
                            )
                        }
                    )
                }

                suggestionsBlock(analysis)
            }
            .padding()
        }
        .refreshable {
            await viewModel.loadAnalysis()
        }
    }

    // MARK: - Lookback picker

    private var lookbackPicker: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text("Lookback window")
                .font(.caption)
                .foregroundColor(.secondary)
            Picker("Lookback", selection: Binding(
                get: { viewModel.lookbackDays },
                set: { newValue in
                    Task { await viewModel.setLookback(newValue) }
                }
            )) {
                ForEach(lookbackOptions, id: \.self) { days in
                    Text("\(days)d").tag(days)
                }
            }
            .pickerStyle(.segmented)
            .disabled(viewModel.isAnalysisLoading || viewModel.isSuggestionsLoading)
        }
    }

    // MARK: - Suggestions block

    @ViewBuilder
    private func suggestionsBlock(_ analysis: NutrientAnalysis) -> some View {
        if viewModel.isSuggestionsLoading {
            VStack(spacing: 12) {
                ProgressView()
                Text("Crafting suggestions...")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }
            .frame(maxWidth: .infinity)
            .padding()
            .background(Color(.secondarySystemBackground))
            .cornerRadius(12)
        } else if let suggestions = viewModel.suggestions {
            suggestionsContent(suggestions)
        } else {
            getSuggestionsButton(disabled: analysis.completedDaysUsed == 0)
        }
    }

    private func getSuggestionsButton(disabled: Bool) -> some View {
        VStack(spacing: 8) {
            Button {
                Task { await viewModel.fetchSuggestions() }
            } label: {
                Label("Get meal suggestions", systemImage: "sparkles")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .disabled(disabled)

            if disabled {
                Text("Complete at least one day of logging to get suggestions.")
                    .font(.caption)
                    .foregroundColor(.secondary)
                    .multilineTextAlignment(.center)
            }
        }
        .padding(.top, 8)
    }

    @ViewBuilder
    private func suggestionsContent(_ response: SuggestMealsResponse) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Label("Meal Suggestions", systemImage: "sparkles")
                    .font(.headline)
                    .foregroundColor(.purple)
                Spacer()
                Button("Regenerate") {
                    Task { await viewModel.fetchSuggestions() }
                }
                .font(.caption)
            }

            Text(response.result.summary)
                .font(.body)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding()
                .background(Color(.secondarySystemBackground))
                .cornerRadius(12)

            if !response.result.mealTweaks.isEmpty {
                tweaksSection(response.result.mealTweaks)
            }

            if !response.result.newMealSuggestions.isEmpty {
                newMealsSection(response.result.newMealSuggestions)
            }
        }
    }

    private func tweaksSection(_ groups: [ExistingMealTweaks]) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Tweaks to your usual meals")
                .font(.subheadline.bold())
            VStack(spacing: 12) {
                ForEach(groups) { group in
                    VStack(alignment: .leading, spacing: 8) {
                        Text(group.existingMealDescription)
                            .font(.subheadline.bold())
                        ForEach(group.tweaks) { tweak in
                            VStack(alignment: .leading, spacing: 4) {
                                Text(tweak.change)
                                    .font(.body)
                                if !tweak.addresses.isEmpty {
                                    addressesChips(tweak.addresses)
                                }
                            }
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding()
                    .background(Color(.secondarySystemBackground))
                    .cornerRadius(12)
                }
            }
        }
    }

    private func newMealsSection(_ meals: [MealSuggestion]) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("New meal ideas")
                .font(.subheadline.bold())
            VStack(spacing: 12) {
                ForEach(meals) { meal in
                    VStack(alignment: .leading, spacing: 8) {
                        Text(meal.name)
                            .font(.subheadline.bold())
                        Text(meal.description)
                            .font(.body)
                        if !meal.addresses.isEmpty {
                            addressesChips(meal.addresses)
                        }
                        if !meal.ingredients.isEmpty {
                            ingredientsList(meal.ingredients)
                        }
                        if let macros = meal.estimatedMacros {
                            macrosRow(macros)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding()
                    .background(Color(.secondarySystemBackground))
                    .cornerRadius(12)
                }
            }
        }
    }

    private func ingredientsList(_ ingredients: [IngredientRef]) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text("Ingredients")
                .font(.caption.bold())
                .foregroundColor(.secondary)
            ForEach(ingredients) { ingredient in
                HStack {
                    Text("• \(ingredient.name)")
                        .font(.caption)
                    Spacer()
                    if let g = ingredient.amountG {
                        Text("\(Int(g))g")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }
            }
        }
    }

    private func macrosRow(_ macros: EstimatedMacros) -> some View {
        HStack(spacing: 12) {
            if let cal = macros.calories {
                macroChip("\(Int(cal)) kcal")
            }
            if let p = macros.proteinG {
                macroChip("P \(format(p))g")
            }
            if let c = macros.carbsG {
                macroChip("C \(format(c))g")
            }
            if let f = macros.fatG {
                macroChip("F \(format(f))g")
            }
        }
    }

    private func macroChip(_ text: String) -> some View {
        Text(text)
            .font(.caption2)
            .padding(.horizontal, 8)
            .padding(.vertical, 4)
            .background(Color.gray.opacity(0.15))
            .cornerRadius(6)
    }

    private func addressesChips(_ keys: [String]) -> some View {
        HStack(spacing: 6) {
            ForEach(keys, id: \.self) { nutrient in
                Text(formatNutrient(nutrient))
                    .font(.caption2)
                    .padding(.horizontal, 8)
                    .padding(.vertical, 4)
                    .background(Color.purple.opacity(0.15))
                    .foregroundColor(.purple)
                    .cornerRadius(8)
            }
        }
    }

    // MARK: - Banners and summary

    private func disclaimerForAnalysis(_ analysis: NutrientAnalysis) -> String? {
        guard !analysis.recommendationsReady else { return nil }
        if analysis.completedDaysUsed == 0 {
            return "Mark at least 1 day complete to start getting personalized suggestions."
        }
        let plural = analysis.completedDaysUsed == 1 ? "" : "s"
        return "Analysis is based on \(analysis.completedDaysUsed) completed day\(plural). Accuracy improves after 7 completed days of logging."
    }

    private func disclaimerBanner(_ text: String) -> some View {
        HStack(alignment: .top, spacing: 8) {
            Image(systemName: "info.circle.fill")
                .foregroundColor(.blue)
            Text(text)
                .font(.footnote)
        }
        .padding()
        .background(Color.blue.opacity(0.1))
        .cornerRadius(10)
    }

    private func summaryCard(_ analysis: NutrientAnalysis) -> some View {
        let counts = (
            d: analysis.flags.deficiencies.count,
            e: analysis.flags.exceedances.count,
            w: analysis.flags.withinRange.count
        )
        let line: String = {
            if counts.d == 0 && counts.e == 0 && counts.w == 0 {
                return "No nutrient data yet. Log and complete some days to see your analysis."
            }
            return "\(counts.d) deficienc\(counts.d == 1 ? "y" : "ies"), \(counts.e) exceedance\(counts.e == 1 ? "" : "s"), \(counts.w) within range over the last \(viewModel.lookbackDays) days."
        }()
        return Text(line)
            .font(.body)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding()
            .background(Color(.secondarySystemBackground))
            .cornerRadius(12)
    }

    private var updatingBanner: some View {
        HStack(spacing: 8) {
            ProgressView()
                .controlSize(.small)
            Text("Updating...")
                .font(.caption)
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 6)
        .background(.regularMaterial)
        .cornerRadius(20)
        .padding(.top, 8)
    }

    private func flagsSection(
        title: String,
        systemImage: String,
        color: Color,
        items: [FlagRow]
    ) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Label(title, systemImage: systemImage)
                .font(.headline)
                .foregroundColor(color)
            VStack(spacing: 0) {
                ForEach(items) { row in
                    HStack {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(formatNutrient(row.nutrient))
                                .font(.subheadline.bold())
                            Text(row.detail)
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                        Spacer()
                        Text("\(Int(row.percent))% \(row.percentLabel)")
                            .font(.caption.bold())
                            .foregroundColor(color)
                    }
                    .padding(.vertical, 8)
                    if row.id != items.last?.id {
                        Divider()
                    }
                }
            }
            .padding(.horizontal)
            .padding(.vertical, 4)
            .background(Color(.secondarySystemBackground))
            .cornerRadius(12)
        }
    }

    private func errorView(_ message: String) -> some View {
        VStack(spacing: 12) {
            Text(message)
                .foregroundColor(.red)
                .multilineTextAlignment(.center)
            Button("Retry") {
                Task { await viewModel.loadAnalysis() }
            }
        }
        .padding()
    }

    // MARK: - Formatters

    private func format(_ value: Double) -> String {
        if value >= 100 { return String(format: "%.0f", value) }
        if value >= 10 { return String(format: "%.1f", value) }
        return String(format: "%.2f", value)
    }

    private func formatNutrient(_ key: String) -> String {
        switch key {
        case "vitamin_c": return "Vitamin C"
        case "vitamin_d": return "Vitamin D"
        case "vitamin_b12": return "Vitamin B12"
        default: return key.replacingOccurrences(of: "_", with: " ").capitalized
        }
    }
}

private struct FlagRow: Identifiable {
    let nutrient: String
    let detail: String
    let percent: Double
    let percentLabel: String
    var id: String { nutrient }
}

#Preview {
    NutrientGapsView(viewModel: NutrientGapsViewModel())
        .environmentObject(InsightsRefreshSignal())
}
