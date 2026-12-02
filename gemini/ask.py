"""Ask Gemini (gemini-4-hydrogen) with Google Search.  Usage: python3 ask.py "your question"
In the cloud session the real key is added by the network proxy (Network secret),
so a placeholder key is fine here; on your own computer set GEMINI_API_KEY."""
import os, sys
from google import genai

client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY", "set-by-proxy"))

tools = [{"type": "google_search"}]
generation_config = {"max_output_tokens": 65536, "thinking_level": "high"}

prompt = " ".join(sys.argv[1:]) or "Say hello in Bangla and English."
interaction = client.interactions.create(
    model="models/gemini-4-hydrogen",
    input=prompt,
    tools=tools,
    generation_config=generation_config,
)
print(interaction.steps[-1])
