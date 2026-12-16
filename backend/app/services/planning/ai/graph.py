from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.services.planning.ai.edit import build_edit_node, load_current_node
from app.services.planning.ai.nodes import (
    PlanningDeps,
    assemble_node,
    budget_node,
    build_days_node,
    check_weather_node,
    find_places_node,
    resolve_city_node,
    understand_node,
    validate_and_route_node,
)
from app.services.planning.ai.state import PlanState


def _route_entry(state: PlanState) -> str:
    req = state.get("request")
    return "load_current" if (req and req.mode == "edit") else "understand"


def _route_after_understand(state: PlanState) -> str:
    return END if state.get("outcome") == "needs_input" else "resolve_city"


def _route_after_city(state: PlanState) -> str:
    return END if state.get("outcome") == "needs_input" else "find_places"


def _route_after_weather(state: PlanState) -> str:
    req = state.get("request")
    return "build_edit" if (req and req.mode == "edit") else "build_days"


def _route_after_build_edit(state: PlanState) -> str:
    return END if state.get("outcome") == "needs_input" else "validate_and_route"


def _route_after_validate(state: PlanState) -> str:
    if state.get("repair_feedback"):
        req = state.get("request")
        return "build_edit" if (req and req.mode == "edit") else "build_days"
    return "budget"


def build_graph():
    """Compile the LangGraph StateGraph supporting both create and edit modes."""

    async def _understand(state: PlanState, runtime: Runtime[PlanningDeps]):
        return await understand_node(state, runtime.context)

    async def _load_current(state: PlanState, runtime: Runtime[PlanningDeps]):
        return await load_current_node(state, runtime.context)

    async def _resolve_city(state: PlanState, runtime: Runtime[PlanningDeps]):
        return await resolve_city_node(state, runtime.context)

    async def _find_places(state: PlanState, runtime: Runtime[PlanningDeps]):
        return await find_places_node(state, runtime.context)

    async def _check_weather(state: PlanState, runtime: Runtime[PlanningDeps]):
        return await check_weather_node(state, runtime.context)

    async def _build_days(state: PlanState, runtime: Runtime[PlanningDeps]):
        return await build_days_node(state, runtime.context)

    async def _build_edit(state: PlanState, runtime: Runtime[PlanningDeps]):
        return await build_edit_node(state, runtime.context)

    async def _validate_and_route(state: PlanState, runtime: Runtime[PlanningDeps]):
        return await validate_and_route_node(state, runtime.context)

    async def _budget(state: PlanState, runtime: Runtime[PlanningDeps]):
        return await budget_node(state, runtime.context)

    async def _assemble(state: PlanState, runtime: Runtime[PlanningDeps]):
        return await assemble_node(state, runtime.context)

    builder = StateGraph(PlanState, context_schema=PlanningDeps)
    builder.add_node("understand", _understand)
    builder.add_node("load_current", _load_current)
    builder.add_node("resolve_city", _resolve_city)
    builder.add_node("find_places", _find_places)
    builder.add_node("check_weather", _check_weather)
    builder.add_node("build_days", _build_days)
    builder.add_node("build_edit", _build_edit)
    builder.add_node("validate_and_route", _validate_and_route)
    builder.add_node("budget", _budget)
    builder.add_node("assemble", _assemble)

    builder.add_conditional_edges(
        START,
        _route_entry,
        {"understand": "understand", "load_current": "load_current"},
    )
    builder.add_conditional_edges(
        "understand",
        _route_after_understand,
        {"resolve_city": "resolve_city", END: END},
    )
    builder.add_edge("load_current", "resolve_city")
    builder.add_conditional_edges(
        "resolve_city",
        _route_after_city,
        {"find_places": "find_places", END: END},
    )
    builder.add_edge("find_places", "check_weather")
    builder.add_conditional_edges(
        "check_weather",
        _route_after_weather,
        {"build_days": "build_days", "build_edit": "build_edit"},
    )
    builder.add_edge("build_days", "validate_and_route")
    builder.add_conditional_edges(
        "build_edit",
        _route_after_build_edit,
        {"validate_and_route": "validate_and_route", END: END},
    )
    builder.add_conditional_edges(
        "validate_and_route",
        _route_after_validate,
        {"build_days": "build_days", "build_edit": "build_edit", "budget": "budget"},
    )
    builder.add_edge("budget", "assemble")
    builder.add_edge("assemble", END)

    return builder.compile()
