"""The Entropic page (0.45.0, owner, 2026-12-12): what an entropic disintegrator costs to make, stage by stage.

Per weapon size (Light, Heavy, Supratidal, Ultratidal) three stages, each made from the one before:

- **T1**: minerals, Crystalline Isogen-10 and Zero-Point Condensate, from a blueprint copy (the copies drop in the Abyss
  and trade on contracts; there is no original).
- **T2**: the T1 gun plus Robotics, R.A.M., Morphite and Laser Focusing Crystals, from a copy that is invented from a
  T1 copy (two kinds of datacores, a decryptor if you like, and one run of the T1 copy per attempt) or bought on a contract.
- **Veles**: the T2 gun plus a little Crystalline Isogen-10 and Zero-Point Condensate, from a blueprint copy (contracts).
  The Ultratidal has no Veles.

The owner's question at every stage is "make the stage before, or buy it": each tile prices its input both ways and
uses the cheaper, and compares its own total against Jita's lowest sell. For T2 a table sets every decryptor (and none,
and a bought copy) side by side per finished gun and marks the cheapest.

Where the figures come from:
- bills of materials, job costs and the invention figures: EVE Ref's cost API per facility, stored in ModuleBuild by the
  six-hourly build refresh (refresh_builds below), every skill at V;
- prices: the hourly Jita snapshot (PriceSnapshot), materials and bought inputs at the lowest sell;
- blueprint copies: public contracts (BlueprintContractPrice, the cheapest five runs on offer, as for the ships).
The scoped and enduring variants are left out at the owner's word.
"""

import logging
from datetime import timedelta

from django.utils import timezone

from .. import app_settings
from ..models import BlueprintContractPrice, MaterialType, ModuleBuild, PriceSnapshot
from . import everef
from .http import polite_pause

logger = logging.getLogger(__name__)

# batch = the runs of the T1 and Veles job the figures are taken from (a unit's materials round up per job)
SIZES = [
    {"key": "light", "label": "Light", "fits": "frigates and destroyers", "batch": 10, "t2_runs": 10,
     "t1": 47272, "t1_bp": 47969, "t2": 47914, "t2_bp": 47970, "veles": 47915, "veles_bp": 52348},
    {"key": "heavy", "label": "Heavy", "fits": "cruisers and battlecruisers", "batch": 10, "t2_runs": 10,
     "t1": 47273, "t1_bp": 47971, "t2": 47918, "t2_bp": 47972, "veles": 47919, "veles_bp": 52349},
    {"key": "supratidal", "label": "Supratidal", "fits": "battleships", "batch": 10, "t2_runs": 10,
     "t1": 47274, "t1_bp": 47973, "t2": 47922, "t2_bp": 47974, "veles": 47923, "veles_bp": 52350},
    {"key": "ultratidal", "label": "Ultratidal", "fits": "dreadnoughts", "batch": 1, "t2_runs": 5,
     "t1": 52915, "t1_bp": 53030, "t2": 92514, "t2_bp": 92654, "veles": None, "veles_bp": None},
]
T2_BASE_ME, T2_BASE_TE = 2, 4  # an invented copy without a decryptor
# (type id, name, probability multiplier, extra runs, ME change, TE change): EVE's reference data, checked 2026-12-12
DECRYPTORS = [
    {"type_id": 0, "name": "No decryptor", "prob": 1.0, "runs": 0, "me": 0, "te": 0},
    {"type_id": 34201, "name": "Accelerant", "prob": 1.2, "runs": 1, "me": 2, "te": 10},
    {"type_id": 34202, "name": "Attainment", "prob": 1.8, "runs": 4, "me": -1, "te": 4},
    {"type_id": 34203, "name": "Augmentation", "prob": 0.6, "runs": 9, "me": -2, "te": 2},
    {"type_id": 34207, "name": "Optimized Attainment", "prob": 1.9, "runs": 2, "me": 1, "te": -2},
    {"type_id": 34208, "name": "Optimized Augmentation", "prob": 0.9, "runs": 7, "me": 2, "te": 0},
    {"type_id": 34204, "name": "Parity", "prob": 1.5, "runs": 3, "me": 1, "te": -2},
    {"type_id": 34205, "name": "Process", "prob": 1.1, "runs": 0, "me": 3, "te": 6},
    {"type_id": 34206, "name": "Symmetry", "prob": 1.0, "runs": 2, "me": 1, "te": 8},
]
SKILLS = [("physics", "High Energy Physics"), ("laser", "Laser Physics"), ("encryption", "Triglavian Encryption Methods")]
NAMES = {
    47272: "Light Entropic Disintegrator I", 47914: "Light Entropic Disintegrator II", 47915: "Veles Light Entropic Disintegrator",
    47273: "Heavy Entropic Disintegrator I", 47918: "Heavy Entropic Disintegrator II", 47919: "Veles Heavy Entropic Disintegrator",
    47274: "Supratidal Entropic Disintegrator I", 47922: "Supratidal Entropic Disintegrator II", 47923: "Veles Supratidal Entropic Disintegrator",
    52915: "Ultratidal Entropic Disintegrator I", 92514: "Ultratidal Entropic Disintegrator II",
    20411: "Datacore - High Energy Physics", 20413: "Datacore - Laser Physics",
    47975: "Crystalline Isogen-10", 48112: "Zero-Point Condensate", 9848: "Robotics", 11486: "R.A.M.- Weapon Tech",
    11399: "Morphite", 11689: "Laser Focusing Crystals",
    34: "Tritanium", 35: "Pyerite", 36: "Mexallon", 37: "Isogen", 38: "Nocxium", 39: "Zydrine", 40: "Megacyte",
    **{d["type_id"]: d["name"] + " Decryptor" for d in DECRYPTORS if d["type_id"]},
}


