# GifHub Packs

The community pack catalog for [GifHub](https://github.com/cjgrover/gifhub-feedback). Every pack listed in
[`index.json`](index.json) shows up in the app under **+ › Browse Packs**, where anyone can install it for free.

Only packs merged into `main` by a maintainer appear in the app. Opening a pull request or a submission
issue doesn't publish anything until it has been reviewed.

## What's in this repo

```
index.json                    The catalog the app reads (generated, don't edit by hand)
packs/<id>/pack.json          Name, description, author, tags, rating, version, date, optional source
packs/<id>/items.json         Per-GIF manifest (generated, don't edit by hand)
packs/<id>/source/            The GIFs in the pack, also used as the in-app preview strip
packs/<id>/cover.png          Square cover, 320×320 or larger (cover.gif or cover.jpg also work)
packs/<id>/<id>.gifvaultpack  Optional zip for older GifHub builds (TestFlight 22 and earlier)
scripts/make_pack.py          Builds a .gifvaultpack from a folder of GIFs
scripts/build_index.py        Checks every pack and rebuilds index.json and items.json
scripts/source_rules.py       The rules for a pack's optional source credit
scripts/approve_submission.py Turns an in-app submission into a pack (moderators)
```

The app reads `https://raw.githubusercontent.com/cjgrover/gifhub-packs/main/index.json`, caches it, and works
offline from the cached copy. Current GifHub builds then fetch each pack's `items.json` and download only the
GIFs that aren't already in the vault. Older builds install the optional `.gifvaultpack` zip when one is listed.

## Pack rules

Every pack must follow all of these. Packs that don't are declined or removed.

1. **Original or licensed content only.** You made it, or you have the right to share it and say so
   (for example CC0 or CC BY, with credit in the description). No clips from films, TV, sports broadcasts,
   games, or other people's GIFs unless you own the rights.
2. **No NSFW content.** No nudity, sexual content, graphic violence, or gore. Ratings are `everyone` or
   `teen` (mild language or cartoon violence). Anything stronger isn't accepted.
3. **No hate or harassment.** Nothing targeting people for who they are, and no real private individuals
   without their consent.
4. **No personal data, links, or ads** inside GIFs or descriptions.
5. **Size limits:** up to 200 GIFs and 20 MB per GIF. A `.gifvaultpack` zip, if you include one, must stay
   under 50 MB so older app builds can still install it. New or large packs can omit the zip entirely.
   Smaller is better; most packs should be well under 5 MB.
6. **One theme per pack**, a clear name, and an honest description.

## Submitting a pack

The easiest way is right in the app. You can also use a pull request or, if you'd rather not use git, an issue form.

### In the app

In GifHub, open **Browse Packs** and tap the share button (or **Suggest GIFs for This Pack** on a pack's page).
Pick GIFs from your library, give them a name, description, and tags, confirm you have the right to share them
under CC0, and tap **Submit**. It works on the free plan. Up to 100 GIFs and 50 MB per submission, 3 a day and
10 a month. Each submission opens an issue here labelled `submission`, and a moderator turns approved ones into
a pack. Uploads are deleted after 30 days whether or not they're approved.

### Pull request

1. Fork this repo and create `packs/<id>/` where `<id>` is lowercase letters, numbers, and dashes
   (for example `cat-reactions`).
2. Put your GIFs in `packs/<id>/source/`. File names become tags, so `happy-cat.gif` is tagged *happy* and *cat*.
3. Add `packs/<id>/cover.png` and `packs/<id>/pack.json` (copy one from `packs/basic-reactions`).
   To credit where the GIFs come from, add the optional source fields (see [Source credit](#source-credit)).
4. A `.gifvaultpack` zip is optional. Include one if you want older GifHub builds to be able to install the pack:
   ```
   python3 scripts/make_pack.py packs/<id>/source packs/<id>/<id>.gifvaultpack --tags cats --collection "Cat Reactions"
   ```
   You can also export a pack from GifHub (Pro) and drop the `.gifvaultpack` in instead.
5. Run `python3 scripts/build_index.py`, then commit everything, including the updated `index.json` and
   `packs/<id>/items.json`.
6. Open a pull request and fill in the checklist. The **Validate packs** check must pass.

### Source credit

`pack.json` can say where the GIFs come from. Both fields are optional:

```json
"sourceTitle": "Show, movie, or creator name",
"sourceLinks": [
  { "platform": "youtube", "url": "https://www.youtube.com/@channel" },
  { "platform": "website", "url": "https://example.com/" }
]
```

- `sourceTitle`: up to 80 characters.
- `sourceLinks`: up to 5. `platform` is one of `youtube`, `instagram`, `facebook`, `tiktok`, `x`, or
  `website`. Every `url` must start with `https://`, have no login or port, and be on that platform's
  site (`youtube.com`/`youtu.be`, `instagram.com`, `facebook.com`/`fb.com`/`fb.watch`, `tiktok.com`,
  `x.com`/`twitter.com`); `website` links can be anywhere. Up to 300 characters each.

`build_index.py` checks these and copies them into `index.json`, and the app shows them as a **Source**
row on the pack page. A credit line doesn't replace rule 1: you still need the right to share the GIFs.

### Issue form

Open a [pack submission](../../issues/new?template=submit-pack.yml), attach your GIFs as a zip, and fill
in the form. A maintainer builds the pack and opens the pull request for you.

### Review

Volunteer moderators check every submission against the rules above, watch every GIF, and make sure the
pack imports cleanly. Approved packs are merged and appear in the app within about 15 minutes. Updates go
through the same review; bump `version` in `pack.json` so people who installed the pack see
**Update Available**.

## Reporting a pack

In GifHub, open the pack and tap **Report**. You can also
[open a report](../../issues/new?template=report-pack.yml) here. Reports are checked quickly, and a pack
can be pulled from every copy of the app right away.

## Copyright and takedowns (DMCA)

We respect copyright. If you believe a pack infringes your copyright, send a notice to
**carson.optout+gifhub@mail.grokbot.com** with the subject "DMCA notice" and include:

- your name and contact details;
- the pack (its name or id) and which GIFs in it;
- the original work you own, or a link to it;
- a statement that you have a good-faith belief the use isn't authorised by you, your agent, or the law;
- a statement, under penalty of perjury, that the notice is accurate and that you are the owner or
  authorised to act for the owner;
- your physical or electronic signature.

When we receive a valid notice we remove the pack (or the affected GIFs) from the catalog, usually within
two business days. Removing it from the catalog stops anyone from installing it in GifHub; copies people
already installed stay on their devices because GifHub has no access to them. The submitter is told and
can send a counter-notice to the same address. Repeat infringers are banned from submitting.

You can also use the [report form](../../issues/new?template=report-pack.yml) for a quick heads-up, but
please send the full notice by email so it has everything the law requires.

### How removal works

A maintainer sets `"removed": true` in the pack's `pack.json` (or deletes the folder) and rebuilds
`index.json`. GifHub re-reads the index and refuses to install any pack that is marked removed or missing.

## License

The sample packs (`basic-reactions`, `simple-shapes`) were drawn from scratch with code in
`samples-src/` and are released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
Every other pack is licensed by its author as stated in its description. The scripts are MIT licensed.
