# Session handoff

Shared notebook between the **cloud session** and the **local session** (rule in `CLAUDE.md`, "Session handoff"). Newest entry on top. Each session pulls and reads the top entry before resuming, and writes a new entry, commits and pushes before the owner switches. No secrets, no fenced blocks.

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


---

## 2026-12-04 (20:15 UTC) — laptop session → any session

**Runbook / topic:** runbook 13 section C: Shipyard 0.43.0, Update LP in stock on Finance (owner's ask of 4 December: a button to update the LP in store by hand).

**Done.** Built, tested and released; the release note in runbook 13 C has the detail. `LpDonation` got `counted` and a signed `units` (migration 0041); `services/books.py` got `count_lp`, `lp_in_books`, the "LP counted in the wallet" movement, the `counted` kind in the LP log and `lp_last_count`; view `finance_lp_count` (POST, `manage_shipyard` only) at `/shipyard/finance/lp/count/`; the form is `templates/shipyard/_lp_count_form.html`, included on Finance and on the corporation LP log. Three new tests, 182 in total. Server: commit `aafb736` pinned, backup `aa-db-2026-12-04-2004.sql.gz`, build, migrate, `up -d`, nginx. Checked live, read-only: both pages answer 200 for the owner with the button and the form, the books' figure in the form is 2,016,953 LP, a visitor is sent to the SSO login, a member without `manage_shipyard` gets 403, no count was posted.

**Findings.**
- A live sheet now reads the LP donations register up to the present moment instead of up to the journal's last line, so a count (and a donation entered for today) shows at once. Stock batches still wait for the journal; `lp_in_books` allows for that.
- `makemigrations shipyard --check` still reports only the old pending index rename on `LpSnapshot`; left alone again.
- Earlier the same day, read-only: Crank Mann (auth user `Crank_Mann`, Discord `crankman88`) is no longer in the Discord server; no kick or ban in the audit log, so he left by himself. He is still in OARMI and a Family Member in auth. Nothing was changed.

**Owner by hand.** Open the corporation wallet in game, the LP tab, read the State Protectorate figure, then Finance → Update LP in stock and type it. `/radio on` if the radio was playing (the rollout restarted the bot).

**Open.** As in the entries below.

**Next.** Nothing pending on the server.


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
