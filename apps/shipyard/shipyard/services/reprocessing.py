"""Reprocessing dashboard: what compressed ore and ice is worth buying to reprocess.

Catalog: every published "Compressed …" type in EVE's Asteroid category (EVE Ref
reference data: groups, types, type_materials, portion sizes). Yield: the Upwell
formula (EVE University, checked 2026-10-08):

    yield = (50 + rig) % × (1 + security) × (1 + structure)
            × (1 + 0.03 × Reprocessing) × (1 + 0.02 × Reprocessing Efficiency)
            × (1 + 0.02 × ore-specific skill) × (1 + implant)

Owner's setup (app_settings.SHIPYARD_REPRO_*): T2-rigged Tatara in Sobaseki (high-sec),
all skills V, RX-804 implant, 2 % service tax → 80.9 % on ore, ice and moon ore.

Figures per unit of compressed ore: the minerals it gives (per unit = per portion ÷
portion size × yield, no batch rounding), their Jita value, the net value after the
structure tax, and the price points the owner wants (90, 92, 95, 98, 100 % of the net
value): the most you can pay for the ore to keep that share of the output value.
"""

import logging
import re
from dataclasses import dataclass, field

from django.utils import timezone

from .. import app_settings, constants
from ..models import MaterialType, Ore, OreMarketStats, PriceSnapshot
from . import everef

logger = logging.getLogger(__name__)

ASTEROID_CATEGORY_ID = 25
# Variant codes, in display order. Asteroid, abyssal and ice ores carry a grade in the name
# ("Gneiss II-Grade"), moon ores an adjective ("Brimful Zeolites" +15 %, "Glistening Zeolites" +100 %).
VARIANT_ORDER = ["base", "0", "II", "III", "IV", "X", "+15", "+100"]
VARIANT_LABELS = {"base": "base", "0": "0-Grade", "II": "II-Grade", "III": "III-Grade", "IV": "IV-Grade",
                  "X": "X-Grade", "+15": "+15 %", "+100": "+100 %"}
GRADE_RE = re.compile(r"^(?P<base>.+?) (?P<grade>0|II|III|IV|X)-Grade$")
MOON_PLUS_15 = {"Brimful", "Copious", "Bountiful", "Lavish", "Replete"}
MOON_PLUS_100 = {"Glistening", "Twinkling", "Shining", "Shimmering", "Glowing"}
KINDS = ["ore", "ice", "moon", "abyssal"]
KIND_LABELS = {"ore": "Asteroid ore", "ice": "Ice", "moon": "Moon ore", "abyssal": "Abyssal ore"}
STRUCTURE_BONUS = {"tatara": 0.055, "athanor": 0.02, "other": 0.0}


# --- yield ---------------------------------------------------------------------------

DEFAULT_LEVEL = 5  # a member who set nothing is taken at V (the owner's setup)


def member_skills(settings=None) -> dict:
    """{skill type id: level} for every reprocessing skill, the member's own where set, else V."""
    own = {}
    if settings is not None:
        own = {int(k): int(v) for k, v in (settings.repro_skills or {}).items()}
    ids = list(constants.REPRO_GENERAL_SKILLS) + list(constants.REPRO_ORE_SKILLS)
    return {sid: max(0, min(5, own.get(sid, DEFAULT_LEVEL))) for sid in ids}


def member_implant(settings=None) -> float:
    """Implant bonus as a fraction (0.04 for the RX-804)."""
    if settings is None:
        return float(app_settings.SHIPYARD_REPRO_IMPLANT)
    return int(settings.repro_implant or 0) / 100.0


def ore_skill_id(ore) -> int:
    """The ore-processing skill that applies to this ore."""
    if ore.kind == "ice":
        return 18025
    if ore.kind == "moon":
        return constants.REPRO_MOON_SKILL.get(ore.rarity, 46152)
    if ore.kind == "abyssal":
        return 60381
    return constants.REPRO_FAMILY_SKILL.get(ore.family, 60380)


