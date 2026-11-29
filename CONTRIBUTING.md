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

Be kind in reviews. Decline clearly and say which rule applies.
