import SwiftUI

struct MealBlockView: View {
    let block: MealBlock
    let onAdd: () -> Void
    let onDeleteIngredient: (Int) -> Void
    let onDeleteEntry: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            // Header
            HStack {
                Image(systemName: block.mealType.icon)
                    .foregroundColor(.accentColor)
                Text(block.mealType.displayName)
                    .font(.headline)

                Spacer()

                if !block.ingredients.isEmpty {
                    Text("\(Int(block.totals.calories)) kcal")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                }

                Button { onAdd() } label: {
                    Image(systemName: "plus.circle.fill")
                        .font(.title3)
                }
            }
            .contextMenu {
                if block.entryId != nil && !block.ingredients.isEmpty {
                    Button(role: .destructive) { onDeleteEntry() } label: {
                        Label("Clear \(block.mealType.displayName)", systemImage: "trash")
                    }
                }
            }

            if block.ingredients.isEmpty {
                Button { onAdd() } label: {
                    HStack {
                        Image(systemName: "plus")
                        Text("Nothing logged yet — tap to add")
                    }
                    .font(.subheadline)
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.vertical, 8)
                }
            } else {
                ForEach(block.ingredients) { ingredient in
                    ingredientRow(ingredient)
                }
            }
        }
        .padding()
        .background(Color(.systemBackground))
        .cornerRadius(12)
        .shadow(color: .black.opacity(0.05), radius: 4, y: 2)
    }

    private func ingredientRow(_ ingredient: DailyLogIngredientResponse) -> some View {
        HStack {
            VStack(alignment: .leading, spacing: 2) {
                if let name = ingredient.foodName {
                    Text(name)
                        .font(.subheadline.bold())
                }
                Text(ingredient.portionLabel ?? "\(Int(ingredient.amountG))g")
                    .font(.caption)
                    .foregroundColor(.secondary)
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
            Spacer()
        }
        .padding(.vertical, 4)
        .contentShape(Rectangle())
        .contextMenu {
            Button(role: .destructive) {
                onDeleteIngredient(ingredient.id)
            } label: {
                Label("Delete", systemImage: "trash")
            }
        }
    }
}
