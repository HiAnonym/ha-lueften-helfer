"""Follow a window that was opened without starting a run, from opening to the end of the observation (specification 8.1)."""

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from custom_components.lueftassistent.const import Status
from custom_components.lueftassistent.coordinator.run import Run, Snapshot

SHORT_OBSERVATION = timedelta(minutes=10)
CURVE_SPAN = timedelta(minutes=10)


class OpeningRecorder:
    """
    Record an opening nobody started a run for.

    An opening is a run without a user, kept apart from the room's own run: "airing" while the window is open, then
    "observing". Only a window seen closed before counts as newly opened, so neither an ended run whose window is still
    open nor a contact that comes back after a restart starts one. Likewise only a window seen open just before counts as
    closed: when its contact reported nothing in between, the closing time is unknown and the opening is forgotten.
    """

    def __init__(
        self,
        stored: dict[str, Any],
        *,
        begin: Callable[[datetime], Run],
        close: Callable[[Run, datetime], None],
        finish: Callable[[Run, datetime, bool], None],
        save: Callable[[], None],
    ) -> None:
        """
        Take over an opening that was stored before a restart or a reload.

        Args:
            stored: The room's mutable state; the opening lives under "opening".
            begin: Returns a new run with the values and the surroundings of this moment.
            close: Notes the closing time and the values of this moment on the run.
            finish: Logs the observed opening; the flag says whether the observation was interrupted.
            save: Queues the stored state for saving.

        """
        self._stored = stored
        self._begin = begin
        self._close = close
        self._finish = finish
        self._save = save
        self._was_closed = False
        self._was_open = False
        stored_opening = stored.get("opening")
        self.opening = Run.from_dict(stored_opening) if isinstance(stored_opening, dict) else None
        if self.opening is not None:
            self.opening.continued = True

    def update(
        self,
        now: datetime,
        *,
        window_open: bool,
        window_closed: bool,
        idle: bool,
        minimum: timedelta,
        observation: timedelta,
        values: Snapshot,
        over_limit: bool,
    ) -> None:
        """
        Advance the opening.

        Args:
            now: The current time.
            window_open: Whether a contact reports open.
            window_closed: Whether every contact reports closed; both are False while the state is unknown.
            idle: Whether the room has no run of its own.
            minimum: How long a window has to be open to count as ventilation.
            observation: The room's observation time; a shorter opening is observed for ten minutes at most.
            values: The readings of this moment.
            over_limit: Whether the humidity is above the room's limit.

        """
        was_closed, self._was_closed = self._was_closed, window_closed
        was_open, self._was_open = self._was_open, window_open
        opening = self.opening
        if opening is not None:
            _sample(opening, now, values)
            if opening.status is Status.AIRING:
                if window_closed and was_open:
                    self._close(opening, now)
                    _sample(opening, now, values)
                    if over_limit:
                        opening.over_limit_after_s = 0
                    self._keep(opening)
                elif window_closed:
                    self.drop()
            elif window_open:
                self._end(opening, now, interrupted=True)
            else:
                closed_at = opening.closed_at or now
                if over_limit and opening.over_limit_after_s is None:
                    opening.over_limit_after_s = round((now - closed_at).total_seconds())
                    self._keep(opening)
                short = closed_at - (opening.started_at or closed_at) < minimum
                if now - closed_at >= (min(observation, SHORT_OBSERVATION) if short else observation):
                    self._end(opening, now, interrupted=False)
        if self.opening is None and idle and was_closed and window_open:
            opening = self._begin(now)
            _sample(opening, now, values)
            self._keep(opening)

    def take_over(self, now: datetime, buffer: timedelta) -> Run | None:
        """
        End the opening because a run is started.

        Args:
            now: The current time.
            buffer: How long after the opening a start still belongs to it.

        Returns:
            The opening when the window is still open and was opened within the buffer, so the run can begin with it.

        """
        opening = self.opening
        if opening is None:
            return None
        if opening.status is Status.OBSERVING:
            self._end(opening, now, interrupted=True)
            return None
        self._keep(None)
        return opening if now - (opening.started_at or now) <= buffer else None

    def drop(self) -> None:
        """Forget the opening without logging it."""
        if self.opening is not None:
            self._keep(None)

    def _end(self, opening: Run, now: datetime, *, interrupted: bool) -> None:
        self._keep(None)
        self._finish(opening, now, interrupted)

    def _keep(self, opening: Run | None) -> None:
        self.opening = opening
        self._stored["opening"] = None if opening is None else opening.to_dict()
        self._save()


def _sample(opening: Run, now: datetime, values: Snapshot) -> None:
    """Add temperature and humidity to the curve when they changed, in the first minutes after opening and after closing."""
    started_at = opening.started_at or now
    if now - (opening.closed_at or started_at) > CURVE_SPAN:
        return
    point = [values.get("t"), values.get("rh")]
    if not opening.curve or opening.curve[-1][1:] != point:
        opening.curve.append([round((now - started_at).total_seconds()), *point])
