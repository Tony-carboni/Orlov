# Runbook 27 — the weekly inactive-members report in `#oarmi-directors`

*Prerequisite: the bot container from runbook 08. For the full picture, a director's token with the member-tracking scope (the front door's "Every scope" login of a director, runbook 15 A, Shipyard 0.41.6).*
*Set up 2026-12-08 by the desktop session on the owner's request: "set up a weekly report to post in #oarmi-directors; list all characters that have not been online for more than 90 days; if they are known alts, list the main they belong to; run the first report today".*

**Goal:** every Monday at 08:00 EVE the bot posts in `#oarmi-directors` one message with every character of the corporation that has not logged in for 90 days or more: the character, the last login, the days since, and whose it is ("main", "alt of X", or "not in auth"; for unregistered characters the known-alts list gives the main). An empty list is posted too, as one line. `/inactive` gives Alliance Directors the same report on demand, privately.

How it works:
- **Source 1, EVE's member tracking.** `/corporations/{id}/membertracking/` returns the last logon of every member, registered in auth or not. It needs a valid token of a character with the Director role carrying `esi-corporations.track_members.v1`. The bot takes the newest such token among the corporation's characters in auth. Catherine Frey's "Every scope" login on the front door provides it.
- **Source 2, Member Audit.** Without that token the bot falls back to Member Audit's login records. Only characters registered in Member Audit carry a date; the others are listed as "no data" and the footer says so. On 2026-12-08 that was 37 of 83 known characters with no data and nobody over 90 days among the rest, which is why the first report waited for the token.
- **Whose character it is.** Auth's ownership first: the account's main character, or "alt of <main>". A character not in auth is looked up in `ORLOVBOT_KNOWN_ALTS` (a copy of `docs/reference/known-alts.md`; keep the two in step), else "not in auth".
- **When.** The weekday and hour are settings; the bot checks once a day at five past the hour and at every start whether this week's report is still due (the ISO week of the last report is kept in the Django cache), so a restart later in the week posts a missed report once and never twice.

## Known values

| Item | Value |
|---|---|
| Channel | `#oarmi-directors` (id 1555298501938905099), `ORLOVBOT_INACTIVE_CHANNEL` |
| Threshold | 90 days, `ORLOVBOT_INACTIVE_DAYS` |
| When | Monday 08:00 EVE, `ORLOVBOT_INACTIVE_WEEKDAY` (0 = Monday) and `ORLOVBOT_INACTIVE_HOUR` |
| Corporation | 98843356 (OARMI), `ORLOVBOT_INACTIVE_CORP_ID` |
| Ping | none, `ORLOVBOT_INACTIVE_MENTION` |
| Known alts | `ORLOVBOT_KNOWN_ALTS`, a name-to-main map |
| Settings | block "Inactive members" at the end of `deploy/conf/local.py.append`, appended to `conf/local.py` (copy `~/backups/local.py.pre-inactive`) |
| Code | `deploy/orlovbot/cogs/inactive.py` → `~/aa-docker/orlovbot/cogs/inactive.py`; registered in `deploy/orlovbot/auth_hooks.py` (copy `~/backups/auth_hooks.py.pre-inactive`) |
| Bot output | `docker compose logs allianceauth_discordbot`, lines starting `orlovbot.cogs.inactive` |

The report: an ansi block, one line per character, the name in orange from 90 days and red from 180, then the last login date, the days, and whose it is; the footer gives the count, the source used and the schedule.

## A. What was done on 2026-12-08 (local session)

1. `inactive.py` and the updated `auth_hooks.py` copied to `~/aa-docker/orlovbot/`; the settings block appended to `conf/local.py`.
2. A dry run in the bot container found no member-tracking token, so the fallback would have listed 37 characters without data and nobody over 90 days; this week's automatic post was held (the cache key set to the current week) until the owner's login gives the token.
3. `docker compose restart allianceauth_discordbot`: `orlovbot.cogs.inactive` among the loaded cogs.
4. After the owner's "Every scope" login with Catherine Frey: the hold cleared and the first report posted (section B).

✅ Done when `#oarmi-directors` shows "Members not seen online for 90+ days" with the footer "Source: EVE member tracking, read with Catherine Frey" and `/inactive` appears in the command popup.

## B. Posting a report outside the schedule (local session)

Clear the week marker and let the bot's start-up catch-up post it: in the gunicorn container's Django shell, `cache.delete("orlovbot:inactive:last_week")`, then `docker compose restart allianceauth_discordbot`. Or press `/inactive` in Discord for a private copy without touching the schedule.

## Changing things later

| Wish | How |
|---|---|
| Another threshold, day or hour | `ORLOVBOT_INACTIVE_DAYS`, `ORLOVBOT_INACTIVE_WEEKDAY`, `ORLOVBOT_INACTIVE_HOUR` in both files, restart the bot |
| A ping | `ORLOVBOT_INACTIVE_MENTION = "<@&1561411839336644780>"` (OARMI Director), restart the bot |
| A new known alt | add it to `ORLOVBOT_KNOWN_ALTS` in both files and to `docs/reference/known-alts.md`, restart the bot |
| Another corporation | `ORLOVBOT_INACTIVE_CORP_ID`, and a director token of that corporation with the tracking scope |
| Switch it off | `ORLOVBOT_INACTIVE_CHANNEL = ""`, restart the bot (`/inactive` keeps working) |

## Troubleshooting

- **Footer says "Member Audit login records"** → no director token with `esi-corporations.track_members.v1` is valid: a director registers again through the front door's "Every scope" button on My settings.
- **A character shows "not in auth" but is somebody's alt** → add it to `ORLOVBOT_KNOWN_ALTS` (and the reference file).
- **No report on Monday** → `docker compose logs --tail 100 allianceauth_discordbot | grep "inactive report"`; "no text channel named" means the channel was renamed.