def product_type_ids() -> set:
    return {s[k] for s in SIZES for k in ("t1", "t2", "veles") if s[k]}


def blueprint_type_ids() -> set:
    """The blueprint copies the page prices from public contracts."""
    return {s[k] for s in SIZES for k in ("t1_bp", "t2_bp", "veles_bp") if s[k]}


def type_ids() -> set:
    """Everything the page prices from the market: the guns, their materials, the datacores and the decryptors."""
    ids = product_type_ids() | {t for t in NAMES if t not in blueprint_type_ids()}
    for mats, inv in ModuleBuild.objects.filter(product_type_id__in=product_type_ids()).values_list("materials", "invention"):
        ids.update(int(m["type_id"]) for m in mats or [])
        ids.update(int(m["type_id"]) for m in (inv or {}).get("materials") or [])
    return ids


def skill_factor(skills: dict | None = None) -> float:
    """Invention's skill bonus: 1 + (the two science skills) / 30 + the encryption skill / 40; every skill V when None."""
    s = {key: 5 for key, _ in SKILLS}
    s.update({k: max(0, min(5, int(v))) for k, v in (skills or {}).items() if k in s})
    return 1.0 + (s["physics"] + s["laser"]) / 30.0 + s["encryption"] / 40.0


# --- refresh (EVE Ref cost API) ---------------------------------------------------------

def _cost(fac, product, me, te, runs, decryptor=None) -> dict:
    return everef.industry_cost(
        product, system_id=fac.system_id, structure_type_id=fac.structure_type_id or None, rig_type_ids=fac.rig_type_ids,
        facility_tax_pct=float(fac.facility_tax), me=me, te=te, runs=runs, decryptor_id=decryptor or None,
    )


def _store(fac, product, decryptor, runs, me, te, data, invented=False) -> None:
    block = (data.get("manufacturing") or {}).get(str(int(product)))
    if not block:
        raise ValueError(f"EVE Ref returned no manufacturing block for {product}")
    norm = everef.normalise_cost_block(block)
    invention = {}
    if invented:
        blocks = list((data.get("invention") or {}).values())
        if not blocks:
            raise ValueError(f"EVE Ref returned no invention block for {product}")
        invention = everef.normalise_invention_block(blocks[0])
    ModuleBuild.objects.update_or_create(
        facility=fac, product_type_id=product, decryptor_type_id=decryptor or 0,
        defaults={"runs": runs, "me": me, "te": te, "materials": norm["materials"], "job_cost": norm["job_cost"],
                  "time_seconds": norm["time_seconds"], "invention": invention, "fetched_at": timezone.now()},
    )


