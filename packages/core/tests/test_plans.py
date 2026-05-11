"""Tests for the task DAG schema."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from swarm_core.plans import TaskDag, TaskNode


def _task(tid: str, *, agent: str = "backend-coder", deps: list[str] | None = None):
    return {
        "id": tid,
        "title": f"Task {tid}",
        "agent_id": agent,
        "depends_on": deps or [],
    }


def test_minimal_dag_validates() -> None:
    dag = TaskDag.model_validate({"tasks": [_task("scaffold")]})
    assert len(dag.tasks) == 1
    assert dag.tasks[0].complexity == "medium"
    assert dag.tasks[0].deliverables == []


def test_topological_levels_linear() -> None:
    dag = TaskDag.model_validate(
        {
            "tasks": [
                _task("a"),
                _task("b", deps=["a"]),
                _task("c", deps=["b"]),
            ]
        }
    )
    levels = dag.topological_levels()
    assert [[t.id for t in lvl] for lvl in levels] == [["a"], ["b"], ["c"]]


def test_topological_levels_diamond() -> None:
    dag = TaskDag.model_validate(
        {
            "tasks": [
                _task("root"),
                _task("left", deps=["root"]),
                _task("right", deps=["root"]),
                _task("merge", deps=["left", "right"]),
            ]
        }
    )
    levels = dag.topological_levels()
    assert [t.id for t in levels[0]] == ["root"]
    assert sorted(t.id for t in levels[1]) == ["left", "right"]
    assert [t.id for t in levels[2]] == ["merge"]


def test_parallel_roots() -> None:
    dag = TaskDag.model_validate(
        {"tasks": [_task("a"), _task("b"), _task("c", deps=["a", "b"])]}
    )
    levels = dag.topological_levels()
    assert sorted(t.id for t in levels[0]) == ["a", "b"]
    assert [t.id for t in levels[1]] == ["c"]


def test_rejects_empty_tasks() -> None:
    with pytest.raises(ValidationError):
        TaskDag.model_validate({"tasks": []})


def test_rejects_duplicate_task_ids() -> None:
    with pytest.raises(ValidationError, match="duplicate"):
        TaskDag.model_validate({"tasks": [_task("a"), _task("a")]})


def test_rejects_unknown_dep() -> None:
    with pytest.raises(ValidationError, match="unknown"):
        TaskDag.model_validate({"tasks": [_task("a", deps=["ghost"])]})


def test_rejects_self_dep() -> None:
    with pytest.raises(ValidationError, match="itself"):
        TaskDag.model_validate({"tasks": [_task("a", deps=["a"])]})


def test_rejects_cycle() -> None:
    with pytest.raises(ValidationError, match="cycle"):
        TaskDag.model_validate(
            {
                "tasks": [
                    _task("a", deps=["b"]),
                    _task("b", deps=["c"]),
                    _task("c", deps=["a"]),
                ]
            }
        )


def test_rejects_duplicate_depends_on() -> None:
    with pytest.raises(ValidationError, match="unique"):
        TaskDag.model_validate(
            {"tasks": [_task("a"), _task("b", deps=["a", "a"])]}
        )


@pytest.mark.parametrize(
    "bad_id",
    ["TaskOne", "task_one", "1task", "-task", "task-", "task--two", ""],
)
def test_rejects_bad_task_id(bad_id: str) -> None:
    with pytest.raises(ValidationError, match=r"kebab-case|at least"):
        TaskDag.model_validate({"tasks": [_task(bad_id)]})


def test_rejects_bad_agent_id() -> None:
    with pytest.raises(ValidationError, match="kebab-case"):
        TaskDag.model_validate({"tasks": [_task("a", agent="BadAgent")]})


def test_rejects_bad_dep_id() -> None:
    with pytest.raises(ValidationError, match="kebab-case"):
        TaskNode.model_validate(
            {
                "id": "a",
                "title": "A",
                "agent_id": "backend-coder",
                "depends_on": ["BadDep"],
            }
        )


def test_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError, match="extra"):
        TaskDag.model_validate({"tasks": [_task("a")], "unexpected": 1})

    with pytest.raises(ValidationError, match="extra"):
        TaskNode.model_validate(
            {
                "id": "a",
                "title": "A",
                "agent_id": "backend-coder",
                "depends_on": [],
                "weird": True,
            }
        )


def test_validate_against_registry_returns_unknowns() -> None:
    dag = TaskDag.model_validate(
        {
            "tasks": [
                _task("a", agent="backend-coder"),
                _task("b", agent="ghost-agent"),
                _task("c", agent="backend-coder"),
                _task("d", agent="another-ghost"),
            ]
        }
    )
    bad = dag.validate_against_registry({"backend-coder", "frontend-coder"})
    assert sorted(bad) == ["b", "d"]


def test_validate_against_registry_empty_when_all_known() -> None:
    dag = TaskDag.model_validate(
        {"tasks": [_task("a", agent="backend-coder")]}
    )
    assert dag.validate_against_registry({"backend-coder"}) == []


def test_complexity_enum_enforced() -> None:
    with pytest.raises(ValidationError):
        TaskNode.model_validate(
            {
                "id": "a",
                "title": "A",
                "agent_id": "backend-coder",
                "complexity": "huge",
            }
        )

    for c in ("small", "medium", "large"):
        node = TaskNode.model_validate(
            {
                "id": "a",
                "title": "A",
                "agent_id": "backend-coder",
                "complexity": c,
            }
        )
        assert node.complexity == c


def test_deliverables_must_be_unique() -> None:
    with pytest.raises(ValidationError, match="unique"):
        TaskNode.model_validate(
            {
                "id": "a",
                "title": "A",
                "agent_id": "backend-coder",
                "deliverables": ["src/cli.py", "src/cli.py"],
            }
        )
