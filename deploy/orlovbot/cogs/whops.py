"""/whops: the leaders of WH Operations hand out that one role, and no other (owner, 2026-12-05: "can we give bern and
logan rights to add the WH operations role to people, but no other roles?").

Discord cannot express this: its Manage Roles right covers every role below the holder's highest one, and a role given
by hand is taken away again at auth's next sync. So the leaders do it through the bot, which changes the member's auth
group; auth's own sync then gives or takes the Discord role, as for every other group.

- /whops add member      puts the member in the auth group and syncs the Discord role at once
- /whops remove member   takes the member out again
- /whops list            who is in, and who the leaders are (private reply)

Who may add and remove: the **group leaders** of the auth group (auth admin -> Groups -> WH Operations -> Group leaders;
members of a group under "Group leader groups" count too), holders of an admin role, and auth superusers. The group stays
internal, so being a leader gives nothing in auth's own pages; this command is the whole of it.

Who can be added: someone who has linked Discord in auth and whose state is one the group allows (auth admin -> Groups ->
WH Operations -> States; Family Member and, since 2026-12-27, Family Friend). Every
change is written to auth's group audit log and announced in the log channel.

Settings (conf/local.py), all optional:
- ORLOVBOT_WHOPS_GROUP         auth group and Discord role name, "WH Operations"
- ORLOVBOT_WHOPS_ADMIN_ROLES   Discord roles that may also add and remove, ["Alliance Director"]
- ORLOVBOT_WHOPS_LOG_CHANNEL   channel that gets one line per change, "wh-operations"; "" for none
"""

import logging
import re

import discord
from asgiref.sync import sync_to_async
from discord.ext import commands

from django.conf import settings

logger = logging.getLogger(__name__)


def group_name() -> str:
    return str(getattr(settings, "ORLOVBOT_WHOPS_GROUP", "") or "WH Operations")


def admin_roles() -> list:
    return [str(r) for r in (getattr(settings, "ORLOVBOT_WHOPS_ADMIN_ROLES", None) or ["Alliance Director"])]


def log_channel() -> str:
    value = getattr(settings, "ORLOVBOT_WHOPS_LOG_CHANNEL", None)
    return "wh-operations" if value is None else str(value)


def clean_name(member) -> str:
    """A display name without the '[TICKER] ' prefix auth puts in front."""
    return re.sub(r"^\[[^\]]+\]\s*", "", getattr(member, "display_name", "") or "").strip() or "unknown"


# --- auth (synchronous; called through sync_to_async) ---------------------------------------------------------------------
def _group():
    from django.contrib.auth.models import Group

    return Group.objects.select_related("authgroup").get(name=group_name())


def _auth_user(discord_uid: int):
    from allianceauth.services.modules.discord.models import DiscordUser

    link = DiscordUser.objects.filter(uid=int(discord_uid)).select_related("user__profile__state", "user__profile__main_character").first()
    return link.user if link else None


def _name(user) -> str:
    main = getattr(user.profile, "main_character", None)
    return main.character_name if main else user.username


def may_manage(user, group) -> bool:
    """A leader of the group, a member of one of its leader groups, or an auth superuser."""
    if user is None:
        return False
    ag = group.authgroup
    return bool(user.is_superuser or ag.group_leaders.filter(pk=user.pk).exists() or ag.group_leader_groups.filter(user__pk=user.pk).exists())


def _audit(group, actor, target, joined: bool) -> None:
    """One row in auth's own group audit log (Group Management -> Audit log)."""
    try:
        from allianceauth.groupmanagement.models import RequestLog

        # ids, not instances: auth's models point at its own proxy classes of User and Group
        RequestLog.objects.create(request_type=False if joined else None, group_id=group.pk, request_info=f"{target}:{group} (/whops)"[:254], action=True, request_actor_id=actor.pk)
    except Exception:  # noqa: BLE001
        logger.exception("whops: the audit row was not written")


def _sync_now(target) -> bool:
    """Give or take the Discord role at once. Auth's signal queues the same sync, but the queue can be minutes behind
    (2026-12-05: about a thousand tasks waiting); the queued one then finds nothing left to do."""
    import time

    from allianceauth.services.modules.discord.models import DiscordUser

    for attempt in (1, 2):
        try:
            link = DiscordUser.objects.filter(user_id=target.pk).first()
            return bool(link and link.update_groups())
        except Exception as exc:  # noqa: BLE001
            # auth's own Discord rate limiter says wait (two changes within seconds): wait as long as it says, once
            if attempt == 1 and type(exc).__name__ == "DiscordRateLimitExhausted":
                time.sleep(min(max(float(getattr(exc, "resets_in", 5000) or 5000) / 1000.0, 1.0), 12.0))
                continue
            logger.exception("whops: the direct Discord sync failed; auth's queued sync will do it")
            return False
    return False


