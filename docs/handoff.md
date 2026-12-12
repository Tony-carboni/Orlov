# Session handoff

Shared notebook between the **cloud session** and the **local session** (rule in `CLAUDE.md`, "Session handoff"). Newest entry on top. Each session pulls and reads the top entry before resuming, and writes a new entry, commits and pushes before the owner switches. No secrets, no fenced blocks.

---

## 2026-12-12 (13:40 UTC) — laptop session → any session

**Runbook / topic:** Shipyard 0.45.0 (runbook 13 C): the Entropic page; before it the same day two read-only answers on drone mutaplasmids.

**Done.**
- **Shipyard 0.45.0 is live** (commit e71bad7 pinned; backup aa-db-2026-12-12-1330.sql.gz and requirements.txt.pre-0.45.0 in ~/backups; 197 tests; migration 0042_entropic_page, two new tables; up -d, nginx). New tab **Entropic** (/shipyard/entropic/, full access only): per disintegrator size (Light, Heavy, Supratidal, Ultratidal) three tiles side by side, T1, T2 and Veles, each with the cost of one gun broken down, the stage before priced both made and bought with the cheaper one used, a Make it or Buy it verdict against Jita's lowest sell and the profit after tax; under them the decryptor table for the T2 copy (none, the eight decryptors, a bought copy) per finished gun with the cheapest marked. Scoped and enduring variants are left out at the owner's word; the Ultratidal has no Veles. Details in the release note in runbook 13 and in the plugin's README.
- The data was filled once by hand after the release (215 build rows for 5 facilities, 11 of 11 blueprint copies priced from contracts, all 34 types priced). From here it runs by itself: build figures with the six-hourly build refresh (log step "entropic"), contracts and prices on the hour.
- First reading for the owner's Raitaru (13:37 UTC): Light and Heavy and Supratidal T1 and T2 are cheaper made than bought; Veles Light is cheaper bought (its copy costs 16.67 M a run), Veles Heavy and Supratidal cheaper made; Ultratidal T1 is cheaper bought (its copy costs 50 M a run), Ultratidal T2 cheaper made from a bought T1. Cheapest T2 copy: no decryptor (Light), Parity (Heavy), Process (Supratidal), Optimized Attainment (Ultratidal); for the three subcapital sizes the decryptors differ by less than 0.1 M a gun.

**Findings.**
- Entropic blueprints do not trade on the market, only copies on contracts; the page prices one run from the cheapest five runs on offer in Jita, and a copy nobody offers is left out of the total and marked. The capital copies are thinly offered, so their price can jump.
- EVE Ref reports a job cost of 0 for the Veles jobs (the Triglavian materials carry almost no adjusted price). Not checked in the game; the job window in EVE is the reference.
- Read-only answers the same day, nothing changed: which attributes the medium drone mutaplasmids roll on a Caldari Navy Vespa, and a simulation at Jita prices (Exigent Durability about 62 M per drone with better shields and at least equal tracking and damage, one in twelve rolls).
- The local preview of a page cannot be opened in the browser pane for a screenshot (a local file); the check was the rendered text and a fetch of the live page as the owner.

**Owner by hand.** Look at the Entropic tab and say what to change. `/radio on` if the radio was playing (the bot restarted with the release, 13:33 UTC). Still open: yes or no to the proposals in the entry below (the calendar-month leaderboard; Move Members for Family Members; a watchdog for the Structures sync character).

**Open.** As in the entries below.

**Next.** Nothing pending on the server.


---

## 2026-12-12 (08:05 UTC) — laptop session → any session

**Runbook / topic:** Shipyard 0.44.0 (runbook 13 C): mineral value columns on the Projects page, and the project read that missed the oldest projects; before it, on 6 and 11 December, the dashboard's ISK/LP rates, a check of who can move people in voice, a profit sum and a check of the buyback leaderboard.

