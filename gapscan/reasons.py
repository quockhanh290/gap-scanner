"""Validation for analyst-supplied catalyst classifications."""

CATALYST_TYPES = frozenset({
    "earnings", "guidance", "fda_regulatory", "ma_deal", "analyst_action",
    "macro_or_sector_wide", "legal_regulatory_action", "management_change",
    "product_launch", "rumor_unconfirmed", "other", "no_clear_catalyst",
})
SUBSTANCE = frozenset({"hard_fact", "guidance_or_estimate", "rumor_or_speculation", "opinion_or_analyst_view"})
MAGNITUDE = frozenset({"large", "moderate", "small", "unclear"})


def validate(obj) -> tuple[bool, str | None]:
    if not isinstance(obj, dict):
        return False, "reason must be an object"
    if not isinstance(obj.get("id"), str) or not obj["id"]:
        return False, "id must be a non-empty string"
    if obj.get("catalyst_type") not in CATALYST_TYPES:
        return False, "invalid catalyst_type"
    if type(obj.get("is_idiosyncratic")) is not bool:
        return False, "is_idiosyncratic must be a boolean"
    if obj.get("catalyst_substance") not in SUBSTANCE:
        return False, "invalid catalyst_substance"
    if obj.get("magnitude_signal") not in MAGNITUDE:
        return False, "invalid magnitude_signal"
    if not obj["is_idiosyncratic"] and obj["catalyst_type"] != "macro_or_sector_wide":
        return False, "non-idiosyncratic reasons must be macro_or_sector_wide"
    return True, None
