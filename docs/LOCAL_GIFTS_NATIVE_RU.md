# Native Telegram gifts and local gifts

This feature is applied after `patches/voidgram-port.patch` by `ci/prepare.py`.

## Profile entry

A native **🎁 Send a gift** action is added to a regular user's profile. It opens the Telegram gift catalog available from `cachedStarGifts()`.

## Two separate actions

- **Pay with Telegram Stars** opens Telegram's native `GiftStoreScreen`. Any actual purchase is handled by Telegram's normal payment flow.
- **Pay Local** stores a `VYROLocalGiftRecord` in this installation's `UserDefaults`. It does not create a Telegram payment, message, notification, or server-side gift. The other person cannot see it.

The local status is explicitly shown as **«Оплачено локально»**; this is a local label, not a real payment receipt.

## Important limitations

- The catalog contains the generic gifts present in Telegram's cached catalog at the time it is opened. A full refresh path and catalog completeness have not yet been verified.
- Local records are stored, but a full animated local-gift gallery in the profile has not yet been implemented.
- The new Swift source file's inclusion in the TelegramCore build target still needs to be verified by the native Xcode/Bazel build.
- The patch has not yet passed Swift compilation or device testing. Do not treat this as a tested IPA.
