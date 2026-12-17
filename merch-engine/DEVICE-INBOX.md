# Merch artwork and phrase inbox

Two nightly workflows create 25 drafts each, at 03:13 Linehaul and 04:13 PFG Pacific. Each batch creates five hats, shirts, hoodies, stickers and cups/mugs. Each brand targets 8 holiday, 11 casual and 6 evergreen designs (32%, 44%, 24%); the holiday selection uses the existing calendar. Extra product types are supported through the existing `generate-blueprint` action invoked by the Council Blanks interface. No automatic publishing.

## One private inbox shared by all devices

The runner reads `MERCH_INBOX_OBJECT` (`bucket/prefix`) using its existing R2 account and credentials, or defaults to the bucket from `LINEHAUL_ARTWORK_R2_OBJECT` and `merch-inbox-v2`. The existing master artwork ZIP is retained. New device uploads are content-addressed and append-only; same-name files with different contents are preserved, and exact repeats are deduplicated when read. Removing local files does not erase previously approved cloud files. Only put approved art/phrases in these folders. Use transparent PNGs when possible. The generator preserves real alpha transparency, never assumes black is transparent, and does not edit the source file. It attempts OCR on ordinary uploads to distinguish finished lettering from text-free artwork; OCR can miss stylized or curved words. For guaranteed behavior, optionally put finished designs in a `finished/` subfolder or text-free images in `artwork/` under a theme (e.g. `linehaul/casual/artwork/`). For holidays, place these inside the event folder. The updated uploader preserves those subfolders. Flat uploads from older uploader versions remain compatible. If OCR is unavailable or errors, new unclassified art is treated as finished. Each category attempts a mix of five modes: existing art plus text, image-only, finished image, text-only, and original procedural art plus text. Fonts, ink palettes, and top/bottom layout vary; missing asset types fall back to an available mode rather than reducing the 25-draft target. Original procedural graphics are simple Pillow illustrations, not diffusion art. For holiday-specific files use `holiday/christmas/`, `holiday/new-year/`, etc.; files directly in `holiday/` are generic seasonal assets. Existing phrase pools fill any gaps.

The script is `merch-engine/merch_inbox.py`. Configure rclone on each device with a private R2 S3 remote named `merch` using the real R2 endpoint and a bucket-scoped object read/write key. Keep keys in rclone's private configuration, never in the Downloads folder, GitHub, or shared files. The GitHub runner needs list/read on the inbox bucket. Confirm the same bucket/prefix on each device. If existing credentials are archive-object-only, grant the runner read/list access to the inbox separately before enabling schedules. Do not change the existing archive pointer.

### Windows

Install Python and rclone, then copy the script to a private scripts directory or clone the repository. In PowerShell, from the repository root:

```powershell
python merch-engine/merch_inbox.py "$HOME/Downloads/Merch" --init
python merch-engine/merch_inbox.py "$HOME/Downloads/Merch" --remote "merch:YOUR-BUCKET/merch-inbox-v2"
```

Schedule the second command with Windows Task Scheduler, every 15 minutes while the computer is on. Use absolute paths and the same user account that configured rclone.

### Note 20 / Tab S10 FE (Termux)

Install Python and rclone in Termux; grant Downloads access with `termux-setup-storage`. Copy/clone the script to `$HOME/merch_inbox.py`, not the shared Downloads directory.

```sh
pkg install python rclone
termux-setup-storage
python "$HOME/merch_inbox.py" "$HOME/storage/downloads/Merch" --init
python "$HOME/merch_inbox.py" "$HOME/storage/downloads/Merch" --remote 'merch:YOUR-BUCKET/merch-inbox-v2'
```

For automatic uploads, save the second command in a private shell script and schedule it via the Termux:API job scheduler (requires the matching Termux:API app/package, plus battery background permission). Android can delay background jobs; manually run the same command before a remote batch to ensure recent files are uploaded. Verify a test file arrives in R2 first. No files or credentials are provisioned on your devices by GitHub itself.

## First live test

Open the existing Daily merch drafts and catalog workflow, select the repair branch and `test-draft`; enter an actual Printify blueprint ID and audience, category/title if available. This creates one unpublished product. Verify the exact selected blueprint and placement, then check the Council queue and approve only if desired. `verify-preview` is read-only. After merging, the two independent new workflows can be run directly with Run workflow, or on schedule. Draft creation does not edit the public catalog. Existing approval/withdraw/sync operations remain on the same workflow filename for Council compatibility.