def refresh_builds(facility) -> tuple:
    """One facility: the T1 and Veles job of every size and the T2 job per decryptor. Returns (rows stored, [errors])."""
    n, errors = 0, []

    def attempt(label, fn):
        nonlocal n
        try:
            fn()
            n += 1
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{label}@{facility.name}: {exc}")
            logger.warning("entropic build refresh failed for %s at %s: %s", label, facility, exc)
        polite_pause()

    for size in SIZES:
        batch = size["batch"]
        attempt(NAMES[size["t1"]], lambda: _store(facility, size["t1"], 0, batch, 0, 0, _cost(facility, size["t1"], 0, 0, batch)))
        for d in DECRYPTORS:
            runs, me, te = size["t2_runs"] + d["runs"], T2_BASE_ME + d["me"], T2_BASE_TE + d["te"]
            attempt(f"{NAMES[size['t2']]} ({d['name']})",
                    lambda d=d, runs=runs, me=me, te=te: _store(facility, size["t2"], d["type_id"], runs, me, te,
                                                                 _cost(facility, size["t2"], me, te, runs, d["type_id"]), invented=True))
        if size["veles"]:
            attempt(NAMES[size["veles"]], lambda: _store(facility, size["veles"], 0, batch, 0, 0, _cost(facility, size["veles"], 0, 0, batch)))
    return n, errors


# --- the page ------------------------------------------------------------------------------

def _name(type_id, names: dict) -> str:
    return NAMES.get(type_id) or names.get(type_id) or f"type {type_id}"


def _lines(materials, divisor: float, prices: dict, names: dict, exclude=()) -> tuple:
    """([{type_id, name, quantity, unit_price, cost}] per finished unit, dearest first; total or None when a price is missing)."""
    lines, total, complete = [], 0.0, True
    for m in materials or []:
        tid = int(m["type_id"])
        if tid in exclude:
            continue
        qty = float(m["quantity"]) / divisor
        unit = prices.get(tid)
        cost = qty * unit if unit is not None else None
        if cost is None:
            complete = False
        else:
            total += cost
        lines.append({"type_id": tid, "name": _name(tid, names), "quantity": qty, "unit_price": unit, "cost": cost})
    lines.sort(key=lambda line: -(line["cost"] or 0))
    return lines, (total if complete else None)


def _quantity(materials, type_id, divisor: float) -> float:
    return sum(float(m["quantity"]) for m in materials or [] if int(m["type_id"]) == type_id) / divisor


def _input(type_id, quantity: float, built, bought, names: dict) -> dict:
    """The stage before as an input: priced both ways, the cheaper one used."""
    options = [(v, k) for k, v in (("built", built), ("bought", bought)) if v is not None]
    price, use = min(options) if options else (None, None)
    return {"type_id": type_id, "name": _name(type_id, names), "quantity": quantity, "built": built, "bought": bought, "use": use,
            "price": price, "cost": price * quantity if price is not None else None,
            "saving": abs(built - bought) * quantity if built is not None and bought is not None else None}


def _finish(stage: dict, sell, buy, rates) -> dict:
    """Total, the make-or-buy verdict against Jita's lowest sell, and the profit when sold there."""
    parts = [stage.get("materials_total"), stage["job"]]
    if stage.get("input"):
        parts.append(stage["input"]["cost"])
    parts.append(stage["blueprint"]["per_unit"] if stage["blueprint"]["per_unit"] is not None else 0.0)
    stage["total"] = sum(parts) if all(p is not None for p in parts) else None
    stage["sell"], stage["buy"] = sell, buy
    stage["verdict"] = None
    if stage["total"] is not None and sell:
        diff = sell - stage["total"]
        stage["verdict"] = {"kind": "build" if diff > 0 else "buy", "diff": abs(diff), "pct": 100.0 * abs(diff) / sell}
    fee = (rates.sales_tax + rates.broker_fee) if rates is not None else 0.0
    stage["sell_net"] = sell * (1.0 - fee) if sell else None
    stage["profit"] = stage["sell_net"] - stage["total"] if stage["total"] is not None and stage["sell_net"] is not None else None
    stage["margin"] = 100.0 * stage["profit"] / stage["total"] if stage["profit"] is not None and stage["total"] else None
    return stage