def yield_fraction(kind: str, settings=None, skill_id: int | None = None) -> float:
    """Reprocessing yield for this kind of ore (0.809 = 80.9 % with everything at V and the RX-804).

    `settings` brings the member's own levels and implant; `skill_id` picks the ore skill
    (the kind's usual one when not given).
    """
    rig = float(app_settings.SHIPYARD_REPRO_RIG.get(kind, app_settings.SHIPYARD_REPRO_RIG.get("ore", 0)))
    structure = STRUCTURE_BONUS.get(str(app_settings.SHIPYARD_REPRO_STRUCTURE).lower(), 0.0)
    levels = member_skills(settings)
    if skill_id is None:
        skill_id = {"ice": 18025, "moon": 46152, "abyssal": 60381}.get(kind, 60377)
    y = (50.0 + rig) / 100.0
    y *= 1.0 + float(app_settings.SHIPYARD_REPRO_SECURITY) if rig else 1.0
    y *= 1.0 + structure
    y *= 1.0 + 0.03 * levels[constants.SKILL_REPROCESSING]
    y *= 1.0 + 0.02 * levels[constants.SKILL_REPROCESSING_EFFICIENCY]
    y *= 1.0 + 0.02 * levels.get(skill_id, DEFAULT_LEVEL)
    y *= 1.0 + member_implant(settings)
    return y


def yield_for(ore, settings=None) -> float:
    return yield_fraction(ore.kind, settings, ore_skill_id(ore))


def setup_summary(settings=None) -> dict:
    levels = member_skills(settings)
    return {
        "location": app_settings.SHIPYARD_REPRO_LOCATION,
        "structure": app_settings.SHIPYARD_REPRO_STRUCTURE,
        "tax": float(app_settings.SHIPYARD_REPRO_TAX),
        "implant": member_implant(settings),
        "yields": {k: yield_fraction(k, settings) for k in KINDS},
        "price_points": list(app_settings.SHIPYARD_REPRO_PRICE_POINTS),
        "source": getattr(settings, "repro_source", "default") if settings is not None else "default",
        "character": getattr(settings, "repro_character_name", "") if settings is not None else "",
        "general": [(sid, name, levels[sid]) for sid, (_, name, _) in constants.REPRO_GENERAL_SKILLS.items()],
        "ore_skills": [(sid, name, levels[sid]) for sid, (_, name) in constants.REPRO_ORE_SKILLS.items()],
        "implant_choices": constants.REPRO_IMPLANTS,
        "implant_pct": int(settings.repro_implant) if settings is not None else int(round(float(app_settings.SHIPYARD_REPRO_IMPLANT) * 100)),
        "all_max": all(v == 5 for v in levels.values()) and member_implant(settings) >= 0.04,
    }


def load_skills_from_esi(settings, token) -> int:
    """Read the member's reprocessing skills from the token's character; returns how many were found."""
    from . import esi
    ids = list(constants.REPRO_GENERAL_SKILLS) + list(constants.REPRO_ORE_SKILLS)
    levels = esi.character_skill_levels(token.character_id, token.valid_access_token(), ids)
    settings.repro_skills = {str(sid): int(levels.get(sid, 0)) for sid in ids}
    settings.repro_source = "esi"
    settings.repro_character_name = token.character_name
    settings.repro_fetched_at = timezone.now()
    settings.save()
    return len(levels)


# --- catalog import (EVE Ref) ----------------------------------------------------------

def _kind_for(group_name: str, type_name: str) -> str:
    g = group_name.lower()
    if g == "ice":
        return "ice"
    if "moon" in g:
        return "moon"
    if g in ("bezdnacine", "rakovene", "talassonite") or "abyssal" in g:
        return "abyssal"
    return "ore"


def family_and_variant(name: str) -> tuple[str, str]:
    """("Gneiss", "II") for "Compressed Gneiss II-Grade"; ("Zeolites", "+15") for "Compressed Brimful Zeolites"."""
    n = name.replace("Compressed ", "", 1).strip()
    m = GRADE_RE.match(n)
    if m:
        return m.group("base"), m.group("grade")
    first, _, rest = n.partition(" ")
    if rest and first in MOON_PLUS_15:
        return rest, "+15"
    if rest and first in MOON_PLUS_100:
        return rest, "+100"
    return n, "base"


