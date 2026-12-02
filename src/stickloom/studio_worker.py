"""Isolate a Studio render while forwarding interactive Windows cancellation."""
import signal

from .cli import main


def interrupt(number, frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, interrupt)
    raise SystemExit(main())
