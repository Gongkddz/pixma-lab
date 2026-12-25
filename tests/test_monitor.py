from __future__ import annotations

from pixma_lab.devices import parse_windows_instance
from pixma_lab.monitor import watch_events


def _dev(pid: str, instance: str, name: str):
    parsed = parse_windows_instance(f"USB\\VID_04A9&PID_{pid}\\{instance}", name)
    assert parsed is not None
    return parsed


def test_watch_yields_snapshot_then_add_remove_only() -> None:
    normal = _dev("1746", "A160BC", "Canon MP280 series")
    service = _dev("12FE", "A160BC", "Canon service-mode device")
    sequence = iter([
        [normal],
        [normal],
        [],
        [service],
        [service],
    ])
    events = list(watch_events(lambda: next(sequence), interval=0, polls=5))

    assert [event.kind for event in events] == ["snapshot", "update", "update"]
    assert events[0].devices == (normal,)
    assert events[1].removed == (normal,)
    assert events[1].added == ()
    assert events[1].devices == ()
    assert events[2].added == (service,)
    assert events[2].removed == ()
    assert events[2].devices == (service,)


def test_watch_event_json_is_complete_and_serializable() -> None:
    normal = _dev("1746", "A160BC", "Canon MP280 series")
    event = next(watch_events(lambda: [normal], interval=0, polls=1))
    payload = event.to_dict()
    assert payload["event"] == "snapshot"
    assert payload["added"] == []
    assert payload["removed"] == []
    assert payload["devices"][0]["vid_pid"] == "04A9:1746"
    assert payload["ts"]


def test_watch_handles_no_devices_and_invalid_options() -> None:
    events = list(watch_events(lambda: [], interval=0, polls=2))
    assert len(events) == 1
    assert events[0].kind == "snapshot"
    assert events[0].devices == ()
    try:
        list(watch_events(lambda: [], interval=-1, polls=1))
    except ValueError as exc:
        assert "interval" in str(exc)
    else:
        raise AssertionError("negative interval should be rejected")
