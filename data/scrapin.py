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
        self, school: str, skills: list[str], max_results: int = 10
    ) -> list[ProfileSummary]:
        """
        Search for people by school and skills.
        Stub — exact search endpoint and filter params TBD from full API docs.
        """
        await self._delay()
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{BASE_URL}/v2/search/persons",
                headers=self._headers(),
                json={"school": school, "skills": skills, "limit": max_results},
                timeout=30,
            )
            self._safe_raise(response)
            payload = response.json()

        results = []
        for item in (payload.get("data") or {}).get("items", [])[:max_results]:
            name = " ".join(filter(None, [item.get("firstName"), item.get("lastName")])) or None
            results.append(
                ProfileSummary(
                    name=name,
                    linkedin_url=item.get("url"),
                    headline=item.get("headline"),
                    current_company=(item.get("currentPosition") or {}).get("companyName"),
                )
            )
        return results
