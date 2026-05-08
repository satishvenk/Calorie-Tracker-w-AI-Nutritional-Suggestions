import SwiftUI

struct DiaryView: View {
    @StateObject private var viewModel = DiaryViewModel()
    @State private var addingToMealType: MealType?
    @EnvironmentObject private var insightsSignal: InsightsRefreshSignal

    var body: some View {
        NavigationStack {
            Group {
                if viewModel.isLoading && viewModel.dayLog == nil {
                    ProgressView("Loading...")
                } else if let dayLog = viewModel.dayLog {
                    if dayLog.blocks.allSatisfy({ $0.ingredients.isEmpty }) {
                        firstTimeEmptyState(dayLog)
                    } else {
                        dayContent(dayLog)
                    }
                } else if let error = viewModel.errorMessage {
                    errorView(error)
                } else {
                    ProgressView()
                }
            }
            .navigationTitle("Diary")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .principal) {
                    dateNavigator
                }
            }
            .task {
                await viewModel.loadDay()
            }
            .sheet(item: $addingToMealType) { mealType in
                AddFoodSheet(mealType: mealType, diaryViewModel: viewModel) {
                    addingToMealType = nil
                }
            }
        }
    }

    // MARK: - Date Navigator

    private var dateNavigator: some View {
        HStack(spacing: 16) {
            Button { viewModel.goToPreviousDay() } label: {
                Image(systemName: "chevron.left")
            }

            Button { viewModel.goToToday() } label: {
                Text(viewModel.isToday ? "Today" : viewModel.displayDate)
                    .font(.headline)
            }
            .foregroundColor(.primary)

            Button { viewModel.goToNextDay() } label: {
                Image(systemName: "chevron.right")
            }
        }
    }

    // MARK: - Day Content

    private func dayContent(_ dayLog: DailyLogResponse) -> some View {
        ScrollView {
            VStack(spacing: 16) {
                dailyTotalsCard(dayLog.totals)

                ForEach(dayLog.blocks) { block in
                    MealBlockView(
                        block: block,
                        onAdd: { addingToMealType = block.mealType },
                        onDeleteIngredient: { ingredientId in
                            Task { await viewModel.deleteIngredient(ingredientId: ingredientId) }
                        },
                        onDeleteEntry: {
                            if let entryId = block.entryId {
                                Task { await viewModel.deleteEntry(entryId: entryId) }
                            }
                        }
                    )
                }

                completionButton(dayLog)
            }
            .padding()
        }
        .refreshable {
            await viewModel.loadDay()
        }
    }

    @ViewBuilder
    private func completionButton(_ dayLog: DailyLogResponse) -> some View {
        if dayLog.completed {
            VStack(spacing: 8) {
                Label("Day marked complete", systemImage: "checkmark.circle.fill")
                    .foregroundColor(.green)
                    .font(.subheadline.bold())
                Button("Mark incomplete") {
                    Task {
                        await viewModel.uncompleteDay()
                        insightsSignal.markStale()
                    }
                }
                .font(.caption)
            }
            .padding(.top, 8)
        } else {
            Button {
                Task {
                    await viewModel.completeDay()
                    insightsSignal.markStale()
                }
            } label: {
                Label("Complete Day", systemImage: "checkmark.circle")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
            .padding(.top, 8)
        }
    }

    // MARK: - Daily Totals

    private func dailyTotalsCard(_ totals: MealBlockTotals) -> some View {
        VStack(spacing: 8) {
            Text("\(Int(totals.calories))")
                .font(.system(size: 36, weight: .bold))
            Text("calories")
                .font(.caption)
                .foregroundColor(.secondary)

            HStack(spacing: 24) {
                macroColumn("Protein", grams: totals.proteinG)
                macroColumn("Carbs", grams: totals.carbsG)
                macroColumn("Fat", grams: totals.fatG)
                macroColumn("Fiber", grams: totals.fiberG)
            }
        }
        .padding()
        .frame(maxWidth: .infinity)
        .background(Color(.systemBackground))
        .cornerRadius(12)
        .shadow(color: .black.opacity(0.05), radius: 4, y: 2)
    }

    private func macroColumn(_ label: String, grams: Double) -> some View {
        VStack(spacing: 2) {
            Text(String(format: "%.1fg", grams))
                .font(.subheadline.bold())
            Text(label)
                .font(.caption2)
                .foregroundColor(.secondary)
        }
    }

    // MARK: - Empty / Error States

    private func firstTimeEmptyState(_ dayLog: DailyLogResponse) -> some View {
        ScrollView {
            VStack(spacing: 16) {
                VStack(spacing: 8) {
                    Image(systemName: "fork.knife.circle")
                        .font(.system(size: 48))
                        .foregroundColor(.secondary)
                    Text("Log your first meal to get started")
                        .font(.headline)
                    Text("The more you track, the better your suggestions get.")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                        .multilineTextAlignment(.center)
                }
                .padding()

                ForEach(dayLog.blocks) { block in
                    MealBlockView(
                        block: block,
                        onAdd: { addingToMealType = block.mealType },
                        onDeleteIngredient: { _ in },
                        onDeleteEntry: {}
                    )
                }
            }
            .padding()
        }
    }

    private func errorView(_ message: String) -> some View {
        VStack(spacing: 12) {
            Text(message)
                .foregroundColor(.red)
                .multilineTextAlignment(.center)
            Button("Retry") {
                Task { await viewModel.loadDay() }
            }
        }
        .padding()
    }
}

#Preview {
    DiaryView()
}
