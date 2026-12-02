# Private support inbox rollout

1. Verify that the production Pages project binds `DB` to `andysdevstudio-community`, and that the configured moderator fingerprint identifies an active community member. Keep the existing moderator key and browser identity.
2. Test with a separate preview D1 database, preview-specific `SITE_ORIGIN`, and synthetic data. Enable `SUPPORT_INTAKE_ENABLED=true` only in that preview for testing. Confirm a real Turnstile submission, moderator listing and status update, email fallback, and mobile layout.
3. Before migration, record the production D1 Time Travel bookmark and export a private SQL backup. Keep the dump outside GitHub and public storage. Validate the export with a restore into an isolated local SQLite database. Apply `community/support-inbox.sql` to the verified production database, then confirm the new table and index.
4. Review the public disclosure and decide how long live reports and backup copies should be kept and who will handle removal requests. The current implementation has no automatic report expiration. Set a retention and deletion process before enabling production intake.
5. Deploy the tested commit with intake disabled. Confirm community health and email fallback. Set `SUPPORT_INTAKE_ENABLED=true` on the production Pages deployment and confirm `/api/community/config` returns `supportReady: true`. Run one clearly labeled synthetic report through intake and the moderator inbox, then close it.
6. For the daily briefing, set a dedicated 64-character lowercase hex random secret as `SUPPORT_SUMMARY_TOKEN` in production Pages and as an Actions secret in the private operations repository. Keep it out of preview configuration. The endpoint returns only totals by status and the number received in the last 24 hours. It grants no access to the moderator inbox.
7. To pause intake, remove or disable `SUPPORT_INTAKE_ENABLED` and redeploy. Existing reports remain available to the authenticated moderator inbox and the aggregate briefing. A code rollback can leave the additive D1 schema in place.

Reports do not ask for contact information. Customers who need a reply can choose email. The public form directs deletion requests to the studio email and asks customers to supply their report reference. Do not forward report text to Discord, GitHub, or the briefing.

## Retention and deletion

Confirm the retention schedule with the studio owner before enabling intake. A starting policy is a monthly review of closed or fixed reports older than 90 days from submission. Review older active reports before deciding whether they are still needed. Agree on when to remove the private migration export and record when the D1 Time Travel window expires.

The studio owner receives removal requests by email. Verify the report reference in the private inbox. For an approved removal, use the matching UUID to select a single row by `id` in the verified production `support_reports` table. Check that it is the intended report, delete that row by the same `id`, and verify the row is gone. Keep an internal record of the action date and outcome without copying the report. A closed status leaves report content stored. Database backups may retain a copy until their retention expires.

## Release evidence and recovery

- Keep preview on a separate D1 database with a test moderator and preview-specific Turnstile configuration. Use the deployed preview origin for both `SITE_ORIGIN` and the Turnstile hostname allowlist. Keep the production summary credential out of preview.
- Record the current production Pages deployment and a fresh D1 recovery bookmark before the migration. Restore the private export into a temporary SQLite database, verify integrity and compare table counts without printing customer data. Keep the backup and bookmark outside GitHub.
- Before enabling intake, verify the original moderator browser can use the signed inbox on production. Confirm `supportInboxReady` is true and `supportReady` is false. The form requires both Turnstile settings and an abuse salt.
- If there is a production problem, disable intake and use the recorded previous Pages deployment as needed. Leave the additive table in place. Use D1 recovery only for verified data damage, after accounting for newer community writes that restoration would rewind.
