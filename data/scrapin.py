import asyncio
import os
import random
from typing import Optional

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

BASE_URL = "https://api.scrapin.io"


class EducationEntry(BaseModel):
    school: Optional[str] = None
    degree: Optional[str] = None
    field_of_study: Optional[str] = None
    start_year: Optional[int] = None
    end_year: Optional[int] = None


class ExperienceEntry(BaseModel):
    company: Optional[str] = None
    title: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    description: Optional[str] = None


class LinkedInProfile(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    headline: Optional[str] = None
    profile_url: Optional[str] = None
    profile_photo: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    current_title: Optional[str] = None
    current_company: Optional[str] = None
    skills: list[str] = Field(default_factory=list)
    education: list[EducationEntry] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)


class ProfileSummary(BaseModel):
    name: Optional[str] = None
    linkedin_url: Optional[str] = None
    headline: Optional[str] = None
    current_company: Optional[str] = None


class ScrapInClient:
    def __init__(self) -> None:
        self._api_key = os.getenv("SCRAPIN_API_KEY")
        if not self._api_key:
            raise ValueError("SCRAPIN_API_KEY not set in environment")

    async def _delay(self) -> None:
        await asyncio.sleep(random.uniform(2, 5))

    def _safe_raise(self, response: httpx.Response) -> None:
        """Raise an HTTP error without exposing the API key in the URL."""
        if response.is_error:
            raise httpx.HTTPStatusError(
                f"HTTP {response.status_code} for {response.url.copy_with(params={k: v for k, v in response.url.params.items() if k != 'apikey'})}",
                request=response.request,
                response=response,
            )

    async def get_profile(self, linkedin_url: str) -> LinkedInProfile:
        await self._delay()
        params = {"apikey": self._api_key, "linkedinUrl": linkedin_url}
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{BASE_URL}/enrichment/profile", params=params, timeout=30
            )
            self._safe_raise(response)
            data = response.json()

        person = data.get("person", {})
        company = data.get("company", {})

        education = [
            EducationEntry(
                school=e.get("schoolName"),
                degree=e.get("degreeName"),
                field_of_study=e.get("fieldOfStudy"),
                start_year=e.get("startYear"),
                end_year=e.get("endYear"),
            )
            for e in person.get("schools", {}).get("educationHistory", [])
        ]

        experience = [
            ExperienceEntry(
                company=e.get("companyName"),
                title=e.get("title"),
                start_date=e.get("startEndDate", {}).get("start", {}).get("year"),
                end_date=e.get("startEndDate", {}).get("end", {}).get("year"),
                description=e.get("description"),
            )
            for e in person.get("positions", {}).get("positionHistory", [])
        ]

        return LinkedInProfile(
            first_name=person.get("firstName"),
            last_name=person.get("lastName"),
            headline=person.get("headline"),
            profile_url=person.get("linkedInUrl"),
            profile_photo=person.get("photoUrl"),
            city=person.get("location"),
            country=person.get("country"),
            current_title=person.get("currentPositionTitle") or (
                experience[0].title if experience else None
            ),
            current_company=person.get("currentCompanyName")
                or company.get("name")
                or (experience[0].company if experience else None),
            skills=[s.get("name", "") for s in person.get("skills", []) if s.get("name")],
            education=education,
            experience=experience,
        )

    async def search_people(
        self, school: str, skills: list[str], max_results: int = 10
    ) -> list[ProfileSummary]:
        """
        Search for people by school and skills.

        Note: ScrapIn's /enrichment/search endpoint filters by name, company,
        and email — not directly by school or skills. This method is a stub
        that will need to be extended once you have access to ScrapIn's full
        People Search API (scrapin.io/data/person-search-api), which supports
        school and skill filters via a separate endpoint.
        """
        await self._delay()
        params = {
            "apikey": self._api_key,
            "school": school,
            "skills": ",".join(skills),
            "count": max_results,
        }
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{BASE_URL}/enrichment/search", params=params, timeout=30
            )
            self._safe_raise(response)
            data = response.json()

        results = []
        for item in data.get("items", [])[:max_results]:
            person = item.get("person", item)
            name = " ".join(
                filter(None, [person.get("firstName"), person.get("lastName")])
            ) or None
            results.append(
                ProfileSummary(
                    name=name,
                    linkedin_url=person.get("linkedInUrl"),
                    headline=person.get("headline"),
                    current_company=person.get("currentCompanyName"),
                )
            )
        return results
