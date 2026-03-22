import asyncio

try:
    from rich.pretty import pprint
except ImportError:
    from pprint import pprint

from data.scrapin import ScrapInClient

# Swap this URL for any real LinkedIn profile URL
TEST_LINKEDIN_URL = "https://www.linkedin.com/in/williamhgates/"


async def main() -> None:
    client = ScrapInClient()
    print(f"Fetching profile: {TEST_LINKEDIN_URL}\n")
    profile = await client.get_profile(TEST_LINKEDIN_URL)
    pprint(profile.model_dump())


if __name__ == "__main__":
    asyncio.run(main())
