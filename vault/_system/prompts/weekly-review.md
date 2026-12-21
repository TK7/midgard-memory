# Weekly review procedure

Runs once a week, either from the scheduler that `install.py --reviews` sets up (`midgard.py review`, which starts `claude -p` in the vault) or as a Claude app scheduled task. Run every command from the vault root. In a Claude app scheduled task using the device shell, the vault is mounted at `$HOME/mnt/<vault folder name>`. On Windows, use `python` wherever these steps say `python3`.

1. Run `python3 _system/midgard.py review-data --days 7`. It prints the cap report, then each of this week's threads with its decisions and tenet candidates.
2. Read `Memory.md` and the `Projects/<name>/Memory.md` of every project that had threads this week.
3. Decide on proposals:
   - **Promote** a tenet candidate only if it is durable (still true in a month), {{OWNER}} stated or agreed to it, and no tenet already covers it.
   - Target the global `Memory.md` only if the rule holds for every new project. Otherwise target that project's Memory.md.
   - If the same rule shows up in two or more projects, propose one global tenet plus **Retire** for the project copies.
   - If a file is over its cap (global 200 lines, project 150), propose the cuts that bring it back under.
   - Skip one-off facts, status updates, and anything that belongs in a Notion Second Brain (to-dos, roadmap, decision records).
4. Write `Reviews/<YYYY>-W<ww>.md` (ISO week) from `_system/templates/review.md`, with `kind: weekly`. Each proposal is an unticked checkbox naming the action (Promote / Edit / Merge / Retire / Override), the target file, the exact wording, and a wikilink to the thread it came from. Copy the cap report into its section. If nothing qualifies, write the file anyway with "No proposals this week."
5. If today is the first Sunday of January, April, July or October, also follow `_system/prompts/quarterly-review.md`.
6. Run `python3 _system/midgard.py archive --days 90`.
7. Don't edit any Memory.md, `Archive/retired-tenets.md` or thread file. {{OWNER}} ticks what they approve and applies it with `/promote`.
8. Finish with one line: the review file, the number of proposals, and any file over its cap.
