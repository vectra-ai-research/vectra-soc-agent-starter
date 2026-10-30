"""Smoke tests for the report executor.

Focus: the vectra_rest argument path (YAML `arguments` must reach the
client method through its **params signature) and literal coercion —
the exact regression class CI previously could not catch.

Run from skills/vectra-reports/:

    uv run --extra dev pytest -q tests
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.client import VectraAPIError  # noqa: E402
from engine.executor import (  # noqa: E402
    _coerce_argument,
    _merge_template_context,
    _rows_from_investigation_response,
    _run_vectra_rest,
)
from engine.loader import VectraRestDataSource  # noqa: E402


class StubClient:
    """Mimics VectraClient's **params REST helper shape."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def get_detections(self, **params):
        self.calls.append(params)
        return {"results": [{"id": 1, "type": "hidden_dns_tunnel"}]}


def test_rest_arguments_reach_kwargs_method():
    ds = VectraRestDataSource(
        id="open_detections",
        client_method="get_detections",
        arguments={"page": "1", "page_size": "{{ page_size }}"},
    )
    client = StubClient()
    rows, meta = asyncio.run(_run_vectra_rest(ds, {"page_size": 25}, client))
    assert client.calls == [{"page": 1, "page_size": 25}]
    assert rows == [{"id": 1, "type": "hidden_dns_tunnel"}]
    assert meta["request_id"] is None


def test_rest_unknown_method_rejected():
    ds = VectraRestDataSource(
        id="bad",
        client_method="submit_investigation_query",
        arguments={},
    )
    with pytest.raises(ValueError, match="not allowlisted"):
        asyncio.run(_run_vectra_rest(ds, {}, StubClient()))


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("25", 25),
        ("-3", -3),
        ("true", True),
        ("False", False),
        ("active", "active"),
        ("1.5", "1.5"),  # floats stay strings — httpx renders them fine
    ],
)
def test_coerce_argument(raw, expected):
    assert _coerce_argument(raw) == expected


def test_merge_template_context_renders_source_parameters():
    ctx = _merge_template_context(
        {"hours": 24}, {"window": "last {{ hours }}h"}
    )
    assert ctx == {"hours": 24, "window": "last 24h"}


# --- Investigate API row format ---------------------------------------------
#
# The API is moving from one object per row to one array per row, with a
# `columns` list giving the order. Before this was handled, array rows were
# silently dropped and reports rendered with no rows and no error.

PAIR_COLUMNS = [
    ["timestamp", [{"type": "timestamp"}, ""]],
    ["identity_principal", [{"type": "string"}, ""]],
    ["error_code", [{"type": "number"}, ""]],
    ["is_managed", [{"type": "boolean"}, ""]],
]


def test_object_rows_pass_through():
    resp = {"data": [{"a": 1}, {"a": 2}], "meta": {"columns": PAIR_COLUMNS}}
    assert _rows_from_investigation_response(resp) == [{"a": 1}, {"a": 2}]


def test_array_rows_are_keyed_by_meta_columns():
    """Shape of a real entra.signins response (30 Oct 2026), trimmed."""
    resp = {
        "data": [
            ["2026-10-30T12:06:14+00:00", "pm@demolab.vectra.ai", 50126, False],
            ["2026-10-30T09:39:16+00:00", "pm@demolab.vectra.ai", 53011, None],
        ],
        "request_id": "e1868ac6-5f6a-44a4-b98b-80e32e2b75d7",
        "meta": {"query_status": "SUCCESS", "num_rows_available": 2,
                 "columns": PAIR_COLUMNS},
    }
    rows = _rows_from_investigation_response(resp)
    assert rows[0] == {
        "timestamp": "2026-10-30T12:06:14+00:00",
        "identity_principal": "pm@demolab.vectra.ai",
        "error_code": 50126,
        "is_managed": False,
    }
    assert rows[1]["is_managed"] is None


def test_array_rows_with_results_block_layout():
    resp = {"results": {"columns": ["a", "b"], "data": [[1, 2], [3, 4]]}}
    assert _rows_from_investigation_response(resp) == [
        {"a": 1, "b": 2}, {"a": 3, "b": 4},
    ]


def test_duplicate_column_names_are_not_overwritten():
    resp = {"data": [[1, 2]], "meta": {"columns": ["ip", "ip"]}}
    assert _rows_from_investigation_response(resp) == [{"ip": 1, "ip_2": 2}]


def test_array_rows_without_columns_raise_rather_than_vanish():
    with pytest.raises(VectraAPIError, match="no usable"):
        _rows_from_investigation_response({"data": [[1, 2]]})


def test_row_width_mismatch_raises():
    with pytest.raises(VectraAPIError, match="3 values"):
        _rows_from_investigation_response(
            {"data": [[1, 2, 3]], "meta": {"columns": ["a", "b"]}}
        )


def test_running_response_has_no_rows_and_no_error():
    resp = {"data": [], "meta": {"query_status": "RUNNING", "columns": []}}
    assert _rows_from_investigation_response(resp) == []
