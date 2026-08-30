from contextvars import ContextVar


_request_timings: ContextVar[dict[str, float] | None] = ContextVar(
    "request_timings",
    default=None,
)


def start_request_timings() -> object:
    return _request_timings.set({})


def reset_request_timings(token: object) -> None:
    _request_timings.reset(token)


def record_request_timing(name: str, elapsed_ms: float) -> None:
    timings = _request_timings.get()
    if timings is not None:
        timings[name] = elapsed_ms


def format_request_timings() -> str:
    timings = _request_timings.get()
    if not timings:
        return ""
    return " ".join(f"{name}={elapsed_ms:.1f}ms" for name, elapsed_ms in timings.items())
