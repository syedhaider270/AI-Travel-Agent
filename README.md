# ✈️ TravelMate AI — Your Intelligent Travel Planning Agent

A Streamlit travel-planning chatbot powered by **CrewAI + Google Gemini**, with three real tools:
1. **DestinationSearchTool** — Tavily web search for attractions, heritage, restaurants and travel research.
2. **WeatherCheckerTool** — Open-Meteo geocoding, current weather and daily forecast.
3. **ItineraryGeneratorTool** — deterministic Python itinerary scheduling and indicative cost ranges.

The app uses one CrewAI agent (`TravelPlannerAgent`) and a task/crew execution for each user turn. The last 10 chat messages are supplied as short-term conversational context, allowing follow-ups such as “make day two lighter” or “replace the museum”.

## Requirements

- Python **3.11** (recommended; Python 3.2 is obsolete and not supported by these packages)
- Google Gemini API key
- Tavily API key for destination web search
- Internet connection for Tavily, Open-Meteo and Gemini

Open-Meteo does not require a key for eligible non-commercial use. Review its terms before commercial deployment.

## Run locally

```bash
# Windows PowerShell
py -3.11 -m venv .venv
.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
streamlit run app.py
```

Edit `.env` and add your credentials:

```env
GOOGLE_API_KEY=your_gemini_api_key
TAVILY_API_KEY=your_tavily_api_key
GEMINI_MODEL=gemini/gemini-2.5-flash
```

You can also enter keys in the app sidebar. Do not commit `.env` or expose API keys in a public repository.

Get keys:
- Gemini: https://aistudio.google.com/apikey
- Tavily: https://app.tavily.com/

## Streamlit Community Cloud deployment

1. Create a GitHub repository and upload the project files.
2. In Streamlit Community Cloud, create an app pointing to `app.py`.
3. Choose Python 3.11 in Advanced settings if the option is available.
4. Add secrets in **App settings → Secrets**:

```toml
GOOGLE_API_KEY = "your_gemini_api_key"
TAVILY_API_KEY = "your_tavily_api_key"
GEMINI_MODEL = "gemini/gemini-2.5-flash"
```

5. Deploy. Never put API keys directly in source code.

## Architecture

```text
User
  │
  ▼
Streamlit chat UI ─── short-term chat history (last 10 messages)
  │
  ▼
TravelPlannerAgent (one CrewAI Agent)
  │  Gemini native provider integration
  │  decides which tools are relevant
  ├───────────────┬──────────────────┐
  ▼               ▼                  ▼
Tavily Search   Open-Meteo       Python itinerary
Destination     Weather tool     generator
Search Tool     + Geocoding      (no external API)
  │               │                  │
  └───────────────┴──────────────────┘
                  ▼
           Tool observations
                  ▼
        Gemini final response
                  ▼
          Streamlit chat UI
```

## Important behavior and limitations

- CrewAI agent receives real callable `BaseTool` implementations; the tools are not simulated.
- Search is performed only when the agent determines current/sourced destination research is relevant.
- Weather is fetched from Open-Meteo only when relevant.
- The itinerary tool is local Python logic; it produces a draft schedule and estimated ground-spend ranges.
- The itinerary templates include starter attractions for Islamabad, Lahore, Karachi, Murree, Hunza and Skardu. Other destinations receive a generic schedule that should be complemented with destination research.
- The map uses OpenStreetMap tiles (no CARTO API key required) and locates a city-level destination marker using Open-Meteo geocoding. It does not pretend to have verified coordinates for every attraction.
- Prices, opening hours, transport, ticket availability and reservations are not verified. All generated costs are explicitly estimates.
- Weather forecasts can change. Recheck near departure.
- Short-term memory is session-based and clears when the user starts a new chat or the Streamlit session expires. It is not persistent database memory.

## Package compatibility

The project targets Python 3.11. The dependency pins/ranges are selected around package releases available on 29 December 2026. CrewAI's native Gemini provider is used via the `google-genai` extra rather than routing Gemini through LiteLLM. See the official package/docs links below for updates:

- CrewAI: https://pypi.org/project/crewai/
- CrewAI Gemini/LLM docs: https://docs.crewai.com/en/concepts/llms
- Streamlit: https://pypi.org/project/streamlit/
- Tavily SDK: https://docs.tavily.com/sdk/python/quick-start
- Streamlit-Folium: https://pypi.org/project/streamlit-folium/
- Open-Meteo: https://open-meteo.com/en/docs

Before a production deployment, test dependency resolution in a clean Python 3.11 environment and confirm the Gemini model ID remains enabled for your Google AI Studio account.
