import SwiftUI

struct BarcodeScannerScreen: View {
    @StateObject private var viewModel = FoodSearchViewModel()
    @State private var showConfirmation = false
    @State private var isScanning = true

    // In a real flow this would come from a selected meal
    let mealId: Int

    var body: some View {
        ZStack {
            if isScanning {
                BarcodeScannerView { barcode in
                    isScanning = false
                    Task {
                        await viewModel.handleScan(barcode)
                        if viewModel.scannedFood != nil {
                            showConfirmation = true
                        } else {
                            // Error — allow retry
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

            if viewModel.isLoading {
                Color.black.opacity(0.4).ignoresSafeArea()
                ProgressView()
                    .tint(.white)
                    .scaleEffect(1.5)
            }

            if let error = viewModel.errorMessage {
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
        .sheet(isPresented: $showConfirmation, onDismiss: {
            if viewModel.addedIngredient == nil {
                isScanning = true
                viewModel.reset()
            }
        }) {
            if let food = viewModel.scannedFood {
                FoodConfirmationView(food: food, mealId: mealId, viewModel: viewModel)
            }
        }
    }
}
