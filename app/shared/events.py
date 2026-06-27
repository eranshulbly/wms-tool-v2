"""In-process domain event bus.

Modules publish domain events here; other modules subscribe to react. This
keeps producers decoupled from consumers (e.g. `order` does not know that
`assignment` listens to it).

When a module is later extracted into its own service, swap this synchronous
in-process bus for a real broker (AWS SNS/SQS, Kafka, ...) — the publish/
subscribe contract stays the same, so module code barely changes.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class Event:
    """Base class for all domain events."""


Handler = Callable[[Event], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type[Event], list[Handler]] = defaultdict(list)

    def subscribe(self, event_type: type[Event], handler: Handler) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: Event) -> None:
        handlers = self._handlers.get(type(event), [])
        if not handlers:
            logger.debug("No subscribers for %s", type(event).__name__)
        for handler in handlers:
            try:
                handler(event)
            except Exception:  # noqa: BLE001 - one bad subscriber must not break others
                logger.exception(
                    "Error in handler %s for event %s",
                    getattr(handler, "__name__", handler),
                    type(event).__name__,
                )


# Process-wide singleton bus.
event_bus = EventBus()
