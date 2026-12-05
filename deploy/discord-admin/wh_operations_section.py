"""The WH Operations section (owner's instruction 2026-12-05: "a dedicated WH operations section on discord, with a text
channel and a voice channel. Only available to those with WH Operations role. People with the role can have a lot of
rights within the channels, but getting WH operations role is manual only. Directors can also see this chat.").

Runs on the server through the Django shell, with the bot's token from settings:
    docker compose exec -T allianceauth_gunicorn python /home/allianceauth/myauth/manage.py shell < wh_operations_section.py
Re-runnable: everything that already exists is left as it is. Set DRY_RUN = False to make the changes.

What it makes:
- Discord role "WH Operations" (no server-wide permissions; access rests on the category's overwrites alone).
- Auth group "WH Operations": internal (cannot be requested), hidden, not open, not public, Family Member only. An admin
  adds members in the auth admin; auth's Discord sync hands out the role. A role given by hand in Discord would be taken
  away again at the next sync, so the group is the only way in.
- Category "WH Operations" after Member channels: @everyone cannot see it; the role gets wide rights inside it; Corp
  Director and Alliance Director can see it and take part.
- "#wh-operations" (text) and "voice - WH Operations" (voice) inside it, in sync with the category.

Lesson of 2026-11-01 (docs/design/membership.md): after creating a role through the API, refresh auth's role cache before
anyone is added to the auth group, or the sync creates a duplicate role. This script refreshes it; adding members is a
separate step.
"""
import requests
from django.conf import settings
from django.contrib.auth.models import Group
from allianceauth.authentication.models import State

DRY_RUN = True
API = "https://discord.com/api/v10"
NAME = "WH Operations"
COLOUR = 0x1ABC9C  # teal
AFTER_CATEGORY = "1555297735576526908"  # Member channels
TEXT, VOICE = "wh-operations", "voice - WH Operations"


def bits(*numbers):
    return sum(1 << n for n in numbers)


# view, send, embed, attach, history, reactions, external emoji and stickers, threads, app commands, voice messages, polls
TEXT_BASE = bits(10, 11, 14, 15, 16, 6, 18, 37, 35, 38, 31, 46, 49)
# connect, speak, video, voice activity, activities, soundboard, external sounds, voice channel status
VOICE_BASE = bits(20, 21, 9, 25, 39, 42, 45, 48)
# manage messages, mention everyone, manage threads, private threads, pin messages; priority speaker, mute, deafen, move members
WIDE = bits(13, 17, 34, 36, 51, 8, 22, 23, 24)
VIEW, CONNECT, MOVE = 1 << 10, 1 << 20, 1 << 24

h = {"Authorization": "Bot " + settings.DISCORD_BOT_TOKEN, "X-Audit-Log-Reason": "Owner: WH Operations section"}
g = str(settings.DISCORD_GUILD_ID)


def get(path):
    r = requests.get(API + path, headers=h, timeout=20)
    r.raise_for_status()
    return r.json()


def post(path, body):
    if DRY_RUN:
        print("   (dry run) POST", path, {k: v for k, v in body.items() if k != "permission_overwrites"})
        return {"id": "0"}
    r = requests.post(API + path, headers=h, json=body, timeout=20)
    print("   POST", path, "->", r.status_code, "" if r.ok else r.text[:300])
    r.raise_for_status()
    return r.json()


roles = get(f"/guilds/{g}/roles")
by_name = {r["name"]: r for r in roles}
same = [r for r in roles if r["name"] == NAME]
assert len(same) <= 1, "more than one role named %s: %s" % (NAME, [r["id"] for r in same])
if same:
    role = same[0]
    print("role exists:", role["id"])
else:
    role = post(f"/guilds/{g}/roles", {"name": NAME, "permissions": "0", "color": COLOUR, "hoist": False, "mentionable": False})
    print("role created:", role["id"])

