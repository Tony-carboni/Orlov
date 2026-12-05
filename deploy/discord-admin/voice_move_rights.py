"""Officers, corporation CEOs and directors can move members between voice channels (owner's instruction 2026-12-05:
"give officers in general also the ability to move members between voice channels. Extend that to all corporate CEOS and
directors also").

The four roles (Officer, CEO, Corp Director, Alliance Director) already hold Move Members server-wide. That is not enough
where a channel's @everyone overwrite denies it: Discord applies that denial after the server-wide grant, and only an
allow on one of the member's own roles lifts it. Moving someone also needs View and Connect on the channel they go to.
So this script gives each of the four roles an overwrite with View, Connect and Move Members on every voice channel
where a holder of the role lacks one of the three. Nothing else in an existing overwrite changes.

Left alone: voice channels in a category that is private to one group (PRIVATE below); a role that cannot see such a
channel does not get in through this script.

Runs on the server through the Django shell, with the bot's token from settings:
    docker compose exec -T allianceauth_gunicorn python /home/allianceauth/myauth/manage.py shell < voice_move_rights.py
Prints the effective rights per channel and role. Set DRY_RUN = False to make the changes. Re-runnable.

2026-12-05: run as a dry run only. The five overwrites it proposed all open a room to people who cannot enter it today
(allied CEOs into the member voice channels, officers and CEOs into the Alliance Leadership voice channel), which is the
owner's decision; see docs/design/membership.md, change log of that day.
"""
import requests
from django.conf import settings

DRY_RUN = True
API = "https://discord.com/api/v10"
VIEW, CONNECT, MOVE, ADMIN = 1 << 10, 1 << 20, 1 << 24, 1 << 3
NEED = VIEW | CONNECT | MOVE
MOVERS = ("Officer", "CEO", "Corp Director", "Alliance Director")
# who a holder of the role is besides: an allied CEO may be a Family Friend, everyone else is a Family Member
ALSO = {"Officer": ["Family Member"], "CEO": ["Family Friend"], "Corp Director": ["Family Member"], "Alliance Director": ["Family Member"]}
PRIVATE = {"WH Operations": ("Corp Director", "Alliance Director")}  # category -> the mover roles that do get the rights there

h = {"Authorization": "Bot " + settings.DISCORD_BOT_TOKEN, "X-Audit-Log-Reason": "Owner: officers, CEOs and directors move members between voice channels"}
g = str(settings.DISCORD_GUILD_ID)
roles = requests.get(f"{API}/guilds/{g}/roles", headers=h, timeout=20).json()
by_name = {r["name"]: r for r in roles}
by_id = {r["id"]: r for r in roles}


def effective(channel, role_names):
    ids = [by_name[n]["id"] for n in role_names] + [g]
    perms = 0
    for i in ids:
        perms |= int(by_id[i]["permissions"])
    if perms & ADMIN:
        return ~0
    ow = {o["id"]: o for o in channel["permission_overwrites"]}
    if g in ow:
        perms = (perms & ~int(ow[g]["deny"])) | int(ow[g]["allow"])
    allow = deny = 0
    for i in ids[:-1]:
        if i in ow:
            allow |= int(ow[i]["allow"])
            deny |= int(ow[i]["deny"])
    return (perms & ~deny) | allow


def show(p):
    return "".join(c if p & b else "-" for c, b in (("V", VIEW), ("C", CONNECT), ("M", MOVE)))


def report(chs):
    cats = {c["id"]: c["name"] for c in chs if c["type"] == 4}
    print("%-24s %-22s %s" % ("category", "voice channel", "  ".join("%-17s" % m for m in MOVERS)), "  (V view, C connect, M move)")
    for c in sorted((c for c in chs if c["type"] in (2, 13)), key=lambda c: c["position"]):
        print("%-24s %-22s %s" % (cats.get(c.get("parent_id"), "-"), c["name"], "  ".join("%-17s" % show(effective(c, [m] + ALSO[m])) for m in MOVERS)))


chs = requests.get(f"{API}/guilds/{g}/channels", headers=h, timeout=20).json()
cats = {c["id"]: c["name"] for c in chs if c["type"] == 4}
print("server-wide Move Members:", {m: bool(int(by_name[m]["permissions"]) & MOVE) for m in MOVERS})
print("\nbefore:")
report(chs)
print()
changes = 0
for c in sorted((c for c in chs if c["type"] in (2, 13)), key=lambda c: c["position"]):
    cat = cats.get(c.get("parent_id"), "-")
    for m in MOVERS:
        if cat in PRIVATE and m not in PRIVATE[cat]:
            continue
        if effective(c, [m] + ALSO[m]) & NEED == NEED:
            continue
        rid = by_name[m]["id"]
        o = next((x for x in c["permission_overwrites"] if x["id"] == rid), {"allow": "0", "deny": "0"})
        allow, deny = int(o["allow"]) | NEED, int(o["deny"]) & ~NEED
        changes += 1
        print("%s / %s: %s overwrite allow %s -> %s, deny %s -> %s" % (cat, c["name"], m, o["allow"], allow, o["deny"], deny), end="")
        if DRY_RUN:
            print("  (dry run)")
        else:
            r = requests.put(f"{API}/channels/{c['id']}/permissions/{rid}", headers=h, timeout=20, json={"type": 0, "allow": str(allow), "deny": str(deny)})
            print("  ->", r.status_code, "" if r.ok else r.text[:200])
print("%s overwrite%s %s" % (changes, "" if changes == 1 else "s", "to change" if DRY_RUN else "changed"))
if not DRY_RUN and changes:
    print("\nafter:")
    report(requests.get(f"{API}/guilds/{g}/channels", headers=h, timeout=20).json())
print("\ndry run" if DRY_RUN else "\ndone")
