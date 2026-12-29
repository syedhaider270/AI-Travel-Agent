import os
from typing import Any
from crewai import Agent, Task, Crew, Process, LLM

from tools import DestinationSearchTool, WeatherCheckerTool, ItineraryGeneratorTool


def _history_as_text(history: list[dict[str, str]], max_messages: int = 10) -> str:
    """Compact short-term memory: only the most recent conversation turns."""
    recent = history[-max_messages:]
    if not recent:
        return "No previous conversation."
    return "\n".join(
        f"{'User' if item.get('role') == 'user' else 'TravelMate'}: {item.get('content', '')[:1800]}"
        for item in recent
    )


def run_travel_agent(
    user_message: str,
    conversation_history: list[dict[str, str]],
    gemini_api_key: str,
    tavily_api_key: str,
    model_name: str,
    currency: str = "PKR",
    travel_style: str = "Balanced",
) -> dict[str, Any]:
    """Create one CrewAI agent and run one task with real callable tools."""
    os.environ["GOOGLE_API_KEY"] = gemini_api_key
    os.environ["GEMINI_API_KEY"] = gemini_api_key
    if tavily_api_key:
        os.environ["TAVILY_API_KEY"] = tavily_api_key

    normalized_model = (model_name or "gemini/gemini-3.5-flash-lite").strip()
    if normalized_model.startswith("models/"):
        normalized_model = normalized_model[len("models/"):]
    if not normalized_model.startswith(("gemini/", "google/")):
        normalized_model = f"gemini/{normalized_model}"

    llm = LLM(
        model=normalized_model,
        api_key=gemini_api_key,
