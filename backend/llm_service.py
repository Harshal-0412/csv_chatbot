
import os
import json
import re

from dotenv import load_dotenv
from google import genai
from google.genai import types

from backend.prompts import SYSTEM_PROMPT

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY is missing from .env")

client = genai.Client(api_key=API_KEY)


def generate_sql(question, dataset_context):

    user_prompt = f"""
DATABASE INFORMATION:

Table Name:
{dataset_context["table_name"]}

Total Rows:
{dataset_context["total_rows"]}

Table Schema:
{json.dumps(dataset_context["schema"], indent=2)}

Sample Records:
{json.dumps(dataset_context["sample_data"], indent=2, default=str)}

USER QUESTION:
{question}

Generate the appropriate SQLite SQL query.
"""

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0,
            response_mime_type="application/json",
            max_output_tokens=1024
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response.")

    try:
        result = json.loads(response.text)
    except json.JSONDecodeError:
        raise ValueError("Gemini returned invalid JSON.")

    required_fields = {"status", "sql_query", "explanation"}

    if not isinstance(result, dict) or not required_fields.issubset(result):
        raise ValueError("Gemini returned an invalid response structure.")

    if result["status"] not in {"success", "clarification"}:
        raise ValueError("Invalid response status from Gemini.")

    if result["status"] == "success":
        if not isinstance(result["sql_query"], str) or not result["sql_query"].strip():
            raise ValueError("Gemini did not generate a valid SQL query.")

    if result["status"] == "clarification":
        result["sql_query"] = None

    return result
