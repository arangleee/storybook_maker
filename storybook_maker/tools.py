"""Tools for saving generated illustrations as session artifacts."""

from __future__ import annotations

from typing import Any

from google.genai import types as genai_types

from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext

from .image_service import generate_illustration_jpeg
from .schema import storybook_state_to_dict


STYLE_SUFFIX_EN = (
    "Cute simple children's book illustration, soft pastel colors, rounded "
    "shapes, friendly characters, consistent character design, no scary or "
    "violent elements, clean composition, full-bleed illustration suitable "
    "for ages 3–6."
)


def make_save_page_illustration_tool(page_index: int) -> FunctionTool:
  """One tool per parallel illustrator (page 1..5)."""

  async def save_page_illustration(
      image_prompt: str,
      tool_context: ToolContext,
  ) -> dict[str, Any]:
    """
    Generate one JPEG illustration for this page and store it as a session artifact.

    Args:
      image_prompt: Short visual description in English (scene, characters, action).
    """
    sb = storybook_state_to_dict(tool_context.state.get("storybook"))
    title = sb.get("title", "")
    pages = sb.get("pages") or []
    page_text = ""
    for p in pages:
      if not isinstance(p, dict):
        continue
      if p.get("page_index") == page_index:
        page_text = p.get("text") or ""
        break

    full_prompt = (
        f"{image_prompt.strip()}. {STYLE_SUFFIX_EN} "
        f'Story title (context only): "{title}". '
        f"This page's story text (context only): {page_text!r}."
    )

    try:
      jpeg_bytes = await generate_illustration_jpeg(full_prompt)
    except Exception as e:
      return {"error": str(e)}

    filename = f"illustrations/page_{page_index:02d}.jpg"
    part = genai_types.Part(
        inline_data=genai_types.Blob(mime_type="image/jpeg", data=jpeg_bytes)
    )
    version = await tool_context.save_artifact(filename, part)

    # Progress in session state (parallel-safe: one key per page).
    tool_context.state[f"illustration_page_{page_index}_artifact"] = filename
    tool_context.state[f"illustration_page_{page_index}_version"] = version

    done = sum(
        1
        for i in range(1, 6)
        if f"illustration_page_{i}_artifact" in tool_context.state
    )
    tool_context.state["storybook_progress"] = {
        "stage": "complete" if done >= 5 else "illustrating",
        "detail": f"삽화 저장 완료 {done}/5 (페이지 {page_index})",
        "illustrations_saved": done,
        "last_completed_page": page_index,
    }

    return {
        "saved": filename,
        "version": version,
        "message": f"Page {page_index} illustration saved.",
    }

  save_page_illustration.__name__ = f"save_page_{page_index}_illustration"
  return FunctionTool(save_page_illustration)
