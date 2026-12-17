import Foundation

/// One DCA or channel from a show file. `argument` is what goes to the CLI; `title` is shown.
public struct ShowItem: Identifiable, Hashable, Sendable {
    public let number: Int
    public let name: String
    public let title: String
    public let argument: String
    public var id: String { argument }
}

public struct ShowContents: Sendable, Equatable {
    public var sections: [ShowItem] = []
    public var channels: [ShowItem] = []
    public init(sections: [ShowItem] = [], channels: [ShowItem] = []) {
        self.sections = sections
        self.channels = channels
    }
}

/// Reads ~/Documents/WING Shows/*.snap. Lists always come from disk, so they match the files.
public struct ShowLibrary: Sendable {
    public let folder: URL
    /// DCAs that are not sections of the band.
    public static let excludedSections: Set<String> = ["FX", "PLAYBACK", "TRACKS"]

    public init(folder: URL = ShowLibrary.defaultFolder) {
        self.folder = folder
    }

    public static var defaultFolder: URL {
        FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Documents/WING Shows", isDirectory: true)
    }

    public func showNames() -> [String] {
        let files = (try? FileManager.default.contentsOfDirectory(atPath: folder.path)) ?? []
        return files.filter { $0.lowercased().hasSuffix(".snap") }
            .map { String($0.dropLast(5)) }
            .sorted { $0.localizedStandardCompare($1) == .orderedAscending }
    }

    /// The show Gus opens with until another is picked: the full rig band show.
    public static let defaultShow = "Studio - Band, full rig"

    /// The file name (without .snap) for a show, from its full name or a clear part of it,
    /// like "full rig". Unclear or unknown names come back unchanged.
    public func resolve(_ show: String) -> String {
        Self.match(show, in: showNames()) ?? show
    }

    /// Lower case, punctuation dropped: "Studio - Band, full rig" -> ["studio", "band", "full", "rig"].
    static func words(_ text: String) -> [String] {
        text.lowercased()
            .components(separatedBy: CharacterSet.alphanumerics.union(CharacterSet(charactersIn: "&")).inverted)
            .filter { !$0.isEmpty }
    }

    /// Same rules as the CLI's match_show: the full name, then the words in order, then all the words
    /// in any order. When several match and one is the plain show the others build on
    /// ("Studio - Band, full rig" for its Deluxe, horn night and recording versions), that one wins.
    public static func match(_ show: String, in names: [String]) -> String? {
        if names.contains(show) { return show }
        let want = words(show)
        guard !want.isEmpty else { return nil }
        let joined = want.joined(separator: " ")
        var hits = names.filter { words($0) == want }
        if hits.isEmpty { hits = names.filter { words($0).joined(separator: " ").contains(joined) } }
        if hits.isEmpty { hits = names.filter { n in let w = Set(words(n)); return want.allSatisfy(w.contains) } }
        if hits.count == 1 { return hits[0] }
        let plain = hits.filter { h in hits.allSatisfy { $0 == h || $0.hasPrefix(h + ",") } }
        return plain.count == 1 ? plain[0] : nil
    }

    public func contents(of show: String) -> ShowContents {
        let url = folder.appendingPathComponent(resolve(show) + ".snap")
        guard let data = try? Data(contentsOf: url) else { return ShowContents() }
        return Self.parse(data)
    }

    public static func parse(_ data: Data) -> ShowContents {
        guard let root = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let ae = root["ae_data"] as? [String: Any] else { return ShowContents() }

        func numbered(_ key: String) -> [(Int, String)] {
            guard let dict = ae[key] as? [String: Any] else { return [] }
            return dict.compactMap { k, v -> (Int, String)? in
                guard let n = Int(k), let entry = v as? [String: Any],
                      let name = (entry["name"] as? String)?.trimmingCharacters(in: .whitespaces),
                      !name.isEmpty else { return nil }
                return (n, name)
            }.sorted { $0.0 < $1.0 }
        }

        let dcas = numbered("dca").filter { !excludedSections.contains($0.1.uppercased()) }
        let chans = numbered("ch")

        func items(_ list: [(Int, String)], titled: Bool) -> [ShowItem] {
            var counts: [String: Int] = [:]
            for (_, n) in list { counts[n.lowercased(), default: 0] += 1 }
            return list.map { num, name in
                // A repeated name would be ambiguous to the CLI, so send the number instead.
                let arg = (counts[name.lowercased()] ?? 0) > 1 ? String(num) : name
                let title = titled && name == name.uppercased() ? name.capitalized : name
                return ShowItem(number: num, name: name, title: title, argument: arg)
            }
        }
        return ShowContents(sections: items(dcas, titled: true), channels: items(chans, titled: false))
    }
}
