from collections.abc import Callable
from datetime import date
import logging
import time

from app.core.config import Settings
from app.services.geoapify import GeoapifyClient
from app.services.llm import LlmClient, LlmClientProtocol, LlmError
from app.services.osrm import OsrmClient
from app.services.planning.ai.graph import build_graph
from app.services.planning.ai.nodes import PlanningDeps
from app.services.planning.base import (
    NeedsInput,
    PlanRequest,
    PlanResult,
    Planner,
    PlannerError,
    ProgressReporter,
    Ready,
)
from app.services.weather import OpenMeteoClient

logger = logging.getLogger(__name__)


class AiPlanner(Planner):
    """LangGraph-based AI trip planner using OpenAI, Geoapify, OSRM, and Open-Meteo."""

    def __init__(
        self,
        *,
        settings: Settings,
        geoapify_client: GeoapifyClient,
        osrm_client: OsrmClient,
        weather_client: OpenMeteoClient,
        llm_factory: Callable[[Settings], LlmClientProtocol] | None = None,
        clock: Callable[[], date] = date.today,
    ) -> None:
        self.settings = settings
        self.geoapify_client = geoapify_client
        self.osrm_client = osrm_client
        self.weather_client = weather_client
        self.llm_factory = llm_factory or LlmClient
        self.clock = clock
        self._graph = build_graph()

    async def plan(
        self,
        request: PlanRequest,
        report: ProgressReporter,
    ) -> PlanResult:
        llm = self.llm_factory(self.settings)
        deps = PlanningDeps(
            llm=llm,
            geoapify=self.geoapify_client,
            osrm=self.osrm_client,
            weather=self.weather_client,
            settings=self.settings,
            report=report,
            clock=self.clock,
        )

        started = time.monotonic()
        result_state: dict = {}
        try:
            result_state = await self._graph.ainvoke(
                {
                    "request": request,
                    "warnings": [],
                    "assumptions": [],
                    "repaired": False,
                },
                context=deps,
            )
        except LlmError as exc:
            if exc.code in {"auth", "rate_limited"}:
                raise PlannerError(
                    "ai_unavailable",
                    "The AI service is busy or not set up. Please try again later.",
                ) from exc
            if exc.code == "timeout":
                raise PlannerError(
                    "ai_timeout",
                    "The AI took too long. Please try again.",
                ) from exc
            raise PlannerError(
                "invalid_plan",
                "The plan didn't come out right. Please try again.",
            ) from exc
        finally:
            duration_s = round(time.monotonic() - started, 2)
            candidates_count = len(result_state.get("candidates") or {})
            repaired_flag = "yes" if result_state.get("repaired") else "no"
            logger.info(
                "AiPlanner summary session_id=%s model=%s llm_calls=%d input_tokens=%d output_tokens=%d candidates=%d repaired=%s duration_s=%.2f",
                request.session_id,
                self.settings.openai_model,
                llm.call_count,
                llm.total_input_tokens,
                llm.total_output_tokens,
                candidates_count,
                repaired_flag,
                duration_s,
            )

        if result_state.get("outcome") == "needs_input":
            return NeedsInput(question=result_state["question"])

        itinerary = result_state["itinerary"]
        if request.mode == "edit":
            edit_summary = result_state.get("edit_summary") or "Updated your itinerary."
            return Ready(
                itinerary=itinerary,
                summary=edit_summary,
                note=edit_summary,
            )
        return Ready(
            itinerary=itinerary,
            note=f"Here is your {itinerary.num_days}-day plan for {itinerary.destination.name}. Ask me to change anything.",
        )
