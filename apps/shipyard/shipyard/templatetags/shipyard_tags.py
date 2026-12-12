from django import template

register = template.Library()


@register.simple_tag
def shipyard_logout_url():
    """Auth's logout address, whatever it is named in this version."""
    from django.urls import NoReverseMatch, reverse

    for name in ("logout", "auth_logout", "authentication:logout"):
        try:
            return reverse(name)
        except NoReverseMatch:
            continue
    return "/account/logout/"


@register.simple_tag
def shipyard_logout_url():
    """Auth's logout address, whatever it is named in this version."""
    from django.urls import NoReverseMatch, reverse

    for name in ("logout", "auth_logout", "authentication:logout"):
        try:
            return reverse(name)
        except NoReverseMatch:
            continue
    return "/account/logout/"


@register.filter
def remaining(delta):
    """A timedelta as '2h 13m' / '3d 4h'; 'done' once it has passed."""
    if delta is None:
        return "–"
    seconds = int(delta.total_seconds())
    if seconds <= 0:
        return "done"
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes:02d}m"
    return f"{minutes}m"


@register.filter
def isk(value, digits=1):
    """92683787 → '92.7 M'; None → '–'."""
    if value is None:
        return "–"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "–"
    sign = "-" if v < 0 else ""
    a = abs(v)
    if a >= 1e9:
        return f"{sign}{a / 1e9:.{digits}f} B"
    if a >= 1e6:
        return f"{sign}{a / 1e6:.{digits}f} M"
    if a >= 1e3:
        return f"{sign}{a / 1e3:.{digits}f} k"
    return f"{sign}{a:.{max(0, digits)}f}"


@register.filter
def isk_auto(value):
    """ISK with the decimals the size allows (owner's rule): under 10 k two decimals ('1.23 k'),
    from 10 k one ('12.3 k'), from 100 k none ('154 k'); millions three ('2.850 M', so the
    thousands stay visible, owner 2026-10-09); None → '–'."""
    try:
        a = abs(float(value))
    except (TypeError, ValueError):
        return "–"
    return isk(value, 3 if a >= 1e6 else 0 if a >= 1e5 else 1 if a >= 1e4 else 2)


@register.filter
def isk_full(value):
    """Full ISK with thousands separators."""
    if value is None:
        return "–"
    try:
        return f"{float(value):,.2f}"
    except (TypeError, ValueError):
        return "–"


@register.filter
def pct(value, digits=1):
    if value is None:
        return "–"
    try:
        return f"{float(value) * 100:.{digits}f} %"
    except (TypeError, ValueError):
        return "–"


@register.filter
def num(value, digits=1):
    if value is None:
        return "–"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "–"
    if v == int(v) and digits == 0:
        return f"{int(v):,}"
    return f"{v:,.{digits}f}"


@register.filter
def qty(value):
    """A quantity per unit: whole numbers plain ('450'), fractions with up to two decimals ('6.3', '0.05'); None → '–'."""
    if value is None:
        return "–"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "–"
    if abs(v - round(v)) < 1e-9:
        return f"{int(round(v)):,}"
    return f"{v:,.2f}".rstrip("0").rstrip(".")


@register.filter
def duration(seconds):
    try:
        s = int(seconds)
    except (TypeError, ValueError):
        return "–"
    if s <= 0:
        return "–"
    d, rem = divmod(s, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    if d:
        return f"{d}d {h}h"
    if h:
        return f"{h}h {m:02d}m"
    return f"{m}m"


@register.filter
def depth(value):
    """Market depth in days; None → '–', > 999 → '999+'."""
    if value is None:
        return "–"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "–"
    if v > 999:
        return "999+"
    return f"{v:.1f}"


@register.filter
def get_item(mapping, key):
    """{{ dict|get_item:key }}"""
    try:
        return mapping.get(key)
    except AttributeError:
        return None


@register.filter
def variant_label(value):
    from ..services.reprocessing import variant_label as _label
    return _label(value)


@register.filter
def area_label(value):
    from ..services.reprocessing import AREA_LABELS
    return AREA_LABELS.get(value, value)


@register.filter
def slug(value):
    import re
    return re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")


@register.filter
def profit_class(value):
    if value is None:
        return "text-muted"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return ""
    return "text-success fw-semibold" if v > 0 else "text-danger"


@register.filter
def mil(value, sign=False):
    """Millions with one decimal for the Finance tab: 2703077119 → '2,703.1 M'; sign=True adds + or −."""
    if value is None:
        return "–"
    try:
        v = float(value) / 1e6
    except (TypeError, ValueError):
        return "–"
    return f"{v:+,.1f} M" if sign else f"{v:,.1f} M"


@register.filter
def kilo(value):
    """Whole thousands for counts such as LP: 519375 → '519k', 950 → '950', None → '–' (owner, 2026-11-08)."""
    if value is None:
        return "–"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "–"
    if abs(v) < 1000:
        return f"{v:,.0f}"
    return f"{v / 1000:,.0f}k"


@register.filter
def split(value, sep=" "):
    """"7 14 30"|split -> ["7", "14", "30"]."""
    return str(value).split(sep)


@register.filter
def mail_kind(value):
    """'corp' → 'Corp' on the Mail tab."""
    from ..services.mail import KIND_LABELS

    return KIND_LABELS.get(value, value)
