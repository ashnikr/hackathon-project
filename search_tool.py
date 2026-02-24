import os
import requests
from dotenv import load_dotenv

load_dotenv()

_api_key = os.getenv("TAVILY_API_KEY")
if not _api_key:
    raise EnvironmentError(
        "TAVILY_API_KEY is not set. Add it to your .env file before running."
    )

_TAVILY_URL = "https://api.tavily.com/search"


def tavily_search(query: str) -> list[dict]:
    payload = {
        "api_key": _api_key,
        "query": query,
        "num_results": 5,
    }

    try:
        response = requests.post(_TAVILY_URL, json=payload, timeout=10)
        response.raise_for_status()
    except requests.exceptions.Timeout:
        raise RuntimeError("Tavily search request timed out.")
    except requests.exceptions.HTTPError as e:
        raise RuntimeError(f"Tavily API error {response.status_code}: {response.text}") from e
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Tavily request failed: {e}") from e

    data = response.json()
    results = data.get("results", [])

    return [
        {
            "title": r.get("title", ""),
            "content": r.get("content", ""),
            "url": r.get("url", ""),
        }
        for r in results
    ]
