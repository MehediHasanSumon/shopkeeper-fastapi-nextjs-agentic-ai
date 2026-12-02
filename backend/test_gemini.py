from __future__ import annotations

import sys

from src.model import get_gemini_model


def main() -> None:
    try:
        model = get_gemini_model()
        print(f"Streaming from Gemini model: {model.model}\n", flush=True)

        received_any = False
        for chunk in model.stream("Say hello and confirm the Gemini API key is working in 2 short sentences."):
            text = chunk.text if hasattr(chunk, "text") else str(chunk.content)
            if text:
                received_any = True
                print(text, end="", flush=True)

        print("\n")
        if received_any:
            print("SUCCESS: Stream completed.")
        else:
            print("WARNING: Stream finished with empty response.")
    except Exception as exc:
        print(f"\nFAILED: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
