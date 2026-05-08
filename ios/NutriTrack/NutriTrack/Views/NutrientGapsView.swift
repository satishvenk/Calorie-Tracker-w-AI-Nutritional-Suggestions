import SwiftUI

struct NutrientGapsView: View {
    @ObservedObject var viewModel: NutrientGapsViewModel
    @EnvironmentObject private var refreshSignal: InsightsRefreshSignal

    var body: some View {
        NavigationStack {
            Group {
                if viewModel.response == nil && viewModel.isLoading {
                    ProgressView("Analyzing your last 7 days...")
                } else if let response = viewModel.response {
                    content(response)
                        .overlay(alignment: .top) {
                            if viewModel.isLoading {
                                updatingBanner
                            }
                        }
                } else if let error = viewModel.errorMessage {
                    errorView(error)
                } else {
                    ProgressView()
                }
            }
            .navigationTitle("Insights")
            .toolbar {
                ToolbarItem(placement: .primaryAction) {
                    Button {
                        Task { await viewModel.load() }
                    } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                    .disabled(viewModel.isLoading)
                }
            }
            .task {
                if refreshSignal.consumeIfStale() {
                    await viewModel.reanalyze()
                } else if viewModel.response == nil {
                    await viewModel.load()
                }
            }
        }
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

    @ViewBuilder
    private func content(_ response: NutrientGapsResponse) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if let disclaimer = response.disclaimer {
                    disclaimerBanner(disclaimer)
                }

                summaryCard(response.summary)

                if !response.flags.deficiencies.isEmpty {
                    flagsSection(
                        title: "Deficiencies",
                        systemImage: "arrow.down.circle.fill",
                        color: .orange,
                        items: response.flags.deficiencies.map { d in
                            FlagRow(
                                nutrient: d.nutrient,
                                detail: "\(format(d.averageIntake)) \(d.unit) / \(format(d.rda)) \(d.unit)",
                                percent: d.percentOfRda,
                                percentLabel: "of RDA"
                            )
                        }
                    )
                }

                if !response.flags.exceedances.isEmpty {
                    flagsSection(
                        title: "Exceedances",
                        systemImage: "exclamationmark.triangle.fill",
                        color: .red,
                        items: response.flags.exceedances.map { e in
                            FlagRow(
                                nutrient: e.nutrient,
                                detail: "\(format(e.averageIntake)) \(e.unit) / \(format(e.upperLimit)) \(e.unit) UL",
                                percent: e.percentOfUl,
                                percentLabel: "of UL"
                            )
                        }
                    )
                }

                if !response.flags.withinRange.isEmpty {
                    flagsSection(
                        title: "Within Range",
                        systemImage: "checkmark.circle.fill",
                        color: .green,
                        items: response.flags.withinRange.map { w in
                            FlagRow(
                                nutrient: w.nutrient,
                                detail: "\(format(w.averageIntake)) \(w.unit) / \(format(w.rda)) \(w.unit)",
                                percent: w.percentOfRda,
                                percentLabel: "of RDA"
                            )
                        }
                    )
                }

                if !response.suggestions.isEmpty {
                    suggestionsSection(response.suggestions)
                }
            }
            .padding()
        }
        .refreshable {
            await viewModel.load()
        }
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

    private func summaryCard(_ text: String) -> some View {
        Text(text)
            .font(.body)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding()
            .background(Color(.secondarySystemBackground))
            .cornerRadius(12)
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

    private func suggestionsSection(_ suggestions: [MealSuggestion]) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Label("Suggestions", systemImage: "sparkles")
                .font(.headline)
                .foregroundColor(.purple)
            VStack(spacing: 12) {
                ForEach(suggestions) { suggestion in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(suggestion.name)
                            .font(.subheadline.bold())
                        Text(suggestion.description)
                            .font(.body)
                        if !suggestion.addresses.isEmpty {
                            HStack(spacing: 6) {
                                ForEach(suggestion.addresses, id: \.self) { nutrient in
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
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding()
                    .background(Color(.secondarySystemBackground))
                    .cornerRadius(12)
                }
            }
        }
    }

    private func errorView(_ message: String) -> some View {
        VStack(spacing: 12) {
            Text(message)
                .foregroundColor(.red)
                .multilineTextAlignment(.center)
            Button("Retry") {
                Task { await viewModel.load() }
            }
        }
        .padding()
    }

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
