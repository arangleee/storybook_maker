"""Storybook maker: sequential story writer, then five parallel illustrators."""

from __future__ import annotations

import os
from pathlib import Path


def _load_dotenv() -> None:
  """Load `.env` from package path and from cwd (adk web cwd may differ)."""
  try:
    from dotenv import find_dotenv, load_dotenv
  except ImportError:
    return
  here = Path(__file__).resolve().parent
  for env_path in (here / ".env", here.parent / ".env"):
    if env_path.is_file():
      load_dotenv(env_path, override=True, encoding="utf-8")
  found = find_dotenv(usecwd=True)
  if found:
    load_dotenv(found, override=True, encoding="utf-8")


_load_dotenv()


def _normalize_openai_key(raw: str) -> str:
  """Strip whitespace and optional surrounding quotes from .env values."""
  key = (raw or "").strip()
  if len(key) >= 2 and key[0] == key[-1] and key[0] in "'\"":
    key = key[1:-1].strip()
  return key


def _openai_key_for_litellm() -> str | None:
  key = _normalize_openai_key(os.environ.get("OPENAI_API_KEY", ""))
  if key:
    os.environ["OPENAI_API_KEY"] = key
    return key
  return None


from google.adk.agents import Agent, ParallelAgent, SequentialAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.apps import App
from google.adk.models.lite_llm import LiteLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.models.llm_request import LlmRequest
from google.genai import types as genai_types

from .prompt import (
    STORY_WRITER_DESCRIPTION,
    STORY_WRITER_INSTRUCTION,
    ILLUSTRATOR_DESCRIPTION,
    format_illustrator_instruction,
)
from .schema import Storybook, storybook_state_to_dict
from .tools import make_save_page_illustration_tool

_openai_key = _openai_key_for_litellm()
MODEL = LiteLlm(
    model="openai/gpt-4o",
    **({"api_key": _openai_key} if _openai_key else {}),
)


def _normalize_storybook_for_instruction(
    raw: object,
) -> tuple[str, dict[int, str]]:
  sb = storybook_state_to_dict(raw)
  title = sb.get("title") or ""
  pages = sb.get("pages") or []
  # Map by page_index for robustness.
  by_idx: dict[int, str] = {}
  for p in pages:
    if isinstance(p, dict) and "page_index" in p:
      by_idx[int(p["page_index"])] = str(p.get("text") or "")
  return title, by_idx


async def _before_story_writer(
    callback_context: CallbackContext, llm_request: LlmRequest
) -> None:
  callback_context.state["storybook_progress"] = {
      "stage": "writing",
      "detail": "5페이지 동화를 작성 중입니다.",
  }
  return None


async def _after_story_writer(
    callback_context: CallbackContext, llm_response: LlmResponse
) -> None:
  callback_context.state["storybook_progress"] = {
      "stage": "illustrating",
      "detail": "동화 본문이 완성되었습니다. 5개 삽화를 병렬로 생성합니다.",
      "illustrations_saved": 0,
  }
  return None


def _make_illustrator_before_model(page_index: int):
  async def _before_illustrator(
      callback_context: CallbackContext, llm_request: LlmRequest
  ) -> None:
    callback_context.state["storybook_progress"] = {
        "stage": "illustrating",
        "detail": f"페이지 {page_index} 삽화 에이전트 실행 중",
        "active_page": page_index,
    }
    return None

  return _before_illustrator


def _make_illustrator_instruction(page_index: int):
  async def _instruction(ctx: ReadonlyContext) -> str:
    title, by_idx = _normalize_storybook_for_instruction(ctx.state.get("storybook"))
    page_text = by_idx.get(page_index, "")
    return format_illustrator_instruction(page_index, title, page_text)

  return _instruction


story_writer_agent = Agent(
    name="StoryWriterAgent",
    description=STORY_WRITER_DESCRIPTION,
    instruction=STORY_WRITER_INSTRUCTION,
    model=MODEL,
    output_schema=Storybook,
    output_key="storybook",
    before_model_callback=_before_story_writer,
    after_model_callback=_after_story_writer,
)


def _build_illustrator(page_index: int) -> Agent:
  return Agent(
      name=f"IllustratorAgent_{page_index}",
      description=ILLUSTRATOR_DESCRIPTION,
      instruction=_make_illustrator_instruction(page_index),
      model=MODEL,
      tools=[make_save_page_illustration_tool(page_index)],
      include_contents="none",
      generate_content_config=genai_types.GenerateContentConfig(temperature=0.35),
      disallow_transfer_to_parent=True,
      disallow_transfer_to_peers=True,
      before_model_callback=_make_illustrator_before_model(page_index),
  )


_parallel_illustrations = ParallelAgent(
    name="ParallelIllustrations",
    sub_agents=[_build_illustrator(i) for i in range(1, 6)],
)

root_agent = SequentialAgent(
    name="StorybookMaker",
    sub_agents=[story_writer_agent, _parallel_illustrations],
)

app = App(name="storybook_maker", root_agent=root_agent)
