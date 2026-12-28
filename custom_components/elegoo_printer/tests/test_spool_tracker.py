"""Tests for the per-tray filament remaining tracker."""

from __future__ import annotations

import pytest

from custom_components.elegoo_printer.spool_tracker import (
    EMPTY_GRACE_SECONDS,
    SpoolTracker,
    TrackerEvents,
    TrackerInput,
)

ALL_LOADED = {0: True, 1: True, 2: False, 3: True}


def _run(  # noqa: PLR0913
    tracker: SpoolTracker,
    key: str,
    total: float | None,
    steps: list[tuple[float, int]],
    *,
    end: str = "complete",
    trays: dict[int, bool] | None = None,
) -> None:
    """Feed a print: (percent, active tray) steps, then a terminal status."""
    trays = trays if trays is not None else ALL_LOADED
    for percent, tray in steps:
        tracker.update(
            TrackerInput(
                job_active=True,
                job_key=key,
                filename=f"{key}.gcode",
                percent=percent,
                total_grams=total,
                active_tray=tray,
                trays_loaded=trays,
            )
        )
    last_tray = steps[-1][1] if steps else None
    tracker.update(
        TrackerInput(
            job_complete=end == "complete",
            job_stopped=end == "stopped",
            job_key=key,
            filename=f"{key}.gcode",
            percent=None,
            total_grams=total,
            active_tray=last_tray,
            trays_loaded=trays,
        )
    )


def test_trays_start_unknown() -> None:
    """Nothing is assumed about spools the tracker has never seen loaded."""
    tracker = SpoolTracker()
    tracker.update(TrackerInput(trays_loaded=ALL_LOADED))
    assert all(t.remaining is None for t in tracker.trays)


def test_complete_print_bills_full_total() -> None:
    """A completed print is charged 100% even if the last percent was 99."""
    tracker = SpoolTracker()
    tracker.set_remaining(1, 1000)
    _run(tracker, "a", 100.0, [(10, 1), (50, 1), (99, 1)])
    assert tracker.trays[1].remaining == pytest.approx(900)
    assert tracker.job.finished


def test_stopped_print_bills_only_progress() -> None:
    """A stopped print is charged only for what it got through."""
    tracker = SpoolTracker()
    tracker.set_remaining(1, 1000)
    _run(tracker, "a", 200.0, [(5, 1), (25, 1)], end="stopped")
    assert tracker.trays[1].remaining == pytest.approx(950)


def test_auto_refill_splits_between_trays() -> None:
    """Auto-refill mid-print: each tray pays for its own share."""
    tracker = SpoolTracker()
    tracker.set_remaining(1, 100)
    tracker.set_remaining(3, 1000)
    loaded = dict(ALL_LOADED)
    tracker.update(TrackerInput(trays_loaded=loaded))
    _run(tracker, "horn", 801.73, [(10, 1), (23, 1)], end="none", trays=loaded)
    # tray 1 runs dry and the printer switches to tray 3
    out = {**loaded, 1: False}
    steps = [(23, 3), (60, 3), (100, 3)]
    _run(tracker, "horn", 801.73, steps, trays=out)
    assert tracker.trays[1].remaining == 0
    assert tracker.trays[1].last_runout_used == pytest.approx(801.73 * 0.23, abs=0.01)
    assert tracker.trays[3].remaining == pytest.approx(1000 - 801.73 * 0.77)
    assert sum(tracker.job.per_tray.values()) == pytest.approx(801.73)


def test_waits_for_total_before_billing() -> None:
    """Progress seen before the file's grams arrive is billed once they do."""
    tracker = SpoolTracker()
    tracker.set_remaining(0, 500)
    tracker.update(
        TrackerInput(job_active=True, job_key="a", percent=20, active_tray=0)
    )
    assert tracker.trays[0].remaining == 500
    tracker.update(
        TrackerInput(
            job_active=True, job_key="a", percent=40, total_grams=100, active_tray=0
        )
    )
    assert tracker.trays[0].remaining == pytest.approx(460)


def test_same_file_printed_twice_bills_twice() -> None:
    """A repeat of a finished job with the same key is a new print."""
    tracker = SpoolTracker()
    tracker.set_remaining(1, 1000)
    _run(tracker, "shelf", 58.22, [(50, 1)])
    _run(tracker, "shelf", 58.22, [(50, 1)])
    assert tracker.trays[1].remaining == pytest.approx(1000 - 2 * 58.22)


def test_terminal_status_after_finish_does_not_rebill() -> None:
    """Repeated complete snapshots after a print change nothing."""
    tracker = SpoolTracker()
    tracker.set_remaining(1, 1000)
    _run(tracker, "a", 100.0, [(50, 1)])
    for _ in range(3):
        tracker.update(
            TrackerInput(
                job_complete=True, job_key="a", total_grams=100.0, active_tray=1
            )
        )
    assert tracker.trays[1].remaining == pytest.approx(900)


def test_empty_to_loaded_is_new_spool() -> None:
    """Loading an empty tray assumes a fresh spool of the configured weight."""
    tracker = SpoolTracker()
    tracker.new_spool_weight = 750
    tracker.update(TrackerInput(trays_loaded={2: False}))
    events = tracker.update(TrackerInput(trays_loaded={2: True}))
    assert events.loaded == [2]
    assert tracker.trays[2].remaining == 750


def test_unloaded_while_idle_keeps_remaining() -> None:
    """Taking a spool out between prints is not a run-out."""
    tracker = SpoolTracker()
    tracker.update(TrackerInput(trays_loaded={0: True}))
    tracker.set_remaining(0, 300)
    events = tracker.update(TrackerInput(trays_loaded={0: False}))
    assert events.ran_out == []
    assert tracker.trays[0].remaining == 300


