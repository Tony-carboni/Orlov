"""Server watch: a direct message to the owner when the server runs short of memory (owner, 2026-12-19:
"give me a heads up when you see the memory becoming not enough, so I can upgrade the server").

The server (2 cores, 4 GB, no swap) has plenty of CPU and disk; memory is the one resource without much
room: 65 to 75 % in use, 620 to 800 MB available in the week before this was written. Every
ORLOVBOT_SERVERWATCH_MINUTES minutes the bot reads the host's own figures (/proc/meminfo; a container
sees the host's) and keeps a day of them in the Django cache.

- **Getting tight**: available memory under ORLOVBOT_SERVERWATCH_WARN_MB (400) at every check for
  ORLOVBOT_SERVERWATCH_WARN_CHECKS checks in a row (6 = one hour). One message a day at most. This is
  the heads-up to plan the upgrade.
- **Urgent**: under ORLOVBOT_SERVERWATCH_URGENT_MB (200) for two checks in a row. One message per six
  hours at most. At this point a release build or a busy hour can get a process killed.

A short dip (a release build takes a few hundred MB for some minutes) does not count, which is why a
level needs several checks in a row. The message goes as a DM to ORLOVBOT_SERVERWATCH_USER_IDS
(Discord user ids; empty = the Discord accounts of auth's superusers); when a DM cannot be delivered it
is posted in ORLOVBOT_SERVERWATCH_FALLBACK_CHANNEL instead. /server shows the figures on request
(Alliance Director, private reply). ORLOVBOT_SERVERWATCH = False switches the watch off.
"""

import datetime as dt
import logging
import shutil

import discord
from asgiref.sync import sync_to_async
from discord.ext import commands, tasks

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)

SAMPLES_KEY = "orlovbot:serverwatch:samples"   # [[unix time, available MB], ...] of the last day
SENT_KEY = "orlovbot:serverwatch:sent:%s"       # ISO time of the last message of a level
ADMIN_ROLE = "Alliance Director"
KEEP = dt.timedelta(hours=24)
REPEAT = {"warn": dt.timedelta(hours=24), "urgent": dt.timedelta(hours=6)}
URGENT_CHECKS = 2


def _setting(name, default):
    return getattr(settings, "ORLOVBOT_SERVERWATCH_" + name, default)


def enabled() -> bool:
    return bool(getattr(settings, "ORLOVBOT_SERVERWATCH", True))


def minutes() -> int:
    return max(1, int(_setting("MINUTES", 10)))


def read_memory(path: str = "/proc/meminfo") -> dict:
    """{total, available} in MB, from the host's /proc/meminfo."""
    values = {}
    with open(path, encoding="ascii") as handle:
        for line in handle:
            key, _, rest = line.partition(":")
            if key in ("MemTotal", "MemAvailable"):
                values[key] = int(rest.split()[0]) / 1024.0
    return {"total": values["MemTotal"], "available": values["MemAvailable"]}


def level_of(samples: list) -> str:
    """'urgent', 'warn' or '' from the samples so far (newest last): a level needs its last checks in a row under its line."""
    values = [float(mb) for _, mb in samples]
    urgent_mb, warn_mb, warn_checks = float(_setting("URGENT_MB", 200)), float(_setting("WARN_MB", 400)), int(_setting("WARN_CHECKS", 6))
    if len(values) >= URGENT_CHECKS and all(v < urgent_mb for v in values[-URGENT_CHECKS:]):
        return "urgent"
    if len(values) >= warn_checks and all(v < warn_mb for v in values[-warn_checks:]):
        return "warn"
    return ""


def due(level: str, now) -> bool:
    """May a message of this level go out now? An urgent one also holds back the next 'getting tight' one."""
    for key in ((level, "urgent") if level == "warn" else (level,)):
        last = cache.get(SENT_KEY % key)
        if last and now - dt.datetime.fromisoformat(last) < REPEAT[level]:
            return False
    return True


def remember(now, available: float) -> list:
    """Add a sample, drop the ones older than a day, return the list."""
    cutoff = (now - KEEP).timestamp()
    samples = [s for s in (cache.get(SAMPLES_KEY) or []) if s[0] >= cutoff]
    samples.append([now.timestamp(), round(available, 1)])
    cache.set(SAMPLES_KEY, samples, timeout=int(KEEP.total_seconds()) * 2)
    return samples


