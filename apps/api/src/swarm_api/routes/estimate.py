"""Cost estimation endpoint.

POST /estimate — given a Plan, returns a token-based cost estimate
for each task and a total across the job.

Prices are static and approximate; they should be treated as order-of-magnitude
guidance. The estimate uses:
  - input_tokens_per_task: ~3000 (system prompt + task prompt + tool schemas)
  - output_tokens_per_task: max_tokens_per_task * 0.25 (typical utilisation)

Prices per 1M tokens (input/output, USD) last updated 2026-05.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel
from swarm_core.plans import Plan

router = APIRouter(prefix="/estimate", tags=["estimate"])

# (input_price_per_1m, output_price_per_1m) in USD
_PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-4-7": (15.0, 75.0),
    "claude-opus-4-5": (15.0, 75.0),
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-sonnet-4-5": (3.0, 15.0),
    "claude-haiku-4-5": (0.25, 1.25),
    "gpt-4o": (2.50, 10.0),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4-turbo": (10.0, 30.0),
}

_DEFAULT_PRICE: tuple[float, float] = (3.0, 15.0)  # sonnet-class fallback

_INPUT_TOKENS_PER_TASK = 3_000
_OUTPUT_FRACTION = 0.25  # fraction of max_tokens we expect agents to use


class TaskEstimate(BaseModel):
    task_id: str
    agent_id: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


class EstimateResponse(BaseModel):
    tasks: list[TaskEstimate]
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float
    currency: str = "USD"
    note: str = (
        "Rough estimate only. Actual costs depend on prompt length, "
        "tool-call depth, and model behaviour."
    )


class EstimateRequest(BaseModel):
    plan: Plan
    max_tokens_per_task: int = 8192


@router.post("", response_model=EstimateResponse)
async def estimate_cost(req: EstimateRequest, request: Request) -> Any:
    registry = request.app.state.agent_registry
    output_tokens_per_task = int(req.max_tokens_per_task * _OUTPUT_FRACTION)

    task_estimates: list[TaskEstimate] = []
    for task in req.plan.dag.tasks:
        agent = registry.get(task.agent_id)
        model = agent.model.preferred if agent else "claude-sonnet-4-6"
        in_price, out_price = _PRICES.get(model, _DEFAULT_PRICE)
        cost = (
            _INPUT_TOKENS_PER_TASK * in_price / 1_000_000
            + output_tokens_per_task * out_price / 1_000_000
        )
        task_estimates.append(
            TaskEstimate(
                task_id=task.id,
                agent_id=task.agent_id,
                model=model,
                input_tokens=_INPUT_TOKENS_PER_TASK,
                output_tokens=output_tokens_per_task,
                cost_usd=round(cost, 5),
            )
        )

    total_in = sum(t.input_tokens for t in task_estimates)
    total_out = sum(t.output_tokens for t in task_estimates)
    total_cost = round(sum(t.cost_usd for t in task_estimates), 4)

    return EstimateResponse(
        tasks=task_estimates,
        total_input_tokens=total_in,
        total_output_tokens=total_out,
        total_cost_usd=total_cost,
    )
