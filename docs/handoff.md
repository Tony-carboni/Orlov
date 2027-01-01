# Session handoff

Shared notebook between the **cloud session** and the **local session** (rule in `CLAUDE.md`, "Session handoff"). Newest entry on top. Each session pulls and reads the top entry before resuming, and writes a new entry, commits and pushes before the owner switches. No secrets, no fenced blocks.

---

## 2027-01-01 (07:55 UTC) — laptop session → any session

**Runbook / topic:** the PVP leaderboards in #zkillboard-leaderboards (new runbook 29).

**Done.**
- **New channel #zkillboard-leaderboards** in Info-panels, below #buyback-leaderboards, with the category's rights (Family Member and Family Friend read, only the bot writes). Made with deploy/discord-admin/zkillboard_leaderboards_channel.py.
- **New bot module pvpboard** (deploy/orlovbot/cogs/pvpboard.py, registered in auth_hooks.py, three ORLOVBOT_PVPBOARD_ settings at the end of conf/local.py; old files in ~/backups as orlovbot-auth_hooks.py.pre-pvpboard and local.py.pre-pvpboard). One post, refreshed every hour at a quarter to: four top-three lists (solo kills, kills involved, pods, flawless), the three most expensive kills (with zKillboard links) and losses (with the pilot), the alliance totals, two highlights (best hitchhike, biggest gang), four habits. Rolling 30 days, alliance-wide, alts under their auth main, losses to NPCs left out.
- Owner's decisions: alliance-wide, alts count for the main, no lists that name pilots for losing ("remove the wall of shame"), and after the first post the layout: section titles and spacing as on the other boards, ranks as 1. 2. 3., no emojis, no introduction line, and the lists of final blows and damage replaced by the most expensive kills and losses.
- Finding from December's killmails: on more than half of our kills our pilots did under half the damage (riding along on other groups' fleets). So "most expensive kill" counts only kills where we did at least half the damage, and the biggest ride-along is shown as "best hitchhike". "Kills involved" stays zKillboard's count.
- Layout lesson: in this post Discord draws a masked link in a list line as a link but in an ordinary paragraph as raw text, so every line with a link is a list line (noted in runbook 29). Checked by looking at the post in the owner's Discord window.
- The bot restarted three times (07:10, 07:13 and about 07:50 UTC).

**Open, waiting on the owner (unchanged).** The FW gatecamp fits for the draft doctrine page; which "arnold schwarzenegg" clip; whether the bot should DM a pilot whose auth login expired.

**Owner by hand.** /radio on (the bot restarted). Php Onzo and Yarvas Kouvo are on kills but not registered in auth; once their owners add them there, they count for their main on the board.

**Next for any session.** Nothing waiting on a session.

---

## 2026-12-31 (14:55 UTC) — laptop session → any session

**Runbook / topic:** Shipyard 0.46.2 (runbook 13 C): Mordunium on the Projects page.

**Done.**
- **Shipyard 0.46.2 is live** (commit e14d626 pinned; backup aa-db-2026-12-31-1445.sql.gz and requirements.txt.pre-0.46.2 in ~/backups; 199 tests; no migration; up -d and nginx at 14:48 UTC). The Projects page's price list holds **Compressed Mordunium in its four grades** (base, II, III, IV-Grade) under the highsec asteroid ores, with the usual three figures; the running projects have a Mordunium section that shows the four grades as missing until projects run; the grade filter has an IV-Grade button. Kernite, asked with it, was already there.
- First reading (Jita, 14:42 UTC, ISK a unit, base / II / III / IV): 90 % of Jita buy 14.65 / 16.11 / 14.54 / 17.68; 95 % of the minerals 10.66 / 11.10 / 11.76 / 12.31. **Jita's buy orders are above the mineral value for Mordunium**, so a project at 90 % of Jita buy pays more than the minerals bring; told the owner.
- Correction during the release: the pin command matched the Doctrines line as well; restored before the build (Doctrines stays 0.4.0 at da661c4). Runbook 13 C carries the warning.

**Open, waiting on the owner (unchanged).** The FW gatecamp fits for the draft doctrine page; which "arnold schwarzenegg" clip; whether the bot should DM a pilot whose auth login expired.

**Owner by hand.** /radio on (the bot restarted 14:48 UTC). Make the Mordunium projects in game.

**Next for any session.** Nothing waiting on a session.

---

## 2026-12-27 — laptop session → any session

**Runbook / topic:** WH Operations open to Family Friends (docs/design/membership.md); an answer on reading alliance fits.

**Done.**
- **WH Operations allows Family Friends.** The auth group's allowed states are now Family Member and Family Friend (owner: "Either family member or friend should be fine"). The role stays manual (/whops add by the leaders Bern Akiga and Logan Grishnar, or an admin); the Discord category looks at the role alone, so nothing changed on Discord. No bot restart: /whops reads the allowed states from the group.
- **Bern Akiga is back in WH Operations** (owner's instruction). He had lost it on 11 December when he became a Family Friend; Discord roles now Family Friend, WH Operations, corp_3GODS. Written to auth's group audit log.
- **Alliance fits cannot be read** (owner asked for a draft doctrine page from "the FW gatecamp fits I made"): EVE's API has personal character fittings only, no alliance or corporation fittings. Catherine Frey's 172 personal fittings were read; none is named as a gatecamp fit.

**Open, waiting on the owner.**
- The FW gatecamp fits: pasted in chat, or saved as personal fittings on Catherine Frey with "gatecamp" in the name. Then the doctrine is built on the Doctrines site as a hidden draft (is_active unticked).
- Which "arnold schwarzenegg" clip for the soundboard; whether the bot should DM a pilot whose auth login expired (both asked 19 December).

**Owner by hand.** /radio on if the radio is wanted (the bot last restarted 19 December 15:29 UTC).

**Next for any session.** Nothing waiting on a session.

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
