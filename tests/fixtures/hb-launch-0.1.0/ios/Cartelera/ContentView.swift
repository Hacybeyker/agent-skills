import SwiftUI

let tmdb = URL(string: "https://api.themoviedb.org/3/")!

struct ContentView: View {
    @AppStorage("favoritos") var favoritos = ""
    var body: some View { Text("Cartelera") }
}

func guardar() { UserDefaults.standard.set(true, forKey: "visto") }