# auth's own copy of the guild's roles, so the sync finds the new role instead of making a second one
if not DRY_RUN:
    from allianceauth.services.modules.discord.core import default_bot_client
    cached = default_bot_client.guild_roles(guild_id=settings.DISCORD_GUILD_ID, use_cache=False)
    print("auth's role cache refreshed: knows %s: %s" % (NAME, any(getattr(r, "name", None) == NAME for r in cached)))

group = Group.objects.filter(name=NAME).first()
if group:
    print("auth group exists")
elif DRY_RUN:
    print("   (dry run) auth group", NAME, "would be created")
else:
    group = Group.objects.create(name=NAME)
    print("auth group created")
if group:
    ag = group.authgroup
    ag.internal, ag.hidden, ag.open, ag.public = True, True, False, False
    ag.description = "Wormhole operations: the WH Operations section on Discord. Manual only; an admin adds members here."
    if not DRY_RUN:
        ag.save()
        ag.states.set([State.objects.get(name="Family Member")])
    print("auth group settings: internal=%s hidden=%s open=%s public=%s states=%s members=%s" % (
        ag.internal, ag.hidden, ag.open, ag.public, [s.name for s in ag.states.all()], group.user_set.count()))

chs = get(f"/guilds/{g}/channels")
overwrites = [
    {"id": g, "type": 0, "allow": "0", "deny": str(VIEW | CONNECT)},
    {"id": role["id"], "type": 0, "allow": str(TEXT_BASE | VOICE_BASE | WIDE), "deny": "0"},
    {"id": by_name["Corp Director"]["id"], "type": 0, "allow": str(TEXT_BASE | VOICE_BASE | MOVE), "deny": "0"},
    {"id": by_name["Alliance Director"]["id"], "type": 0, "allow": str(TEXT_BASE | VOICE_BASE | MOVE), "deny": "0"},
]
cat = next((c for c in chs if c["type"] == 4 and c["name"] == NAME), None)
if cat:
    print("category exists:", cat["id"])
else:
    cat = post(f"/guilds/{g}/channels", {"name": NAME, "type": 4, "permission_overwrites": overwrites})
    print("category created:", cat["id"])
    if not DRY_RUN:
        after = next(c for c in chs if c["id"] == AFTER_CATEGORY)
        r = requests.patch(f"{API}/guilds/{g}/channels", headers=h, timeout=20, json=[{"id": cat["id"], "position": after["position"] + 1}])
        print("   category placed after %s -> %s" % (after["name"], r.status_code))
for name, kind, extra in ((TEXT, 0, {"topic": "Wormhole operations. For the WH Operations role and the directors only."}), (VOICE, 2, {})):
    have = next((c for c in chs if c["name"] == name and c.get("parent_id") == cat["id"]), None)
    if have:
        print("channel exists:", name, have["id"])
    else:
        made = post(f"/guilds/{g}/channels", {"name": name, "type": kind, "parent_id": cat["id"], "permission_overwrites": overwrites, **extra})
        print("channel created:", name, made["id"])

if not DRY_RUN:
    chs = get(f"/guilds/{g}/channels")
    rname = {r["id"]: r["name"] for r in get(f"/guilds/{g}/roles")}
    print("\nresult:")
    for c in sorted((c for c in chs if c["type"] == 4), key=lambda c: c["position"]):
        print("  category %-22s pos=%s" % (c["name"], c["position"]))
    key = lambda c: sorted((o["id"], o["allow"], o["deny"]) for o in c["permission_overwrites"])
    cat = next(c for c in chs if c["type"] == 4 and c["name"] == NAME)
    for c in [cat] + [c for c in chs if c.get("parent_id") == cat["id"]]:
        print("  %s (type %s) same overwrites as the category: %s" % (c["name"], c["type"], key(c) == key(cat)))
    for o in cat["permission_overwrites"]:
        print("     %-18s allow=%s deny=%s" % (rname.get(o["id"], o["id"]), o["allow"], o["deny"]))
print("\ndry run" if DRY_RUN else "\ndone")
