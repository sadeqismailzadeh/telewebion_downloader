# Telewebion -> IDM

Paste two links, and the app builds a download list for Internet Download Manager (IDM) with proper file names. You never have to copy JSON or use the browser console.

## What You Need

- Windows
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (installs and manages the app's Python version and dependencies)
- Internet Download Manager (IDM)

## First-Time Setup (once)

1. Install `uv` using the instructions at <https://docs.astral.sh/uv/getting-started/installation/>.
2. Unzip this folder anywhere.
3. Double-click `setup.bat`. It installs the app's Python dependencies and the hidden browser it uses (a few minutes). Wait until it says `Done`.

## Using the App (every series)

1. Double-click `run.bat`.
2. **Archive page link**: the series' archive page, for example:
   ```
   https://telewebion.ir/program/0x1b27e3b/archive
   ```
3. **One download link**: open any episode on the same site, click the download button (دانلود), hover the download arrow and copy the link shown at the bottom-left of Chrome. It looks like:
   ```
   https://dl.telewebion.ir/9000ab35-.../0x1b5025c/320p/?coid=...
   ```
   The app reads the site, the code, and the quality (`320p` / `576p` ...) from this link. Always use a link from the **same** site as the archive page (`.ir` or `.net`).
4. Click **1. Collect episodes**. The app scrolls the page by itself and fills the list with the final file names. Check the list before continuing.
5. **Save downloads to** fills in automatically (`Downloads\<program name>`). Change it with **Browse...** if you like.
6. Click **2. Add to IDM queue**. The episodes are added to IDM's queue and **not** started. Open IDM and start them when you are ready.

   **Alternative:** **Save .ps1 file instead** writes `add_to_idm_<name>.ps1` in the app folder. Right-click it -> **Run with PowerShell** to add the same list to IDM.

## File Names

```
<number> - <title>.mp4
```

- Number `1` is the **oldest** episode (the page lists newest first; the app reverses it).
- Titles that appear more than once get `(1)`, `(2)`, ... with the older one as `(1)`:
  ```
  13 - 25 Bahman 1401 (1).mp4
  14 - 25 Bahman 1401 (2).mp4
  ```
- Characters Windows does not allow in file names (`\ / : * ? " < > |`) are removed.
- If a series mixes `"قسمت N"` episodes and other named videos, they are numbered together in date order.

## Options

- **Show browser window**: tick this if collecting fails. You will see what the page is doing (captcha, login, region block, VPN needed...).
- **Page lists newest episode first**: leave ticked. Untick only if a page lists the oldest first.

## Troubleshooting

- **"Run setup.bat first"**: the browser component is missing. Run `setup.bat` again.
- **"No episodes appeared on that page"**: check the link, try **Show browser window**, and make sure the site opens in your normal browser (VPN if needed).
- **Episode count looks too low**: run **Collect episodes** again. If still low, the site may have loaded slowly. Send the problem to Claude along with the number you expected.
- **IDM not found**: the app asks you to locate `IDMan.exe` (usually `C:\Program Files (x86)\Internet Download Manager\IDMan.exe`).
- **Some downloads fail in IDM with 403/404**: that episode may not offer that quality, or the link code differs. Copy a fresh download link of a failing episode and compare it with the one you pasted into the app.
- **IDM starts downloading by itself**: check IDM's queue settings.

## Files

| File | Purpose |
| --- | --- |
| `telewebion_idm.py` | The app |
| `pyproject.toml` | Python project and dependency configuration |
| `uv.lock` | Locked dependency versions (created by `setup.bat`) |
| `run.bat` | Starts the app |
| `setup.bat` | One-time install of the browser component |
| `README.md` | This file |