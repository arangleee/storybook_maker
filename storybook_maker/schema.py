"""Structured output for the story writer (session state / JSON)."""

from __future__ import annotations

from typing import Any, Self

from pydantic import BaseModel, Field, model_validator


class StoryPage(BaseModel):
  """One page of the picture book."""

  page_index: int = Field(description="Page number from 1 to 5.")
  text: str = Field(description="Korean story text for this page (short, age 3–6).")


class Storybook(BaseModel):
  """Full five-page story stored in agent state under the configured output key."""

  title: str = Field(description="Korean title of the picture book.")
  pages: list[StoryPage] = Field(
      description="Exactly five pages in order; page_index must be 1..5."
  )

  @model_validator(mode="after")
  def validate_five_pages(self) -> Self:
    if len(self.pages) != 5:
      raise ValueError("pages must contain exactly 5 entries")
    indices = {p.page_index for p in self.pages}
    if indices != {1, 2, 3, 4, 5}:
      raise ValueError("page_index values must be 1, 2, 3, 4, 5 exactly once")
    return self


def storybook_state_to_dict(raw: Any) -> dict[str, Any]:
  """Normalize storybook value from session state to a plain dict."""
  if raw is None:
    return {}
  if hasattr(raw, "model_dump"):
    return raw.model_dump()
  if isinstance(raw, dict):
    return raw
  return {}
