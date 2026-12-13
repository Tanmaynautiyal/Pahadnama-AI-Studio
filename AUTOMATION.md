# Daily automation and publishing

## Running a schedule

Follow [local setup](frontend/STUDIO.md), including installation of backend requirements and Alembic upgrade to head (0005_automation). Keep secrets in backend/.env or a secret manager. Use the same persistent Fernet AI_ENCRYPTION_KEY, PostgreSQL database and private media directory across workers. Keep backups of the key separate from database backups. Use a direct database connection and leave FastAPI running.

1. An editor reviews Uttarakhand sources in Topic Research and saves verified original notes in the desired language. Crossref discovery supplies leads only. Check each source, claim classification, location and usage rights.
2. Add licensed or original visuals in Media Library. Choose appropriate files for the category. Automated selection uses existing library assets. Check every scene for location accuracy.
3. In Settings choose categories, local times, Hindi or English, template, duration, daily limit and retries. Enable and save the schedule. Asia/Kolkata is the default. Each language at each time consumes a slot, up to 12 outputs per day. Retries are limited to 0–3 per slot.
4. Review generation history and in-app errors. The worker builds an extractive script from reviewed notes, synthesizes offline eSpeak narration and renders the video. Missing suitable notes or assets can stop generation. Check pronunciation, subtitles, factual accuracy and rights before approving. Leave OFFLINE_VOICE_RIGHTS empty for preview use. A rights reviewer must independently clear commercial use and record the approval reference before a publishable render.
5. In Publishing, preview the final cut, check the destination, caption, cover and scheduled instant, then explicitly approve each delivery. No schedule grants publishing authority. Cancel pending approvals before dispatch if necessary.

APScheduler polls for work. PostgreSQL holds schedules, run snapshots, attempts and deliveries. Separate advisory locks serialize generation, rendering and dispatch across processes. Unique slots and content fingerprints protect against repeated work. Restart catches up due slots for the current local day and resumes persisted unfinished work within its retry budget. Editing the schedule does not reset existing slots. Monitor failed jobs in the app. No email or SMS alerts are sent.

## Eligibility and Meta configuration

[Meta minimum ages](https://about.fb.com/news/2021/07/age-verification/) generally start at 13 and may be higher locally. Consumer eligibility alone does not authorize app administration or publishing. The operator must satisfy [Meta Platform Terms](https://developers.facebook.com/terms/), local eligibility and account authority requirements. Complete applicable business verification, App Review, Advanced Access for external accounts and any Page publishing authorization first.

- [Facebook Reels](https://developers.facebook.com/documentation/video-api/guides/reels-publishing) requires a Page with content creation access. Requested permissions are pages_show_list, pages_read_engagement and pages_manage_posts. This integration targets public Page Reels, with title and description. Facebook selects its cover. Custom Facebook thumbnail uploads are unavailable.
- [Instagram publishing](https://developers.facebook.com/documentation/instagram-platform/content-publishing) uses Facebook Login and a linked professional Business or Creator account. Requested permissions are pages_show_list, pages_read_engagement, instagram_basic and instagram_content_publish. Instagram uses caption text and a [cover frame offset](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media). Subtitles appear inside the render. No separate closed-caption track is uploaded.

Use an HTTPS frontend with same-origin API proxy and SPA routing for /oauth/meta. Register the exact HTTPS callback in Meta and set META_REDIRECT_URI to that URL. Include its origin in the server CORS allowlist. Keep META_APP_ID, META_APP_SECRET and the supported approved META_GRAPH_VERSION (vN.N format) server-side. Keep META_REVIEW_CONFIRMED=false until approvals and configuration have been verified. This flag records operator confirmation only. Protect callback query strings and tokens from proxy logs and analytics.

Connect from Settings. Consent uses expiring single-use state bound to the signed-in user. The backend exchanges the grant for a [long-lived token](https://developers.facebook.com/documentation/facebook-login/guides/access-tokens/get-long-lived), encrypts credentials and checks account permissions again for delivery. Expired or revoked user authorization requires interactive reconnection. There is no silent renewal of expired consent.

Scheduling is local. Keep the server online at delivery time. Approvals over an hour late fail closed. Processing may take several polls. Published status requires a platform ID and confirmed permalink. For a reconcile state, check the destination and stored IDs before taking further action. Never reset the ledger to force another upload. A remote request may have succeeded even when its response was lost.

## Other services

YouTube is export-only. No YouTube OAuth, upload, thumbnails, captions or scheduled delivery are active. [YouTube API terms](https://developers.google.com/youtube/terms/api-services-terms-of-service) require legal capacity to contract. [Consumer age and guardian requirements](https://www.youtube.com/static?template=terms) are separate. [YouTube uploads](https://developers.google.com/youtube/v3/docs/videos/insert) require an authorized channel and OAuth upload permission. Unverified projects subject to the audit requirement are limited to private uploads until approved.

[Gemini API](https://ai.google.dev/gemini-api/terms) and [OpenRouter](https://openrouter.ai/terms) require users to be at least 18. Daily automation does not call either service.

