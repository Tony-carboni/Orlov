"""Inactive members: a weekly report to the directors of every corporation character not seen online
for ORLOVBOT_INACTIVE_DAYS (90) days or more, with the main each known alt belongs to (owner,
2026-12-08: "set up a weekly report to post in #oarmi-directors; list all characters that have not
been online for more than 90 days; if they are known alts, list the main they belong to").

Sources, in order:
1. EVE's member tracking (/corporations/{id}/membertracking/, scope esi-corporations.track_members.v1,
   a director's token): the last logon of every member of the corporation, registered or not.
2. Without such a token, Member Audit's login records: only the characters registered there carry a
   date; the others are listed as "no data", and the footer says which source was used.
The main of a character comes from auth (the account's main character) or, for characters not in
auth, from ORLOVBOT_KNOWN_ALTS (docs/reference/known-alts.md on the server side).

Posted every ORLOVBOT_INACTIVE_WEEKDAY (0 = Monday) at ORLOVBOT_INACTIVE_HOUR EVE in
ORLOVBOT_INACTIVE_CHANNEL, also when the list is empty; the ISO week of the last report is kept in
the Django cache, so a restart later in the week posts a missed report once and never repeats one.
/inactive (Alliance Director) runs the same report privately.

docs/runbooks/27-inactive-members.md
"""

import datetime as dt
import logging

import discord
import requests
from asgiref.sync import sync_to_async
from discord import Color, Embed
from discord.ext import commands, tasks

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)

TITLE = "Members not seen online for {days}+ days"
CACHE_KEY = "orlovbot:inactive:last_week"  # "YYYY-Www" of the last weekly report
ADMIN_ROLE = "Alliance Director"
TRACK_SCOPE = "esi-corporations.track_members.v1"
ESI = "https://esi.evetech.net/latest"
UA = "orlovbot inactive members"
ESC = chr(27)
NL = chr(10)
COLOURS = {"red": "1;31", "orange": "1;33", "white": "1;37", "grey": "0;37"}


def _setting(name, default):
    return getattr(settings, name, default)


def _days() -> int:
    return int(_setting("ORLOVBOT_INACTIVE_DAYS", 90))


def _corp_id() -> int:
    return int(_setting("ORLOVBOT_INACTIVE_CORP_ID", getattr(settings, "SHIPYARD_PROJECTS_CORP_ID", 98843356)))


def _weekday() -> int:
    return int(_setting("ORLOVBOT_INACTIVE_WEEKDAY", 0))


def _hour() -> int:
    return int(_setting("ORLOVBOT_INACTIVE_HOUR", 8))


def _known_alts() -> dict:
    return {str(k).lower(): str(v) for k, v in (_setting("ORLOVBOT_KNOWN_ALTS", None) or {}).items()}


def week_key(now) -> str:
    y, w, _ = now.isocalendar()
    return f"{y}-W{w:02d}"


def tracking_token():
    """A valid director token of the corporation with the member-tracking scope, or None."""
    from allianceauth.eveonline.models import EveCharacter
    from esi.models import Token

    ids = list(EveCharacter.objects.filter(corporation_id=_corp_id()).values_list("character_id", flat=True))
    return Token.objects.filter(character_id__in=ids).require_scopes([TRACK_SCOPE]).require_valid().order_by("-created").first() if ids else None


def _names(ids) -> dict:
    out = {}
    ids = [int(i) for i in ids]
    for i in range(0, len(ids), 500):
        r = requests.post(f"{ESI}/universe/names/", params={"datasource": "tranquility"}, json=ids[i:i + 500], headers={"User-Agent": UA}, timeout=30)
        r.raise_for_status()
        out.update({n["id"]: n["name"] for n in r.json()})
    return out


def from_tracking(token) -> list:
    """[{character_id, name, last_login}] for every member of the corporation, per EVE's member tracking."""
    r = requests.get(f"{ESI}/corporations/{_corp_id()}/membertracking/", params={"datasource": "tranquility"},
                     headers={"Authorization": f"Bearer {token.valid_access_token()}", "User-Agent": UA}, timeout=30)
    r.raise_for_status()
    rows = r.json()
    names = _names([m["character_id"] for m in rows])
    out = []
    for m in rows:
        last = m.get("logon_date")
        last = dt.datetime.fromisoformat(last.replace("Z", "+00:00")) if last else None
        out.append({"character_id": m["character_id"], "name": names.get(m["character_id"], str(m["character_id"])), "last_login": last})
    return out


def from_memberaudit() -> list:
    """[{character_id, name, last_login}] for the corporation's characters auth knows; only Member Audit's have a date."""
    from allianceauth.eveonline.models import EveCharacter

    try:
        from memberaudit.models import Character, CharacterOnlineStatus
    except Exception:  # noqa: BLE001
        Character = CharacterOnlineStatus = None
    out = []
    for c in EveCharacter.objects.filter(corporation_id=_corp_id()).order_by("character_name"):
        last = None
        if Character is not None:
            ma = Character.objects.filter(eve_character=c).first()
            st = CharacterOnlineStatus.objects.filter(character=ma).first() if ma else None
            last = st.last_login if st else None
        out.append({"character_id": c.character_id, "name": c.character_name, "last_login": last})
    return out


