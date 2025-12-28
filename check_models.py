import google.generativeai as genai
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Load secrets from environment variables
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

genai.configure(api_key=GEMINI_API_KEY)

print("--- 1. Listing all available models ---")
try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(m.name)
except Exception as e:
    print(f"Could not list models: {e}")


print("\n--- 2. Testing the current model name: 'models/gemini-2.5-flash' ---")
try:
    model = genai.GenerativeModel(model_name="models/gemini-2.5-flash")
    result = model.generate_content("Hello")
    print("Successfully generated content with 'models/gemini-2.5-flash'.")
    print("Response:", result.text)
except Exception as e:
    print(f"Failed to use 'models/gemini-2.5-flash'. Error: {e}")
