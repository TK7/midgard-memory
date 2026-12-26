---
description: Write a Midgard checkpoint for this thread
argument-hint: "[optional title]"
---
<!-- midgard -->
Write a checkpoint of this session to the Midgard thread log.

1. The Midgard session context names the thread log file, agent and session ID. If you know the session ID but lack the path, pass it to `"{{PYTHON}}" "{{VAULT}}/_system/midgard.py" thread-path --agent <agent> --session-id <id>`.
2. Write that session file following `{{VAULT}}/_system/templates/thread.md`. Fill every section from this session so far and use "None." for an empty section. Set `logged_by: checkpoint`. Set `agent` to the agent the context names (`claude` if it names none) and `session_id` to the current session ID. Title: "$ARGUMENTS" if given, otherwise a 3–8 word title of your own.
3. Secret names are fine; secret values (keys, tokens, passwords, connection strings) never go in the file.
4. Do not edit any Memory.md. Durable rules go under "Tenet candidates".
5. Run `"{{PYTHON}}" "{{VAULT}}/_system/midgard.py" daily` to refresh today's daily note. If another computer maintains the daily notes, this changes nothing.
6. Reply with one line: the file you wrote.

When the session ends, the automatic summary replaces this checkpoint, so nothing is lost if you keep working.
