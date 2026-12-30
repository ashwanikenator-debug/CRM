# Wishes — draft-only

Open **CRM navigation → Wishes**, or `/crm_wishes` while signed in as a System Manager.

1. Create a campaign name and occasion.
2. Write subject/message; optionally insert `{{first_name}}` and the configured existing signature.
3. Select individual leads, filtered by category/name. Nothing is automatically selected.
4. Save draft, then Preview & check audience. Preview excludes missing/invalid emails, duplicate addresses and native opt-outs; original lead records remain unchanged.

**Sending and scheduling are not enabled.** The send button remains disabled. There is no Wishes SMTP, queue, send or schedule endpoint/worker. No real or test email was sent during implementation. This is a draft workspace, not a launched email-marketing delivery system. Sending, suppression policy and dedicated dispatch require separately authorized work.

Safety: System Manager only, POST+CSRF writes, native lead read permissions, escaped message content, sandboxed preview with remote images blocked, no-store responses. Draft save/preview and Guest denial were checked against production with transaction rollback. No campaign/test record was retained. Existing booking automation settings/templates/jobs were not edited.

Rebuild: install app; execute `softtrix_calendly.wishes.install`, run `patch-wishes.py`, then `bench build --app crm`. The patch is guarded and only marks a build necessary when nav/page content changes. Production uses the incremental `deployment/wishes-release/Dockerfile`; preserve the previous image and database backup for rollback. Browser visual review passed: Jewellery all4, partial3/mixed, Clear0, search preserves category-wide4, category change clears0. No saves or sends.

## Category selection
Select all picks unique eligible emails across the current category, regardless of the search field. Clear selection removes all choices. Changing category clears selection. Partial selection is indicated by the native checkbox. Sending remains disabled. Synthetic offline tests cover category scope, duplicates, unavailable addresses, clear/partial and disabled sending.

