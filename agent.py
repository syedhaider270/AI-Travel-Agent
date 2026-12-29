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
    if tavily_api_key:
        os.environ["TAVILY_API_KEY"] = tavily_api_key

    llm = LLM(
        model=model_name,
        api_key=gemini_api_key,
        temperature=0.35,
        max_tokens=3500,
        timeout=120,
    )

    search_tool = DestinationSearchTool(api_key=tavily_api_key or None)
    weather_tool = WeatherCheckerTool()
    itinerary_tool = ItineraryGeneratorTool()

    agent = Agent(
        role="Intelligent Travel Planning Assistant",
        goal=(
            "Understand travel requests, choose only relevant tools, retrieve current "
            "travel information, and create practical, personalized travel plans."
        ),
        backstory=(
            "You are TravelPlannerAgent, an experienced travel research and planning "
            "assistant. You are transparent about uncertainty, distinguish sourced facts "
            "from estimates, and never claim to have booked anything."
        ),
        llm=llm,
        tools=[search_tool, weather_tool, itinerary_tool],
        verbose=True,
        allow_delegation=False,
        max_iter=8,
        max_retry_limit=2,
    )

    history_text = _history_as_text(conversation_history)
    task = Task(
        description=f"""
You are responding inside an ongoing travel-planning conversation.

RECENT CONVERSATION (short-term memory):
{history_text}

CURRENT USER REQUEST:
{user_message}

USER PREFERENCES:
- Preferred currency: {currency}
- Travel style: {travel_style}

TOOL SELECTION RULES:
1. Use Destination Search when the user asks to discover/research attractions, restaurants,
   destinations, current travel information, or requests sourced recommendations.
2. Use Weather Checker when the user asks about current weather, a forecast, or weather
   implications for a trip. Do not call it for unrelated questions.
3. Use Itinerary Generator when the user asks to create, structure, or modify a schedule.
   Pass prior itinerary context and requested changes when modifying an existing plan.
4. You may call more than one tool when the request genuinely needs them. Do not call
   tools just to demonstrate tool use. If the user asks a general travel question answer
   directly when no tool is needed.
5. For follow-up messages, resolve references such as "there", "day two", "make it cheaper",
   and "replace that stop" using the conversation memory.

QUALITY AND SAFETY:
- Use the tools, do not pretend to have called them. Incorporate their actual outputs.
- Provide source URLs returned by search when using web research.
- Label itinerary costs as estimates. State assumptions and avoid false precision.
- Never claim that prices, tickets, opening hours, availability, transport, or bookings
  have been verified unless a tool actually verified them.
- Weather is a forecast, not a guarantee. Mention forecast dates/time zone when available.
- If a required detail is missing, make a reasonable clearly stated assumption or ask
  one concise follow-up question.
- Format responses with useful headings and concise bullets. Make itineraries easy to scan.
- Do not expose hidden reasoning or internal chain-of-thought. You may briefly state which
  capabilities/tools were used.
""",
        expected_output=(
            "A clear, helpful response that answers the request, integrates relevant tool "
            "results, labels estimates, and includes source links when research was used."
        ),
        agent=agent,
    )

    crew = Crew(
        agents=[agent],
        tasks=[task],
        process=Process.sequential,
        verbose=True,
    )
    result = crew.kickoff()
    answer = getattr(result, "raw", str(result))
    tools_used = []
    for tool_name, marker in [
        ("Destination Search", "DestinationSearchTool"),
        ("Weather Checker", "WeatherCheckerTool"),
        ("Itinerary Generator", "ItineraryGeneratorTool"),
    ]:
        if marker in str(result) or marker.lower() in answer.lower():
            tools_used.append(tool_name)

    # Tool traces are not consistently included in every CrewAI result version;
    # the response is authoritative. Tool names are shown only if observed in output.
    return {
        "answer": answer,
        "tools_used": tools_used,
        "destination": _guess_destination(user_message),
    }


def _guess_destination(text: str) -> str | None:
    common = ["Islamabad", "Lahore", "Karachi", "Murree", "Hunza", "Skardu",
              "Peshawar", "Quetta", "Multan", "Naran", "Swat", "Gilgit"]
    for city in common:
        if city.lower() in text.lower():
            return city
    return None
