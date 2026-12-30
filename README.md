# CRM
Private, sanitized source backup for the customized Frappe CRM and internal mobile test client.

- `crm/integration`: Calendly verification, exact Q&A presentation, lead segments/arrival, action dashboard, scoped email history/threading, member controls, call links, booking email sequence and draft-only Wishes.
- `crm/patch-*.py` and `crm/integration/ui`: guarded upstream UI patches and shared components.
- `deployment`: example compose/nginx/image-stage templates. Configure privately; these are not live credentials or a migration archive.
- `mobile`: bundled Vue/Capacitor Android/iOS project source. No APK, SDK or customer cache is uploaded.

Upstream pins: Frappe `v15.132.0`, CRM `v15.1.3`, frappe_docker `fb59606e4559f37d12cea0e140e149550b2f7d5e`. Compose pins the local bench image digest. The deployment image-stage must be appended to the upstream custom Containerfile with its resources and this CRM source copied as `softtrix/`. Apply the guarded patches before `bench build --app crm`; never expose the development bench as production.

## Configuration and safety
Create local `.env` from `.env.example`; use strong unique values. Set actual domain/sender/site settings through the framework and configure the approved private signature. All example hosts and migration-scope IDs must be reviewed before use. Do not run source fixture/check helpers against customer databases. This repository is not a turn-key clone of production state: encrypted site configuration, database, attachments and backups must be migrated separately through authorized secure operations.

Wishes supports drafts, audience selection and previews only. It has no sending or scheduling endpoint/worker. Existing booking automation remains a separate opt-in channel. Do not unmute or drain the native email queue as a deployment shortcut.

## Mobile test client
`cd mobile`, `npm ci`, `npm test`, `npm run build`, `npx cap sync`. Android debug: configure Android SDK/JDK 21 and run `android/gradlew.bat assembleDebug` (Windows). iOS requires macOS/Xcode and signing; no IPA is promised. Configure the fixed HTTPS CRM origin in source before building. Web mode is labeled demo-only. Native physical-device authentication remains to be validated; full CRUD, conversion, private uploads and complete admin editors remain parity work. Existing test APK is intentionally excluded.

See `NOTICE.md` for licensing and `SOURCE-MANIFEST.json` for the allowlisted snapshot manifest. No customer records or private staff signature captures are part of this backup.

## Clean history
This public source history was sanitized before publication. Use a fresh clone for future contributions. Do not merge or push branches from older private working copies: they may reintroduce private data. Preserve customer data and runtime credentials outside Git.