def _families(entries: list[dict]) -> None:
    """Fill `family` and `variant` in place from the names."""
    for e in entries:
        e["family"], e["variant"] = family_and_variant(e["name"])


def import_catalog() -> dict:
    """Read every published compressed ore type from EVE Ref into Ore; returns counts."""
    category = everef.get_category(ASTEROID_CATEGORY_ID)
    entries = []
    for gid in category.get("group_ids", []):
        group = everef.get_group(gid)
        gname = everef.type_name(group)
        for tid in group.get("type_ids", []):
            t = everef.get_type(tid)
            name = everef.type_name(t)
            if not t.get("published") or not name.startswith("Compressed "):
                continue
            materials = {int(k): float(v["quantity"]) for k, v in (t.get("type_materials") or {}).items()}
            if not materials:
                continue
            skills = t.get("required_skills") or {}
            entries.append({
                "type_id": int(tid), "name": name, "group_id": int(gid), "group_name": gname,
                "kind": _kind_for(gname, name), "portion_size": int(t.get("portion_size") or 1),
                "volume": float(t.get("volume") or 0), "materials": materials,
                "skill_id": int(next(iter(skills), 0)) if skills else None,
            })
    _families(entries)
    seen = set()
    for e in entries:
        Ore.objects.update_or_create(type_id=e["type_id"], defaults={
            "name": e["name"], "group_id": e["group_id"], "group_name": e["group_name"], "kind": e["kind"],
            "family": e["family"], "variant": e["variant"], "portion_size": e["portion_size"],
            "volume": e["volume"], "materials": {str(k): v for k, v in e["materials"].items()},
            "skill_id": e["skill_id"], "updated_at": timezone.now(),
        })
        seen.add(e["type_id"])
    gone = Ore.objects.exclude(type_id__in=seen).update(is_active=False)
    # names and volumes of the output materials
    out_ids = {int(k) for e in entries for k in e["materials"]}
    known = set(MaterialType.objects.filter(type_id__in=out_ids).values_list("type_id", flat=True))
    for tid in sorted(out_ids - known):
        try:
            t = everef.get_type(tid)
            MaterialType.objects.update_or_create(type_id=tid, defaults={"name": everef.type_name(t), "volume": float(t.get("volume") or 0)})
        except Exception as exc:  # noqa: BLE001
            logger.warning("material %s not read from EVE Ref: %s", tid, exc)
    return {"ores": len(entries), "families": len({e["family"] for e in entries}), "retired": gone, "materials": len(out_ids)}


def output_type_ids() -> set:
    ids = set()
    for mats in Ore.objects.filter(is_active=True).values_list("materials", flat=True):
        ids.update(int(k) for k in mats)
    return ids


# --- dashboard rows --------------------------------------------------------------------

@dataclass
class Output:
    type_id: int
    name: str
    quantity: float          # per unit of compressed ore, after yield
    unit_price: float | None
    value: float | None
    share: float | None = None  # of the ore's gross value; None while the mineral has no price


@dataclass
class OreRow:
    ore: Ore
    yield_fraction: float
    outputs: list = field(default_factory=list)
    gross_value: float = 0.0        # per unit, before tax
    net_value: float = 0.0          # per unit, after the structure tax
    sell_price: float | None = None  # Jita lowest sell of the compressed ore
    buy_price: float | None = None   # Jita highest buy
    missing: int = 0                 # outputs without a price
    area: str = ""                   # highsec | lowsec | nullsec | anomaly, "" for moon ore
    avg_daily_volume: float = 0.0    # units traded per day in The Forge, 7-day average
    avg_price: float = 0.0           # 7-day average trade price
    sell_volume: float = 0.0         # units on Jita sell orders right now

    @property
    def market_depth_days(self):
        """Days the current sell orders would last at the 7-day volume; None without volume."""
        return self.sell_volume / self.avg_daily_volume if self.avg_daily_volume else None

    @property
    def complete(self):
        return self.missing == 0 and self.net_value > 0

    @property
    def sell_ratio(self):
        """Jita sell price as a share of the net output value (0.87 = 87 %)."""
        return self.sell_price / self.net_value if self.sell_price and self.net_value else None

    @property
    def buy_ratio(self):
        return self.buy_price / self.net_value if self.buy_price and self.net_value else None

    @property
    def buyback_price(self) -> float | None:
        """The alliance buyback price for one unit: a share of the reprocessing output value after tax
        (owner's rule, 2026-10-18: 85 %), i.e. one more price point."""
        from .. import app_settings
        return self.net_value * app_settings.SHIPYARD_BUYBACK_SHARE if self.net_value else None

    @property
    def price_points(self):
        return [(p, self.net_value * p / 100.0) for p in app_settings.SHIPYARD_REPRO_PRICE_POINTS]

    @property
    def margin_per_m3(self):
        """Net value minus sell price per m³ of compressed ore, for the hauler."""
        if self.sell_price is None or not self.ore.volume:
            return None
        return (self.net_value - self.sell_price) / self.ore.volume


