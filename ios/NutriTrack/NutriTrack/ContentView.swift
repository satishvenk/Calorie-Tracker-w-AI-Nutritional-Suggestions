//
//  ContentView.swift
//  NutriTrack
//
//  Created by Satish Venkatesan on 3/26/26.
//

import SwiftUI

struct ContentView: View {
    // Hardcoded meal ID for Phase 2 testing — matches a meal you create via the backend
    // Replace with the actual meal ID from POST /api/v1/meals
    @State private var testMealId: Int = 1
    @State private var showScanner = false

    var body: some View {
        NavigationStack {
            VStack(spacing: 24) {
                Text("NutriTrack")
                    .font(.largeTitle)
                    .bold()

                Text("Phase 2 — Barcode Scanning")
                    .font(.subheadline)
                    .foregroundColor(.secondary)

                VStack(spacing: 12) {
                    Text("Test Meal ID")
                        .font(.headline)
                    TextField("Meal ID", value: $testMealId, format: .number)
                        .textFieldStyle(.roundedBorder)
                        .keyboardType(.numberPad)
                        .frame(width: 120)
                }

                NavigationLink {
                    BarcodeScannerScreen(mealId: testMealId)
                } label: {
                    Label("Scan Barcode", systemImage: "barcode.viewfinder")
                        .font(.headline)
                        .frame(maxWidth: .infinity)
                        .padding()
                        .background(Color.accentColor)
                        .foregroundColor(.white)
                        .cornerRadius(12)
                        .padding(.horizontal)
                }
            }
            .padding()
            .navigationTitle("NutriTrack")
            .navigationBarTitleDisplayMode(.inline)
        }
    }
}

#Preview {
    ContentView()
}
