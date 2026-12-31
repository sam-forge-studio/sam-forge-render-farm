# SAM FORGE factory

## Install
1. Upload everything in this zip to the root of your GitHub repo, keeping the folders
   (`.github/workflows/factory.yml` must be at exactly that path).
2. Settings > Actions > General > Workflow permissions: **Read and write**.
3. Actions > SAM FORGE factory > Run workflow, brand `MECHORA`.
   With no LIVE variable it only sends a preview to Telegram.
4. Happy with it? Run brand `ALL` for nine previews.
5. Go live: Settings > Secrets and variables > Actions > **Variables** > `LIVE` = `1`.

To stop everything: delete `LIVE` (previews continue) or disable the workflow.

## How it behaves
- Actions land on spoken words; up to 3 photos per video from Wikimedia Commons (free licences, credited). None for UNFOLDED.
- Good drawings are saved in studios/BRAND/library and reused. Each brand alternates between two series and gets a cover.
- Three runs a day; each fills up to 2 empty slots per brand in the next 40 hours, so a failed run is retried.
- Gates: source-only script, separate fact check, length, audio, visual critic. Three attempts, then a Telegram alert.
- UNFOLDED is held for your OK: run the workflow with brand `UNFOLDED` and `approve` = the tag from Telegram.
- Videos are 2160x3840, rendered in up to nine parallel jobs.
- Each topic gets its own layered illustrations (engine/illus.py). Releases in a public repo are visible before their posting time.
- Posting times are in `engine/brands.json` (UTC).

## v6
- Emblem, badge number, channel light and ambience, loop join, key-word captions, matching covers.
- state/history_BRAND.csv (one per channel) logs day, date and year of every live video. Previews are not numbered into it.

## v5 additions
- engine/premium.py: hook styles, one signature move per brand, three kinds of cut.
- studios/BRAND/core: one hand-built drawing per brand, reused by the director.
- Retention: add rows to state/retention.csv (brand,title,drop_second) from YouTube Studio. Use the exact video title, quoted if it has commas.
  Only videos made with v5 can be matched.

## v9
- Drawings without a complete <svg> wrapper are repaired (the MECHORA error).
- Only broken or weak scenes are redrawn; script and voice are kept on the first retry.
- One still per drawn scene is checked before rendering (engine/review.py).
- Story shape, pacing, camera moves and cut order vary between episodes.

## v10
- av<19 pin; start-up self-test; no retries on code errors.
- Approval saves each channel, so a retry skips the ones already scheduled.
- Previews are kept 7 days on the run page. Labels are no longer cut mid-word.
- One review frame per scene; black and frozen video is rejected.
- Upload factory.yml to .github/workflows yourself.
