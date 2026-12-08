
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


def display_chat_message(message):

    with st.chat_message(message["role"]):

        st.write(message["content"])

        if message.get("sql_query"):
            with st.expander("View generated SQL"):
                st.code(message["sql_query"], language="sql")

        if message.get("results") is not None:

            if message["results"]:
                result_df = pd.DataFrame(message["results"])

                st.dataframe(
                    result_df,
                    use_container_width=True,
                    hide_index=True
                )

                st.caption(
                    f"Records returned: {message['row_count']}"
                )

            else:
                st.info("No records found for this question.")

            if message.get("truncated"):
                st.warning(
                    "Only the first 500 records are displayed."
                )


if st.session_state.session_id:

    st.divider()
    st.subheader("💬 Chat with your data")

    for message in st.session_state.chat_history:
        display_chat_message(message)

    user_question = st.chat_input(
        "Ask something about your dataset..."
    )

    if user_question:

        user_message = {
            "role": "user",
            "content": user_question
        }

        st.session_state.chat_history.append(user_message)
        display_chat_message(user_message)

        assistant_message = None

        with st.spinner("Processing your question..."):

            try:

                response = requests.post(
                    f"{API_URL}/chat",
                    json={
                        "session_id": st.session_state.session_id,
                        "question": user_question
                    },
                    timeout=120
                )

                if response.status_code == 200:

                    result = response.json()

                    if result["status"] == "clarification":

                        assistant_message = {
                            "role": "assistant",
                            "content": result["explanation"]
                        }

                    else:

                        assistant_message = {
                            "role": "assistant",
                            "content": result["explanation"],
                            "sql_query": result["sql_query"],
                            "results": result["results"],
                            "row_count": result["row_count"],
                            "truncated": result.get("truncated", False)
                        }

                else:

                    error_message = response.json().get(
                        "detail",
                        "Unable to process your question."
                    )

                    assistant_message = {
                        "role": "assistant",
                        "content": f"Error: {error_message}"
                    }

            except requests.exceptions.Timeout:

                assistant_message = {
                    "role": "assistant",
                    "content": "The request timed out. Please try again."
                }

            except requests.exceptions.ConnectionError:

                assistant_message = {
                    "role": "assistant",
                    "content": "Cannot connect to the FastAPI backend."
                }

            except requests.exceptions.RequestException as e:

                assistant_message = {
                    "role": "assistant",
                    "content": f"Request failed: {e}"
                }

        if assistant_message:

            st.session_state.chat_history.append(
                assistant_message
            )

            display_chat_message(assistant_message)
