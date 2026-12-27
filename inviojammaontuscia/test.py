from google import genai

if __package__:
    from .credentials import get_gemini_key
else:
    from credentials import get_gemini_key

client = genai.Client(api_key=get_gemini_key())

print("Available Generate Content Models:")
for model in client.models.list():
    if "generateContent" in (model.supported_actions or []):
        print(f"- {model.name}")