def dashboard_rows(market, settings=None) -> list[OreRow]:
    ores = sorted(Ore.objects.filter(is_active=True),
                  key=lambda o: (o.kind, o.family, VARIANT_ORDER.index(o.variant) if o.variant in VARIANT_ORDER else 99))
    mat_ids = {int(k) for o in ores for k in o.materials}
    type_ids = mat_ids | {o.type_id for o in ores}
    prices = {}
    if market is not None:
        prices = {p.type_id: p for p in PriceSnapshot.objects.filter(location=market, type_id__in=type_ids)}
    names = {m.type_id: m.name for m in MaterialType.objects.filter(type_id__in=mat_ids)}
    stats = {s.ore_id: s for s in OreMarketStats.objects.filter(ore__in=ores)}
    tax = float(app_settings.SHIPYARD_REPRO_TAX)
    rows = []
    for ore in ores:
        y = yield_for(ore, settings)
        outputs, gross, missing = [], 0.0, 0
        for k, qty in ore.materials.items():
            tid = int(k)
            per_unit = float(qty) / max(1, ore.portion_size) * y
            p = prices.get(tid)
            unit_price = p.sell_min if p else None
            value = per_unit * unit_price if unit_price is not None else None
            if value is None:
                missing += 1
            else:
                gross += value
            outputs.append(Output(type_id=tid, name=names.get(tid, f"Type {tid}"), quantity=per_unit, unit_price=unit_price, value=value))
        outputs.sort(key=lambda o: -(o.value or 0))
        for o in outputs:
            o.share = (o.value / gross) if (gross and o.value is not None) else None
        p = prices.get(ore.type_id)
        st = stats.get(ore.type_id)
        rows.append(OreRow(
            ore=ore, yield_fraction=y, outputs=outputs, gross_value=gross, net_value=gross * (1.0 - tax),
            sell_price=p.sell_min if p else None, buy_price=(p.buy_max_near if p.buy_max_near is not None else p.buy_max) if p else None, missing=missing,
            avg_daily_volume=st.avg_daily_volume if st else 0.0, avg_price=st.avg_price if st else 0.0,
            sell_volume=p.sell_volume if p else 0.0, area=area_for(ore),
        ))
    rows.sort(key=lambda r: (r.buy_ratio is None, r.buy_ratio or 0))  # the owner buys: buy-order share first
    return rows


def net_values(type_ids, market, settings=None) -> dict:
    """{type id: what one unit's minerals are worth after the structure tax}, the same figure as OreRow.net_value
    (minerals at Jita's lowest sell, the yield of `settings`, the corporation's own setup when None). A type that is
    no ore we know, or whose minerals are not all priced, is left out. For pages that need the figure without the
    whole Reprocessing table (the Projects page, 0.44.0)."""
    ores = list(Ore.objects.filter(type_id__in=[int(t) for t in type_ids if t]))
    if not ores or market is None:
        return {}
    mat_ids = {int(k) for o in ores for k in o.materials}
    sell = dict(PriceSnapshot.objects.filter(location=market, type_id__in=mat_ids).values_list("type_id", "sell_min"))
    tax = float(app_settings.SHIPYARD_REPRO_TAX)
    out = {}
    for ore in ores:
        y = yield_for(ore, settings)
        gross = 0.0
        for k, qty in ore.materials.items():
            price = sell.get(int(k))
            if price is None:
                break
            gross += float(qty) / max(1, ore.portion_size) * y * price
        else:
            if gross > 0:
                out[ore.type_id] = gross * (1.0 - tax)
    return out


