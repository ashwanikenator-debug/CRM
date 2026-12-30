# Wishes — drafts, occasions, AI suggestions and private video

Open **CRM navigation → Wishes**, or `/crm_wishes` as a System Manager. **+ New Wishes** opens a local blank composer; only **Save draft** creates a campaign. Unsaved text, audience, occasion edits, AI material and video selections are protected when switching drafts.

## Occasions and audience
New Year / Good Friday / Festival Wishes are seeded once. Use **+ Add occasion**, enter a name and Save occasion. Duplicate names reuse the existing option. **Edit name** changes that registry entry; already-saved campaigns retain their original occasion text. Saving an occasion does not create a campaign.

Category **Select all** picks unique eligible emails throughout that category, even when search hides rows. Clear selection removes choices; changing category clears selection. Preview retains invalid-email, duplicate and native opt-out exclusions. No contacts/leads are created.

## Write with AI
Write with AI → brief + Generate/Improve → review suggestion → **Apply to message**. Nothing overwrites the current message automatically. If it changed after generation, Apply asks before replacing it. Nothing is saved or emailed by generation/apply.

The real adapter calls OpenAI Responses API from the server using a native encrypted Password field, fixed HTTPS endpoint, bounded inputs/output, five requests/minute and `store:false`. No audience list, email addresses selected in the UI or video is added to the request. Provider retention rules still apply; this setting is not a claim of zero provider retention.

**Actual generation is not yet verified/connected: the user has no API key/account setup.** Configure it manually: sign in to [OpenAI Platform](https://platform.openai.com/), arrange API billing, create a key at [API keys](https://platform.openai.com/api-keys), then paste it directly into the masked CRM AI setup field. Keep model editable, tick Enable AI drafting, Save AI settings. Saving makes no provider call. Key never returns to the client or goes into Git. First actual Generate is a separately user-triggered API usage; API billing is separate from ChatGPT subscriptions. No paid API call or account enrollment occurred during implementation.

Default `gpt-6-luna` was verified in [official model documentation](https://developers.openai.com/api/docs/models); protocol follows the [official quickstart](https://developers.openai.com/api/docs/quickstart) and [Responses guidance](https://developers.openai.com/api/docs/guides/migrate-to-responses). Model/account access is only proven after an actual successful generation.

## Your video attachment
Choose an MP4/MOV/WebM. It previews locally and is uploaded privately only when you click Save draft. The UI reports the actual native server maximum (verified deployment:10MiB). The server validates size, extension, MIME and container header. Browser codec compatibility is still required.

Native private File records reference the saved campaign and enforce read/write permissions. Saved attachment metadata reloads with the draft. Remove from draft clears that draft reference on Save; it does not delete unrelated files. Preview can show your attachment, but this is not a promise of inline video playback in email clients. No synthetic video/voice was made; no uploaded file is in this repository.

## Email sending remains disabled
No SMTP/test-email/send/schedule endpoint, Wishes dispatcher or new scheduler is installed. The send control stays disabled. Existing booking automation remains separate and unchanged.

## Rebuild and verification
Install/update the app then run `bench --site YOUR_SITE execute softtrix_calendly.wishes.install` for additive occasion/AI/video metadata. `patch-wishes.py` adds CRM navigation; run `bench build --app crm` if it marks a build needed. Keep runtime `.env`, encryption config, keys, videos and backups private.

Offline checks: `python test-wishes.py`, `python test-wishes-features.py` (test-requirements.txt), `node --test test-wishes-selection.mjs test-wishes-editor.mjs`.
Native checks: `SITE_NAME=YOUR_SITE python tests/native_wishes_checks.py` from a configured Frappe environment, on an authorized fixture/test context. They use fake credentials and a byte-container fixture, mock the provider call, verify native encrypted __Auth/readiness, private File ownership/persistence/remove, Guest denial and rollback all fixtures. Do not treat mock success as actual provider generation or codec playback. No customer mail is sent.

Production native fixture checks and build/JS checks passed. Browser review partially passed at 1280/1536: occasion Add/Edit panels, AI Not connected/masked key/disabled generation, 10MiB video guidance, category Select all/Clear and disabled sending; no horizontal overflow. Unsaved-confirm Cancel made only the dedicated test tab unresponsive, so text-retention/cleanup is inconclusive, not a confirmed application defect. Fresh review tab remained responsive. No saves/uploads/API calls/emails occurred. Native/JS guard checks passed; no full browser PASS claimed.
