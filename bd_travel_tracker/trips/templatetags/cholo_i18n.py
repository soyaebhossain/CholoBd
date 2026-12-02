"""Tiny bilingual helpers for templates.

Usage::

    {% load cholo_i18n %}
    {% tr "Home" "হোম" %}
    {% pick guide.name_en guide.name_bn %}

Both tags choose the Bangla text when the active language is "bn" and the
Bangla value is not empty, otherwise they fall back to English.
"""

from django import template

register = template.Library()


def _is_bangla(context):
    return context.get("active_language") == "bn"


@register.simple_tag(takes_context=True)
def tr(context, english, bangla=""):
    if _is_bangla(context) and bangla:
        return bangla
    return english


@register.simple_tag(takes_context=True)
def pick(context, english, bangla=""):
    return tr(context, english, bangla)


_BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


@register.simple_tag(takes_context=True)
def num(context, value):
    """Render a number with Bangla digits when Bangla is active."""
    text = str(value if value is not None else "")
    if _is_bangla(context):
        return text.translate(_BN_DIGITS)
    return text


@register.simple_tag(takes_context=True)
def tx(context, english):
    """Translate a fixed English label from Python code (see trips/i18n_terms.py)."""
    from trips.i18n_terms import bangla_term

    return tr(context, english, bangla_term(english))
