"""Comprehensive benchmark suite for MarkupSafe escape functions.

Supports multiple output formats, escape statistics reporting, and
side-by-side comparison of native vs speedups implementations.

Usage:
    python bench.py                     # Run all benchmarks (text output)
    python bench.py --format json       # JSON output for CI integration
    python bench.py --cases short       # Run only 'short' test cases
    python bench.py --stats             # Include escape density statistics
"""

import argparse
import json
import subprocess
import sys

from markupsafe._native import _escape_stats

# Benchmark test cases: (name, expression_that_produces_string)
BENCH_CASES = {
    "short escape": '"<strong>Hello, World!</strong>"',
    "long escape": '"Hello, World!" * 1000',
    "short plain": '"Hello, World!"',
    "long plain": '"Hello, World!" * 1000',
    "long suffix": '"<strong>Hello, World!</strong>" + "x" * 100_000',
}

IMPLEMENTATIONS = ("native", "speedups")

# Entity modes supported by the native implementation
ENTITY_MODES = ("named", "numeric")


def collect_escape_stats(cases: dict[str, str]) -> dict[str, dict[str, int]]:
    """Evaluate each case expression and return per-case escape statistics."""
    stats: dict[str, dict[str, int]] = {}
    for name, expr in cases.items():
        value = eval(expr)  # noqa: S307
        stats[name] = _escape_stats(value)
        stats[name]["total_chars"] = len(value)
        escapable = sum(v for k, v in stats[name].items() if k != "total_chars")
        stats[name]["escape_density"] = (
            round(escapable / len(value), 6) if len(value) > 0 else 0.0
        )
    return stats


def build_pyperf_command(
    name: str, mod: str, expr: str, entity_mode: str = "named"
) -> list[str]:
    """Build the pyperf timeit command for a single benchmark case.

    When *mod* is ``"native"``, the *entity_mode* parameter selects
    between the named-entity and numeric-entity escape implementations.
    For the ``"speedups"`` module the parameter is ignored since the C
    extension only provides one variant.
    """
    if mod == "native" and entity_mode == "numeric":
        escape_import = (
            f"from markupsafe._{mod} import _escape_inner_numeric as _escape_inner"
        )
    else:
        escape_import = f"from markupsafe._{mod} import _escape_inner"

    return [
        sys.executable,
        "-m",
        "pyperf",
        "timeit",
        "--name",
        f"{name} {mod} ({entity_mode})",
        "-s",
        (
            "import markupsafe\n"
            f"{escape_import}\n"
            "markupsafe._escape_inner = _escape_inner\n"
            "from markupsafe import escape\n"
            f"s = {expr}"
        ),
        "escape(s)",
    ]


def run_benchmarks(
    cases: dict[str, str],
    implementations: tuple[str, ...],
    entity_modes: tuple[str, ...] = ("named",),
    show_stats: bool = False,
    output_format: str = "text",
) -> list[dict[str, object]]:
    """Run the benchmark suite and return collected results.

    When *entity_modes* contains more than one mode, the native
    implementation is benchmarked once per mode so that named-entity
    and numeric-entity performance can be compared side by side.
    """
    results: list[dict[str, object]] = []
    stats = collect_escape_stats(cases) if show_stats else None

    if show_stats and output_format == "text" and stats is not None:
        print("\n=== Escape Statistics ===")
        for case_name, case_stats in stats.items():
            density = case_stats["escape_density"]
            total = case_stats["total_chars"]
            print(f"  {case_name}: {total} chars, density={density}")
        print()

    for name, expr in cases.items():
        for mod in implementations:
            modes = entity_modes if mod == "native" else ("named",)
            for mode in modes:
                cmd = build_pyperf_command(name, mod, expr, entity_mode=mode)
                result_entry: dict[str, object] = {
                    "case": name,
                    "implementation": mod,
                    "entity_mode": mode,
                }
                if stats is not None:
                    result_entry["stats"] = stats.get(name, {})

                proc = subprocess.run(cmd, capture_output=(output_format == "json"))
                result_entry["returncode"] = proc.returncode
                results.append(result_entry)

    return results


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments for the benchmark suite."""
    parser = argparse.ArgumentParser(
        description="MarkupSafe escape benchmark suite"
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )
    parser.add_argument(
        "--cases",
        nargs="*",
        default=None,
        help="Filter to specific case name prefixes (e.g., 'short' 'long')",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        default=False,
        help="Include escape density statistics in output",
    )
    parser.add_argument(
        "--entity-mode",
        choices=["named", "numeric", "both"],
        default="named",
        help=(
            "Entity escaping mode for native implementation: "
            "'named' uses &quot; (default), 'numeric' uses &#34;, "
            "'both' benchmarks both modes for comparison"
        ),
    )
    return parser.parse_args(argv)


def filter_cases(
    cases: dict[str, str], prefixes: list[str] | None
) -> dict[str, str]:
    """Filter benchmark cases by name prefix."""
    if prefixes is None:
        return cases
    return {
        name: expr
        for name, expr in cases.items()
        if any(name.startswith(p) for p in prefixes)
    }


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    selected_cases = filter_cases(BENCH_CASES, args.cases)

    if not selected_cases:
        print("No matching benchmark cases found.", file=sys.stderr)
        sys.exit(1)

    if args.entity_mode == "both":
        entity_modes = ENTITY_MODES
    else:
        entity_modes = (args.entity_mode,)

    results = run_benchmarks(
        selected_cases,
        IMPLEMENTATIONS,
        entity_modes=entity_modes,
        show_stats=args.stats,
        output_format=args.format,
    )

    if args.format == "json":
        print(json.dumps({"benchmarks": results}, indent=2))


if __name__ == "__main__":
    main()
