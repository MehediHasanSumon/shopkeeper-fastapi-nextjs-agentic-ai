from __future__ import annotations

import os

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()


def get_gemini_model(
    model: str | None = None,
    temperature: float | None = None,
) -> ChatGoogleGenerativeAI:
    api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError(
            "GOOGLE_API_KEY is missing. Please add your Google AI Studio API key in backend/.env."
        )

    model_name = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    kwargs: dict[str, object] = {
        "model": model_name,
        "google_api_key": api_key,
        "timeout": 30.0,
        "max_retries": 1,
    }
    if temperature is not None:
        kwargs["temperature"] = temperature

    return ChatGoogleGenerativeAI(**kwargs)
