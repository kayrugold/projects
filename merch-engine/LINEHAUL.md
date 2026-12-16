# Linehaul batch generation

The scheduled workflow now targets 25 public Linehaul and 25 private PFG drafts independently at 5:13 AM Pacific. Manual **drafts-and-sync** and **pfg-drafts** still target their respective audience; **balanced-drafts** targets both. A shortfall is marked incomplete, even if some drafts were saved. Its default mix is 8 native, 12 hybrid and 5 premium compositions. Set the optional `LINEHAUL_MODE_WEIGHTS` repository variable to a JSON object with `native`, `hybrid` and `premium` weights to change the proportions. Artwork availability, season, variant contrast and print areas can change the actual mix. The batch report lists every skipped slot.

The batch uses Pacific dates and the website holiday calendar. A workflow rerun uses the same batch ID and Printify draft tags. A fresh manual dispatch gets its own batch ID. The generator uses Printify’s existing product records for design history, including hash and style tags on v2 drafts and title checks against older public products. Keep those tags for cross-run deduplication. Premium artwork can be drafted once, and an illustration can reappear in a substantially different composition after seven days. Titles and artwork submitted by this workflow enter the owner’s Royal Council review queue.

## Holidays and new phrases

The calendar rolls forward each year. The generator checks the Pacific date against the lead-up and end dates in `season.py`. It can target an active major holiday and an active minor holiday in the same batch, alongside weather-season and everyday designs. Christmas stops taking slots after December 25. If New Year is already in its lead-up window, it can share the run before that date. Review the `requested.theme` and `actual.theme` counts in the report to see the target mix and what fit. Previous drafts, available artwork, and product sizes may affect the final mix.

To add lettering, open [linehaul_phrases.json](linehaul_phrases.json) in GitHub and edit the appropriate theme. Add a pair with a topic and the exact words. Use spaces around `/` for a line break and keep each line especially short for hats and pockets. Everyday includes both evergreen brand phrases and casual sayings. For example:

```json
{
  "everyday": [
    ["humor", "FIRST COFFEE / THEN DISPATCH"],
    ["workwear", "YARD CREW"]
  ],
  "new-year": [
    ["night", "FIRST MILE / OF THE YEAR"]
  ]
}
```

Add entries to the existing file so the other themes stay available. A text-only entry needs no artwork manifest update. For a phrase that should pair with an illustration, give both the same theme and topic. The generator still varies compatible fonts, palettes, and layouts by batch seed. Product size, resolution, and placement rules decide where the finished composition sits on the garment.

### PFG batches

Select `pfg-drafts` in **Daily merch drafts and catalog** to target 25 distinct crew drafts (7 work tees, 6 hoodies, 6 caps and 6 stickers) using the configured PFG logo. Categories with exhausted compatible phrases are logged and skipped. Existing four-slot runs retain their original resume behavior. PFG drafts enter the same Council queue with PFG audience tags. Add your own crew phrases to the `pfg` list in [linehaul_phrases.json](linehaul_phrases.json). Rerunning the same workflow resumes its existing draft slots. The scheduled balanced operation runs both audiences independently.

If a failed PFG run already created some drafts and the workflow needs a code fix, dispatch `pfg-drafts` with the failed run's numeric ID in `resume_pfg_run`. The runner uses the original date and skips the slots already recorded in Printify.

## Review locally

```sh
python -m pip install -r merch-engine/requirements.txt
python -m unittest discover -s merch-engine -p 'test_linehaul*.py' -v
python merch-engine/linehaul_run.py --artwork /path/to/unpacked-library --date 2026-12-10 --out output/linehaul-review
```

Add `--live-catalog` with existing Printify credentials to check real variants, artwork sizing and history. Both review commands produce transparent PNGs, garment-color proofs, a contact sheet and JSON reports. The local runner performs no merchandise writes. Full production submission runs through `daily.py` and retains the GitHub Actions concurrency group and retrying catalog sync.

To launch an owner-approved assortment via `drafts-and-sync`, set the workflow's `reviewed_batch` input to the preview report's date, batch and review fingerprint, separated by slashes. The runner compares the planned products against the reviewed set before it submits any drafts.

## Artwork storage

Keep the private library archive outside the website checkout. The ZIP contains `linehaul_outfitters_artwork_manifest.json`, `masters/` with manifest filenames, and optional `artwork-review.json` and `print-ready/`. New IDs and suitable product metadata can be added without editing Python. Review lettering and backgrounds before adding art. Keep unaltered source PNGs in `masters/`. An explicitly reviewed derivative can be enabled through `use_print_ready`. The same resolution is required. Set `brand_credit` for an artwork ID in the review file to add a small Linehaul Outfitters credit in its hybrid compositions.

### Add artwork or a symbol

