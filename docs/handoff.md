# Session handoff

Shared notebook between the **cloud session** and the **local session** (rule in `CLAUDE.md`, "Session handoff"). Newest entry on top. Each session pulls and reads the top entry before resuming, and writes a new entry, commits and pushes before the owner switches. No secrets, no fenced blocks.

---

## 2026-11-28 (15:45 UTC) — laptop session → any session

**Runbook / topic:** Discord, category Member channels (owner's asks of 28 November): a `#wormhole` channel, and trade as a threads-only channel.

**Done.** Through the bot's token from the Django shell, as in `deploy/discord-admin/`. (1) `#wormhole` (text, id `1576259543799828580`) created with the overwrites of `#alliance-chat`, in sync with the category. (2) Trade: Discord cannot convert a text channel, so a **forum channel** `#trade` (id `1576260338146476054`) was created with the same overwrites: one post per listing, the talk inside the post; post guidelines set, tags WTS, WTB and Closed, list view, newest first. The old text channel (id `1555298172887109742`, 51 messages, 2 running threads) was kept, renamed `#trade-old` and made read-only for Family Member (Send Messages and Create Threads denied; Send Messages in Threads left on so the two running threads can finish). Nothing was deleted and no message was posted.

**Findings.**
- The server is not a Community server; forum channels work without it.
- The Family Member overwrite on the category Member channels allows Mention Everyone, so any member can ping `@everyone` in those channels. Left as it is; the owner's call.
- Order in the category after Discord renumbered: alliance-chat, wormhole, faction-warfare, mining-and-industry, trade, trade-old.

**Owner by hand.** Tell the members that listings now go in the `#trade` forum. Delete `#trade-old` when its two threads are done, or say so and a session does it.

**Open.** As in the entry below.

**Next.** Nothing pending on the server.


---

## 2026-11-28 (06:50 UTC) — laptop session → any session

**Runbook / topic:** runbook 13 section C: Shipyard 0.42.0, the Mail tab (owner's ask of 28 November: read his EVE mail outside the game, on the Shipyard).

**Done.** Built, tested and released; the release note in runbook 13 C has the detail. New: `services/mail.py` (headers per character with paging by `last_mail_id`, labels and mailing lists, sender names through `/universe/names/` with a split-on-404 fallback and a month's cache, `clean_body`, `read`), views `mail_view` and `mail_body` (both behind `access.allows("mail")`, so full-access members only), `templates/shipyard/mail.html`, `static/shipyard/mail.js`, the nav entry, `mail` in `access.ALL_TABS`, two cache settings, 15 tests (179 in total). No model, no migration, no beat entry. Server: commit `8600cb3` pinned, backup `aa-db-2026-11-28-0640.sql.gz`, build, collectstatic from the new image, `up -d`, nginx; the page answers 200 for the owner with 312 rows, the script is served, a visitor is sent to the SSO login, the bot found its boards again and reports the radio patch active.

**Findings.**
- Privacy rule built in and tested: a member reads only the mail of characters on their own account, through their own token; nothing is stored; no director, manager or superuser view exists. Keep it that way unless the owner says otherwise.
- The live dry run printed counts only (no subjects, senders or bodies); do the same in later sessions.
- `makemigrations shipyard --check` reports a pending index rename on `LpSnapshot` (`shipyard_lp_charact_6b1f2e_idx` → `…_00de85_idx`). It predates this release and was not touched; harmless at runtime, worth a small migration when the LP log is next worked on.
- Test settings for a run before collectstatic: override `STORAGES["staticfiles"]` with the plain `StaticFilesStorage`, or the manifest storage raises on a new static file.
- One of the owner's 11 characters has no token with the mail scope; the page names it.

**Owner by hand.** Open https://shipyards.orlovfamily.space/shipyard/mail/ and look. `/radio on` if the radio was playing (the rollout restarted the bot).

**Open.** Everything open from the 27 November entry (the five projects without a delivery office, the structures token, proof that the radio survives a member leaving) and from the earlier entries.

**Next.** Whichever session the owner opens: nothing pending on the server.


---

## 2026-11-27 (20:40 UTC) — laptop session → any session

**Runbook / topic:** runbook 21 (radio in comms): the radio went silent; and a read-only check of the corporation projects' delivery office (26 November).

**Done.**
- **Radio fixed.** Owner: "the radio bot does not seem to be playing music". The bot's voice log showed the cause to the second: at 20:27:06 a member left `Voice - music & relax` (voice op 13), after which no heartbeat was answered any more and the heartbeats stopped at 20:28:00; `/radio on` at 20:31 then "played" into the dead connection. py-cord 2.8.1 (the latest release, so nothing to upgrade to) raises an AttributeError in `VoiceClient._remove_ssrc` whenever a member leaves while the bot is only playing (`self._reader` is the MISSING sentinel), and that kills the voice websocket's poll task without a log line. Reproduced in a fresh process in the bot container. `deploy/orlovbot/cogs/radio.py`: the method is replaced at import by a guarded one (only while the unguarded line is there), `/radio on` drops a dead connection before reusing it, and the once-a-minute check reconnects and restarts the station when the poll task has ended. Installed on the server (old file: `~/backups/radio.py.pre-leave-crash-fix`), only the bot restarted, all 12 modules loaded, boards found, log line "py-cord's member-leave crash patched". Runbook 21 troubleshooting has the row.
- **Projects check (26 November, nothing changed).** Of the 28 active corporation projects, 23 deliver to the office in Piekura - Freeport Giant Mini-Mart (office 1055911110036); five carry no office in EVE's record (brim bitumen, brim zeolites, compressed scordite III, scordite, veldspar II; read as "any corporation office", not confirmed in game). The corp has three offices: Piekura Mini-Mart, Isikano - Orlov Family Facilities, Sobaseki - T2 Refinery. Office → station comes from the corp assets (`OfficeFolder` rows: item_id = office, location_id = structure).

**Findings.**
- The bot logs "Structure board: could not read structure profiles from EVE: no valid structures token" at every check (287 times in two days). The board still posts; the profile line is what is missing. Not touched; needs the structure owner's token renewed (Structures → Add Owner) if the profile names matter.
- Not yet proven with a real listener: that the music survives a member leaving. The next time somebody leaves the music channel while the radio plays, the bot's log should keep showing heartbeat answers.

**Owner by hand.** `/radio on` in the music channel (the restart ended the dead session). Fix the five projects' delivery office in the client if they should be Piekura only.

**Open.** Everything open from the earlier entries (the mapper decision, the planned fleets rollout, the Fractured Skies cron lines, PARXU's one-off).

**Next.** Whichever session the owner opens: nothing pending on the server.


---

## 2026-11-21 (18:50 UTC) — desktop session (PC) → any session

**Runbook / topic:** membership design changelog: Parallax Ultima [PARXU], Family Member and CEO for Auroraee and Raistlin Kano (owner's ask of 21 November).

**Done.** Both authed today as Family Friend with the auto-group corp_PARXU (Parallax Ultima, corp 98846666, founded 14 October, 15 members, in-game CEO Raistlin Kano). ESI lists three corporations inside ORLOV (OARMI, MONO1, Wartorn Industries) and PARXU is not among them, so the alliance rule cannot give them Family Member; as with Go Browns on 6 October a one-off was made, per character this time: Auroraee and Raistlin Kano were added to the Family Member state's character list (not the corp), and both users were added to the CEO group. Discord followed at once: roles CEO, Family Member and corp_PARXU, nicknames [PARXU] Auroraee and [PARXU] Raistlin Kano; the CEO group holds tony, ThatOneClone, Auroraee and Raistlin_Kano. Backup aa-db-2026-11-21-1846 first. Recorded in docs/design/membership.md (corp table and changelog).

**Findings.** Wartorn Industries (corp 98701264) is in ORLOV per ESI but has no row in the membership design's entity table; worth a look when a session next touches the table.

**Owner by hand.** Nothing. Tell the two CEOs the CEO onboarding guide exists (docs/guides/corp-ceo-onboarding.md: the Corp Stats / Member Audit token) if PARXU is joining.

**Open.** When ESI shows PARXU inside ORLOV: take the two characters off the Family Member state's character list so membership follows the alliance. Everything open from the 19 November entry (the mapper decision, the planned fleets rollout, the Fractured Skies cron lines, the earlier items).

**Next.** Whichever session the owner opens: nothing pending on the server.

---

## 2026-11-25 (09:30 UTC) — desktop session (PC) → any session

**Runbook / topic:** Shipyard 0.41.0, the Projects page (runbook 13 C); earlier the same session: the blacklist (runbook 25), the leadership board (24), the leaderboards' ice total (20), the juicy feed's structure bar (18).

**Done.** Shipyard 0.41.0: a Projects page at /shipyard/projects/board/ for the new permission projects_access (migration 0040), tab "Projects": the running projects fullest first with a progress bar and a Nearly full flag from 75 % (SHIPYARD_PROJECTS_NEARLY_PCT), the projects completed in the last 30 days with a Completed flag, and the ores the projects buy (highsec R4 moon ores, highsec asteroid ores with the II and III grades, ice; compressed) at Jita 4-4's best buy, ice fixed at 150,000 a block (SHIPYARD_PROJECTS_ICE_ISK). 0.41.1 the same morning: the ore prices are 90 % of that buy order (SHIPYARD_PROJECTS_BUY_PCT), the only value shown; ice is Compressed White Glaze only; the running projects sit in a section per ore family with every grade without a project shown as Missing; search and tick filters on both lists (projects_board.js); the percentage in white over the bar. 0.41.2: a price flag per running project, the reward per unit against Jita's best buy, Remake below 80 % or above 100 % (SHIPYARD_PROJECTS_PRICE_LOW_PCT, _HIGH_PCT; 85 and 95 for an hour), ice excluded; the Completed section dropped, a full project stays in its family flagged Full until EVE closes it. 0.41.3: band 80 to 100. 0.41.4: a "Read the projects now" button on the page (two-minute cooldown; ESI does not cache the project routes, the hourly beat at :25 is our choice); the running table trimmed to item, filled, still wanted, reward, vs Jita buy, flags; Kernite and Pyroxeres priced too (0.41.5). 0.41.6: an "Every scope" button on the character picker, because a Member Audit token counts as full access and the picker never asked for the wider set; the owner can now give Catherine Frey the corporation titles scope for the Projects Officer title check. The hourly price refresh now covers those 24 ore types. services/projectsboard.py, template projects_board.html, 162 tests. Released per runbook 13 C (see the release note there for the backup and the pin). The permission sits on the auth groups OARMI Officer and OARMI Director (owner's rule: whoever sees #oarmi-officers, with all their registered alts; the two roles that see the channel are driven by those groups), so the six officers, Hamu and tony; the officers see only this page and the character picker on the front door.

**Findings.** A member with a limited permission who opens another Shipyard page is sent to their own tab (302), not refused (403); the test asserts the gate through access.allowed_url_names instead.

**Owner by hand.** Open the Projects tab once; tell the officers it exists (front door, shipyards.orlovfamily.space, EVE login). Decide who else gets projects_access (auth admin → Groups → the group → permissions, or ask a session).

**Open.** `makemigrations --check` on the server wants a migration for Shipyard that only renames an auto-named index on LpSnapshot (shipyard_lp_charact_6b1f2e_idx to _00de85_idx; Django's naming changed, nothing in our models): harmless, add it with the next release that has a migration anyway. Everything of the 21 November entry (the mapper, the planned fleets rollout, the Fractured Skies check, the older items).

**Next.** Whichever session the owner opens: nothing pending on the server.
