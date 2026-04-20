def _escape_inner(s: str, /) -> str:
    return (
        s.replace("&", "&amp;")
        .replace(">", "&gt;")
        .replace("<", "&lt;")
        .replace("'", "&#39;")
        .replace('"', "&quot;")
    )


def _escape_inner_numeric(s: str, /) -> str:
    """Escape using only numeric character references for quotes.

    This uses ``&#39;`` and ``&#34;`` instead of named entities.
    Provided for backward-compatibility benchmarking and contexts where
    numeric references are preferred.
    """
    return (
        s.replace("&", "&amp;")
        .replace(">", "&gt;")
        .replace("<", "&lt;")
        .replace("'", "&#39;")
        .replace('"', "&#34;")
    )


def _escape_stats(s: str, /) -> dict[str, int]:
    """Return a count of each HTML-escapable character found in the string.

    This is used by the benchmark suite to report escape density metrics
    without performing the actual escaping.
    """
    return {
        "&": s.count("&"),
        "<": s.count("<"),
        ">": s.count(">"),
        "'": s.count("'"),
        '"': s.count('"'),
    }
