# Working agreement (standing instructions from Will to Claude)

Recorded 2026-12-02.

1. **Keep improving the project.** Claude keeps working on expanding and improving this project
   (more regions, more satellite data, better validation, figures, docs) and does not stop
   without Will's explicit permission. When a long job is running, Claude queues the next
   improvement instead of going idle.
2. **Earthdata account.** Will gave explicit permission for Claude to access and change settings
   in his NASA Earthdata account (e.g. approving data-provider apps / EULAs such as ASF) when the
   project needs it. Claude never stores the password anywhere and does not type passwords;
   if the browser session is logged out, Will signs back in. The API token lives only in
   `~/.earthdata_token` (never in the repo).
3. AI use (Claude) is disclosed and referenced in the submission; Will learns and explains
   everything that is built, writes the PDF in his own words, does the blind labeling himself,
   and records the video.
4. **Watch memory pressure** (32 GB Mac, 6 GB swap). `tools/mem_guard.sh` logs memory to `logs/mem.log`
   every 2 min and pauses (never kills) low-priority jobs below 15% free, resuming above 30%.
   Don't stack several heavy jobs at once. Stop the guard with `touch logs/STOP_MEM_GUARD`.
5. **Keep at least 50 GB free on the Mac** (Will, 2026-12-03). Before any big download, check free space
   (`df -g /`). Downloading scripts call `ppdetect.diskguard.require_free()` which stops the job if free space
   would drop below 55 GB (5 GB margin). If space gets low, delete re-downloadable caches first
   (`data/interim/s1`, `data/interim/preview`, `data/interim/s2img`) and log what was deleted.
