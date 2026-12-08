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

## B. Fixing the stale Structures read (owner, 5 min)

On auth open **Structures → Add Owner** and log in with a character of the structure-owning corp that holds the Director role (the one used before was "Gewoon voor structures"). Accept the scopes. Within 30 minutes the Structures app reads EVE again, the structure board's "Structure data from EVE is old" warning disappears, and the fuel figures are live. Runbook 10, Troubleshooting, has the same steps.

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
