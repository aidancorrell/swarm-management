from __future__ import annotations

import pytest
from swarm_api.auto_pipeline import _extract_dag_json, parse_swarm_mention


class TestParseSwarmMention:
    def test_plain_mention(self) -> None:
        assert parse_swarm_mention("@swarm fix the bug") == "fix the bug"

    def test_leading_whitespace(self) -> None:
        assert parse_swarm_mention("   @swarm fix the bug") == "fix the bug"

    def test_case_insensitive(self) -> None:
        assert parse_swarm_mention("@SWARM fix the bug") == "fix the bug"

    def test_multiline_prompt_preserved(self) -> None:
        # The prompt content after @swarm should keep multi-line shape.
        body = "@swarm Fix the off-by-one.\n\nSee #42."
        assert parse_swarm_mention(body) == "Fix the off-by-one.\n\nSee #42."

    def test_returns_none_for_other_handles(self) -> None:
        assert parse_swarm_mention("@swarms is a typo") is None
        assert parse_swarm_mention("hello @swarm") is None
        assert parse_swarm_mention("regular comment") is None

    def test_returns_none_for_bare_mention(self) -> None:
        # `@swarm` with no following content is not actionable.
        assert parse_swarm_mention("@swarm") is None
        assert parse_swarm_mention("@swarm   ") is None


class TestExtractDagJson:
    def test_plain_json(self) -> None:
        out = '{"tasks": [{"id": "a"}]}'
        assert _extract_dag_json(out) == {"tasks": [{"id": "a"}]}

    def test_fenced_json_block(self) -> None:
        out = 'Here is the plan:\n```json\n{"tasks": []}\n```\nDone.'
        assert _extract_dag_json(out) == {"tasks": []}

    def test_fenced_plain_block(self) -> None:
        out = 'Here:\n```\n{"tasks": [1]}\n```'
        assert _extract_dag_json(out) == {"tasks": [1]}

    def test_object_inside_prose(self) -> None:
        out = 'Plan: {"tasks": [{"id": "x"}]} done.'
        assert _extract_dag_json(out) == {"tasks": [{"id": "x"}]}

    def test_nested_objects_balanced(self) -> None:
        out = '{"tasks": [{"id": "a", "meta": {"k": "v"}}]}'
        assert _extract_dag_json(out) == {
            "tasks": [{"id": "a", "meta": {"k": "v"}}]
        }

    def test_raises_on_no_json(self) -> None:
        with pytest.raises(ValueError):
            _extract_dag_json("no json here")
