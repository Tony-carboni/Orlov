# Session handoff

Shared notebook between the **cloud session** and the **local session** (rule in `CLAUDE.md`, "Session handoff"). Newest entry on top. Each session pulls and reads the top entry before resuming, and writes a new entry, commits and pushes before the owner switches. No secrets, no fenced blocks.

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
