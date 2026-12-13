"""EVE Ref: reference data and the industry cost API."""

import logging
import re

from .http import get_json

logger = logging.getLogger(__name__)

REF_BASE = "https://ref-data.everef.net"
COST_URL = "https://api.everef.net/v1/industry/cost"


def get_type(type_id: int) -> dict:
    return get_json(f"{REF_BASE}/types/{int(type_id)}")


def get_group(group_id: int) -> dict:
    return get_json(f"{REF_BASE}/groups/{int(group_id)}")


def get_blueprint(blueprint_type_id: int) -> dict:
    return get_json(f"{REF_BASE}/blueprints/{int(blueprint_type_id)}")


def get_category(category_id: int) -> dict:
    return get_json(f"{REF_BASE}/categories/{int(category_id)}")


def type_name(data: dict) -> str:
    name = data.get("name") or {}
    if isinstance(name, dict):
        return name.get("en") or next(iter(name.values()), "")
    return str(name)


_DURATION = re.compile(r"P(?:(?P<d>\d+)D)?T?(?:(?P<h>\d+)H)?(?:(?P<m>\d+)M)?(?:(?P<s>[\d.]+)S)?")


def parse_duration(iso: str) -> int:
    """ISO-8601 duration (PT2H18M43S) → seconds."""
    if not iso:
        return 0
    m = _DURATION.fullmatch(iso)
    if not m:
        return 0
    d = int(m.group("d") or 0)
    h = int(m.group("h") or 0)
    mi = int(m.group("m") or 0)
    s = float(m.group("s") or 0)
    return int(d * 86400 + h * 3600 + mi * 60 + s)


def industry_cost(
    product_id: int,
    *,
    system_id: int,
    structure_type_id: int | None,
    rig_type_ids=(),
    facility_tax_pct: float = 0,
    me: int = 0,
    te: int = 0,
    runs: int = 1,
    skills: dict | None = None,
    decryptor_id: int | None = None,
) -> dict:
    """The whole answer of the EVE Ref cost API for one product: {manufacturing: {product id: block},
    invention: {blueprint id: block}, ...}. `decryptor_id` only changes the invention block (0.45.0)."""
    params = [
        ("product_id", int(product_id)),
        ("runs", int(runs)),
        ("me", int(me)),
        ("te", int(te)),
        ("system_id", int(system_id)),
        ("facility_tax", float(facility_tax_pct) / 100.0),
    ]
    if structure_type_id:
        params.append(("structure_type_id", int(structure_type_id)))
    for rig in rig_type_ids or ():
        params.append(("rig_id", int(rig)))
    if decryptor_id:
        params.append(("decryptor_id", int(decryptor_id)))
    for key, value in (skills or {}).items():
        params.append((key, int(value)))
    return get_json(COST_URL, params=params) or {}


def manufacturing_cost(
    product_id: int,
    *,
    system_id: int,
    structure_type_id: int | None,
    rig_type_ids=(),
    facility_tax_pct: float = 0,
    me: int = 0,
    te: int = 0,
    runs: int = 1,
    skills: dict | None = None,
) -> dict:
    """Return the `manufacturing.<product_id>` block of the EVE Ref cost API.

    Quantities already include ME, structure and rig bonuses. Material prices
    in the response are ignored by us (we price with our own market snapshot).
    """
    data = industry_cost(product_id, system_id=system_id, structure_type_id=structure_type_id, rig_type_ids=rig_type_ids,
                         facility_tax_pct=facility_tax_pct, me=me, te=te, runs=runs, skills=skills)
    block = (data.get("manufacturing") or {}).get(str(int(product_id)))
    if not block:
        raise ValueError(f"EVE Ref returned no manufacturing block for {product_id}: {str(data)[:200]}")
    return block


def normalise_invention_block(block: dict) -> dict:
    """An invention block per attempt: {probability, runs_per_copy, me, te, materials [{type_id, quantity}], job_cost, time_seconds}.

    The API answers for the attempts one copy takes on average (`runs` = 1 / probability, with every skill at V);
    we store one attempt, so the page can apply the member's own skills to the probability."""
    attempts = float(block.get("runs") or 0) or 1.0
    materials = [{"type_id": int(type_id), "quantity": float(m.get("quantity") or 0) / attempts}
                 for type_id, m in (block.get("materials") or {}).items()]
    materials.sort(key=lambda x: x["type_id"])
    return {
        "probability": float(block.get("probability") or 0),
        "runs_per_copy": int(block.get("runs_per_copy") or 0),
        "me": int(block.get("me") or 0),
        "te": int(block.get("te") or 0),
        "materials": materials,
        "job_cost": float(block.get("total_job_cost") or 0) / attempts,
        "time_seconds": int(parse_duration(block.get("time") or "") / attempts),
    }


def normalise_cost_block(block: dict, runs: int = 1) -> dict:
    """Pick the fields we store from a cost block, per run: a block asked for `runs` runs is divided back to one
    (quantities then carry fractions: 357 of an input over 100 runs is 3.57 a run)."""
    runs = max(1, int(runs or 1))
    materials = []
    for type_id, m in (block.get("materials") or {}).items():
        materials.append({"type_id": int(type_id), "quantity": float(m.get("quantity") or 0) / runs})
    materials.sort(key=lambda x: -x["quantity"])
    return {
        "materials": materials,
        "estimated_item_value": float(block.get("estimated_item_value") or 0) / runs,
        "job_cost": float(block.get("total_job_cost") or 0) / runs,
        "system_cost_isk": float(block.get("system_cost_index") or 0) / runs,
        "scc_surcharge": float(block.get("scc_surcharge") or 0) / runs,
        "facility_tax_isk": float(block.get("facility_tax") or 0) / runs,
        "time_seconds": parse_duration(block.get("time_per_run") or block.get("time") or ""),
        "materials_volume": float(block.get("materials_volume") or 0) / runs,
    }
