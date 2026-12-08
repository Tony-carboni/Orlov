"""Fuel reminder: a morning note to the directors while one of our structures has less than two
weeks of fuel (owner, 2026-12-08: "the fuel in the Orlov Family Facilities went to 9 days; I
would be expecting a message in #oarmi-directors once per day once it dips under 14 days").

Every morning at ORLOVBOT_FUEL_REMINDER_HOUR (EVE time) the bot looks at every structure that
the Structures app knows (the corps registered under Structures → Add Owner; customs offices and
skyhooks left out). A structure whose fuel runs out in less than ORLOVBOT_FUEL_REMINDER_DAYS days,
or that has no fuel at all, is listed in one message in ORLOVBOT_FUEL_REMINDER_CHANNEL with a
ping. Nothing is posted when every structure is fine. The message repeats every morning until
the fuel is topped up. The Structures app reads EVE every 30 minutes; when its data is older
than a day the note says so, because the fuel dates are then the last ones seen.

- A bot restart after the morning hour posts the day's note once if it was missed (the day is
  remembered in the Django cache).
- /fuel runs the same check on request and answers privately (Alliance Director).

docs/runbooks/26-fuel-reminder.md
"""

import datetime as dt
import logging

import discord
from asgiref.sync import sync_to_async
from discord import Color, Embed
from discord.ext import commands, tasks

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from orlovbot.cogs.structures import _block, _stamp

logger = logging.getLogger(__name__)

TITLE = "Structures running low on fuel"
CACHE_KEY = "orlovbot:fuelreminder:last_day"  # ISO date of the last morning note
ADMIN_ROLE = "Alliance Director"
DEFAULT_HOUR = 8  # EVE time, with the idle moon reminder
DEFAULT_DAYS = 14
STALE_AFTER = dt.timedelta(hours=24)  # the Structures app reads EVE every 30 minutes; older than this is a token problem


def _hour() -> int:
    return int(getattr(settings, "ORLOVBOT_FUEL_REMINDER_HOUR", DEFAULT_HOUR))


def _days() -> dt.timedelta:
    return dt.timedelta(days=float(getattr(settings, "ORLOVBOT_FUEL_REMINDER_DAYS", DEFAULT_DAYS)))


def _left(moment, now) -> str:
    seconds = max(0, int((moment - now).total_seconds()))
    days, rest = divmod(seconds, 86400)
    return f"{days}d {rest // 3600}h"


def low_structures(now) -> dict:
    """{rows: [{name, type, system, fuel_expires_at, low_power}], oldest_read, threshold}: the structures under the threshold."""
    from structures.models import Owner, Structure

    rows, reads = [], []
    for owner in Owner.objects.filter(is_active=True):
        structures = Structure.objects.filter(owner=owner).select_related("eve_type", "eve_solar_system").order_by("name")
        for s in structures:
            if s.is_poco or s.is_skyhook:
                continue
            if s.last_updated_at:
                reads.append(s.last_updated_at)
            if s.fuel_expires_at is None or s.fuel_expires_at - now < _days():
                rows.append({"name": s.name, "type": s.eve_type.name, "system": s.eve_solar_system.name,
                             "fuel_expires_at": s.fuel_expires_at, "low_power": bool(s.is_low_power)})
    rows.sort(key=lambda r: (r["fuel_expires_at"] is not None, r["fuel_expires_at"] or now))
    return {"rows": rows, "oldest_read": min(reads) if reads else None, "threshold": _days()}


def build_embed(data: dict, now) -> Embed:
    lines = []
    for row in data["rows"]:
        fuel = row["fuel_expires_at"]
        if fuel is None:
            block = [("Fuel:", "NONE", "red", "low power" if row["low_power"] else "")]
        elif fuel <= now:
            block = [("Fuel:", "RAN OUT", "red", f"{fuel:%a %d %b %H:%M} EVE")]
        else:
            urgent = fuel - now < dt.timedelta(days=7)
            block = [("Fuel:", f"{_left(fuel, now)} left", "red" if urgent else "orange", f"runs out {fuel:%a %d %b %H:%M} EVE")]
        lines.append(f"### {row['name']} ({row['type']}, {row['system']})")
        lines.append(_block(block))
        if fuel is not None:
            lines.append(f"Runs out {_stamp(fuel, 'F')}")
    embed = Embed(title=TITLE, colour=Color.orange())
    embed.description = "\n".join(lines).strip()[:4096]
    oldest = data["oldest_read"]
    stale = f" Structure data from EVE is {_left(now, oldest)} old: the Structures token needs a new Add Owner login." if oldest and now - oldest > STALE_AFTER else ""
    embed.set_footer(text=f"Under {int(data['threshold'].days)} days of fuel. This note repeats every morning at {_hour():02d}:00 EVE until the fuel is topped up.{stale}")
    return embed


async def fuel_embed(now):
    """The reminder embed, or None when every structure has enough fuel."""
    data = await sync_to_async(low_structures)(now)
    if not data["rows"]:
        return None
    return build_embed(data, now)


class FuelReminder(commands.Cog):
    """Morning note about structures low on fuel."""

    def __init__(self, bot):
        self.bot = bot
        self._warned_no_channel = False

    @commands.Cog.listener()
    async def on_ready(self):
        if not self.morning.is_running():
            self.morning.start()
        now = timezone.now()
        if now.hour >= _hour() and cache.get(CACHE_KEY) != now.date().isoformat():
            await self.post(now)

    def cog_unload(self):
        self.morning.cancel()

    def get_channel(self):
        name = getattr(settings, "ORLOVBOT_FUEL_REMINDER_CHANNEL", "")
        if not name:
            return None
        guild = self.bot.get_guild(int(settings.DISCORD_GUILD_ID))
        channel = discord.utils.get(guild.text_channels, name=name) if guild else None
        if channel is None:
            if not self._warned_no_channel:
                logger.warning("fuel reminder: no text channel named #%s", name)
                self._warned_no_channel = True
            return None
        self._warned_no_channel = False
        return channel

    async def post(self, now):
        """One morning note; remembers the day so a reconnect does not repeat it."""
        channel = self.get_channel()
        if channel is None:
            return
        try:
            embed = await fuel_embed(now)
        except Exception:
            logger.exception("fuel reminder: the check failed")
            return
        cache.set(CACHE_KEY, now.date().isoformat(), timeout=None)
        if embed is None:
            logger.info("fuel reminder: every structure has enough fuel, nothing posted")
            return
        mention = getattr(settings, "ORLOVBOT_FUEL_REMINDER_MENTION", "") or ""
        await channel.send(content=mention or None, embed=embed)
        logger.info("fuel reminder: posted in #%s", channel.name)

    @tasks.loop(time=dt.time(_hour(), 0, tzinfo=dt.timezone.utc))
    async def morning(self):
        now = timezone.now()
        if cache.get(CACHE_KEY) == now.date().isoformat():
            return
        await self.post(now)

    @commands.slash_command(
        name="fuel",
        description="Which of our structures are running low on fuel (private reply)",
        guild_ids=[int(settings.DISCORD_GUILD_ID)],
    )
    async def fuel(self, ctx):
        roles = getattr(ctx.author, "roles", [])
        if not any(role.name == ADMIN_ROLE for role in roles):
            return await ctx.respond(f"This command is for {ADMIN_ROLE}s.", ephemeral=True)
        embed = await fuel_embed(timezone.now())
        if embed is None:
            return await ctx.respond("Every structure has more than two weeks of fuel.", ephemeral=True)
        return await ctx.respond(embed=embed, ephemeral=True)


def setup(bot):
    bot.add_cog(FuelReminder(bot))
