# Runbook 26 — the fuel reminder in `#oarmi-directors`

*Prerequisite: the bot container from runbook 08 and the Structures app with the structure-owning corp registered (runbook 07 E, runbook 10).*
*Set up 2026-12-08 by the desktop session on the owner's request: "the fuel in the Orlov Family Facilities went to 9 days; I would be expecting a message in #oarmi-directors once per day once it dips under 14 days".*

**Goal:** every morning at 08:00 EVE the bot looks at every structure the Structures app knows. Each one with less than 14 days of fuel, or no fuel at all, is listed in one message in `#oarmi-directors` with a ping of the `OARMI Director` role: the structure, the fuel left, when it runs out (in EVE time and as a live Discord timestamp). When every structure has enough fuel, nothing is posted. The note comes back every morning until the fuel is topped up.

How it works:
- Same data as the structure board (runbook 10): the Structures app's structures, read from EVE every 30 minutes with the registered character's token; customs offices and skyhooks are left out. The fuel is an absolute moment (when it runs out), so the figure stays right while nobody fuels, even when the app's read is stale.
- Under 7 days the fuel line is red, under 14 orange. The day of the last note is kept in the Django cache (redis), so a bot restart later the same day does not repeat it; a restart after 08:00 on a day without a note posts it once.
- When the Structures app's last read is older than a day, the footer says so and names the fix (Structures → Add Owner again), because the fuel dates are then the last ones seen. On 8 December the data was 20 days old: the sync character "Gewoon voor structures" of GWON had lost its token on 18 November ("No valid character found for sync").
- `/fuel` (Alliance Director) runs the same check on request and answers privately; it does not count as the morning note.
- The structure board's own fuel pings stayed off (`FUEL_PINGS = False` in `cogs/structures.py`, owner 2026-10-11); this reminder is the directors' channel version of them.

## Known values

| Item | Value |
|---|---|
| Channel | `#oarmi-directors` (id 1555298501938905099), `ORLOVBOT_FUEL_REMINDER_CHANNEL` |
| Ping | role `OARMI Director` (id 1561411839336644780), `ORLOVBOT_FUEL_REMINDER_MENTION` |
| Time | 08:00 EVE, `ORLOVBOT_FUEL_REMINDER_HOUR` (with the idle moon reminder, runbook 23) |
| Threshold | 14 days, `ORLOVBOT_FUEL_REMINDER_DAYS` |
| Settings | block "Fuel reminder" at the end of `deploy/conf/local.py.append`, appended to `conf/local.py` (copy `~/backups/local.py.pre-fuelreminder`) |
| Code | `deploy/orlovbot/cogs/fuelreminder.py` → `~/aa-docker/orlovbot/cogs/fuelreminder.py`; registered in `deploy/orlovbot/auth_hooks.py` (copy `~/backups/auth_hooks.py.pre-fuelreminder`) |
| Bot output | `docker compose logs allianceauth_discordbot`, lines starting `orlovbot.cogs.fuelreminder` |

## A. What was done on 2026-12-08 (local session)

1. `fuelreminder.py` and the updated `auth_hooks.py` copied to `~/aa-docker/orlovbot/`; a dry run in the bot container listed Orlov Family Facilities (Raitaru, Isikano) with 9 d 22 h left, running out 18 December 17:00 EVE, and the stale-data warning.
2. The settings block appended to `conf/local.py`.
3. `docker compose restart allianceauth_discordbot`. Log: `orlovbot.cogs.fuelreminder` among the loaded cogs, then "fuel reminder: posted in #oarmi-directors" (the catch-up note for the day).

✅ Done when `#oarmi-directors` shows "Structures running low on fuel" and `/fuel` appears in the command popup.

## B. When the Structures read goes stale

What happened on 2026-11-18: the Structures app failed once to refresh the token of its sync character (Vieze Jonge Pass, the owner's alt in GWON; probably a short EVE login outage) and switched that character off for good in its owner record (`is_enabled = False`, reason "No valid token found for character"). The character kept valid tokens with the structures scope, but the app never re-enables a character by itself, so the structures, their fuel and the war notifications stood still for 20 days. On 2026-12-08 the local session set the character back to enabled, cleared the reason and queued `structures.tasks.update_structures_esi_for_owner` and `fetch_notification_for_owner`; one minute later the data was live (the Raitaru had 39 days of fuel, not 9) and a correction was posted in `#oarmi-directors`. It happened again on 2026-12-10 (last read 11:38 UTC, shortly after EVE's daily downtime); found on 2026-12-12 when the owner asked for fresh fuel levels, fixed the same way (the token refreshed at once), read live again at 08:45 UTC with the fuel dates unchanged. So expect it after any hiccup of EVE's login servers.

To fix it next time: on auth, admin → Structures → Owners → the owner → its characters: tick *is enabled*, clear the reason, save; the next half-hourly read follows. Ask a session, which does the same from the shell. Only when the character has no valid token at all (left the corp, lost the Director role, revoked the login) is a new **Structures → Add Owner** login needed. The sign is the warning "Structure data from EVE is old" on the structure board, and in this note's footer.

## Changing things later

| Wish | How |
|---|---|
| Another threshold | `ORLOVBOT_FUEL_REMINDER_DAYS` in both files, restart the bot |
| Another hour | `ORLOVBOT_FUEL_REMINDER_HOUR`, restart the bot |
| No ping, or ping somebody else | `ORLOVBOT_FUEL_REMINDER_MENTION` (`""`, `<@&ROLE_ID>` or `<@USER_ID>`), restart the bot |
| Another channel | `ORLOVBOT_FUEL_REMINDER_CHANNEL`, restart the bot; the bot needs View and Send there |
| Switch it off | `ORLOVBOT_FUEL_REMINDER_CHANNEL = ""`, restart the bot |
| A second corp's structures | Structures → Add Owner with a director of that corp; they are included automatically |

## Troubleshooting

- **No note although a structure is low** → `docker compose logs --tail 100 allianceauth_discordbot | grep "fuel reminder"`. "every structure has enough fuel" means the Structures app's fuel dates are all more than 14 days out: check Structures on auth. "no text channel named" means the channel was renamed.
- **The footer says the data is old** → section B.
- **The note repeats within one day** → the cache lost the day marker (redis restarted); harmless.
