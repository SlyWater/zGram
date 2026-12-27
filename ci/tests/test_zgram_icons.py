import base64
import importlib.util
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]

spec = importlib.util.spec_from_file_location('ayugram_branding', ROOT / 'ci' / 'ayugram_branding.py')
branding = importlib.util.module_from_spec(spec)
spec.loader.exec_module(branding)

ICONS_FILE = 'Swiftgram/AyuBranding/icons.json'
SETTINGS_FILE = 'Swiftgram/SGSimpleSettings/Sources/AyuGramIconSettings.swift'
BUILD_FILE = 'Telegram/BUILD'
APP_FILE = 'submodules/TelegramUI/Sources/AppDelegate.swift'
BADGE_FILE = 'submodules/Display/Source/AyuGramAppBadge.swift'
GENERATOR_FILE = 'ci/zgram_icons.py'

ZGRAM_ICONS = ['AyuZMidnight', 'AyuZNeon', 'AyuZPaper', 'AyuZTerminal', 'AyuZGold',
               'AyuZGlass', 'AyuZPixel', 'AyuZEmber', 'AyuZGhost', 'AyuZAurora']


def read(relative):
    return (ROOT / relative).read_text(encoding='utf-8')


class ZGramIconTests(unittest.TestCase):
    def test_new_icons_are_registered_everywhere(self):
        self.assertEqual(branding.AYU_ICONS[:len(ZGRAM_ICONS) + 1], ['AyuClassic'] + ZGRAM_ICONS)

        data = json.loads(read(ICONS_FILE))
        self.assertEqual(list(data)[:len(ZGRAM_ICONS) + 1], ['AyuClassic'] + ZGRAM_ICONS)
        self.assertEqual(set(data), set(branding.AYU_ICONS))

        generator = set(re.findall(r"'(AyuZ[A-Za-z]+)': style_", read(GENERATOR_FILE)))
        self.assertEqual(generator, set(ZGRAM_ICONS))

        folders = re.findall(r'"([A-Za-z0-9]+)"', read(BUILD_FILE).split('alternate_icon_folders = [', 1)[1].split(']', 1)[0])
        self.assertEqual(folders[:len(ZGRAM_ICONS) + 1], ['AyuClassic'] + ZGRAM_ICONS)
        ayu_block = read(APP_FILE).split('getAvailableAlternateIcons: {', 1)[1].split('// Official Telegram icons', 1)[0].split('// MARK: Swiftgram', 1)[-1]
        listed = re.findall(r'PresentationAppIcon\(name: "([A-Za-z0-9]+)"', ayu_block)
        self.assertEqual(listed[:len(ZGRAM_ICONS) + 1], ['AyuClassic'] + ZGRAM_ICONS)

    def test_new_icons_have_settings_titles(self):
        titles = dict(re.findall(r'"([A-Za-z0-9]+)": "([^"]+)"', read(SETTINGS_FILE)))
        for name in ZGRAM_ICONS:
            self.assertEqual(titles.get(name), 'Z ' + name.removeprefix('AyuZ'))
        for name in branding.AYU_ICONS:
            self.assertIn(name, titles)

    def test_new_icon_sources_are_valid_jpeg(self):
        data = json.loads(read(ICONS_FILE))
        for name in ZGRAM_ICONS:
            raw = base64.b64decode(data[name], validate=True)
            self.assertTrue(raw.startswith(b'\xff\xd8'), name)
            self.assertLessEqual(len(raw), 1024 * 1024, name)

    def test_new_icons_have_badge_colors(self):
        badge = read(BADGE_FILE)
        for name in ZGRAM_ICONS:
            self.assertIn('case "{}": color = ayuBadgeColor('.format(name), badge)


if __name__ == '__main__':
    unittest.main()
