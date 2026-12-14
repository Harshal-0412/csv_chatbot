
from dotenv import load_dotenv
from google import genai
import os

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

if not api_key:
    raise ValueError("Gemini API key not found.")

client = genai.Client(api_key=api_key)

response = client.models.generate_content(
    model=model,
    contents="Convert this question into SQL: Find the highest salary."
)

print("Gemini response:")
print(response.text)
