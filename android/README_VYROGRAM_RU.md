# VYROgram Android APK — сборка

## Основа

Android-клиент собирается из закреплённого upstream Telegram for Android, указанного в `android/upstream.json`. Подготовка исходников выполняется скриптом `android/prepare.py`, который проверяет точный commit, применяет Android-патч, добавляет ресурсы и задаёт отдельный application ID:

`one.vyrogram.android`

Версия сборки находится в `android/VERSION`.

## GitHub Actions

Workflow: `.github/workflows/android.yml` (VYROgram Android).

Он запускается при изменениях Android-части в `main` и в ветке `feature/vyrogram-android-apk`, а также вручную через Actions → VYROgram Android → Run workflow.

Сборка использует:
- JDK 17;
- Android SDK / Build Tools 36;
- Android NDK 27.2.12479018;
- CMake 3.22.1;
- standalone APK с ABI armeabi-v7a и arm64-v8a.

Gradle task:

```bash
./gradlew --no-daemon --stacktrace :TMessagesProj_AppStandalone:assembleAfatStandalone
```

## Обязательные GitHub Secrets

Добавить в Settings → Secrets and variables → Actions:
- `TELEGRAM_API_ID`
- `TELEGRAM_API_HASH`

Это собственные API-данные приложения. Не публикуйте их в исходниках, Issues или сообщениях.

Для постоянной подписи обновлений рекомендуется также настроить:
- `ANDROID_KEYSTORE_BASE64`
- `ANDROID_KEYSTORE_PASSWORD`
- `ANDROID_KEY_ALIAS`

Если keystore не задан, workflow использует тестовый ключ из upstream. Такой APK может устанавливаться, но этот ключ не подходит для безопасной публикации и совместимых обновлений.

## Результат

GitHub Actions загружает APK как артефакт `vyrogram-android` на 30 дней. Имя файла:

`VYROgram-27.8.8-android.apk`

Успешная компиляция сама по себе ещё не означает, что проверены вход в аккаунт, уведомления, звонки и все дополнительные функции. Это нужно проверить на устройстве.

## Что пока требует отдельной работы

- Подмена старой графики launcher/icon pack на утверждённый VYROgram artwork.
- Полная проверка брендинга во всех языковых ресурсах и системных уведомлениях.
- Проверка входа, чатов, медиа, звонков и push-уведомлений на реальном Android-устройстве.
- Реализация и проверка Android-аналогов Material Design 3, расширенного каталога шрифтов, Local Gift и каждого плагина. Наличие Android-патча или плагинного движка не означает, что все эти функции уже реализованы.
