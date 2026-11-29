# Contributing

Thanks for sharing a pack. Please read the [pack rules](README.md#pack-rules) first: original or licensed
content only, no NSFW, and stay under the size limits.

## Checklist for a new pack

- [ ] `packs/<id>/` uses a lowercase id with dashes, matching `pack.json`
- [ ] Every GIF is yours or licensed for sharing, and the license is in the description
- [ ] `rating` is `everyone` or `teen`
- [ ] `cover.png` is square and at least 320×320
- [ ] `<id>.gifvaultpack` was built with `scripts/make_pack.py` (or exported from GifHub)
- [ ] `python3 scripts/build_index.py` ran and `index.json` is committed
- [ ] The pack imports in GifHub (open the `.gifvaultpack` file on your iPhone)

## Updating a pack

Change the files, bump `version` (for example `1.0` to `1.1`), set `updated` to today, and rebuild the index.

## For moderators

1. Watch every GIF in `source/` and check it against the rules.
2. Check the license claim. When in doubt, ask for proof or decline.
3. Make sure the **Validate packs** check passes.
4. Merge with a squash commit. The app picks up the change within about 15 minutes.
5. To pull a pack, set `"removed": true` in its `pack.json`, rebuild the index, and merge. Note the
   reason in the commit message. Delete the folder later if the takedown is final.

### In-app submissions

Submissions from the app arrive as issues labelled `submission` (plus `new-pack` or `suggestion`). The
upload is held by the GifHub Worker for 30 days and has already passed the format, GIF, and checksum checks.
You need the moderator key (`export GIFHUB_MODERATOR_KEY=...`; ask the maintainer).

1. Download it with the `curl` line in the issue and open it in GifHub, or look at the cover and GIF list
   in the issue. Watch every GIF and check it against the rules.
2. Approve:
   - New pack: `python3 scripts/approve_submission.py <submission-id> --id <pack-id>`. This creates
     `packs/<pack-id>/` with `source/`, `cover.gif`, `pack.json`, and the `.gifvaultpack`, rebuilds
     `index.json`, and deletes the upload. Check `pack.json` (name, description, author, rating, tags),
     re-run `build_index.py` after any edit, then commit and push or open a PR.
   - Suggestion: `python3 scripts/approve_submission.py <submission-id> --into <pack-id>` adds the new GIFs
     (duplicates are skipped) and bumps the pack's version so installs see **Update Available**.
   - Source: if the submitter gave a source (the **Source** section in the issue), it's copied into
     `pack.json` as `sourceTitle`/`sourceLinks`. Open each link and make sure it really is the source.
     Replace it with `--source-title "..." --source-link platform=https://...`, or drop it with
     `--no-source`. A suggestion only fills in a source when the pack doesn't have one yet.
3. Reject: `python3 scripts/approve_submission.py <submission-id> --reject`, then close the issue saying
   which rule applies.
4. Repeat spam or abuse: `curl -X POST -H "X-GifHub-Moderator: $GIFHUB_MODERATOR_KEY"
   https://gifhub-feedback.gifhub.workers.dev/v1/packs/submissions/<submission-id>/block` blocks that
   device and network and deletes the upload.
5. To pause all submissions, the maintainer sets the `packs:paused` key in the Worker's KV
   (see FeedbackWorker/README.md in the app repo).

Be kind in reviews. Decline clearly and say which rule applies.