def belongs_to(character_id: int, name: str) -> str:
    """'main', 'alt of X' (auth account, or the known-alts list), or 'not in auth'."""
    from allianceauth.authentication.models import CharacterOwnership

    own = CharacterOwnership.objects.filter(character__character_id=character_id).select_related("user__profile__main_character").first()
    if own:
        main = own.user.profile.main_character
        if main is None or main.character_id == character_id:
            return "main"
        return f"alt of {main.character_name}"
    known = _known_alts().get(name.lower())
    return f"alt of {known} (not in auth)" if known else "not in auth"


def report(now) -> dict:
    """{rows: [{name, last_login, days, owner}], source, total, no_data}: the characters offline for _days() or more, longest first."""
    token = tracking_token()
    if token is not None:
        members, source = from_tracking(token), f"EVE member tracking, read with {token.character_name}"
    else:
        members, source = from_memberaudit(), "Member Audit login records (no member-tracking token yet; characters not in Member Audit show no data)"
    cut = now - dt.timedelta(days=_days())
    rows, no_data = [], 0
    for m in members:
        last = m["last_login"]
        if last is None:
            if token is None:
                no_data += 1
                rows.append({"name": m["name"], "last_login": None, "days": None, "owner": belongs_to(m["character_id"], m["name"])})
            continue
        if last < cut:
            rows.append({"name": m["name"], "last_login": last, "days": (now - last).days, "owner": belongs_to(m["character_id"], m["name"])})
    rows.sort(key=lambda r: (r["days"] is None, -(r["days"] or 0), r["name"].lower()))
    return {"rows": rows, "source": source, "total": len(members), "no_data": no_data}


def build_embed(data: dict, now) -> Embed:
    rows = data["rows"]
    width = max((len(r["name"]) for r in rows), default=10)
    lines = []
    for r in rows:
        if r["days"] is None:
            colour, when = "grey", "no data".ljust(22)
        else:
            colour = "red" if r["days"] >= 2 * _days() else "orange"
            when = f"{r['last_login']:%d %b %Y}  {r['days']:>4} days"
        lines.append(f"{ESC}[{COLOURS[colour]}m{r['name'].ljust(width)}{ESC}[0m  {when}  {r['owner']}")
    embed = Embed(title=TITLE.format(days=_days()), colour=Color.orange() if rows else Color.green())
    if rows:
        body = "```ansi" + NL + NL.join(lines) + NL + "```"
        if len(body) > 3900:
            body = body[:3850].rsplit(NL, 1)[0] + NL + "…```"
        embed.description = body
    else:
        embed.description = f"Everyone has been online in the last {_days()} days."
    note = f" {data['no_data']} with no data." if data["no_data"] else ""
    embed.set_footer(text=f"{len([r for r in rows if r['days'] is not None])} of {data['total']} characters.{note} Source: {data['source']}. Weekly, {['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'][_weekday()]} {_hour():02d}:00 EVE.")
    return embed


async def report_embed(now):
    return build_embed(await sync_to_async(report)(now), now)


class Inactive(commands.Cog):
    """The weekly inactive-members report."""

    def __init__(self, bot):
        self.bot = bot
        self._warned_no_channel = False

    @commands.Cog.listener()
    async def on_ready(self):
        if not self.daily.is_running():
            self.daily.start()
        await self.catch_up()

    def cog_unload(self):
        self.daily.cancel()

    def due(self, now) -> bool:
        """This week's report is due once the weekday and hour have passed and it was not posted yet."""
        if cache.get(CACHE_KEY) == week_key(now):
            return False
        monday = (now - dt.timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        moment = monday + dt.timedelta(days=_weekday(), hours=_hour())
        return now >= moment

    async def catch_up(self):
        now = timezone.now()
        if self.due(now):
            await self.post(now)

    def get_channel(self):
        name = _setting("ORLOVBOT_INACTIVE_CHANNEL", "")
        if not name:
            return None
        guild = self.bot.get_guild(int(settings.DISCORD_GUILD_ID))
        channel = discord.utils.get(guild.text_channels, name=name) if guild else None
        if channel is None:
            if not self._warned_no_channel:
                logger.warning("inactive report: no text channel named #%s", name)
                self._warned_no_channel = True
            return None
        self._warned_no_channel = False
        return channel

    async def post(self, now):
        channel = self.get_channel()
        if channel is None:
            return
        try:
            embed = await report_embed(now)
        except Exception:
            logger.exception("inactive report: the report failed")
            return
        cache.set(CACHE_KEY, week_key(now), timeout=None)
        mention = _setting("ORLOVBOT_INACTIVE_MENTION", "") or ""
        await channel.send(content=mention or None, embed=embed)
        logger.info("inactive report: posted in #%s", channel.name)

    @tasks.loop(time=dt.time(_hour(), 5, tzinfo=dt.timezone.utc))
    async def daily(self):
        await self.catch_up()

    @commands.slash_command(
        name="inactive",
        description="Corporation characters not seen online for 90+ days (private reply)",
        guild_ids=[int(settings.DISCORD_GUILD_ID)],
    )
    async def inactive(self, ctx):
        roles = getattr(ctx.author, "roles", [])
        if not any(role.name == ADMIN_ROLE for role in roles):
            return await ctx.respond(f"This command is for {ADMIN_ROLE}s.", ephemeral=True)
        await ctx.defer(ephemeral=True)
        try:
            embed = await report_embed(timezone.now())
        except Exception:
            logger.exception("inactive report: the report failed")
            return await ctx.followup.send("The report failed; see the bot log.", ephemeral=True)
        return await ctx.followup.send(embed=embed, ephemeral=True)


def setup(bot):
    bot.add_cog(Inactive(bot))
