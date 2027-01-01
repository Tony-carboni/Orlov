"""PVP leaderboards: one board message in the channel named by ORLOVBOT_PVPBOARD_CHANNEL, refreshed every hour
(owner, 2026-12-31: "I want to incentivise PVP and do some leaderboards", approved from a mockup on 2027-01-01,
without the two boards that named pilots for losing). docs/runbooks/29-pvp-leaderboards.md

What it shows, over the last ORLOVBOT_PVPBOARD_DAYS days (30), for the alliances and corporations the kill feed
follows (ORLOVBOT_KILLFEED_ALLIANCE_IDS, ORLOVBOT_KILLFEED_CORPORATION_IDS):

- Four top lists of ORLOVBOT_PVPBOARD_TOP (3) players: most solo kills, most kills involved, pod collector
  (capsules killed) and flawless (most kills without a single PVP loss).
  Per player: a character registered in Alliance Auth counts for its main, as on the buyback leaderboard; an
  unregistered character stands on its own name.
- The killmails: the three most expensive kills (ship, value, link to zKillboard) and the three most expensive
  losses (ship, value, pilot). Owner, 2027-01-01: these replace the lists of final blows and damage dealt.
- The totals: kills, losses, ISK destroyed and lost, efficiency, players on a killmail.
- Highlights: the best hitchhike and the biggest gang.
- Habits: the hunting ground, the favourite victim, the most flown ship and the busiest day.

Rules the owner saw in the mockup:
- PVP only: a loss to NPCs (zKillboard's npc flag) is left out everywhere.
- "Kills involved" is zKillboard's count: every killmail with one of ours on it, however small the part.
- The most expensive kills only count kills where our pilots did at least OWN_SHARE (half) of the damage; a big kill
  of somebody else's fleet that one of ours got on with under HITCHHIKE_SHARE (a tenth) of the damage is the
  "best hitchhike" instead. The ISK destroyed total is zKillboard's and includes those.

Layout (owner, 2027-01-01): section titles and spacing as on the other boards, ranks as 1. 2. 3., no emojis, no
introduction line ("it is obvious this comes from zkill").

Where the data comes from: zKillboard's list of the alliance's killmails per calendar month (id, hash, value, npc
and solo flags; cached by Cloudflare for an hour) and, once per killmail, the killmail itself from EVE's public API.
What the board needs of each killmail is kept in the Django cache (redis), so an hourly round only reads the new
ones; the first round after a cache loss reads a few hundred.
"""

import asyncio
import datetime as dt
import logging
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import requests
from asgiref.sync import sync_to_async
from discord import Color, Embed
from discord.ext import commands, tasks

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from orlovbot.board import Board
from orlovbot.cogs.killfeed import ESI, HEADERS, ZKB, _names, _ours

logger = logging.getLogger(__name__)

TITLE = "PVP leaderboards, last 30 days"
STORE_KEY = "orlovbot:pvpboard:killmails"  # {killmail id: what the board needs of it}
PAGE_SIZE = 200  # zKillboard's page length; a shorter page is the last one
MAX_PAGES = 15
MAX_NEW_PER_ROUND = 1500  # killmails read from EVE's API in one round; the rest follows the next hour
CAPSULES = {670, 33328}  # Capsule, Capsule - Genolution 'Auroral' 197-variant
OWN_SHARE = 0.5
HITCHHIKE_SHARE = 0.1


def _cfg() -> dict:
    return {
        "days": int(getattr(settings, "ORLOVBOT_PVPBOARD_DAYS", 30) or 30),
        "top": int(getattr(settings, "ORLOVBOT_PVPBOARD_TOP", 3) or 3),
    }


