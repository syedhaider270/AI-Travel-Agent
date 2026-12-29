import os
from typing import Any
from crewai import Agent, Crew, LLM, Process, Task

from tools import DestinationSearchTool, ItineraryGeneratorTool, WeatherCheckerTool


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

    normalized_model = (model_name or "gemini/gemini-2.5-flash").strip()
    if normalized_model.startswith("models/"):
        normalized_model = normalized_model[len("models/") :]
    if not normalized_model.startswith(("gemini/", "google/")):
        normalized_model = f"gemini/{normalized_model}"

    llm = LLM(
        model=normalized_model,
        api_key=gemini_api_key,
        temperature=0.4,
    )

    tools = [
        DestinationSearchTool(),
        WeatherCheckerTool(),
        ItineraryGeneratorTool(),
    ]

    travel_agent = Agent(
        role="TravelMate AI Concierge",
        goal=(
            f"Provide accurate, practical travel recommendations and itineraries in {currency} "
            f"matching a {travel_style} travel style."
        ),
        backstory=(
            "You are an experienced travel planner who verifies destinations, checks weather "
            "context, and builds structured, realistic trips."
        ),
        tools=tools,
        llm=llm,
        verbose=False,
        allow_delegation=False,
    )

    history_text = _history_as_text(conversation_history)
    task = Task(
        description=(
            f"Conversation history:\n{history_text}\n\n"
            f"Current user request: {user_message}\n"
            f"Preferred currency: {currency}\n"
            f"Travel style: {travel_style}\n\n"
            "Use your tools when helpful. Respond clearly with actionable recommendations."
        ),
        expected_output="A helpful, well-structured travel response with practical details.",
        agent=travel_agent,
    )

    crew = Crew(
        agents=[travel_agent],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )

    output = crew.kickoff()
    response_text = getattr(output, "raw", None) or str(output)

    return {
        "response": response_text,
        "destination": None,
    }
