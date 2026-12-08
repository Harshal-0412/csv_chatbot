
import uuid

import logging

logger = logging.getLogger(__name__)

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.csv_processor import process_csv
from backend.database import get_table_schema, get_engine, TABLE_NAME
from backend.query_executor import execute_query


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

        # STEP 2: Generate SQL using Gemini
        llm_response = generate_sql(
            question=request.question,
            dataset_context=dataset_context
        )

        # STEP 3: Handle clarification
        if llm_response["status"] == "clarification":

            return {
                "success": True,
                "status": "clarification",
                "question": request.question,
                "sql_query": None,
                "explanation": llm_response["explanation"],
                "columns": [],
                "results": [],
                "row_count": 0
            }

        # STEP 4: Validate SQL
        validation_result = validate_sql(
            llm_response["sql_query"]
        )

        validated_sql = validation_result["sql_query"]

        # STEP 5: Execute SQL on SQLite
        query_result = execute_query(
            session_id=request.session_id,
            sql_query=validated_sql
        )

        df = query_result["dataframe"]

        # STEP 6: Convert DataFrame to JSON records
        results = df.to_json(
            orient="records",
            date_format="iso"
        )

        import json
        results = json.loads(results)

        # STEP 7: Return results
        return {
            "success": True,
            "status": "success",
            "question": request.question,
            "sql_query": validated_sql,
            "explanation": llm_response["explanation"],
            "columns": df.columns.tolist(),
            "results": results,
            "row_count": query_result["row_count"],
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