def months_of(since: dt.datetime, until: dt.datetime) -> list:
    """[(year, month)] of every calendar month the period touches, oldest first."""
    out, y, m = [], since.year, since.month
    while (y, m) <= (until.year, until.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


# --- reading (network and cache only, no database: runs in a worker thread) ---------------------------------------------
def list_month(kind: str, entity_id: int, year: int, month: int) -> dict:
    """{killmail id: zKillboard's block} for one entity and calendar month, kills and losses."""
    found = {}
    for page in range(1, MAX_PAGES + 1):
        r = requests.get(f"{ZKB}/api/{kind}/{entity_id}/year/{year}/month/{month}/page/{page}/", headers=HEADERS, timeout=40)
        r.raise_for_status()
        rows = r.json()
        if not isinstance(rows, list):
            raise ValueError(f"unexpected answer: {str(rows)[:100]}")
        for row in rows:
            found[int(row["killmail_id"])] = row.get("zkb") or {}
        if len(rows) < PAGE_SIZE:
            break
        time.sleep(1.0)  # zKillboard asks for unhurried clients
    return found


def reduce_killmail(killmail: dict, zkb: dict, alliances: set, corporations: set) -> dict:
    """What the board needs of one killmail."""
    def ours(party):
        return party.get("alliance_id") in alliances or party.get("corporation_id") in corporations

    attackers = killmail.get("attackers") or []
    victim = killmail.get("victim") or {}
    top = max(attackers, key=lambda a: a.get("damage_done") or 0, default=None)
    return {
        "t": killmail["killmail_time"],
        "sys": killmail.get("solar_system_id"),
        "v": float(zkb.get("totalValue") or 0),
        "npc": bool(zkb.get("npc")),
        "solo": bool(zkb.get("solo")),
        "loss": ours(victim),
        "vic": {"c": victim.get("character_id"), "corp": victim.get("corporation_id"), "ally": victim.get("alliance_id"), "ship": victim.get("ship_type_id")},
        "players": sum(1 for a in attackers if a.get("character_id")),
        "dmg": sum(a.get("damage_done") or 0 for a in attackers),
        "ours": [{"c": a["character_id"], "ship": a.get("ship_type_id"), "d": a.get("damage_done") or 0, "fb": bool(a.get("final_blow")), "top": a is top}
                 for a in attackers if a.get("character_id") and ours(a)],
    }


def _detail(killmail_id: int, zkb: dict):
    r = requests.get(f"{ESI}/killmails/{killmail_id}/{zkb['hash']}/", headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()


def read_round(now: dt.datetime, days: int) -> dict:
    """Bring the store up to date and return it: {killmail id: reduced killmail} for the months the period touches.
    A month zKillboard gave no answer for keeps what the store already had of it."""
    alliances, corporations = _ours()
    since = now - dt.timedelta(days=days)
    store = cache.get(STORE_KEY) or {}
    listed, failed_months = {}, set()
    for year, month in months_of(since, now):
        for kind, entity_id in [("allianceID", a) for a in sorted(alliances)] + [("corporationID", c) for c in sorted(corporations)]:
            try:
                listed.update(list_month(kind, entity_id, year, month))
            except Exception as ex:  # noqa: BLE001
                logger.warning("PVP board: zKillboard gave no list for %s %s, %s-%02d: %s", kind, entity_id, year, month, ex)
                failed_months.add(f"{year}-{month:02d}")
            time.sleep(1.0)
    new_ids = [k for k in listed if k not in store and listed[k].get("hash")][:MAX_NEW_PER_ROUND]
    read = failed = 0
    if new_ids:
        def one(killmail_id):
            try:
                return killmail_id, reduce_killmail(_detail(killmail_id, listed[killmail_id]), listed[killmail_id], alliances, corporations)
            except Exception as ex:  # noqa: BLE001
                return killmail_id, ex

        with ThreadPoolExecutor(max_workers=6) as pool:
            for killmail_id, result in pool.map(one, new_ids):
                if isinstance(result, dict):
                    store[killmail_id] = result
                    read += 1
                else:
                    failed += 1
    # zKillboard revalues killmails now and then: the listed value and flags win over the stored ones
    for killmail_id, zkb in listed.items():
        if killmail_id in store and zkb:
            store[killmail_id].update(v=float(zkb.get("totalValue") or 0), npc=bool(zkb.get("npc")), solo=bool(zkb.get("solo")))
    # keep what is listed, and of a month that gave no answer what was there; the rest has left the period
    keep = {k: v for k, v in store.items() if k in listed or v["t"][:7] in failed_months}
    cache.set(STORE_KEY, keep, timeout=None)
    if read or failed or failed_months:
        logger.info("PVP board: %d killmails listed, %d read from EVE, %d failed, months without an answer: %s", len(listed), read, failed, sorted(failed_months) or "none")
    return keep


# --- the figures (database for the mains and the names: runs through sync_to_async) ------------------------------------
def _when(record: dict) -> dt.datetime:
    return dt.datetime.fromisoformat(record["t"].replace("Z", "+00:00"))


def _mains(character_ids) -> dict:
    """{character id: main character's name} for the characters registered in auth."""
    from allianceauth.authentication.models import CharacterOwnership

    out = {}
    for own in CharacterOwnership.objects.filter(character__character_id__in=list(character_ids)).select_related("character", "user__profile__main_character"):
        main = own.user.profile.main_character
        out[own.character.character_id] = main.character_name if main else own.character.character_name
    return out


def figures(store: dict, now: dt.datetime, days: int, mains: dict | None = None, names: dict | None = None) -> dict:
    """Everything the board shows. mains and names are looked up when not given (the tests give them)."""
    since = now - dt.timedelta(days=days)
    records = {k: r for k, r in store.items() if since <= _when(r) <= now}
    kills = {k: r for k, r in records.items() if not r["loss"] and r["ours"]}
    losses = {k: r for k, r in records.items() if r["loss"] and not r["npc"]}
    character_ids = {a["c"] for r in kills.values() for a in r["ours"]} | {r["vic"]["c"] for r in losses.values() if r["vic"]["c"]}
    if mains is None:
        mains = _mains(character_ids)
    other_ids = set()
    for r in records.values():
        other_ids |= {r["sys"], r["vic"]["ship"], r["vic"]["ally"], r["vic"]["c"]} | {a["ship"] for a in r["ours"]}
    if names is None:
        names = _names((character_ids - set(mains)) | other_ids)

    def person(character_id) -> str:
        return mains.get(character_id) or names.get(character_id) or f"pilot {character_id}"

    def name(entity_id, fallback="unknown") -> str:
        return names.get(entity_id) or fallback

    solo, involved, pods = Counter(), Counter(), Counter()
    systems, victims, flown, per_day = Counter(), Counter(), Counter(), Counter()
    for r in kills.values():
        people = {person(a["c"]) for a in r["ours"]}
        for p in people:
            involved[p] += 1
            if r["vic"]["ship"] in CAPSULES:
                pods[p] += 1
        if r["solo"] and r["players"] == 1:
            solo[person(r["ours"][0]["c"])] += 1
        systems[r["sys"]] += 1
        if r["vic"]["ally"]:
            victims[r["vic"]["ally"]] += 1
        for ship in {a["ship"] for a in r["ours"] if a["ship"] and a["ship"] not in CAPSULES}:
            flown[ship] += 1
        per_day[_when(r).date()] += 1
    lost_by = Counter(person(r["vic"]["c"]) for r in losses.values() if r["vic"]["c"])
    flawless = Counter({p: n for p, n in involved.items() if not lost_by.get(p)})

    def share(r) -> float:
        return sum(a["d"] for a in r["ours"]) / r["dmg"] if r["dmg"] else 0.0

    def kill_line(killmail_id, r) -> dict:
        return {"id": killmail_id, "ship": name(r["vic"]["ship"], "a ship"), "value": r["v"], "system": name(r["sys"], "unknown space"), "when": _when(r),
                "people": sorted({person(a["c"]) for a in r["ours"]}), "ours": len(r["ours"]), "players": r["players"],
                "victim": person(r["vic"]["c"]) if r["loss"] and r["vic"]["c"] else ""}

    own = {k: r for k, r in kills.items() if share(r) >= OWN_SHARE}
    rides = {k: r for k, r in kills.items() if share(r) < HITCHHIKE_SHARE and r["players"] > len(r["ours"])}
    by_value = lambda items: sorted(items, key=lambda kr: -kr[1]["v"])  # noqa: E731
    best = by_value(own.items())
    ride = max(rides.items(), key=lambda kr: kr[1]["v"], default=None)
    worst = by_value(losses.items())
    gang = max(kills.items(), key=lambda kr: (len(kr[1]["ours"]), kr[1]["v"]), default=None)
    destroyed, lost = sum(r["v"] for r in kills.values()), sum(r["v"] for r in losses.values())
    top1 = lambda counter: counter.most_common(1)[0] if counter else None  # noqa: E731
    return {
        "since": since, "until": now,
        "boards": {"solo": solo.most_common(), "involved": involved.most_common(),
                   "pods": pods.most_common(), "flawless": flawless.most_common()},
        "totals": {"kills": len(kills), "losses": len(losses), "destroyed": destroyed, "lost": lost,
                   "efficiency": 100.0 * destroyed / (destroyed + lost) if destroyed + lost else None, "players": len(involved)},
        "top_kills": [kill_line(*kr) for kr in best[:10]],
        "top_losses": [kill_line(*kr) for kr in worst[:10]],
        "hitchhike": kill_line(*ride) if ride and (not best or ride[1]["v"] > best[0][1]["v"]) else None,
        "gang": kill_line(*gang) if gang and len(gang[1]["ours"]) >= 2 else None,
        "system": (name(top1(systems)[0], "unknown space"), top1(systems)[1]) if systems else None,
        "victim": (name(top1(victims)[0]), top1(victims)[1]) if victims else None,
        "flown": (name(top1(flown)[0], "a ship"), top1(flown)[1]) if flown else None,
        "day": top1(per_day),
    }


# --- the embed ----------------------------------------------------------------------------------------------------------
def _isk(value: float) -> str:
    value = float(value or 0)
    if value >= 1e9:
        return f"{value / 1e9:,.2f} B"
    if value >= 1e6:
        return f"{value / 1e6:,.0f} M"
    return f"{value / 1e3:,.0f} k"


def _count(value) -> str:
    return f"{value:,}"


# Coloured text exists in Discord only inside an "ansi" code block; the other boards use the same palette.
GREEN, RED, YELLOW, RESET = "\u001b[1;32m", "\u001b[1;31m", "\u001b[1;33m", "\u001b[0m"
NL = "\n"


def _table(rows: list, top: int, fmt=_count) -> str:
    """A ranked table in an ansi code block, as on the buyback leaderboard: the name in bold green, the figure right-aligned."""
    rows = rows[:top]
    if not rows:
        return "```ansi" + NL + "nobody yet" + NL + "```"
    width = max(len(name) for name, _ in rows)
    figures_ = [fmt(value) for _, value in rows]
    right = max(len(f) for f in figures_)
    lines = [f"{i}. {GREEN}{name:<{width}}{RESET}  {figure:>{right}}" for i, ((name, _), figure) in enumerate(zip(rows, figures_), 1)]
    return "```ansi" + NL + NL.join(lines) + NL + "```"


def _people(names: list) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if len(names) <= 3 else f"{names[0]}, {names[1]} and {len(names) - 2} more"


def _pairs(rows: list) -> str:
    """Label and value lines in an ansi code block: the label padded to one column, the value in its colour, a plain note after it."""
    width = max(len(label) for label, _, _, _ in rows) + 3
    lines = [f"{label:<{width}}{colour}{text}{RESET}" + (f"  ({note})" if note else "") for label, text, colour, note in rows]
    return "```ansi" + NL + NL.join(lines) + NL + "```"


def build_embed(data: dict, top: int) -> Embed:
    """The board in the house style of the other boards (owner, 2027-01-01: "use spacing, section titles", "excessive use of
    emojis", ranks as 1. 2. 3., no introduction): everything in the description, '## ' section titles, '### ' titles over
    ansi tables. The kills are plain numbered lines, because a link does not work inside a code block; the losses follow them."""
    embed = Embed(title=TITLE, colour=Color.red())
    t = data["totals"]
    if not t["kills"] and not t["losses"]:
        embed.description = "No kills or losses in this period yet."
        return embed
    b = data["boards"]
    parts = ["## Top pilots"]
    for title, rows in (("Most solo kills", b["solo"]), ("Most kills involved", b["involved"]),
                        ("Pod collector", b["pods"]), ("Flawless: kills, no losses", b["flawless"])):
        parts += [f"### {title}", _table(rows, top)]
    if data["top_kills"] or data["top_losses"]:
        parts.append("## Top killmails")
    if data["top_kills"]:
        parts += ["### Most expensive kills"]
        parts += [f"{i}. **{k['ship']}** - {_isk(k['value'])} - [zKillboard]({ZKB}/kill/{k['id']}/)" for i, k in enumerate(data["top_kills"][:top], 1)]
    if data["top_losses"]:
        parts += ["### Most expensive losses"]
        parts += [f"{i}. **{k['ship']}** - {_isk(k['value'])} - {k['victim'] or 'unknown pilot'}" for i, k in enumerate(data["top_losses"][:top], 1)]
    efficiency = f"{t['efficiency']:.0f} %" if t["efficiency"] is not None else "n/a"
    parts += ["## Alliance totals", _pairs([
        ("Kills", f"{t['kills']:,}", GREEN, ""), ("Losses", f"{t['losses']:,}", RED, ""),
        ("ISK destroyed", _isk(t["destroyed"]), GREEN, ""), ("ISK lost", _isk(t["lost"]), RED, ""),
        ("Efficiency", efficiency, YELLOW, ""), ("Players on a kill", f"{t['players']:,}", YELLOW, "")])]
    # List items, not paragraphs: seen on 2027-01-01, Discord draws a masked link in a list item of this description as a link
    # and the same link in a paragraph of it as raw text.
    highlights = []
    if data["hitchhike"]:
        k = data["hitchhike"]
        highlights.append(f"- **Best hitchhike:** {k['ship']} - {_isk(k['value'])} - {_people(k['people'])}, "
                          f"{k['ours']} of {k['players']} pilots - [zKillboard]({ZKB}/kill/{k['id']}/)")
    if data["gang"]:
        k = data["gang"]
        highlights.append(f"- **Biggest gang:** {k['ours']} of ours on one {k['ship']} - {k['system']}, {k['when']:%d %b} - "
                          f"[zKillboard]({ZKB}/kill/{k['id']}/)")
    if highlights:
        parts += ["## Highlights"] + highlights
    habits = []
    if data["system"]:
        habits.append(("Hunting ground", data["system"][0], YELLOW, f"{data['system'][1]:,} kills"))
    if data["victim"]:
        habits.append(("Favourite victim", data["victim"][0], YELLOW, f"{data['victim'][1]:,} kills"))
    if data["flown"]:
        habits.append(("Most flown ship", data["flown"][0], YELLOW, f"on {data['flown'][1]:,} kills"))
    if data["day"]:
        habits.append(("Busiest day", f"{data['day'][0]:%d %b}", YELLOW, f"{data['day'][1]:,} kills"))
    if habits:
        parts += ["## Habits", _pairs(habits)]
    embed.description = NL.join(parts).strip()[:4096]
    embed.set_footer(text="PVP only: losses to NPCs are left out. Refreshed every hour from zKillboard.")
    return embed


class PvpBoard(commands.Cog):
    """The PVP leaderboards, kept up to date every hour."""

    def __init__(self, bot):
        self.bot = bot
        self.board = Board(bot, TITLE, "ORLOVBOT_PVPBOARD_CHANNEL")
        self._busy = False

    @commands.Cog.listener()
    async def on_ready(self):
        if not self.hourly.is_running():
            self.hourly.start()
        asyncio.create_task(self.refresh())  # a restart redraws the board; not awaited, the first read can take minutes

    def cog_unload(self):
        self.hourly.cancel()

    async def refresh(self):
        if self._busy or self.board.get_channel() is None:
            return
        self._busy = True
        try:
            cfg = _cfg()
            now = timezone.now()
            store = await asyncio.to_thread(read_round, now, cfg["days"])
            data = await sync_to_async(figures)(store, now, cfg["days"])
            await self.board.update(build_embed(data, cfg["top"]))
        except Exception:
            logger.exception("PVP board update failed")
            self.board.reset()
        finally:
            self._busy = False

    @tasks.loop(time=[dt.time(h, 45, tzinfo=dt.timezone.utc) for h in range(24)])
    async def hourly(self):
        await self.refresh()


def setup(bot):
    bot.add_cog(PvpBoard(bot))