def _blueprint(label: str, row, per_unit, note: str = "") -> dict:
    """A tile's blueprint line. row = the BlueprintContractPrice (or None); per_unit = its cost per finished unit (None = not known)."""
    return {"label": label, "per_unit": per_unit, "known": per_unit is not None, "note": note,
            "per_run": float(row.price_per_run) if row is not None else None,
            "lowest": float(row.lowest_per_run) if row is not None else None,
            "contracts": row.contracts if row is not None else 0, "runs_available": row.runs_available if row is not None else 0}


def _simple_stage(tier: str, product, build, bp_row, input_type, input_built, prices, buys, names, rates) -> dict | None:
    """T1 (no input) or Veles (the T2 gun as input): materials, job and the contract price of one run of the copy."""
    if build is None:
        return None
    runs = float(build.runs or 1)
    lines, materials_total = _lines(build.materials, runs, prices, names, exclude={input_type} if input_type else ())
    stage = {"tier": tier, "type_id": product, "name": _name(product, names), "batch": build.runs, "me": build.me,
             "lines": lines, "materials_total": materials_total, "job": build.job_cost / runs,
             "input": _input(input_type, _quantity(build.materials, input_type, runs), input_built, prices.get(input_type), names) if input_type else None,
             "blueprint": _blueprint("Blueprint copy, one run", bp_row, float(bp_row.price_per_run) if bp_row is not None else None),
             "invention": None}
    return _finish(stage, prices.get(product), buys.get(product), rates)


def _t2_rows(size, builds, bp, t1_built, prices, names, factor) -> list:
    """One row per way to get the T2 copy: no decryptor, each decryptor, and a copy bought on a contract.

    Per finished T2 gun: the invention (datacores, the decryptor, the job and one run of the T1 copy per attempt,
    divided by the guns an attempt yields on average), the build (the T1 gun at its cheaper price, the other
    materials, the job) and the total."""
    t1, t2 = size["t1"], size["t2"]
    t1_bp_row = bp.get(size["t1_bp"])
    t1_bp_run = float(t1_bp_row.price_per_run) if t1_bp_row is not None else None
    rows = []
    for d in DECRYPTORS:
        build = builds.get((t2, d["type_id"]))
        if build is None:
            continue
        inv = build.invention or {}
        runs = float(build.runs or 1)
        probability = min(1.0, float(inv.get("probability") or 0) * factor / skill_factor())
        units = probability * runs  # T2 guns one attempt yields on average
        lines, materials_total = _lines(build.materials, runs, prices, names, exclude={t1})
        gun = _input(t1, _quantity(build.materials, t1, runs), t1_built, prices.get(t1), names)
        inv_lines, inv_materials = _lines(inv.get("materials"), 1.0, prices, names)
        attempt_parts = [inv_materials, float(inv.get("job_cost") or 0), t1_bp_run if t1_bp_run is not None else 0.0]
        attempt = sum(attempt_parts) if inv_materials is not None else None
        per_unit = attempt / units if attempt is not None and units else None
        build_parts = [materials_total, gun["cost"], build.job_cost / runs]
        build_total = sum(build_parts) if all(p is not None for p in build_parts) else None
        rows.append({
            "kind": "invent", "type_id": d["type_id"], "name": d["name"], "price": prices.get(d["type_id"]) if d["type_id"] else 0.0,
            "probability": 100.0 * probability, "runs": build.runs, "me": build.me, "te": build.te, "units": units,
            "attempt": attempt, "invention": per_unit, "build": build_total,
            "total": per_unit + build_total if per_unit is not None and build_total is not None else None,
            "lines": lines, "materials_total": materials_total, "job": build.job_cost / runs, "input": gun,
            "detail": {"per_units": units, "lines": [{**line, "cost": line["cost"] / units if line["cost"] is not None and units else None} for line in inv_lines],
                       "job": float(inv.get("job_cost") or 0) / units if units else None,
                       "t1_copy": t1_bp_run / units if t1_bp_run is not None and units else None, "t1_copy_known": t1_bp_run is not None},
        })
    plain = next((r for r in rows if r["type_id"] == 0), None)
    copy = bp.get(size["t2_bp"])
    if plain is not None and copy is not None:
        per_run = float(copy.price_per_run)
        rows.append({**plain, "kind": "contract", "type_id": -1, "name": "Copy bought on a contract", "price": per_run, "probability": None,
                     "units": None, "attempt": None, "invention": per_run, "total": per_run + plain["build"] if plain["build"] is not None else None,
                     "detail": None, "contracts": copy.contracts, "runs_available": copy.runs_available})
    priced = [r for r in rows if r["total"] is not None]
    best = min(priced, key=lambda r: r["total"]) if priced else None
    for r in rows:
        r["best"] = r is best
        r["vs_plain"] = r["total"] - plain["total"] if plain is not None and plain["total"] is not None and r["total"] is not None else None
    return rows


