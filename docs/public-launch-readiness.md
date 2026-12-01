# StreamFolio public launch prompt and readiness record

## Copy-ready execution prompt

Act as the StreamFolio release engineer. Recover the current GitHub revision, Render deployment, database migration state, provider-transfer evidence, and domain ownership and DNS state before changing anything. Start from the invite-only Render beta and its deployed branch. Verify the facts in this record against current evidence.

Work through reversible, authorized fixes and tests without waiting on routine choices. Preserve existing user records. Keep real provider credentials, verification codes, reset links, and watch histories out of commits, logs, and reports. Keep the Netflix draft unsent. Avoid copy/paste and file upload for connected viewing history. Do not initiate a registrar transfer, change live DNS, enable public signup, send external messages, or buy services before the owner authorizes that action.

Execute the following acceptance checks:

1. Use disposable accounts to verify signup, returning sign-in without a provider prompt, password reset through a real test mailbox, private records across two accounts, deletion, watch history, subscriptions, and release-calendar failure handling. Record the date, deployed SHA, and test outcome. Verify release mode on an isolated test deployment, including email verification and protection against automated signup and repeated login/reset attempts.
2. Before advertising connected viewing history, prove at least one intended U.S. provider sends a dated viewing event for the selected profile after provider sign-in and consent. Verify a user-initiated reimport deduplicates events and that an unavailable or expired connection preserves existing data. Track each provider independently, with verified fields, limits, and evidence. Keep provider links labeled as links until a transfer is proven.
3. Verify recovery using a configured sender and verify the restore procedure against a disposable database copy. Confirm a usable support address and the live privacy and deletion paths for the release.
4. Confirm registrar and DNS control. Inventory current records and preserve mail and verification records. Prepare the candidate application hostnames, correct Django's host handling, and check registration and TLS before a public cutover. Verify apex and www, canonical redirect, form POSTs, cookies, reset links, and preview-host accessibility. Record rollback values. Treat registrar transfer as an independent decision.
5. Say whether the build is ready for an invite-only beta, public self-serve use, and custom-domain activation. Mark any untested gate explicitly. Notify the owner only after the selected public release gates have evidence. A calendar/manual-tracking-only release is a different scope and requires the owner's decision.

## Audit at the start of this release pass

| Gate | Current finding | Next verifiable change |
| --- | --- | --- |
| Hosted beta | Render reports revision `4eb5d31` live. The app is configured for an invite-only beta. Read-only database checks confirmed the user, watch history and subscription tables and core migration `0006`. | Rerun the end-to-end hosted checks after changes. Earlier beta tests are useful baseline evidence. |
| Provider history | The sign-in page opens provider sites and explicitly says viewing history stays with the provider. Prior Netflix test verified the correct profile in Netflix, with zero delivered records. | A verified U.S. handoff plus signed-in import and retry tests. The provider matrix is in [streaming-login-catalog.md](streaming-login-catalog.md). |
| Account recovery | The last hosted check returned unavailable. The code supports Resend or SMTP and enables recovery only when a sender is configured. No current working sender credentials or end-to-end email delivery were verified in this pass. | Configure the authorized sender and prove a reset reaches a test mailbox and can be completed. |
| Public signup | The repo has an invite-only switch and accepts open registration when that switch is disabled. This pass did not verify email ownership or rate limits for an open launch. | Test open mode in isolation, including email verification and abuse controls, while the live beta stays invite-only. |
| Custom domain | Render's current start command exports `ALLOWED_HOSTS="$RENDER_EXTERNAL_HOSTNAME"`. That replaces any list set only through the existing Render `ALLOWED_HOSTS` environment variable. Current registrar control, DNS records and TLS were not verified. | This branch adds a separate, explicit `STREAMFOLIO_CUSTOM_HOSTS` allowlist so the existing start command retains the Render hostname. Set it to `streamfolio.site,www.streamfolio.site` only in the approved candidate configuration. Test all three hostnames before cutover. Keep DNS at the current provider if it is usable. [Render custom domains](https://render.com/docs/custom-domains) |
| Availability | The beta is on Render Free. Public availability and cold-start tolerance have not been signed off. | Test cold start and recovery. Confirm any paid plan with the owner before incurring cost. |

The workspace was unavailable during this audit, so no new local test run or live browser session was performed. Evidence comes from the deployed revision, current Render configuration, read-only database checks, and prior recorded tests. The staged allowlist change was checked by reading the committed code. Runtime verification and deployment are pending. No live code or domain settings were changed by this audit.
