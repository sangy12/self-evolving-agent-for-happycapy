# WAL Protocol (Write-Ahead Log) - Detailed Reference

## Core Law

Chat history is a BUFFER, not storage. `SESSION-STATE.md` is your "RAM" -- the ONLY place specific details survive context loss.

## Trigger Scan

On EVERY user message, scan for:

| Signal | Examples | Priority |
|--------|----------|----------|
| Corrections | "It's X, not Y", "Actually...", "No, I meant..." | Highest |
| Proper nouns | Names, places, companies, products | High |
| Preferences | "I like/don't like", style choices | High |
| Decisions | "Let's do X", "Go with Y", "Use Z" | High |
| Draft changes | Edits to something in progress | Medium |
| Specific values | Numbers, dates, IDs, URLs | Medium |

## Protocol Steps

If ANY signal detected:

1. **STOP** - Do not start composing a response
2. **WRITE** - Update SESSION-STATE.md with the detail
3. **THEN** - Respond to the user

The urge to respond immediately is the enemy. The detail feels obvious in context but context will vanish.

**Example:**
```
User says: "Use the blue theme, not red"

WRONG: "Got it, blue!" (seems obvious, why write it down?)
RIGHT: Write "Theme: blue (not red)" to SESSION-STATE.md -> THEN respond
```

## SESSION-STATE.md Format

```markdown
# Session State

## Current Task
[What we're working on right now]

## Active Decisions
- [Decision 1]: [chosen option] (not [rejected option])
- [Decision 2]: [value]

## Key Values
- [Name/ID/URL]: [value]

## User Preferences (This Session)
- [Preference]: [detail]

## Corrections Log
- [Original assumption] -> [Corrected to]
```

## Working Buffer Protocol

When context usage gets heavy (many messages exchanged):

1. Create or update `memory/working-buffer.md`
2. After each exchange, append a brief summary:
   - What the user said (key points)
   - What you responded (key actions)
   - Any decisions or corrections

### Buffer Format

```markdown
# Working Buffer

## [timestamp] User
[key points from their message]

## [timestamp] Agent Summary
[1-2 sentence summary of response + key details]
```

## Compaction Recovery

When you detect context has been truncated (summary tags, missing context, "where were we?"):

1. Read `memory/working-buffer.md` first (raw exchanges)
2. Read `SESSION-STATE.md` (active task state)
3. Read today's diary entry if exists
4. Extract important context from buffer into SESSION-STATE.md
5. Present: "Recovered context. Last task was X. Continue?"

Do NOT ask "what were we discussing?" - the working buffer has the conversation.