def _t2_stage(size, rows, prices, buys, names, rates) -> dict | None:
    """The T2 tile: the breakdown of the cheapest row."""
    row = next((r for r in rows if r["best"]), None) or (rows[0] if rows else None)
    if row is None:
        return None
    if row["kind"] == "contract":
        blueprint = {"label": "T2 copy bought on a contract, one run", "per_unit": row["invention"], "known": True, "note": "", "per_run": row["price"],
                     "lowest": None, "contracts": row.get("contracts", 0), "runs_available": row.get("runs_available", 0)}
    else:
        how = "no decryptor" if not row["type_id"] else f"{row['name']} decryptor"
        blueprint = {"label": f"Invention, {how}", "per_unit": row["invention"], "known": row["invention"] is not None, "note": "",
                     "per_run": None, "lowest": None, "contracts": 0, "runs_available": 0}
    stage = {"tier": "T2", "type_id": size["t2"], "name": _name(size["t2"], names), "batch": row["runs"], "me": row["me"], "te": row["te"],
             "lines": row["lines"], "materials_total": row["materials_total"], "job": row["job"], "input": row["input"],
             "blueprint": blueprint, "invention": row["detail"], "choice": row}
    return _finish(stage, prices.get(size["t2"]), buys.get(size["t2"]), rates)


def fresh_blueprint_prices(ids=None) -> dict:
    """{blueprint type id: BlueprintContractPrice} for rows younger than SHIPYARD_CONTRACT_MAX_AGE_HOURS."""
    cutoff = timezone.now() - timedelta(hours=app_settings.SHIPYARD_CONTRACT_MAX_AGE_HOURS)
    qs = BlueprintContractPrice.objects.filter(snapshot_at__gte=cutoff)
    if ids is not None:
        qs = qs.filter(blueprint_type_id__in=list(ids))
    return {c.blueprint_type_id: c for c in qs}


def page(facility, market, rates=None, skills: dict | None = None) -> dict:
    """{sizes: [{key, label, fits, stages: [T1, T2, Veles or None], rows: [the T2 choices]}], ready, facility, freshness}."""
    builds = {(b.product_type_id, b.decryptor_type_id): b
              for b in ModuleBuild.objects.filter(facility=facility, product_type_id__in=product_type_ids())} if facility is not None else {}
    snaps = list(PriceSnapshot.objects.filter(location=market, type_id__in=type_ids())) if market is not None else []
    prices = {p.type_id: p.sell_min for p in snaps if p.sell_min}
    buys = {p.type_id: p.buy_max for p in snaps if p.buy_max}
    bp = fresh_blueprint_prices(blueprint_type_ids())
    names = dict(MaterialType.objects.filter(type_id__in=type_ids()).values_list("type_id", "name"))
    factor = skill_factor(skills)
    sizes = []
    for size in SIZES:
        t1 = _simple_stage("T1", size["t1"], builds.get((size["t1"], 0)), bp.get(size["t1_bp"]), None, None, prices, buys, names, rates)
        rows = _t2_rows(size, builds, bp, t1["total"] if t1 else None, prices, names, factor)
        t2 = _t2_stage(size, rows, prices, buys, names, rates)
        veles = None
        if size["veles"]:
            veles = _simple_stage("Veles", size["veles"], builds.get((size["veles"], 0)), bp.get(size["veles_bp"]), size["t2"],
                                  t2["total"] if t2 else None, prices, buys, names, rates)
        sizes.append({"key": size["key"], "label": size["label"], "fits": size["fits"], "has_veles": bool(size["veles"]),
                      "stages": [t1, t2, veles], "rows": rows})
    return {
        "sizes": sizes,
        "ready": bool(builds),
        "skill_factor": factor,
        "freshness": {
            "builds": max((b.fetched_at for b in builds.values()), default=None),
            "prices": max((p.fetched_at for p in snaps), default=None),
            "contracts": max((c.snapshot_at for c in bp.values()), default=None),
        },
    }