def text(level: str, memory: dict, samples: list) -> str:
    low = min(mb for _, mb in samples)
    used = 100.0 * (1 - memory["available"] / memory["total"])
    head = {
        "urgent": f":rotating_light: **Server memory is nearly gone**: {memory['available']:.0f} MB available of {memory['total'] / 1024:.1f} GB, "
                  f"under {int(_setting('URGENT_MB', 200))} MB for the last {URGENT_CHECKS * minutes()} minutes.",
        "warn": f":warning: **Server memory is getting tight**: {memory['available']:.0f} MB available of {memory['total'] / 1024:.1f} GB, "
                f"under {int(_setting('WARN_MB', 400))} MB for the last {int(_setting('WARN_CHECKS', 6)) * minutes()} minutes.",
    }[level]
    advice = {
        "urgent": "A release build or a busy hour can now get a process killed. Upgrade the server's memory, or tell Claude to look at what is using it.",
        "warn": "Nothing is failing yet. This is the heads-up to plan the upgrade to the next size (8 GB); CPU and disk are not the limit.",
    }[level]
    return f"{head}\n{used:.0f} % in use now; lowest in the last 24 hours: {low:.0f} MB available.\n{advice}"


def status_text(memory: dict, samples: list) -> str:
    disk = shutil.disk_usage("/")
    values = [mb for _, mb in samples] or [memory["available"]]
    return (
        f"**Memory**: {memory['available']:.0f} MB available of {memory['total'] / 1024:.1f} GB ({100.0 * (1 - memory['available'] / memory['total']):.0f} % in use).\n"
        f"Last 24 hours ({len(values)} checks): lowest {min(values):.0f} MB, average {sum(values) / len(values):.0f} MB available.\n"
        f"**Disk**: {disk.free / 1e9:.0f} GB free of {disk.total / 1e9:.0f} GB.\n"
        f"You get a DM when memory stays under {int(_setting('WARN_MB', 400))} MB for {int(_setting('WARN_CHECKS', 6)) * minutes()} minutes "
        f"(getting tight) or under {int(_setting('URGENT_MB', 200))} MB for {URGENT_CHECKS * minutes()} minutes (urgent)."
    )


def recipient_ids() -> list:
    """Discord user ids to message: the setting, else the Discord accounts of auth's superusers."""
    ids = [int(i) for i in _setting("USER_IDS", []) or []]
    if ids:
        return ids
    from allianceauth.services.modules.discord.models import DiscordUser

    return [int(uid) for uid in DiscordUser.objects.filter(user__is_superuser=True, user__is_active=True).values_list("uid", flat=True)]


class ServerWatch(commands.Cog):
    """DMs the owner when the server runs short of memory."""

    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        if enabled() and not self.check.is_running():
            self.check.start()

    def cog_unload(self):
        self.check.cancel()

    async def send(self, message: str) -> int:
        """Deliver to every recipient by DM; the fallback channel gets it once when a DM fails. Returns the DMs sent."""
        sent, failed = 0, False
        for uid in await sync_to_async(recipient_ids)():
            try:
                user = self.bot.get_user(uid) or await self.bot.fetch_user(uid)
                await user.send(message)
                sent += 1
            except discord.HTTPException:
                logger.warning("server watch: no DM to %s", uid, exc_info=True)
                failed = True
        if failed or not sent:
            name = _setting("FALLBACK_CHANNEL", "oarmi-directors")
            guild = self.bot.get_guild(int(settings.DISCORD_GUILD_ID))
            channel = discord.utils.get(guild.text_channels, name=name) if guild and name else None
            if channel is not None:
                await channel.send(message)
        return sent

    @tasks.loop(minutes=minutes())
    async def check(self):
        try:
            now = timezone.now()
            memory = read_memory()
            samples = remember(now, memory["available"])
            level = level_of(samples)
            if not level or not due(level, now):
                return
            cache.set(SENT_KEY % level, now.isoformat(), timeout=int(REPEAT[level].total_seconds()) * 2)
            sent = await self.send(text(level, memory, samples))
            logger.warning("server watch: %s, %.0f MB available, %d DM(s) sent", level, memory["available"], sent)
        except Exception:
            logger.exception("server watch: the check failed")

    @check.before_loop
    async def before_check(self):
        await self.bot.wait_until_ready()

    @commands.slash_command(
        name="server",
        description="The server's memory and disk now and over the last day (private reply)",
        guild_ids=[int(settings.DISCORD_GUILD_ID)],
    )
    async def server(self, ctx):
        roles = getattr(ctx.author, "roles", [])
        if not any(role.name == ADMIN_ROLE for role in roles):
            return await ctx.respond(f"This command is for {ADMIN_ROLE}s.", ephemeral=True)
        return await ctx.respond(status_text(read_memory(), cache.get(SAMPLES_KEY) or []), ephemeral=True)


def setup(bot):
    bot.add_cog(ServerWatch(bot))
