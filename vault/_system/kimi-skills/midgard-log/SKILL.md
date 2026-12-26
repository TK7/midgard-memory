---
name: midgard-log
description: Write a Midgard checkpoint for this thread
type: prompt
disableModelInvocation: true
---
<!-- midgard -->
Usage: `/skill:midgard-log [optional title]`

Write a checkpoint of this session to the Midgard thread log.

1. The Midgard session context added at session start names the thread log file and the session id. If that context isn't available, get a path by running `"{{PYTHON}}" "{{VAULT}}/_system/midgard.py" thread-path --client kimi --session-id <id>`, or leave out `--session-id` if you don't know it.
2. Write that file (overwrite it if it exists) following `{{VAULT}}/_system/templates/thread.md`. Fill every section from this session so far; write "None." for an empty section. Set `logged_by: checkpoint` and `client: kimi`, and copy the session id into `session_id`. Title: "$ARGUMENTS" if given, otherwise a 3–8 word title of your own.
3. Secret names are fine; secret values (keys, tokens, passwords, connection strings) never go in the file.
4. Do not edit any Memory.md. Durable rules go under "Tenet candidates".
5. Run `"{{PYTHON}}" "{{VAULT}}/_system/midgard.py" daily` to refresh today's daily note. If another computer maintains the daily notes, this changes nothing.
6. Reply with one line: the file you wrote.

When the session ends, the automatic summary replaces this checkpoint, so nothing is lost if you keep working.
