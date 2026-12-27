from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]

MODE_FILE = 'Swiftgram/SGSimpleSettings/Sources/AyuGramBackgroundMode.swift'
KEEP_ALIVE_FILE = 'submodules/TelegramUI/Sources/AyuGramKeepAlive.swift'
WAKEUP_FILE = 'submodules/TelegramUI/Sources/SharedWakeupManager.swift'
SERVER_FILE = 'Swiftgram/SGSimpleSettings/Sources/AyuGramServer.swift'


def read(relative):
    return (ROOT / relative).read_text(encoding='utf-8')


class BackgroundEcoTests(unittest.TestCase):
    def test_eco_is_the_default_mode(self):
        mode = read(MODE_FILE)
        self.assertIn('case eco', mode)
        getter = mode.split('public static var current: AyuGramBackgroundMode {', 1)[1].split('set {', 1)[0]
        self.assertIn('return .eco', getter)
        self.assertNotIn('return .audio', getter)

    def test_eco_uses_silent_audio_without_location(self):
        mode = read(MODE_FILE)
        uses_audio = mode.split('public var usesAudio: Bool {', 1)[1].split('}', 1)[0]
        self.assertIn('.eco', uses_audio)
        uses_location = mode.split('public var usesLocation: Bool {', 1)[1].split('}', 1)[0]
        self.assertNotIn('.eco', uses_location)
        self.assertIn('case .eco:\n            return "Ayu.BackgroundMode.Eco"', mode)
        self.assertIn('public var isEco: Bool {\n        return self == .eco\n    }', mode)

    def test_keep_alive_window_depends_on_charger(self):
        keep = read(KEEP_ALIVE_FILE)
        self.assertIn('private static let ecoWindowSeconds: Double = 120.0', keep)
        self.assertIn('UIDevice.current.isBatteryMonitoringEnabled = true', keep)
        self.assertIn('UIDevice.batteryStateDidChangeNotification', keep)
        self.assertIn('state == .charging || state == .full', keep)
        self.assertIn('guard self.mode.isEco else {', keep)
        self.assertIn('let inBackground = !self.inForeground && !self.heatPaused && self.ecoAllowsBackground', keep)
        self.assertIn('self.refreshEcoWindow()', keep.split('func update(inForeground: Bool) {', 1)[1])

    def test_keep_alive_runs_for_primary_account_only(self):
        wakeup = read(WAKEUP_FILE)
        self.assertIn('(self.activeExplicitExtensionTimer != nil && primary) || (self.ayuKeepAliveActive && primary)', wakeup)
        self.assertNotIn('(self.activeExplicitExtensionTimer != nil && primary) || self.ayuKeepAliveActive {', wakeup)

    def test_server_is_off_by_default(self):
        server = read(SERVER_FILE)
        self.assertIn('private static let onKey = "ayuGram.server.on"', server)
        self.assertIn('return !AyuGramServer.isExtension && UserDefaults.standard.bool(forKey: AyuGramServer.onKey)', server)
        self.assertNotIn('offKey', server)

    def test_eco_title_and_notice_translated(self):
        expected = {
            'ru': ('Экономное', 'основного аккаунта'),
            'en': ('Eco', 'main account only'),
            'uk': ('Економне', 'основного акаунта'),
        }
        for locale, (title, notice_part) in expected.items():
            strings = read(f'Swiftgram/SGStrings/Strings/{locale}.lproj/SGLocalizable.strings')
            self.assertIn(f'"Ayu.BackgroundMode.Eco" = "{title}";', strings)
            notice = [line for line in strings.splitlines() if line.startswith('"Ayu.BackgroundMode.Notice" = ')]
            self.assertEqual(len(notice), 1, locale)
            self.assertIn(notice_part, notice[0])


if __name__ == '__main__':
    unittest.main()
