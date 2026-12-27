# zGram for iOS

Приватный форк [AyuGram-iOS](https://github.com/mapix3/AyuGram-iOS) (основанного на [Swiftgram](https://github.com/Swiftgram/Telegram-iOS) и официальном [Telegram for iOS](https://github.com/TelegramMessenger/Telegram-iOS)).

## Возможности

- **Режим призрака** — скрыть прочтение, онлайн-статус, «печатает…», запись голосовых и просмотры историй: по отдельности или все сразу.
- **История сообщений** — сохранять удалённые и изменённые сообщения из выбранных чатов на устройстве, включая фото, видео, голосовые и кружки; голосовые можно сохранять как M4A.
- **Контент** — сохранение и пересылка из закрытых чатов, разрешённые скриншоты.
- **Оформление** — темы, обои и видеообои (ветка `custom`).

## Что вырезано в zGram

Внешние сервисы автора исходного форка и телеметрия полностью отключены:

- нет релея (`relay.mapixdev.com`, `push-relay/`), маркетплейса и push-релея;
- нет ассистента через релей и запросов к боту/репозиторию автора;
- нет скачивания обновлений, локализаций и статистики извне;
- репо-ссылки на оригинал (`mapix3/AyuGram-iOS`) заменены на заглушки (`ayugram-offline://disabled`).

Сохранённые сообщения, история и настройки остаются на устройстве.

## Сборка

Приложение собирается GitHub Actions в unsigned IPA на macOS-раннере `xcode-27` (локально на Linux Telegram-iOS не собрать — нужен Xcode).

1. В **Settings → Secrets and variables → Actions** заданы:
   - `TELEGRAM_API_ID` и `TELEGRAM_API_HASH` — из [my.telegram.org](https://my.telegram.org)
   - `APPLE_TEAM_ID` — 10-символьный Team ID
   - `APP_BUNDLE_ID` — bundle identifier сборки
2. **Actions → AyuGram iOS → Run workflow**, вариант `custom` (ветка `custom`).
3. IPA подписывается своим сертификатом (AltStore, SideStore, Sideloadly, ESign, Feather, …) или запускается в LiveContainer.

## Ветки

| Ветка | Что внутри |
| --- | --- |
| `custom` | рабочая ветка zGram: приватная сборка + оформление |
| `standard` | база без оформления (от оригинала) |
| `upstream` | необработанный Swiftgram |

Периодически обновляемся с оригиналом: `upstream/custom` → merge в `custom` с сохранением приватных заглушек (проверка `ci/ayugram_history_checks.py:check_private_transport`).

## Лицензия

GPL-2.0, как у Telegram for iOS и Swiftgram. См. [LICENSE](LICENSE).

## Дисклеймер

Проект не связан с Telegram и Swiftgram. Название и логотип Telegram принадлежат их владельцам.
