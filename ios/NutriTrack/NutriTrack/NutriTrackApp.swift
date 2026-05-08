//
//  NutriTrackApp.swift
//  NutriTrack
//
//  Created by Satish Venkatesan on 3/26/26.
//

import SwiftUI

@main
struct NutriTrackApp: App {
    @StateObject private var insightsSignal = InsightsRefreshSignal()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(insightsSignal)
        }
    }
}
