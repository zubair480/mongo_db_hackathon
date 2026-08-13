"""Tiny pub/sub so my layer can emit the websocket events the frontend map
listens for, without importing or touching the WS server. The backend
subscribes once and pipes these to WS /stream.

Contract events: procedure_captured, coverage_changed, gap_created, fix_created
"""
_subscribers = []


def subscribe(fn):
    """fn(event_name: str, payload: dict). Backend registers its WS broadcaster."""
    _subscribers.append(fn)


def publish(event: str, payload: dict):
    for fn in list(_subscribers):
        try:
            fn(event, payload)
        except Exception as e:  # noqa: BLE001 — a broken subscriber can't break capture
            print(f"[events] subscriber error on {event}: {e}")