def test_usage_factor_scales_billing() -> None:
    """The usage factor corrects for slicer estimates running high or low."""
    tracker = SpoolTracker()
    tracker.usage_factor = 0.9
    tracker.set_remaining(1, 1000)
    _run(tracker, "a", 100.0, [(100, 1)])
    assert tracker.trays[1].remaining == pytest.approx(910)


def test_round_trip_storage() -> None:
    """State survives a save and load, including a job in progress."""
    tracker = SpoolTracker()
    tracker.set_remaining(3, 380, spool_weight=1000)
    tracker.update(
        TrackerInput(
            job_active=True, job_key="a", percent=30, total_grams=100, active_tray=3
        )
    )
    restored = SpoolTracker()
    restored.load_dict(tracker.as_dict())
    assert restored.trays[3].remaining == pytest.approx(350)
    assert restored.trays[3].used == pytest.approx(650)
    # carries on billing from 30%, not from 0
    restored.update(
        TrackerInput(
            job_active=True, job_key="a", percent=50, total_grams=100, active_tray=3
        )
    )
    assert restored.trays[3].remaining == pytest.approx(330)


def test_unknown_tray_is_not_billed() -> None:
    """No active tray reported: wait rather than guess."""
    tracker = SpoolTracker()
    tracker.set_remaining(0, 100)
    tracker.update(
        TrackerInput(job_active=True, job_key="a", percent=50, total_grams=100)
    )
    assert tracker.job.billed_percent == 0
    tracker.update(
        TrackerInput(
            job_active=True, job_key="a", percent=60, total_grams=100, active_tray=0
        )
    )
    assert tracker.trays[0].remaining == pytest.approx(40)


def _printing(
    percent: float,
    *,
    loaded: bool,
    active: int | None = 1,
    paused: bool = False,
    others: dict[int, bool] | None = None,
) -> TrackerInput:
    """Snapshot of a print fed by tray 1."""
    return TrackerInput(
        job_active=True,
        job_paused=paused,
        job_key="pod",
        filename="pod.gcode",
        percent=percent,
        total_grams=500.0,
        active_tray=active,
        trays_loaded={**(others or {}), 1: loaded},
    )


def _feeding_tracker() -> SpoolTracker:
    """Tray 1 holds 400 g and has fed 10 % (50 g) of a 500 g print."""
    tracker = SpoolTracker()
    tracker.update(TrackerInput(trays_loaded={1: True}), now=0)
    tracker.set_remaining(1, 400)
    tracker.update(_printing(10, loaded=True), now=0)
    return tracker


def test_short_empty_report_while_feeding_is_ignored() -> None:
    """The printer says empty for 30 s but keeps printing from the tray."""
    tracker = _feeding_tracker()
    for start in (100, 600, 1100, 1300):
        for step, loaded, active in ((0, False, 1), (15, False, None), (30, True, 1)):
            events = tracker.update(
                _printing(20, loaded=loaded, active=active), now=start + step
            )
            assert events.ran_out == []
            assert events.loaded == []
    assert tracker.trays[1].remaining == pytest.approx(300)
    assert tracker.trays[1].last_runout_used is None


def test_brief_empty_reports_are_counted_per_job() -> None:
    """Each brief empty report is one event, and a new job starts from zero."""
    tracker = _feeding_tracker()
    for count, start in enumerate((100, 600), start=1):
        first = tracker.update(_printing(20, loaded=False), now=start)
        assert first.empty_reports == [1]
        assert tracker.update(_printing(20, loaded=False), now=start + 15) == (
            TrackerEvents()
        )
        tracker.update(_printing(20, loaded=True), now=start + 30)
        assert tracker.empty_reports == {1: count}
    done = _printing(100, loaded=True)
    done.job_active, done.job_complete = False, True
    tracker.update(done, now=700)
    tracker.update(_printing(0, loaded=True), now=800)
    assert tracker.empty_reports == {}


def test_progress_is_still_billed_during_an_empty_blip() -> None:
    """Filament used while the tray reads empty is not lost."""
    tracker = _feeding_tracker()
    tracker.update(_printing(12, loaded=False), now=100)
    tracker.update(_printing(14, loaded=True), now=130)
    assert tracker.trays[1].remaining == pytest.approx(330)


def test_empty_past_the_grace_period_is_a_run_out() -> None:
    """A tray that stays empty has run out, even if nothing else changes."""
    tracker = _feeding_tracker()
    assert tracker.update(_printing(10, loaded=False), now=100).ran_out == []
    late = 100 + EMPTY_GRACE_SECONDS
    assert tracker.update(_printing(10, loaded=False), now=late).ran_out == [1]
    assert tracker.trays[1].remaining == 0


def test_pause_while_empty_is_a_run_out_and_reload_is_a_new_spool() -> None:
    """A real run-out pauses the print; a spool loaded then is a new one."""
    tracker = _feeding_tracker()
    assert tracker.update(_printing(10, loaded=False), now=100).ran_out == []
    paused = tracker.update(_printing(10, loaded=False, paused=True), now=105)
    assert paused.ran_out == [1]
    events = tracker.update(_printing(10, loaded=True, paused=True), now=150)
    assert events.loaded == [1]
    assert tracker.trays[1].remaining == tracker.new_spool_weight


def test_switching_tray_confirms_the_run_out() -> None:
    """Auto-refill moving to another tray ends the wait at once."""
    tracker = _feeding_tracker()
    other = {2: True}
    tracker.update(_printing(10, loaded=False, others=other), now=100)
    switched = _printing(10, loaded=False, active=2, others=other)
    events = tracker.update(switched, now=110)
    assert events.ran_out == [1]
    assert tracker.trays[1].remaining == 0
