import google.generativeai as genai
import os

# Ensure your API key is set
genai.configure(api_key="AIzaSyAeIeIakPAHVOHCcliE4szbe2iwO0svGKo")

print("Available Generate Content Models:")
for m in genai.list_models():
    if 'generateContent' in m.supported_generation_methods:
        print(f"- {m.name}")