from typing import Any


def has_dependency_data(case: dict[str, Any], context: dict[str, Any]) -> bool:
    if case.get("id") == "get_home_feed":
        return ensure_home_feed_context(context)

    extract_names = list(case.get("extract", {}))
    if not extract_names:
        return False
    return all(context.get(name) not in (None, "", []) for name in extract_names)


def ensure_home_feed_context(context: dict[str, Any]) -> bool:
    user_uuids = context.get("feed_user_uuids") or []
    if not user_uuids:
        return False

    context.setdefault("feed_user_uuid", user_uuids[0])
    if len(user_uuids) > 1:
        context.setdefault("target_user_uuid", user_uuids[1])
    else:
        context.setdefault("target_user_uuid", user_uuids[0])
    return bool(context.get("feed_user_uuid") and context.get("target_user_uuid"))