1. Unpack the current private ZIP to a working folder. Put the transparent, production-resolution PNG in `masters/`. Use an unused numeric ID and a lowercase filename such as `101_night_reefer.png`.
2. Copy an entry inside the manifest's `assets` list. Update the ID, filename, theme, subject, recommended products, and suitable garment colors. Increment `total_assets` by one.
3. For a text-free illustration or symbol that can be paired with phrases, use the asset type `Reusable Artwork-Only`, set `has_permanent_lettering` to `false`, and set `lettering_text` to `null`. For a completed design, set `has_permanent_lettering` to `true` and transcribe its existing lettering exactly. The generator treats the lettering as part of the artwork.
4. Use a theme such as `Everyday Trucking`, `Winter Trucking`, `Christmas Trucking`, or a holiday slug such as `new-year`. The generator derives subject topics such as `reefer`, `diesel`, `workwear`, and `night`. To set a topic explicitly, add an entry like `"101": {"topics": ["reefer", "night"]}` inside `artwork-review.json`.
5. Run the local review command above against the unpacked folder. Open `index.html` and check the contact sheet and `report.json`. New art enters the eligible pool, so a preview may select other items according to theme, fit, and product history.
6. ZIP the contents so the manifest and `masters/` are at the archive root. Upload a new private object in the existing R2 bucket. Point `LINEHAUL_ARTWORK_R2_OBJECT` at the new object and set `LINEHAUL_ARTWORK_ARCHIVE_SHA256` to its exact SHA-256. On Windows, run `Get-FileHash .\linehaul-artwork-next.zip -Algorithm SHA256` to get the value. Keep the previous object and hash available until the new batch verifies.

For private R2 Standard storage, set repository variables `LINEHAUL_ARTWORK_R2_ACCOUNT`, `LINEHAUL_ARTWORK_R2_OBJECT` (bucket and archive key), and `LINEHAUL_ARTWORK_ARCHIVE_SHA256`. Provide bucket-scoped read-only credentials in `LINEHAUL_R2_ACCESS_KEY_ID` and `LINEHAUL_R2_SECRET_ACCESS_KEY`. The runner retrieves the pinned archive with AWS CLI. Standard storage fits the initial library of about 240 MB. [Cloudflare R2 pricing](https://developers.cloudflare.com/r2/pricing/)

An authenticated HTTPS download also works using `LINEHAUL_ARTWORK_ARCHIVE_URL`, optional bearer token `LINEHAUL_ARTWORK_ARCHIVE_TOKEN`, and the same SHA-256 variable. Local workflows can set `LINEHAUL_ARTWORK_DIR` to an unpacked library. GitHub Actions stops the v2 batch before draft creation if it cannot load the pinned archive.

## Product placement

Catalog preflight checks the requested blueprint and provider, actual variant print areas, decoration method and garment contrast. Pocket tee artwork goes on a supported right-chest or back placement, and headwear requires a front embroidery position. Production scale uses both placeholder dimensions and the available source pixels. Exact sizes and positions are recorded for every enabled variant. [Printify API reference](https://developers.printify.com/)
### Garment fit for apparel proofs

Review the contact sheet at listing size. The illustrations show an estimated garment silhouette with the selected print area's position and scale. Check Printify's generated garment mockup before publishing. The artwork thumbnail alone cannot show placement.

Full-size apparel must cover at least 58% of the chosen print area's width with visible ink. Full-size raster art must keep at least 200 effective source DPI on the provider's 300-DPI coordinate grid. A design that misses either requirement stays out of the batch. Opaque color panels are rejected on apparel and native badges use open outlines. Stickers can use a solid badge.

Pocket tees use a named pocket or compact chest area. The generator favors actual pocket placement and uses short, bold lettering. The inspected pocket tee's pocket area is 900 × 900 pixels. Larger illustrations belong on full-size areas. Text-free art follows the same coverage, contrast, and panel checks.

[Printify placement guide](https://printify.com/blog/t-shirt-design-placement-guide/) · [Print area and sizing guide](https://help.printify.com/hc/en-us/articles/4483601892497-What-dimensions-should-my-design-be) · [Print file and resolution guide](https://help.printify.com/hc/en-us/articles/4483617936657-What-type-of-print-files-does-Printify-require)


## Owner drop-folder artwork inbox (optional)

After the inbox PR is merged, initialize a Windows folder from your local projects checkout:

```powershell
python -m pip install -r merch-engine/requirements.txt
python merch-engine/pack_inbox.py "C:\Merch Inbox" --init
```

Each of `linehaul` and `pfg` has `casual`, `evergreen`, and `holiday/<event-slug>` folders. Save transparent 4K PNGs (no solid background) directly beside `phrases.txt`; each phrase is one line, with optional / for line breaks. Use separate PFG artwork and phrases, including approved branding in the PFG art where desired. The inbox does not automatically add a PFG logo to the supplied image. Holiday folders must match the website calendar (Christmas uses christmas). When no holiday is active, its allocation rolls into evergreen.

Pack locally without network:

```powershell
python merch-engine/pack_inbox.py "C:\Merch Inbox"
```

Then upload to the EXISTING private R2 bucket using your authenticated AWS CLI and GitHub CLI. Use the R2 account ID already configured for the workflow; don't put access keys in the folder.

```powershell
python merch-engine/pack_inbox.py "C:\Merch Inbox" --upload --account YOUR_R2_ACCOUNT_ID
```

The upload creates an immutable, checksum-addressed private ZIP and only then updates the single MERCH_DROP_ARCHIVE repository variable. It does not create Printify products. Remove that variable to return to the legacy generator. The subsequent workflow uses the owner inbox for each audience and targets 15 holiday, 20 casual and 15 evergreen drafts in total when a holiday is active. It reports shortages instead of quietly inventing substitute art; quality checks and review approval remain in place. Small print areas use short lettering rather than detailed artwork. Provide many distinct phrases and images; artwork and slogan deduplication still apply.

