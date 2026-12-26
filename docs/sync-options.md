# Sync options

Midgard is a folder of Markdown files. How it gets between your computers is up to you. Two setups are tested; others are welcome as requests.

## Tested

### Obsidian Sync (+ GitHub bridge for cloud sessions)

The author's setup. Obsidian Sync keeps the vault identical on every computer and phone. If you use Claude Code on the web, one computer is the **sync computer** (`install.py --git-sync <url>`) and mirrors the vault to a private GitHub repo every 5 minutes.

- Git data lives outside the vault (`~/.midgard/git`), so Obsidian Sync never sees it.
- Run `install.py` (without `--git-sync`) on every other computer.

### Git-only

No paid sync. Each computer's vault is its own clone of the private memory repo:

```
git clone https://github.com/you/midgard.git ~/Obsidian/Midgard
python3 ~/Obsidian/Midgard/_system/install.py --git-only
```

Each computer then syncs itself every 5 minutes (launchd, Task Scheduler or cron). Cloud sessions push to the same repo. Sessions use separate files so Git can integrate updates to different sessions. Run `--init` on the first computer only. The others get its config through Git.

Phones only get the vault if something else syncs it there, for example a mobile git client.

## Daily index ownership

`Daily/_indexes/YYYY-MM-DD.md` lists each day's thread files, and the daily note embeds it, so changes to the list leave the hand-written notes alone. By default, any computer refreshes the index after a session or a sync. When several computers share a vault, designate one so that two never write the same index at once. From then on the others only write their own session files, and `midgard.py daily` does nothing there.

| Vault setup | How to choose its index computer |
| --- | --- |
| GitHub bridge | The existing `--git-sync` computer owns the index and refreshes it after pulling. |
| Git-only vault on several computers | Run `python3 _system/install.py --git-only --daily-index` on one computer. Other clones use plain `--git-only` and pull the index like any other file. |
| Obsidian Sync on several computers, without Git | Run `python3 _system/install.py --daily-index` on one computer. It refreshes the index every five minutes. You can also use `midgard.py daily` for a manual refresh on that computer. |

When upgrading an existing vault, update the vault's runtime, reinstall your client hooks, and refresh any copied Claude project kit. The first refresh replaces the old list between the managed markers with an index embed. Existing session files keep their paths, and handwritten text outside the markers carries over. If you move the index job, update the shared config with `--daily-index --force` on its new computer.

## Not yet supported: request it

**iCloud Drive, Dropbox, Google Drive, OneDrive, Syncthing.** The design is meant to be safe with these: git data never sits inside the vault, and only one computer syncs with GitHub. But nobody has confirmed them yet. Two things are known to matter:

- **Files available offline.** These services can replace files with cloud-only placeholders that a background script can't read. Mark the vault folder "Always keep on this device" (or the service's equivalent).
- **Conflict copies.** Files like `Memory (conflicted copy).md` can appear if two computers edit the same file at once. Per-session files avoid this for entries; edit Memory files on one computer at a time.

If you try one of these, [open a sync service issue](../.github/ISSUE_TEMPLATE/sync-service.md) with what worked and what didn't.
