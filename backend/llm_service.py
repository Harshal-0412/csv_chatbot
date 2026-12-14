
import os
import json

from dotenv import load_dotenv
from google import genai
from google.genai import types

from backend.prompts import SYSTEM_PROMPT


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY is missing from .env")

if not MODEL_NAME:
    raise ValueError("GEMINI_MODEL is missing from .env")

client = genai.Client(api_key=API_KEY)


# --------------------------------------------------
# PREPARE CONVERSATION CONTEXT
# --------------------------------------------------

def prepare_conversation_context(conversation_history):

    compact_history = []

    # Only send the last 6 conversation turns
    for item in conversation_history[-6:]:

        compact_history.append({

            "user_question": item.get(
                "user_question"
            ),

            "sql_query": item.get(
                "sql_query"
            ),

            "explanation": (
                item.get("explanation") or ""
            )[:1500],

            # Send only 5 rows from previous results
            "previous_results": (
                item.get("results", [])[:5]
            ),

            "total_records": item.get(
                "row_count",
                0
            ),

            "status": item.get(
                "status"
            )
        })

    return compact_history


# --------------------------------------------------
# GENERATE SQL USING GEMINI
# --------------------------------------------------

def generate_sql(
    question,
    dataset_context,
    conversation_history=None
):

    if conversation_history is None:
        conversation_history = []

    # Prepare compact conversation history
    compact_history = prepare_conversation_context(
        conversation_history
    )

    # --------------------------------------------------
    # BUILD USER PROMPT
    # --------------------------------------------------

    user_prompt = f"""
DATABASE INFORMATION:

Table Name:
{dataset_context["table_name"]}

Total Rows:
{dataset_context["total_rows"]}

Table Schema:
{json.dumps(
    dataset_context["schema"],
    indent=2,
    default=str
)}

Sample Records:
{json.dumps(
    dataset_context["sample_data"],
    indent=2,
    default=str
)}


PREVIOUS CONVERSATION HISTORY:

{json.dumps(
    compact_history,
    indent=2,
    default=str
)}


CURRENT USER QUESTION:

{question}


INSTRUCTIONS:

1. Understand the current question using the dataset schema.

2. If the question refers to a previous result, use the conversation
   history to understand what the user is referring to.

3. Resolve references such as:
   - it
   - its
   - them
   - those
   - same product
   - second one
   - previous result

4. Generate a NEW SQL query for the current question.
   Do not blindly reuse an old SQL query.

5. If the current question is unrelated to previous questions,
   treat it as an independent question.

6. If the question cannot be understood even after using the
   conversation history, return a clarification response.

7. Use only the available table and column names.

8. Generate SQLite-compatible SQL.

9. Return only the JSON structure required by the system prompt.
"""

    # --------------------------------------------------
    # GEMINI API CALL
    # --------------------------------------------------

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

    # --------------------------------------------------
    # VALIDATE GEMINI RESPONSE
    # --------------------------------------------------

    if not response.text:
        raise ValueError(
            "Gemini returned an empty response."
        )

    try:
        result = json.loads(response.text)

    except json.JSONDecodeError as error:
        raise ValueError(
            "Gemini returned invalid JSON."
        ) from error

    if not isinstance(result, dict):
        raise ValueError(
            "Gemini response must be a JSON object."
        )

    status = result.get("status")
    sql_query = result.get("sql_query")
    explanation = result.get("explanation")

    if status not in ["success", "clarification"]:
        raise ValueError(
            "Invalid status returned by Gemini."
        )

    if not isinstance(explanation, str) or not explanation.strip():
        raise ValueError(
            "Gemini did not provide a valid explanation."
        )

    if status == "success":

        if not isinstance(sql_query, str) or not sql_query.strip():
            raise ValueError(
                "Gemini did not generate a valid SQL query."
            )

    elif status == "clarification":

        sql_query = None

    return {
        "status": status,
        "sql_query": sql_query,
        "explanation": explanation
    }
