# Session handoff

Shared notebook between the **cloud session** and the **local session** (rule in `CLAUDE.md`, "Session handoff"). Newest entry on top. Each session pulls and reads the top entry before resuming, and writes a new entry, commits and pushes before the owner switches. No secrets, no fenced blocks.

---

## 2026-12-19 (15:50 UTC) — laptop session → any session

**Runbook / topic:** a server performance check, the server memory watch (new runbook 28), the CEO role for Q-DEC, why the bot removed Braadslee from Discord, four Arnold clips on the soundboard.

**Done.**
- **Performance check (read-only).** The server runs smoothly and needs no upgrade now: CPU 95 % idle on average over nine days, disk 52 % used, pages answer in 45 to 70 ms, the task queue is empty, no out-of-memory kills, the nightly backup ran. **Memory is the one tight resource**: 3.1 of 3.9 GB in use, 620 to 800 MB available, no swap. Worker restarts are the built-in 500 MB health check, by design. The week's error lines are EVE API timeouts around downtime, Member Audit tripping on EVE's status page on 16 and 18 December, anonymous visitors redirected to login, and Discord refusing to rename the server owner.
- **Server memory watch is live (runbook 28).** New bot module orlovbot.cogs.serverwatch (owner: "give me a heads up when you see the memory becoming not enough, so I can upgrade the server"): a check every 10 minutes, a DM to the owner when available memory stays under 400 MB for an hour (once a day) or under 200 MB for 20 minutes (once per six hours), fallback in #oarmi-directors; /server shows the figures (Alliance Director). Installed 15:27 UTC, bot restarted 15:29 UTC, the module is listed in the bot's log and the first reading is stored. No change in conf/local.py.
- **php3ch0 Isu is in the CEO group** (owner's instruction). CEO of Q-DEC (3 members, in the alliance, EVE confirms it); Discord role CEO followed. Recorded in docs/design/membership.md.
- **Braadslee (read-only finding).** The bot removed him from Discord on 7 December 22:29 UTC, three days before he left OARMI (10 December, to The Golden Marauder Horde). Cause: at the four-hourly ownership check EVE refused the token auth held for his character (Member Audit reported the same at 22:02), auth dropped the character from his account, the account fell to Guest, and Guest is removed from the server by design. Had the token stayed valid he would have become Family Friend on the 10th and stayed. Why EVE refused the token cannot be read any more (the logs of that day are gone). He is back in the Discord since 18 December without roles; his auth account is still Guest with no character. Fourteen accounts dropped to Guest this way since 1 November. Checked on the owner's question whether leavers normally stay authed: yes. Of 30 accounts that stopped being Family Member since 2 October, 20 became Family Friend and kept their login (Bern Akiga among them); 10 fell to Guest, each while auth still saw them as a member, so leaving was never the trigger. For the three drops whose logs still exist (Hecates 13 December, Nicolette III and Tsuyooo 18 December) EVE answered auth's token refresh with invalid_grant, "Invalid refresh token. Token missing/expired", on a single attempt with no second refresh racing it: the token was revoked on EVE's side (the pilot removing the app or an account-level change). Nothing changed in auth.
- **Soundboard.** Four clips from myinstants.com added through the bot on the owner's pick: Get to da choppa (shortened from 6.2 to 5.15 seconds, 12 % faster, to fit Discord's limit), Commando, Arnold take no shit, Arnold ballsy. 8 of 24 slots in use.

**Not done / open.**
- The fifth clip the owner named, "arnold schwarzenegg", matches several clips on the site; asked which one.
- Offered, not done: clearing 27 GB of Docker build cache. Needs sudo, so the owner's: 46 pending system updates with a restart required (78 days up), and a swap file.

**Owner by hand.**
- /radio on (the bot restarted 15:29 UTC).
- Braadslee: log in at auth.orlovfamily.space with the character, then Services → Discord → activate; he becomes Family Friend.
- Try /server in Discord.

**Next for any session.** Nothing waiting on a session. Older open items stand: the mapper, the planned fleets rollout, Fractured Skies, PARXU, the pending LpSnapshot index-rename migration.

---

## 2026-12-13 (16:10 UTC) — laptop session → any session

**Runbook / topic:** Shipyard 0.46.0 and 0.46.1 (runbook 13 C): construction components on the dashboard as type Materials; before it a character update in auth.

**Done.**
- **Shipyard 0.46.1 is live** (commit 460cdcd pinned, after 0.46.0 at 40f660e the same hour; backups aa-db-2026-12-13-1553.sql.gz and aa-db-2026-12-13-1604.sql.gz, requirements.txt.pre-0.46.0 and .pre-0.46.1 in ~/backups; 199 tests; no migration; collectstatic; up -d and nginx, each twice). The dashboard lists the **Auto-Integrity Preservation Seal** and the **Life Support Backup Unit** as things to build, type **Materials**, hull **Component** (owner: "keep an eye on general profitability of building them vs buying them"). Rows are per blueprint run of 3 units, from a blueprint original at ME 10 / TE 20 that costs nothing per run; a badge says **build saves** or **buy saves** against Jita's lowest sell. Details in the release note in runbook 13 and in the plugin's README.
- 0.46.1 corrected 0.46.0 before the owner saw it: build figures for these rows come from a 100-run job divided back to one run, because one run alone rounds the ME saving away.
- First reading (Isikano Raitaru, 16:08 UTC, per run of 3): Seal 120.3 k to make against 153.1 k to buy; Life Support Backup Unit 212.8 k against 272.2 k. Both cheaper made.
- **Minerva Wolfynx** (registered 13 December, owner: "she joined orlov today"): auth still held her NPC corporation; auth's own character update run for her alone at 13:17 UTC. Now Orlov Arms International, state Family Member, group corp_OARMI, Discord roles Family Member and corp_OARMI, nickname with the OARMI ticker.

**Findings.**
- Nobody in auth owns either component blueprint; the ME 10 / TE 20 on these rows is an assumption (a researched original). An unresearched original gives less: the detail page's simulation shows any ME.
- The two items are added by a list in the code (constants.MATERIAL_TYPE_IDS) plus the loader command with --materials-only; another component is a line there and a release.

**Owner by hand.** `/radio on` if the radio was playing (the bot restarted with the releases, last at 16:06 UTC). Still open: look at the Entropic tab and the proposals in the entries below.

**Open.** As in the entries below.

**Next.** Nothing pending on the server.


---

## 2026-12-13 (12:15 UTC) — laptop session → any session

**Runbook / topic:** Shipyard 0.45.1 (runbook 13 C): the reward against the 95 % price on the Projects page.

**Done.**
- **Shipyard 0.45.1 is live** (commit 897dfbe pinned; backup aa-db-2026-12-13-1211.sql.gz and requirements.txt.pre-0.45.1 in ~/backups; 197 tests; no migration, no static files; up -d, nginx). The running projects on the Projects page carry a column **Reward vs 95 %** right after "95 % of minerals": the reward per unit as a percentage of that price (owner: "if the 95% price is 100, and the contract is paying 90, list it as 90%"). Release note in runbook 13, a paragraph in the plugin's README.
- Live check as the owner (12:14 UTC): 25 of 26 running projects have a figure, from 74.5 % (Compressed Omber II-Grade) to 103.2 % (Compressed Scordite III-Grade); the one without is no ore.

**Findings.** None.

**Owner by hand.** `/radio on` if the radio was playing (the bot restarted with the release, 12:13 UTC). Still open: look at the Entropic tab (entry below) and the proposals in the entries below.

**Open.** As in the entries below.

**Next.** Nothing pending on the server.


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
