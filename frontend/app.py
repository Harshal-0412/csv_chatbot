
import streamlit as st
import requests
import pandas as pd

API_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="CSV Intelligence",
    page_icon="📊",
    layout="wide"
)

st.title("📊 CSV Intelligence")
st.caption("Upload your CSV and explore your dataset.")

# Initialize session state
if "session_id" not in st.session_state:
    st.session_state.session_id = None

if "dataset" not in st.session_state:
    st.session_state.dataset = None


# -----------------------------
# CSV Upload Section
# -----------------------------

st.subheader("Upload your dataset")

uploaded_file = st.file_uploader(
    "Choose a CSV file",
    type=["csv"]
)

if st.button("Upload CSV", type="primary"):

    if uploaded_file is None:
        st.warning("Please select a CSV file first.")

    else:
        try:
            files = {
                "file": (
                    uploaded_file.name,
                    uploaded_file.getvalue(),
                    "text/csv"
                )
            }

            with st.spinner("Processing your dataset..."):

                response = requests.post(
                    f"{API_URL}/upload",
                    files=files,
                    timeout=120
                )

            if response.status_code == 200:

                result = response.json()

                st.session_state.session_id = result["session_id"]
                st.session_state.dataset = result["dataset"]

                st.success(result["message"])

            else:
                st.error(response.json().get("detail", "Upload failed."))

        except requests.exceptions.ConnectionError:
            st.error(
                "Cannot connect to FastAPI. "
                "Please start the backend server."
            )

        except requests.exceptions.RequestException as e:
            st.error(f"Request failed: {e}")


# -----------------------------
# Dataset Information
# -----------------------------

if st.session_state.dataset:

    dataset = st.session_state.dataset

    st.divider()

    st.subheader("Dataset Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Rows",
        dataset["total_rows"]
    )

    col2.metric(
        "Total Columns",
        dataset["total_columns"]
    )

    col3.metric(
        "Database Table",
        dataset["table_name"]
    )

    # -------------------------
    # Schema
    # -------------------------

    st.subheader("Dataset Schema")

    schema_df = pd.DataFrame(dataset["schema"])

    st.dataframe(
        schema_df,
        use_container_width=True,
        hide_index=True
    )

    # -------------------------
    # Sample Data
    # -------------------------

    st.subheader("Sample Data Preview")

    sample_df = pd.DataFrame(dataset["sample_data"])

    st.dataframe(
        sample_df,
        use_container_width=True,
        hide_index=True
    )

    st.success(
        "Your dataset is successfully stored in SQLite!"
    )

    st.caption(
        f"Session ID: {st.session_state.session_id}"
    )

else:
    st.info("Upload a CSV file to get started.")



# ----------------------------------
# Chat with your dataset
# ----------------------------------

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []


if st.session_state.session_id:

    st.divider()

    st.subheader("💬 Chat with your data")

    st.caption(
        "Ask questions about your uploaded CSV using natural language."
    )

    # Display previous messages
    for message in st.session_state.chat_history:

        with st.chat_message(message["role"]):

            st.write(message["content"])

            if message.get("sql_query"):

                with st.expander("View generated SQL"):
                    st.code(
                        message["sql_query"],
                        language="sql"
                    )

    # Chat input
    user_question = st.chat_input(
        "Ask something about your dataset..."
    )

    if user_question:

        st.session_state.chat_history.append({
            "role": "user",
            "content": user_question
        })

        with st.chat_message("user"):
            st.write(user_question)

        with st.chat_message("assistant"):

            with st.spinner("Generating SQL using Gemini..."):

                try:

                    payload = {
                        "session_id": st.session_state.session_id,
                        "question": user_question
                    }

                    response = requests.post(
                        f"{API_URL}/chat",
                        json=payload,
                        timeout=90
                    )

                    if response.status_code == 200:

                        result = response.json()

                        if result["status"] == "success":

                            st.success("SQL query generated successfully!")

                            st.write(result["explanation"])

                            st.code(
                                result["sql_query"],
                                language="sql"
                            )

                            st.info(
                                "SQL execution will be integrated in Phase 3."
                            )

                            st.session_state.chat_history.append({
                                "role": "assistant",
                                "content": result["explanation"],
                                "sql_query": result["sql_query"]
                            })

                        else:

                            st.warning(result["explanation"])

                            st.session_state.chat_history.append({
                                "role": "assistant",
                                "content": result["explanation"]
                            })

                    else:

                        error_message = response.json().get(
                            "detail",
                            "Unable to generate SQL."
                        )

                        st.error(error_message)

                except requests.exceptions.RequestException as e:

                    st.error(f"Backend connection error: {e}")
