# Runbook 28 — the server memory watch (a DM to the owner)

*Prerequisite: the bot container from runbook 08.*
*Set up 2026-12-19 by the laptop session on the owner's request, after a performance check of the server: "give me a heads up when you see the memory becoming not enough, so I can upgrade the server".*

**Goal:** the owner gets a direct message from the bot when the server runs short of memory, early enough to plan the upgrade. Nothing is posted while memory is fine.

Why memory: the check of 19 December found the server (DigitalOcean, 2 cores, 4 GB, no swap) with plenty of CPU (95 % idle on average) and disk (52 % used), and memory as the one resource without much room: 65 to 75 % in use, 620 to 800 MB available over nine days.

How it works:
- Every 10 minutes the bot reads the host's memory figures (a container sees the host's `/proc/meminfo`) and keeps a day of them in the Django cache (redis).
- **Getting tight:** available memory under 400 MB at six checks in a row (one hour). One DM a day at most. This is the heads-up to plan the upgrade to the 8 GB size.
- **Urgent:** under 200 MB at two checks in a row (20 minutes). One DM per six hours at most. A release build or a busy hour can then get a process killed.
- A short dip does not count (a Shipyard release build takes a few hundred MB for some minutes), which is why a level needs several checks in a row.
- The DM goes to the Discord accounts of auth's superusers (the owner). When a DM cannot be delivered the same text is posted in `#oarmi-directors`.
- `/server` (Alliance Director) shows memory and disk now and over the last day, as a private reply.

## Known values

| Item | Value | Setting in `conf/local.py` (optional; the defaults are in the code) |
|---|---|---|
| Check | every 10 minutes | `ORLOVBOT_SERVERWATCH_MINUTES` |
| Getting tight | under 400 MB for 6 checks | `ORLOVBOT_SERVERWATCH_WARN_MB`, `ORLOVBOT_SERVERWATCH_WARN_CHECKS` |
| Urgent | under 200 MB for 2 checks | `ORLOVBOT_SERVERWATCH_URGENT_MB` |
| Who gets the DM | auth's superusers | `ORLOVBOT_SERVERWATCH_USER_IDS` (a list of Discord user ids) |
| Fallback channel | `#oarmi-directors` | `ORLOVBOT_SERVERWATCH_FALLBACK_CHANNEL` |
| Off switch | on | `ORLOVBOT_SERVERWATCH = False` |

## A — What was installed (done by the laptop session, 19 December)

1. `deploy/orlovbot/cogs/serverwatch.py` copied to `~/aa-docker/orlovbot/cogs/` on the server.
2. `orlovbot.cogs.serverwatch` added to the list in `~/aa-docker/orlovbot/auth_hooks.py` (the old file is kept as `~/backups/orlovbot-auth_hooks.py.pre-serverwatch`).
3. The bot container restarted. No change in `conf/local.py`: the defaults apply.

✅ Done when: the bot's log lists `orlovbot.cogs.serverwatch` at start, and `/server` in Discord answers with the memory and disk figures.

## B — When the DM arrives

- **Getting tight:** nothing is failing. Plan the resize of the droplet to 8 GB in the DigitalOcean panel (a few minutes of downtime; take the backup of runbook 04 first), or ask a Claude session what is using the memory.
- **Urgent:** do the same now, and hold Shipyard releases (the image build is the heaviest moment) until it is solved.

## C — After a resize

Nothing to change: the watch reads the new total by itself. With 8 GB the same 400 MB and 200 MB lines still mean "nearly full".
