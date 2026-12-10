# Linehaul batch generation

The scheduled and manual **drafts-and-sync** workflow generates up to 25 public Linehaul concepts each run. Its default mix is 8 native, 12 hybrid and 5 premium compositions. Set the optional `LINEHAUL_MODE_WEIGHTS` repository variable to a JSON object with `native`, `hybrid` and `premium` weights to change the proportions. Artwork availability, season, variant contrast and print areas can change the actual mix. The batch report lists every skipped slot.

The batch uses Pacific dates and the website holiday calendar. A workflow rerun uses the same batch ID and Printify draft tags. A fresh manual dispatch gets its own batch ID. The generator uses Printify’s existing product records for design history, including hash and style tags on v2 drafts and title checks against older public products. Keep those tags for cross-run deduplication. Premium artwork can be drafted once, and an illustration can reappear in a substantially different composition after seven days. Titles and artwork submitted by this workflow enter the owner’s Royal Council review queue.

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

For private R2 Standard storage, set repository variables `LINEHAUL_ARTWORK_R2_ACCOUNT`, `LINEHAUL_ARTWORK_R2_OBJECT` (bucket and archive key), and `LINEHAUL_ARTWORK_ARCHIVE_SHA256`. Provide bucket-scoped read-only credentials in `LINEHAUL_R2_ACCESS_KEY_ID` and `LINEHAUL_R2_SECRET_ACCESS_KEY`. The runner retrieves the pinned archive with AWS CLI. Standard storage fits the initial library of about 240 MB. [Cloudflare R2 pricing](https://developers.cloudflare.com/r2/pricing/)

An authenticated HTTPS download also works using `LINEHAUL_ARTWORK_ARCHIVE_URL`, optional bearer token `LINEHAUL_ARTWORK_ARCHIVE_TOKEN`, and the same SHA-256 variable. Local workflows can set `LINEHAUL_ARTWORK_DIR` to an unpacked library. GitHub Actions stops the v2 batch before draft creation if it cannot load the pinned archive.

## Product placement

Catalog preflight checks the requested blueprint and provider, actual variant print areas, decoration method and garment contrast. Pocket tee artwork goes on a supported right-chest or back placement, and headwear requires a front embroidery position. Production scale uses both placeholder dimensions and the available source pixels. Exact sizes and positions are recorded for every enabled variant. [Printify API reference](https://developers.printify.com/)
### Garment fit for apparel proofs

Review the contact sheet at listing size. The illustrations show an estimated garment silhouette with the selected print area's position and scale. Check Printify's generated garment mockup before publishing. The artwork thumbnail alone cannot show placement.

Full-size apparel must cover at least 58% of the chosen print area's width with visible ink. Full-size raster art must keep at least 200 effective source DPI on the provider's 300-DPI coordinate grid. A design that misses either requirement stays out of the batch. Opaque color panels are rejected on apparel and native badges use open outlines. Stickers can use a solid badge.

Pocket tees use a named pocket or compact chest area. The generator favors actual pocket placement and uses short, bold lettering. The inspected pocket tee's pocket area is 900 × 900 pixels. Larger illustrations belong on full-size areas. Text-free art follows the same coverage, contrast, and panel checks.

[Printify placement guide](https://printify.com/blog/t-shirt-design-placement-guide/) · [Print area and sizing guide](https://help.printify.com/hc/en-us/articles/4483601892497-What-dimensions-should-my-design-be) · [Print file and resolution guide](https://help.printify.com/hc/en-us/articles/4483617936657-What-type-of-print-files-does-Printify-require)