**Done.**
- **Shipyard 0.44.0 is live** (commit 9673c8f pinned; backup aa-db-2026-12-12-0754.sql.gz and requirements.txt.pre-0.44.0 in ~/backups; 185 tests; no migration, no static files; up -d, nginx). The Projects page shows **95 % of minerals** and **100 % of minerals** per unit in both tables (owner's ask: judge a listing against the mineral value when Jita's buy orders move). 100 % is the Reprocessing tab's net value, 95 % the direct sales' share; details in the release note in runbook 13 and in the plugin's README.
- **The project read sees every project again.** EVE's list is cursor-paged, newest 100 first; the read never followed cursor.before, so from the 101st project on (4 November) the oldest were flagged as gone, 72 of 172 by 11 December, among them two running ones (glist coesite, crystalline isogen) that the Projects page and the balance sheet's project pools left out. Fixed in 0.44.0; the hourly task run once by hand at 07:57 UTC: 177 projects, 0 gone, 26 running on the page. No payout was ever lost (progress, state and pool of every project matched EVE on 11 December).
- **Dashboard ISK/LP (6 December, owner's figures):** LpFaction rows Imperial Navy 900 to 1,000 and Caldari Navy 900 to 925; Federation Navy 850 and Republic Fleet 725 unchanged; the Finance settings (LP buy and stock rate 800, target 900) untouched. A database value, nothing in the repository.

**Findings.**
- **The buyback leaderboard is not broken** (owner, 11 December: "the top contributors don't seem to be increasing anymore"). It is a rolling 30-day window: in the week to 11 December 603.9 M of payouts came in and 1,370.0 M from the busy first half of November aged out, so the totals fell while the corporation kept buying (board total 4,103.9 M on 27 November, 2,685.1 M on 11 December). The board matched a fresh calculation and EVE to the ISK. Proposed to the owner and not answered yet: a board for the calendar month so far, which only goes up and starts again on the 1st (a change to orlovbot/cogs/leaderboards.py and a bot restart).
- **Family Members cannot move people in voice, except in voice-4** (owner asked for a confirmation on 6 December; read-only check). The Family Member role has no server-wide Move Members; only the Member channels category grants it. Officers, CEOs and directors can move people in every voice channel they can join. Proposed and not answered yet: Move Members on the Family Member role server-wide (role 1555294152080498738, permissions 0 to 16777216), which lets any member move anyone, the owner included.
- A read-only sum for the owner on 11 December: per 1,000 runs (3,000 units) in the Isikano Raitaru at that day's Jita prices, ME 10, Auto-Integrity Preservation Seals about 23.6 M profit and Life Support Backup Units about 52.1 M; nobody in auth is known to own either blueprint.
- **The Structures sync character was switched off again** (10 December 11:38 UTC, "No valid token found", as on 18 November; runbook 26 B). Re-enabled on 12 December 08:45 UTC at the owner's ask for fresh fuel levels; the token was valid. Fuel now: Athanor Piekura 13 d 16 h (out 26 December 01:00 EVE), Athanor Saatuban 30 d, Raitaru Isikano 80 d, Athanor Ambeke 123 d. Offered and not answered yet: a small watchdog that re-enables the character by itself when its token is valid.
- EVE's daily downtime (11:00 UTC, a few minutes) makes ESI type reads fail; a check run at 11:05 that seems to show a broken ESI is only that.

**Owner by hand.** `/radio on` if the radio was playing (the bot restarted with the release, 07:56 UTC). Say yes or no to the two proposals above (the calendar-month leaderboard; Move Members for Family Members). Still open from the entries below: tell Bern and Logan about /whops; whether officers and CEOs get into voice 3 and allied CEOs into the member voice channels; the Catherine Frey "Every scope" login.

**Open.** As in the entries below.

**Next.** Nothing pending on the server.


---

## 2026-12-07 (12:30 UTC) — desktop session (PC) → any session

**Runbook / topic:** the State of the Alliance, December 2026 (runbook 15 D); earlier this week the Shipyard Projects page 0.41.0 to 0.41.6 (runbook 13), the zKillboard monthly reference (docs/reference/zkill-monthly.md), socom.1 (Logan-Riddick) refreshed into OARMI.

**Done.** The post is public at alliance.orlovfamily.space/2026-12-07-state-of-the-alliance-december-2026.html (built on the PC, copied to ~/aa-docker/alliance-site/; posts.json carries it, so the Finance tab opens a new reporting period from 7 December at its next read). Two parts, The Alliance then the corporation, tiles from ESI (3 corporations, 131 members), zKillboard (41 characters active in PvP, 232 kills for 31 B since 30 October against 61 for 9.6 B before; nine out of ten killmails in EU prime by timestamp) and the Finance books (balance 1.14 B = the Result above the owner's 5 B budget, net income 636 M, buyback paid out 3.73 B; the LP figure 2,018,000 and heartbeats about 50 are the owner's). The in-game extract is site/alliance/drafts/state-of-the-alliance-december-2026-ingame.txt (3,626 characters); the owner sends the mails. Drafts are previewed under the site's /preview/ folder (build.py, token in the gitignored .preview-token); a folder copied with scp needs chmod 755, or nginx answers 403.

**Later on 8 December, runbook 26: the fuel reminder.** New cog orlovbot/cogs/fuelreminder.py (settings block "Fuel reminder" in conf/local.py and the template): every morning at 08:00 EVE the bot lists in #oarmi-directors, with the OARMI Director ping, every structure with less than 14 days of fuel; /fuel for Alliance Directors; first note posted 18:56 UTC for Orlov Family Facilities (Raitaru, Isikano, 9 d 22 h, out 18 December 17:00 EVE). Found on the way: the Structures app has not read EVE since 18 November, the GWON sync character "Gewoon voor structures" lost its token ("No valid character found for sync"); the cause was the app's owner-character record switched off after one failed token refresh (the tokens themselves were valid); re-enabled from the shell and a read queued, live again 19:02 UTC: the Raitaru has 39 days of fuel, not 9, nothing under 14 days; a correction posted in #oarmi-directors (runbook 26 B).

**Runbook 27, the weekly inactive-members report (8 December evening).** New cog orlovbot/cogs/inactive.py (settings block "Inactive members"): every Monday 08:00 EVE in #oarmi-directors, every OARMI character not online for 90 days with the main it belongs to; source EVE member tracking when a director token with esi-corporations.track_members.v1 exists, else Member Audit (37 of 83 characters without data). No such token yet, so this week's post is held (cache key orlovbot:inactive:last_week = 2026-W50) until Catherine Frey's "Every scope" login; then clear the key and restart the bot (runbook 27 B) for the first report.

**Owner by hand.** Press "Every scope" on Catherine Frey's card at shipyards.orlovfamily.space, My settings (gives member tracking for runbook 27 and the titles scope for the Projects Officer check). Send the in-game mails. The Catherine Frey "Every scope" login on the front door (My settings) is still open; after it the Projects Officer title holders can be read.

**Open.** Everything of the 21 November entry (the mapper, the planned fleets rollout, the Fractured Skies check, the older items); the LP buy rate per corporation for the books if the owner confirms (24th Imperial Crusade at 1,000).

**Next.** Whichever session the owner opens: nothing pending on the server.
## 2026-12-05 (10:50 UTC) — laptop session → any session

**Runbook / topic:** the bot (`deploy/orlovbot`) and auth groups: `/whops`, so the WH Operations leaders hand out that one role (owner's ask of 5 December, after the section itself; see the entry below).

**Done.** New cog `deploy/orlovbot/cogs/whops.py` (`/whops add`, `/whops remove`, `/whops list`), registered in `orlovbot/auth_hooks.py`, copied to `~/aa-docker/orlovbot/`, bot restarted; Discord lists the command. Bern_Akiga and Logan_Grishnar are the group leaders of the auth group `WH Operations`; the command allows group leaders, the `Alliance Director` role and superusers. Detail and the tests are in the change log of `docs/design/membership.md` (2026-12-05).

**Findings.**
- Auth's models point at its own proxy classes of User and Group: pass ids (`group_leaders.add(user.pk)`, `request_actor_id=`), not instances from `get_user_model()`, or Django raises "'User' instance expected".
- Auth's queued Discord sync can be minutes behind: every few hours `run_model_update` queues an `update_corp` per corporation (1,161 corporations in auth, about 940 waiting when looked at) and a member's `update_groups_for_user` waits behind what the workers already hold. The queue drained by itself within minutes. A command that should feel instant calls `DiscordUser.update_groups()` itself, as `/whops` does.
- Two role changes within seconds trip auth's own Discord rate limiter (`DiscordRateLimitExhausted`); wait and retry once.

**Owner by hand.** Tell Bern and Logan about `/whops add`, `/whops remove` and `/whops list`. `/radio on` if the radio was playing (the bot was restarted). Still open from the entry below: whether officers and CEOs get into `voice 3`, and allied CEOs into the member voice channels.

**Open.** As in the entries below.

**Next.** Nothing pending on the server.


---

## 2026-12-05 (10:45 UTC) — laptop session → any session

**Runbook / topic:** Discord and auth groups (`docs/design/membership.md`): the WH Operations section, and voice-move rights for officers, CEOs and directors (owner's asks of 5 December).

**Done.** (1) WH Operations: Discord role, auth group (hidden, internal, Family Member only, manual), private category with `#wh-operations` and `voice - WH Operations`, visible to the role and to Corp and Alliance Directors; Bern_Akiga and Logan_Grishnar added and synced. Script: `deploy/discord-admin/wh_operations_section.py`; ids and overwrites are in the change log of `docs/design/membership.md` (2026-12-05). (2) Voice moves: read-only check with `deploy/discord-admin/voice_move_rights.py`; the four roles already hold Move Members server-wide and it works in every voice channel a holder can join. Nothing was changed.

**Findings.**
- The first run of the WH script stopped after creating the role (auth's `guild_roles` returns Role objects, not dicts); fixed in the script, the second run made the rest. One role named WH Operations exists.
- To add someone to WH Operations: auth admin → Groups → WH Operations, or a session does it. Never by hand in Discord: the sync removes a role auth does not know about.
- Voice-move gaps that are really access questions, left for the owner: an allied CEO with the Family Friend state cannot join `voice - Mining` and `voice - PVP` and does not see `voice-4`; officers and CEOs do not see `voice 3` (Alliance Leadership) or the WH Operations voice channel.

**Owner by hand.** Decide whether officers and CEOs should get into `voice 3`, and allied CEOs into the member voice channels; a session then runs the script with `DRY_RUN = False`.

**Open.** As in the entries below.

**Next.** Nothing pending on the server.
