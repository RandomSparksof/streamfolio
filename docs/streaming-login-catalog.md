# Streaming account connection catalog

## November 30, 2026 test

Netflix browser sign-in reached an email verification challenge. After the user completed it, Netflix opened Watch History and Ratings. The user confirmed the intended profile, and the history screen explicitly identified that profile and showed Watched, Rated, Show More and Download All. This verifies the Netflix user interface. StreamFolio did not receive any account data. Other providers below were reviewed using documentation and require their own live account tests.

## U.S. provider coverage

| Service | Account and profile checks | Data surfaced to the viewer | Direct transfer into StreamFolio |
| --- | --- | --- | --- |
| Netflix | Netflix sign-in, possible email challenge, verify the selected profile explicitly | Profile Watch History and Ratings, with pagination and a documented CSV export. [Viewing Activity](https://help.netflix.com/en/node/101917) | No direct transfer verified. Netflix restricts automated service access and extraction without authorization. [Terms](https://help.netflix.com/legal/termsofuse) |
| Prime Video | Amazon account, then verify the intended Prime Video profile | Watch History is available in Prime Video settings. [Prime Video support](https://www.amazonforum.com/s/question/0D5at00000d0R09CAE/where-and-how-to-view-watch-history) | Public Login with Amazon scopes document identity and postal data. No Prime Video viewing-history scope verified. [Scopes](https://developer.amazon.com/docs/login-with-amazon/customer-profile.html) |
| Disney+ | MyDisney sign-in, then the intended Disney+ profile | Continue Watching and Watchlist. Eligible Hulu profile linking can bring over Hulu activity inside Disney+. [Profile linking](https://help.disneyplus.com/article/disneyplus-en-us-link-hulu-profile) | No StreamFolio handoff verified. |
| Hulu | Hulu sign-in, then the intended Hulu profile | Continue Watching and My Stuff. Certain bundles and profiles have different Disney+ linking eligibility. [Hulu Home](https://help.hulu.com/article/hulu-home-on-hulu) · [Eligibility](https://help.hulu.com/article/hulu-link-hulu-profile) | No StreamFolio handoff verified. |
| HBO Max | Verify provider sign-in method, intended profile and any profile PIN | My List and Continue Watching are profile-specific. [My Stuff](https://help.hbomax.com/tt/Answer/Detail/000002505) · [Profiles](https://help.hbomax.com/US-en/Answer/Detail/000002539) | No direct transfer verified. |
| Apple TV | Apple Account and the intended viewer profile | Continue Watching can include other channels in the Apple TV app, so preserve the actual source when known. [Apple TV app](https://support.apple.com/guide/tvapp/find-things-to-watch-atvbb35c9fc3/web) | No direct viewing-history transfer verified. |
| Peacock | Verify the Peacock profile and any profile restrictions | Profile controls and a My Stuff watchlist are documented. A dated history screen remains unverified. [Profile restrictions](https://www.peacocktv.com/help/article/does-peacock-have-parental-controls) · [Watchlist](https://www.peacocktv.com/help/article/can-i-create-a-watchlist) | No direct transfer verified. |
| Paramount+ | Verify sign-in, profile selection, and any PIN using a test account | Dated history, completeness, and progress fields remain unverified. [Support](https://support.paramountplus.com/) | No direct transfer verified. |
| YouTube | Google account and consent to export YouTube activity, with an eligible account and a verified OAuth application | YouTube activity is available through Google's Data Portability API. Confirm which export events represent viewing before importing. [Scopes](https://developers.google.com/data-portability/user-guide/scopes) · [Authorization and export](https://developers.google.com/data-portability/user-guide/introduction) | Documented outside the U.S. Google lists eligible locations in Europe, the U.K., and Switzerland. Do not offer this connection to U.S. beta users. [Country eligibility](https://support.google.com/accounts/answer/14452558) |

## Minimum data for a connected service

| Data | Minimum fields and handling |
| --- | --- |
| Viewing history | Provider and profile identifiers, stable play or content identifier if supplied, title, movie or episode, season and episode numbers if supplied, watched timestamp or date, and its precision. Preserve repeated views if the provider distinguishes them. |
| Watchlist | Provider item ID, title and item type. Preserve saved date if supplied. A saved title is not a play. |
| Continue Watching | Title or episode, playback position or percentage, and last activity when supplied. Remaining or resumed items are not completed history. |
| Ratings | Rating or reaction, its scale, and the title ID when supplied. Keep separate from the user's StreamFolio notes and ratings. |
| Subscription details | Plan or tier, billed amount, currency, cadence, and next renewal when a verified source supplies them. Treat billing as a separate capability. Continue to use user-entered billing details when no connection provides billing. |
| Connection state | User and selected provider profile, last successful transfer, date coverage, missing fields, and outcome. Distinguish empty history from partial history and a failed transfer. Provide disconnect and data deletion. |

Calendar listings use a separate release-schedule source. An episode release date is not a watch timestamp. An account connection must be tested with at least one dated viewing event before it is shown as supported. Distinguish a provider's documented account screen from an authorized data handoff, and record which fields and date ranges were actually verified for each integration.

## Connection and import acceptance criteria

- Launch the provider's documented sign-in or consent page from StreamFolio. The provider handles the password and verification challenges. The user triggers the import and any later refresh.
- Verify the intended profile before accepting data. A display-name mismatch requires the user's confirmation. Keep account and profile IDs separate. For shared accounts, verify that switching profiles changes the source scope.
- Confirm each step using evidence from a supported handoff: sign-in completed, consent granted, correct profile selected, transfer started, and transfer completed. A browser page, closed popup, or sign-in success alone does not prove a transfer occurred.
- Show separate outcomes for user cancellation, sign-in failure, profile required, consent denied, expired authorization, pending transfer, partial results, an empty history, and a service that has no available connection. Keep existing records when any of these occurs.
- Import only fields the source supplies. Keep dated plays, watchlists, and resume progress distinct. Preserve service, profile, and time zone when supplied. Never infer a watch date or a completed view from a Continue Watching tile.
- Deduplicate repeated imports by stable source ID when available. Validate title, episode and date mapping, shared accounts, cancellation, expired consent, empty and partial history, pagination, and retry behavior with independent test accounts before enabling a provider.

- Returning users reach StreamFolio without another provider prompt. Preserve previously imported records when a provider session expires. Ask for provider sign-in again only if the user requests an import or refresh and that provider requires it.
