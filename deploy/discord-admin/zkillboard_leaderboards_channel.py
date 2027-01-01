"""The channel #zkillboard-leaderboards in the category Info-panels (owner, 2026-12-31: "make another channel on discord
in the info-panels. Call it zkillboard leaderboards"; built 2027-01-01 after the mockup was approved).

A text channel with the category's own permission overwrites (members read, only the bot writes), placed right below
#buyback-leaderboards so the two leaderboards sit together; #zkillboard and #juicy-killmails move one place down.
The board in it is the bot's: deploy/orlovbot/cogs/pvpboard.py, docs/runbooks/29-pvp-leaderboards.md.

Runs on the server through the Django shell, with the bot's token from settings:
    docker compose exec -T allianceauth_gunicorn python /home/allianceauth/myauth/manage.py shell < zkillboard_leaderboards_channel.py
Re-runnable: an existing channel of that name is left as it is.
"""
import requests
from django.conf import settings

API = "https://discord.com/api/v10"
NAME, CATEGORY, ABOVE = "zkillboard-leaderboards", "Info-panels", "buyback-leaderboards"
TOPIC = "PVP leaderboards of the last 30 days: top pilots, alliance totals and highlights. Refreshed every hour from zKillboard."
h = {"Authorization": "Bot " + settings.DISCORD_BOT_TOKEN, "X-Audit-Log-Reason": "Owner: a channel for the zKillboard leaderboards"}
g = str(settings.DISCORD_GUILD_ID)

chs = requests.get(f"{API}/guilds/{g}/channels", headers=h, timeout=20).json()
cat = next(c for c in chs if c["type"] == 4 and c["name"] == CATEGORY)
inside = sorted((c for c in chs if c.get("parent_id") == cat["id"] and c["type"] == 0), key=lambda c: (c["position"], int(c["id"])))
print("before:", [(c["name"], c["position"]) for c in inside])
existing = next((c for c in inside if c["name"] == NAME), None)
if existing:
    print("already there:", existing["id"])
else:
    above = next(c for c in inside if c["name"] == ABOVE)
    r = requests.post(f"{API}/guilds/{g}/channels", headers=h, timeout=20, json={
        "name": NAME, "type": 0, "parent_id": cat["id"], "topic": TOPIC, "position": above["position"] + 1,
        "permission_overwrites": [{"id": o["id"], "type": o["type"], "allow": o["allow"], "deny": o["deny"]} for o in cat["permission_overwrites"]]})
    print("create:", r.status_code, r.json().get("id"), r.json().get("message", ""))
    r.raise_for_status()
    new_id = r.json()["id"]
    moves = [{"id": new_id, "position": above["position"] + 1}]
    moves += [{"id": c["id"], "position": c["position"] + 1} for c in inside if c["position"] > above["position"]]
    r = requests.patch(f"{API}/guilds/{g}/channels", headers=h, timeout=20, json=moves)
    print("order:", r.status_code, r.text[:120])
chs = requests.get(f"{API}/guilds/{g}/channels", headers=h, timeout=20).json()
roles = {r["id"]: r["name"] for r in requests.get(f"{API}/guilds/{g}/roles", headers=h, timeout=20).json()}
VIEW, SEND = 1 << 10, 1 << 11
for c in sorted((c for c in chs if c.get("parent_id") == cat["id"]), key=lambda c: (c["position"], int(c["id"]))):
    line = "after: #%-24s pos %2d" % (c["name"], c["position"])
    if c["name"] == NAME:
        line += " | " + ", ".join("%s: %s%s" % (roles.get(o["id"], "member"), "view " if int(o["allow"]) & VIEW else "no view " if int(o["deny"]) & VIEW else "", "send" if int(o["allow"]) & SEND else "no send" if int(o["deny"]) & SEND else "") for o in c["permission_overwrites"])
    print(line)
