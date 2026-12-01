# Private support inbox deployment

This additive feature uses the existing community DB binding, SITE_ORIGIN, ABUSE_SALT, Turnstile site key/secret, and moderator fingerprint. No new service or secret is required if those existing bindings are functional.

1. Review and test the pull request and its build checks.
2. Back up the existing Cloudflare D1 community database. Run community/support-inbox.sql against that exact database in the Cloudflare D1 console. Do not replace or reset the database.
3. Deploy the reviewed branch to the production Pages site.
4. Confirm /api/community/config returns supportReady=true.
5. Submit a synthetic report via the website, passing Turnstile. Record the receipt ID.
6. Open The Rookery with the existing moderator identity and find the Private customer support inbox. Confirm the synthetic report and change its status to closed.
7. Verify a signed non-moderator identity cannot read or update reports, anonymous GET/POST cannot retrieve reports, invalid/replayed Turnstile tokens fail, and public boards do not expose report content.
8. Check mobile layout and email fallback.

Reports contain no requested contact information, so replies to anonymous submitters are not supported yet. Reports remain private; no Discord forwarding or analytics integration is enabled. Establish a retention/deletion policy and update privacy disclosures before enabling public intake. The migration is additive; the existing email fallback is retained when supportReady is false. Do not delete the database or its existing tables during rollback.
