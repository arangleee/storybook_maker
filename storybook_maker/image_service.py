"""Image generation via Google GenAI (Imagen). Story text uses LiteLLM/OpenAI separately."""

from __future__ import annotations

import os

from google import genai
from google.genai import types as genai_types


def _client() -> genai.Client:
  api_key = os.environ.get("GOOGLE_API_KEY")
  if not api_key:
    raise ValueError(
        "GOOGLE_API_KEY is required for illustration generation (Imagen)."
    )
  return genai.Client(api_key=api_key)


def imagen_model() -> str:
  return os.environ.get("STORYBOOK_IMAGEN_MODEL", "imagen-3.0-generate-002")


async def generate_illustration_jpeg(prompt: str) -> bytes:
  """Returns JPEG bytes (Imagen with output_mime_type image/jpeg)."""
  client = _client()
  response = await client.aio.models.generate_images(
      model=imagen_model(),
      prompt=prompt,
      config=genai_types.GenerateImagesConfig(
          number_of_images=1,
          aspect_ratio="4:3",
          output_mime_type="image/jpeg",
          output_compression_quality=88,
          negative_prompt=(
              "scary, horror, violent, gore, photorealistic horror, "
              "text, letters, watermark, logo, low quality, nsfw"
          ),
          person_generation=genai_types.PersonGeneration.ALLOW_ALL,
      ),
  )
  if not response.generated_images:
    raise RuntimeError("Imagen returned no images (blocked or empty response).")
  first = response.generated_images[0]
  if first.rai_filtered_reason:
    raise RuntimeError(f"Image filtered: {first.rai_filtered_reason}")
  img = first.image
  if img is None or not img.image_bytes:
    raise RuntimeError("Imagen returned no image bytes.")
  return img.image_bytes
