# Pahadnama AI Studio

## Local setup

Use the FastAPI server in ../backend with a PostgreSQL database. Set DATABASE_URL, AI_ENCRYPTION_KEY and a private SECRET_KEY in backend/.env. From backend, activate the Python virtual environment, install requirements.txt, run alembic upgrade head, then python run.py. For a restricted runtime login, provide MIGRATION_DATABASE_URL only to the Alembic process using the database owner credentials. The app itself uses DATABASE_URL.

From frontend, run npm ci and npm run dev. Vite forwards /api to http://127.0.0.1:8000. Set BACKEND_URL before starting Vite to override this. Production deployments should serve dist and forward /api/v1 to FastAPI on the same origin.

Registration is closed by default. If explicitly enabled, registration creates a viewer. An existing administrator can assign editor access through the users API. Records are shared by all authenticated users. Use a private deployment and restrict registration before adding confidential content.

## Workflow

1. Save a topic and link research sources under Topic Research.
2. Write a script for a topic and queue a video for that script.
3. Review generated videos in Publishing. See [Daily automation and publishing](../AUTOMATION.md) for eligibility, approval and delivery requirements.
4. Browse scheduled posts on the calendar.

Analytics summarizes stored production records. Search, filtering and display pagination run locally across the API pages for each resource, so very large collections will need server-side search and aggregates.

## Verification

Run npm run build and npm run lint. Run node smoke.mjs to test the sign-in layout with Edge. Set STUDIO_URL to the local Vite address if needed. Set STUDIO_EMAIL and STUDIO_PASSWORD for a test account to exercise navigation and responsive layouts. BROWSER_CHANNEL can select another installed Playwright-compatible Chromium channel. Use a fresh disposable PostgreSQL database with a name beginning with tests for backend pytest runs because fixtures persist users with fixed emails.
## AI providers and research

Apply migration 0003_ai before restarting FastAPI. In production set AI_ENCRYPTION_KEY to a persistent Fernet key from a secret manager. In development supply AI_ENCRYPTION_KEY in backend/.env. Keep the existing key when upgrading. Protect it separately from database exports. Losing it requires re-entering credentials.

Daily automation uses offline scripts and speech. See [Eligibility](../AUTOMATION.md) for external provider limits.

Editors can select a topic mentioning Uttarakhand in the research desk and discover Crossref journal references by subject. Discovery imports metadata only. Read each original publication, verify the author and date, check reuse permissions and enter original notes. A DOI or institutional domain alone does not establish reliability. Unknown dates remain blank. Source edits invalidate verification. Draft approvals check the source snapshot again.

AI Studio keeps results private until topic or script approval adds a shared record. Other formats stay in My drafts. Garhwali and Kumaoni require a human language check. Review all drafts for unsupported claims, safety and original wording. Text filters and normalized title matching cannot guarantee factuality or detect every paraphrase.

## Media and video

Apply migration 0004_production. Apply subsequent migrations through head. Run python run.py. Workers must share PostgreSQL and media storage. Use a private writable MEDIA_ROOT outside the frontend, excluded from source control and cloud sync. The default is backend/uploads. Allow disk space for working video, PCM audio and exports. The bundled FFmpeg comes from imageio-ffmpeg. FFMPEG_PATH can point to an alternate executable with libx264, AAC and libass. Choose a SUBTITLE_FONT with Devanagari support. Nirmala UI is installed on this Windows workstation.

Editors can upload JPG, PNG, MP4, MOV, WAV and MP3 files up to 250 MB. Select the role and record ownership or a license reference. Retain the original grant separately. The application cannot verify location, ownership or music clearances automatically. Do not upload generated scenery as documentary footage.

Set PEXELS_API_KEY and PIXABAY_API_KEY in backend/.env and restart the API for stock search. Results are cached for 24 hours. Import only selected assets for a specific production. Open the source and license links, check releases and credits, and retain the attribution. Do not redistribute unaltered stock as a download collection. All stock visuals are labeled illustrative in the export.

For optional Google Cloud speech, enable Cloud Text-to-Speech on the intended project and provide Application Default Credentials to the backend process. Keep credential files out of this project. Set GOOGLE_TTS_ADC=true and TTS_PROVIDER=google. Set TTS_HI_VOICE and TTS_EN_VOICE to currently available hi-IN and en-IN voice names. Synthesis sends scene text to Google and may incur charges, including on retry. The app does not select or switch voices automatically.

Use the [Cloud TTS usage terms](https://docs.cloud.google.com/text-to-speech/quotas) and the applicable project agreement to check commercial rights for each voice. Only after review, set TTS_COMMERCIAL_VOICES to the exact comma-separated approved voice names and TTS_RIGHTS_REFERENCE to an internal approval record identifier. Leave both empty to require a preview watermark and block scheduling. Rerender after clearance. This is a manual compliance control.

In Video Generator choose Reel or Documentary. Link a script for reference, then add visuals and one short caption per scene. For recorded speech supply one matching clip and its transcript per scene. Set a silent duration or let the measured narration length drive the edit. Timing is scene-level. Transitions are cuts or fades through black. The source clip audio is muted and visuals loop and crop to the selected frame. Add optional two-second title cards, a logo and cleared music. Limits are 60 scenes, 120 seconds per narration clip and 30 minutes overall.

The worker saves status in PostgreSQL. Restarted jobs require explicit retry. Exported MP4, JPEG cover and UTF-8 SRT files are available in the queue. A silent project with no captions produces an empty SRT. Temporary files are scoped to each job and removed on completion, normal failure and cancellation. Inspect residual job folders after an abrupt power loss.