def families_by_kind(ores=None) -> dict[str, list[str]]:
    ores = ores if ores is not None else Ore.objects.filter(is_active=True)
    out = {k: [] for k in KINDS}
    for kind, family in sorted(set(ores.values_list("kind", "family"))):
        out.setdefault(kind, []).append(family)
    return out


RARITY_ORDER = ["R4", "R8", "R16", "R32", "R64"]

# Where an ore family is mined. Not in EVE's reference data, so a table (owner can
# correct it; SHIPYARD_ORE_AREAS in local.py overrides single entries).
AREA_ORDER = ["highsec", "lowsec", "nullsec", "anomaly"]
AREA_LABELS = {"highsec": "High-sec", "lowsec": "Low-sec", "nullsec": "Null-sec", "anomaly": "Anomaly"}
DEFAULT_AREAS = {
    # asteroid belts
    "Veldspar": "highsec", "Scordite": "highsec", "Pyroxeres": "highsec", "Plagioclase": "highsec",
    "Omber": "highsec", "Kernite": "highsec", "Mordunium": "highsec",
    "Jaspet": "lowsec", "Hemorphite": "lowsec", "Hedbergite": "lowsec", "Eifyrium": "lowsec", "Kylixium": "lowsec",
    "Dark Ochre": "nullsec", "Gneiss": "nullsec", "Crokite": "nullsec", "Bistot": "nullsec", "Arkonor": "nullsec",
    "Spodumain": "nullsec", "Mercoxit": "nullsec", "Ytirium": "nullsec", "Ducinium": "nullsec",
    # anomaly-only ores (Equinox / Havoc sites, the X-Grade crystal ores, abyssal deadspace)
    "Griemeer": "anomaly", "Hezorime": "anomaly", "Nocxite": "anomaly", "Ueganite": "anomaly",
    "Kangite": "anomaly", "Moissanite": "anomaly", "Polycrase": "anomaly", "Raspite": "anomaly",
    "Bezdnacine": "anomaly", "Rakovene": "anomaly", "Talassonite": "anomaly",
    # ice: the four empire ices in high-sec, their IV-Grade in low-sec, the rest null-sec and wormholes
    "Blue Ice": "highsec", "Clear Icicle": "highsec", "Glacial Mass": "highsec", "White Glaze": "highsec",
    "Glare Crust": "nullsec", "Dark Glitter": "nullsec", "Gelidus": "nullsec", "Krystallos": "nullsec",
}


def area_for(ore) -> str:
    """Area code for a non-moon ore ("" for moon ore and unknown families)."""
    if ore.kind == "moon":
        return ""
    areas = {**DEFAULT_AREAS, **app_settings.SHIPYARD_ORE_AREAS}
    area = areas.get(ore.family, "")
    if ore.kind == "ice" and area == "highsec" and ore.variant == "IV":
        return "lowsec"
    return area


def areas_present(ores=None) -> list[tuple[str, str]]:
    ores = ores if ores is not None else Ore.objects.filter(is_active=True).exclude(kind="moon")
    present = {area_for(o) for o in ores}
    return [(a, AREA_LABELS[a]) for a in AREA_ORDER if a in present]


def rarities_present(ores=None) -> list[str]:
    ores = ores if ores is not None else Ore.objects.filter(is_active=True, kind="moon")
    present = {o.rarity for o in ores if o.rarity}
    return [r for r in RARITY_ORDER if r in present]


def variant_label(variant: str) -> str:
    return VARIANT_LABELS.get(variant, variant)


def variants_present(ores=None) -> list[tuple[str, str]]:
    """[(code, label)] of the variants in the catalog, in display order."""
    ores = ores if ores is not None else Ore.objects.filter(is_active=True)
    present = set(ores.values_list("variant", flat=True))
    return [(v, VARIANT_LABELS[v]) for v in VARIANT_ORDER if v in present] + sorted((v, v) for v in present if v not in VARIANT_ORDER)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