def change(actor_uid: int, target_uid: int, actor_is_admin: bool, add: bool) -> dict:
    """Add the target to the group or take them out. Returns {"ok", "text", "who", "by"}: the private reply and, when
    something changed, the names for the log line."""
    group = _group()
    actor = _auth_user(actor_uid)
    if not (actor_is_admin or may_manage(actor, group)):
        return {"ok": False, "text": f"Only the leaders of {group.name} can do this."}
    if actor is None:
        return {"ok": False, "text": "Link your Discord account in auth first; the change is logged under your auth account."}
    target = _auth_user(target_uid)
    if target is None:
        return {"ok": False, "text": "That member has not linked Discord in auth, so auth cannot give them a role. They log in at auth and activate Discord first."}
    who, by = _name(target), _name(actor)
    inside = target.groups.filter(pk=group.pk).exists()
    if add:
        if inside:
            return {"ok": False, "text": f"{who} already has {group.name}."}
        allowed = list(group.authgroup.states.all())
        state = target.profile.state
        if allowed and state not in allowed:
            return {"ok": False, "text": f"{who} is a {state.name}; {group.name} is for {', '.join(s.name for s in allowed)} only."}
        target.groups.add(group)  # auth's signal queues the Discord sync for this member
    else:
        if not inside:
            return {"ok": False, "text": f"{who} does not have {group.name}."}
        target.groups.remove(group)
    _audit(group, actor, target, add)
    logger.info("whops: %s %s %s %s", by, "added" if add else "removed", who, group.name)
    synced = _sync_now(target)
    if add:
        text = f"{who} is in {group.name} now" + (" and has the role." if synced else "; the role follows within a few minutes.")
    else:
        text = f"{who} is out of {group.name}" + (" and the role is gone." if synced else "; the role goes within a few minutes.")
    return {"ok": True, "text": text, "who": who, "by": by}


def may_list(discord_uid: int) -> bool:
    """The list is for the leaders and the members of the group."""
    group = _group()
    user = _auth_user(discord_uid)
    return user is not None and (may_manage(user, group) or user.groups.filter(pk=group.pk).exists())


def roster() -> dict:
    group = _group()
    ag = group.authgroup
    leaders = {u.pk: u for u in ag.group_leaders.select_related("profile__main_character")}
    for lead_group in ag.group_leader_groups.all():
        for u in lead_group.user_set.select_related("profile__main_character"):
            leaders.setdefault(u.pk, u)
    members = list(group.user_set.select_related("profile__main_character"))
    return {"group": group.name, "members": sorted(_name(u) for u in members), "leaders": sorted(_name(u) for u in leaders.values())}


# --- the cog -----------------------------------------------------------------------------------------------------------
class WhOps(commands.Cog):
    """The /whops commands."""

    whops = discord.SlashCommandGroup("whops", "WH Operations: who has the role", guild_ids=[int(settings.DISCORD_GUILD_ID)])

    def __init__(self, bot):
        self.bot = bot

    @staticmethod
    def _is_admin(ctx) -> bool:
        wanted = admin_roles()
        return any(role.name in wanted for role in getattr(ctx.author, "roles", []))

    async def _announce(self, ctx, line: str) -> None:
        name = log_channel()
        channel = discord.utils.get(ctx.guild.text_channels, name=name) if (name and ctx.guild) else None
        if channel is None:
            return
        try:
            await channel.send(line, allowed_mentions=discord.AllowedMentions.none())
        except Exception:  # noqa: BLE001
            logger.exception("whops: could not post in #%s", name)

    async def _change(self, ctx, member, add: bool):
        await ctx.defer(ephemeral=True)
        if getattr(member, "bot", False):
            return await ctx.followup.send("That is a bot.", ephemeral=True)
        try:
            result = await sync_to_async(change)(ctx.author.id, member.id, self._is_admin(ctx), add)
        except Exception:  # noqa: BLE001
            logger.exception("whops: the change failed")
            return await ctx.followup.send("That did not work; see the bot log.", ephemeral=True)
        await ctx.followup.send(result["text"], ephemeral=True)
        if result["ok"]:
            verb = "added" if add else "removed"
            link = "to" if add else "from"
            await self._announce(ctx, f"**{result['by']}** {verb} {member.mention} ({result['who']}) {link} {group_name()}.")

    @whops.command(name="add", description="Give a member the WH Operations role (leaders only)")
    async def add(self, ctx, member: discord.Option(discord.Member, "The member to add")):  # noqa: B008
        await self._change(ctx, member, True)

    @whops.command(name="remove", description="Take the WH Operations role from a member (leaders only)")
    async def remove(self, ctx, member: discord.Option(discord.Member, "The member to remove")):  # noqa: B008
        await self._change(ctx, member, False)

    @whops.command(name="list", description="Who has the WH Operations role, and who can hand it out (private reply)")
    async def list_(self, ctx):
        await ctx.defer(ephemeral=True)
        try:
            if not (self._is_admin(ctx) or await sync_to_async(may_list)(ctx.author.id)):
                return await ctx.followup.send(f"This list is for the members of {group_name()}.", ephemeral=True)
            data = await sync_to_async(roster)()
        except Exception:  # noqa: BLE001
            logger.exception("whops: the list failed")
            return await ctx.followup.send("That did not work; see the bot log.", ephemeral=True)
        lines = [f"**{data['group']}** ({len(data['members'])}): " + (", ".join(data["members"]) or "nobody yet"),
                 "Can add and remove: " + (", ".join(data["leaders"]) or "nobody") + ", and " + ", ".join(admin_roles()) + "."]
        await ctx.followup.send("\n".join(lines)[:1900], ephemeral=True)


def setup(bot):
    bot.add_cog(WhOps(bot))
