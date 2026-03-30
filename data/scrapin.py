import asyncio
import os
import random
from typing import Optional

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

BASE_URL = "https://api.reversecontact.com"


class EducationEntry(BaseModel):
    school: Optional[str] = None
    degree: Optional[str] = None
    field_of_study: Optional[str] = None
    start_year: Optional[str] = None
    end_year: Optional[str] = None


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

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def _safe_raise(self, response: httpx.Response) -> None:
        """Raise an HTTP error without exposing the API key."""
        if response.is_error:
            raise httpx.HTTPStatusError(
                f"HTTP {response.status_code} for {response.url}",
                request=response.request,
                response=response,
            )

    async def get_profile(self, linkedin_url: str) -> LinkedInProfile:
        await self._delay()
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{BASE_URL}/v2/fetch/persons",
                headers=self._headers(),
                json={"url": linkedin_url},
                timeout=30,
            )
            self._safe_raise(response)
            payload = response.json()

        person = payload.get("data") or {}
        current_pos = person.get("currentPosition") or {}

        def _year(iso: str | None) -> str | None:
            return iso[:4] if iso else None

        education = [
            EducationEntry(
                school=e.get("schoolName"),
                degree=e.get("degreeName"),
                field_of_study=e.get("fieldOfStudy"),
                start_year=_year((e.get("startEndDate") or {}).get("start")),
                end_year=_year((e.get("startEndDate") or {}).get("end")),
            )
            for e in person.get("education", [])
        ]

        experience = [
            ExperienceEntry(
                company=e.get("companyName"),
                title=e.get("title"),
                start_date=_year((e.get("startEndDate") or {}).get("start")),
                end_date=_year((e.get("startEndDate") or {}).get("end")),
                description=e.get("description"),
            )
            for e in person.get("experience", [])
        ]

        location = person.get("location") or {}

        return LinkedInProfile(
            first_name=person.get("firstName"),
            last_name=person.get("lastName"),
            headline=person.get("headline"),
            profile_url=person.get("linkedinUrl") or linkedin_url,
            profile_photo=person.get("photoUrl"),
            city=location.get("city"),
            country=location.get("country"),
            current_title=current_pos.get("title") or (experience[0].title if experience else None),
            current_company=current_pos.get("companyName") or (experience[0].company if experience else None),
            skills=[s if isinstance(s, str) else s.get("name", "") for s in person.get("skills", []) if s],
            education=education,
            experience=experience,
        )

    async def search_people(
        self,
        headline: str | None = None,
        current_position_title: str | None = None,
        current_company_name: str | None = None,
        current_company_industry: str | None = None,
        location_country: str | None = None,
        location_city: str | None = None,
        first_name: str | None = None,
        last_name: str | None = None,
        max_results: int = 10,
    ) -> list[ProfileSummary]:
        """
        Search for people using the /v2/search/persons endpoint.

        Note: the API does not support filtering by school or skills directly.
        Use headline or currentPositionTitle to find NLP/AI/ML profiles.
        Filter by school must be done post-fetch by checking education fields.
        """
        body: dict = {"page": 1, "perPage": min(max_results, 100)}
        if headline:
            body["headline"] = headline
        if current_position_title:
            body["currentPositionTitle"] = current_position_title
        if current_company_name:
            body["currentCompanyName"] = current_company_name
        if current_company_industry:
            body["currentCompanyIndustry"] = current_company_industry
        if first_name:
            body["firstName"] = first_name
        if last_name:
            body["lastName"] = last_name
        if location_country or location_city:
            body["location"] = {}
            if location_country:
                body["location"]["country"] = location_country
            if location_city:
                body["location"]["city"] = location_city

        await self._delay()
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{BASE_URL}/v2/search/persons",
                headers=self._headers(),
                json=body,
                timeout=30,
            )
            self._safe_raise(response)
            payload = response.json()

        seen = set()
        results = []
        for item in (payload.get("data") or {}).get("data", []):
            url = item.get("linkedinUrl")
            if not url or url in seen:
                continue
            seen.add(url)
            name = " ".join(filter(None, [item.get("firstName"), item.get("lastName")])) or None
            results.append(
                ProfileSummary(
                    name=name,
                    linkedin_url=url,
                    headline=item.get("headline"),
                    current_company=item.get("currentCompanyName"),
                )
            )
            if len(results) >= max_results:
                break
        return results
