# Runbook 29 — the PVP leaderboards in `#zkillboard-leaderboards`

*Prerequisite: the bot container from runbook 08 and the kill feed of runbook 11 (its list of alliances and corporations is reused).*
*Set up 2027-01-01 by the laptop session on the owner's request of 31 December: "I want to incentivise PVP and do some leaderboards", approved from a mockup.*

**Goal:** one post in `#zkillboard-leaderboards` that the bot keeps up to date every hour, with the alliance's PVP of the last 30 days: who leads, the totals and the highlights.

What the post shows:
- **Top pilots**, four lists of three: most solo kills, most kills involved, pod collector (capsules killed) and flawless (most kills without a single loss).
- **Top killmails:** the three most expensive kills (ship, value, link to zKillboard) and the three most expensive losses (ship, value, pilot). Owner, 1 January: these replace the lists of final blows and damage dealt.
- **Alliance totals:** kills, losses, ISK destroyed, ISK lost, efficiency and the number of players on a kill.
- **Highlights:** the best hitchhike and the biggest gang, each with a link to the killmail.
- **Habits:** the hunting ground (system), the favourite victim (alliance), the most flown ship and the busiest day.

The rules behind the figures:
- **Per player.** A character registered in Alliance Auth counts for its main, as on the buyback leaderboard. An unregistered character stands on its own name; registering it in auth folds it into the main at the next refresh.
- **PVP only.** A loss to NPCs is left out everywhere.
- **Kills involved is zKillboard's count:** every killmail with one of ours on it, however small the part, so a pilot can compare it with their own zKillboard page.
- **The most expensive kills are our own work:** the list only counts kills where our pilots did at least half the damage. A bigger kill of somebody else's fleet, which one of ours got on with under a tenth of the damage, is the "best hitchhike". The ISK destroyed total is zKillboard's and includes those.
- **No list ranks pilots by their losses** (owner, 1 January: the "wall of shame" was removed from the mockup). The three most expensive losses do name their pilot, on the owner's request.
- **Layout** (owner, 1 January): section titles, aligned tables with ranks 1. 2. 3., no emojis and no introduction line, as on the other boards.
- **Links sit in list lines.** Seen on 1 January: Discord draws a link in a numbered or bulleted line of this post as a link, and the same link in an ordinary paragraph of it as raw text. So every line with a link is a list line; keep it that way when changing the layout.

Where the data comes from: zKillboard's list of the alliance's killmails per calendar month and, once per killmail, the killmail itself from EVE's public API. What the board needs of each killmail is kept in the Django cache (redis), so an hourly round only reads the new ones (a few seconds); the first round after the cache was lost reads a few hundred (under a minute).

## Known values

| Item | Value | Setting in `conf/local.py` |
|---|---|---|
| Channel | `#zkillboard-leaderboards`, category Info-panels, below `#buyback-leaderboards` | `ORLOVBOT_PVPBOARD_CHANNEL` (empty switches the board off) |
| Who can read it | Family Member and Family Friend; only the bot writes (the category's own rights) | none: set on the channel |
| Window | 30 days, rolling | `ORLOVBOT_PVPBOARD_DAYS` (the post's title says "last 30 days"; change `TITLE` in the module with it) |
| Players per list | 3 | `ORLOVBOT_PVPBOARD_TOP` |
| Whose killmails | the alliance (99015337) | the kill feed's `ORLOVBOT_KILLFEED_ALLIANCE_IDS` and `ORLOVBOT_KILLFEED_CORPORATION_IDS` |
| Refresh | every hour at a quarter to, and at a bot restart | in the module |

## A — What was installed (done by the laptop session, 1 January)

1. The channel, made by the bot with `deploy/discord-admin/zkillboard_leaderboards_channel.py` (re-runnable; leaves an existing channel alone).
2. `deploy/orlovbot/cogs/pvpboard.py` copied to `~/aa-docker/orlovbot/cogs/` on the server.
3. `orlovbot.cogs.pvpboard` added to the list in `~/aa-docker/orlovbot/auth_hooks.py` (the old file is kept as `~/backups/orlovbot-auth_hooks.py.pre-pvpboard`).
4. The three `ORLOVBOT_PVPBOARD_` settings added at the end of `~/aa-docker/conf/local.py` (the old file is kept as `~/backups/local.py.pre-pvpboard`).
5. The bot container restarted.

✅ Done when: the bot's log lists `orlovbot.cogs.pvpboard` at start and says "board posted" or "board updated" for the PVP leaderboards, and the post in `#zkillboard-leaderboards` shows a "Last checked" time of under an hour ago.

## B — Day to day

- Nothing to do: the post edits itself. A deleted post comes back at the next refresh.
- A pilot appears under an alt's name: that alt is not registered in auth. The pilot adds it at `auth.orlovfamily.space` (Characters, add character).
- The figures differ a little from zKillboard's statistics page: that page counts calendar months and includes losses to NPCs; the board counts a rolling 30 days, PVP only.

## C — When the board stops moving

- "Last checked" older than an hour: the bot is down or zKillboard gave no answer. The bot's log says which ("PVP board: zKillboard gave no list for …" is the second; the board keeps its last figures and tries again the next hour).
- To switch the board off: set `ORLOVBOT_PVPBOARD_CHANNEL = ""` in `conf/local.py` and restart the bot. The post stays as it was and can be deleted by hand.
