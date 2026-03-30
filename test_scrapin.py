import asyncio
import httpx
import os

try:
    from rich.pretty import pprint
except ImportError:
    from pprint import pprint

from dotenv import load_dotenv
from data.scrapin import ScrapInClient

load_dotenv()

TEST_LINKEDIN_URL = "https://www.linkedin.com/in/ehrenabbott/"


async def test_get_profile() -> None:
    client = ScrapInClient()
    print(f"--- get_profile: {TEST_LINKEDIN_URL}\n")
    profile = await client.get_profile(TEST_LINKEDIN_URL)
    pprint(profile.model_dump())


async def test_search_raw() -> None:
    """
    Hit POST /v2/search/persons directly with various filter combos
    so we can see exactly which fields the API accepts and what it returns.
    """
    api_key = os.getenv("SCRAPIN_API_KEY")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    test_cases = [
        {
            "label": "title: NLP engineer + country: US",
            "payload": {
                "currentPositionTitle": "NLP engineer",
                "location": {"country": "United States"},
                "page": 1, "perPage": 5,
            },
        },
        {
            "label": "title: ML engineer + industry: Technology",
            "payload": {
                "currentPositionTitle": "machine learning engineer",
                "currentCompanyIndustry": "Technology",
                "page": 1, "perPage": 5,
            },
        },
        {
            "label": "headline: NLP + country: US",
            "payload": {
                "headline": "NLP",
                "location": {"country": "United States"},
                "page": 1, "perPage": 5,
            },
        },
    ]

    async with httpx.AsyncClient() as client:
        for case in test_cases:
            print(f"\n--- search test: {case['label']} ---")
            resp = await client.post(
                "https://api.reversecontact.com/v2/search/persons",
                headers=headers,
                json=case["payload"],
                timeout=60,
            )
            print(f"Status: {resp.status_code}")
            pprint(resp.json())
            await asyncio.sleep(3)  # respect rate limit between calls


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "search":
        asyncio.run(test_search_raw())
    else:
        asyncio.run(test_get_profile())
