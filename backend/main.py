
import uuid
import json

import logging

logger = logging.getLogger(__name__)

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.csv_processor import process_csv
from backend.database import get_table_schema, get_engine, TABLE_NAME
from backend.query_executor import execute_query

from backend.conversation_service import (
    save_conversation,
    get_recent_conversation,
    clear_conversation
)


from pydantic import BaseModel, Field

from backend.database import get_dataset_context
from backend.llm_service import generate_sql
from backend.sql_validator import validate_sql


app = FastAPI(title="CSV Chatbot API")

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "CSV Chatbot API is running"
    }


@app.post("/upload")
async def upload_csv(file: UploadFile = File(...)):

    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Only CSV files are allowed."
        )

    try:
        file_bytes = await file.read()

        if not file_bytes:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty."
            )

        if len(file_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size exceeds 50 MB."
            )

        session_id = str(uuid.uuid4())

        profile = process_csv(file_bytes, session_id)

        return {
            "success": True,
            "message": "CSV uploaded and processed successfully.",
            "session_id": session_id,
            "filename": file.filename,
            "database_table": TABLE_NAME,
            "dataset": profile
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Error processing CSV: {str(e)}"
        )


@app.get("/schema/{session_id}")
def get_schema(session_id: str):

    try:
        engine = get_engine(session_id)

        with engine.connect() as connection:
            if not engine.dialect.has_table(
                connection, TABLE_NAME
            ):
                raise HTTPException(
                    status_code=404,
                    detail="Dataset not found."
                )

        schema = get_table_schema(session_id)

        return {
            "success": True,
            "session_id": session_id,
            "table_name": TABLE_NAME,
            "schema": schema
        }

    except HTTPException:
        raise

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid session ID."
        )

    except Exception:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found."
        )


class ChatRequest(BaseModel):
    session_id: str
    question: str = Field(min_length=3, max_length=1000)



@app.post("/chat")
def chat_with_dataset(request: ChatRequest):

    try:

        # STEP 1: Retrieve dataset context
        dataset_context = get_dataset_context(
            request.session_id
        )

        # STEP 2: Retrieve previous conversation
        conversation_history = get_recent_conversation(
            request.session_id,
            limit=6
        )

        # STEP 3: Generate SQL with conversation context
        llm_response = generate_sql(
            question=request.question,
            dataset_context=dataset_context,
            conversation_history=conversation_history
        )

        # STEP 4: Handle clarification
        if llm_response["status"] == "clarification":

            explanation = llm_response["explanation"]

            save_conversation(
                session_id=request.session_id,
                user_question=request.question,
                sql_query=None,
                explanation=explanation,
                results=[],
                columns=[],
                row_count=0,
                status="clarification"
            )

            return {
                "success": True,
                "status": "clarification",
                "question": request.question,
                "sql_query": None,
                "explanation": explanation,
                "columns": [],
                "results": [],
                "row_count": 0
            }

        # STEP 5: Validate SQL
        validation_result = validate_sql(
            llm_response["sql_query"]
        )

        validated_sql = validation_result["sql_query"]

        # STEP 6: Execute SQL
        query_result = execute_query(
            session_id=request.session_id,
            sql_query=validated_sql
        )

        df = query_result["dataframe"]

        # STEP 7: Convert results into JSON
        results = json.loads(
            df.to_json(
                orient="records",
                date_format="iso"
            )
        )

        columns = df.columns.tolist()

        explanation = llm_response["explanation"]

        row_count = query_result["row_count"]

        # STEP 8: Save conversation
        save_conversation(
            session_id=request.session_id,
            user_question=request.question,
            sql_query=validated_sql,
            explanation=explanation,
            results=results,
            columns=columns,
            row_count=row_count,
            status="success"
        )

        # STEP 9: Return response
        return {
            "success": True,
            "status": "success",
            "question": request.question,
            "sql_query": validated_sql,
            "explanation": explanation,
            "columns": columns,
            "results": results,
            "row_count": row_count,
            "truncated": query_result["truncated"]
        }

    except ValueError as e:

        logger.warning("Chat request failed: %s", str(e))

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    except TimeoutError as e:

        raise HTTPException(
            status_code=408,
            detail=str(e)
        )

    except Exception:

        logger.exception("Unexpected error in chat endpoint")

        raise HTTPException(
            status_code=500,
            detail="Something went wrong while processing your question."
        )


@app.get("/conversation/{session_id}")
def get_conversation(session_id: str):

    try:

        history = get_recent_conversation(
            session_id,
            limit=50
        )

        return {
            "success": True,
            "session_id": session_id,
            "conversation": history
        }

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid session ID."
        )

    except Exception:
        logger.exception("Unable to retrieve conversation")

        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )


@app.delete("/conversation/{session_id}")
def delete_conversation(session_id: str):

    try:

        clear_conversation(session_id)

        return {
            "success": True,
            "message": "Conversation history cleared."
        }

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid session ID."
        )

    except Exception:
        logger.exception("Unable to clear conversation")

        raise HTTPException(
            status_code=500,
            detail="Unable to clear conversation."
        )
