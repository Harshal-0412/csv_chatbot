
import streamlit as st
import requests
import pandas as pd

API_URL = "http://127.0.0.1:8000"


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="CSV Intelligence",
    page_icon="📊",
    layout="wide"
)

st.title("📊 CSV Intelligence")
st.caption("Upload your CSV and explore your dataset.")


# --------------------------------------------------
# SESSION STATE INITIALIZATION
# --------------------------------------------------

if "session_id" not in st.session_state:
    st.session_state.session_id = None

if "dataset" not in st.session_state:
    st.session_state.dataset = None

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

if "history_loaded_session_id" not in st.session_state:
    st.session_state.history_loaded_session_id = None


# --------------------------------------------------
# DISPLAY CHAT MESSAGE
# --------------------------------------------------

def display_chat_message(message):

    with st.chat_message(message["role"]):

        st.write(message.get("content", ""))

        # Display generated SQL
        if message.get("sql_query"):

            with st.expander("View generated SQL"):
                st.code(
                    message["sql_query"],
                    language="sql"
                )

        # Display query results
        if "results" in message:

            results = message.get("results", [])

            if results:

                result_df = pd.DataFrame(results)

                st.dataframe(
                    result_df,
                    use_container_width=True,
                    hide_index=True
                )

                st.caption(
                    f"Records returned: "
                    f"{message.get('row_count', len(results))}"
                )

                if message.get("truncated", False):

                    st.warning(
                        "Only the first 500 records are displayed."
                    )

            else:

                st.info("No records found for this question.")


# --------------------------------------------------
# RESTORE CONVERSATION HISTORY
# --------------------------------------------------

def load_conversation_history(session_id):

    try:

        response = requests.get(
            f"{API_URL}/conversation/{session_id}",
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        restored_history = []

        for item in data.get("conversation", []):

            # Restore user message
            restored_history.append({
                "role": "user",
                "content": item["user_question"]
            })

            # Restore assistant message
            assistant_message = {
                "role": "assistant",
                "content": item.get(
                    "explanation",
                    "No explanation available."
                )
            }

            # Restore successful query information
            if item.get("status") == "success":

                assistant_message["sql_query"] = (
                    item.get("sql_query")
                )

                assistant_message["results"] = (
                    item.get("results", [])
                )

                assistant_message["row_count"] = (
                    item.get("row_count", 0)
                )

            restored_history.append(assistant_message)

        st.session_state.chat_history = restored_history

        return True

    except requests.RequestException as error:

        st.error(
            f"Unable to restore conversation history: {error}"
        )

        return False


# --------------------------------------------------
# SIDEBAR - CSV UPLOAD
# --------------------------------------------------

with st.sidebar:

    st.header("Upload Dataset")

    uploaded_file = st.file_uploader(
        "Choose a CSV file",
        type=["csv"]
    )

    if st.button(
        "Upload CSV",
        type="primary",
        use_container_width=True
    ):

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

                response.raise_for_status()

                result = response.json()

                # Store dataset and session information
                st.session_state.session_id = result["session_id"]

                st.session_state.dataset = result["dataset"]

                # Reset old conversation
                st.session_state.chat_history = []

                # New session has no previous history
                st.session_state.history_loaded_session_id = (
                    result["session_id"]
                )

                st.success(result["message"])

                st.rerun()

            except requests.HTTPError as error:

                try:
                    error_message = response.json().get(
                        "detail",
                        "Upload failed."
                    )
                except ValueError:
                    error_message = str(error)

                st.error(error_message)

            except requests.ConnectionError:

                st.error(
                    "Cannot connect to FastAPI. "
                    "Please start the backend server."
                )

            except requests.RequestException as error:

                st.error(f"Request failed: {error}")

    st.divider()

    # --------------------------------------------------
    # CLEAR CHAT HISTORY
    # --------------------------------------------------

    if st.session_state.session_id:

        st.success("Dataset is ready.")

        if st.button(
            "Clear Chat History",
            use_container_width=True
        ):

            try:

                response = requests.delete(
                    f"{API_URL}/conversation/"
                    f"{st.session_state.session_id}",
                    timeout=30
                )

                response.raise_for_status()

                st.session_state.chat_history = []

                st.success("Conversation history cleared.")

                st.rerun()

            except requests.RequestException as error:

                st.error(
                    f"Unable to clear chat history: {error}"
                )


# --------------------------------------------------
# DATASET INFORMATION
# --------------------------------------------------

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

    # --------------------------------------------------
    # DATASET SCHEMA
    # --------------------------------------------------

    st.subheader("Dataset Schema")

    schema_df = pd.DataFrame(
        dataset["schema"]
    )

    st.dataframe(
        schema_df,
        use_container_width=True,
        hide_index=True
    )

    # --------------------------------------------------
    # SAMPLE DATA PREVIEW
    # --------------------------------------------------

    st.subheader("Sample Data Preview")

    sample_df = pd.DataFrame(
        dataset["sample_data"]
    )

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


# --------------------------------------------------
# RESTORE CONVERSATION WHEN SESSION CHANGES
# --------------------------------------------------

if (
    st.session_state.session_id
    and st.session_state.history_loaded_session_id
    != st.session_state.session_id
):

    loaded = load_conversation_history(
        st.session_state.session_id
    )

    if loaded:

        st.session_state.history_loaded_session_id = (
            st.session_state.session_id
        )


# --------------------------------------------------
# CHAT WITH YOUR DATASET
# --------------------------------------------------

if st.session_state.session_id:

    st.divider()

    st.subheader("💬 Chat with your data")

    # Display existing conversation
    for message in st.session_state.chat_history:

        display_chat_message(message)

    # User input
    user_question = st.chat_input(
        "Ask something about your dataset..."
    )

    if user_question:

        # --------------------------------------------------
        # DISPLAY USER MESSAGE
        # --------------------------------------------------

        user_message = {
            "role": "user",
            "content": user_question
        }

        st.session_state.chat_history.append(
            user_message
        )

        display_chat_message(user_message)

        assistant_message = None

        # --------------------------------------------------
        # SEND QUESTION TO FASTAPI
        # --------------------------------------------------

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

                response.raise_for_status()

                result = response.json()

                # ------------------------------------------
                # CLARIFICATION RESPONSE
                # ------------------------------------------

                if result.get("status") == "clarification":

                    assistant_message = {
                        "role": "assistant",
                        "content": result.get(
                            "explanation",
                            "Please clarify your question."
                        )
                    }

                # ------------------------------------------
                # SUCCESSFUL SQL RESPONSE
                # ------------------------------------------

                elif result.get("status") == "success":

                    assistant_message = {
                        "role": "assistant",
                        "content": result.get(
                            "explanation",
                            "Query executed successfully."
                        ),
                        "sql_query": result.get("sql_query"),
                        "results": result.get("results", []),
                        "row_count": result.get("row_count", 0),
                        "truncated": result.get("truncated", False)
                    }

                else:

                    assistant_message = {
                        "role": "assistant",
                        "content": "Unexpected response received from the backend."
                    }

            # --------------------------------------------------
            # ERROR HANDLING
            # --------------------------------------------------

            except requests.HTTPError as error:

                try:

                    error_message = response.json().get(
                        "detail",
                        "Unable to process your question."
                    )

                except ValueError:

                    error_message = str(error)

                assistant_message = {
                    "role": "assistant",
                    "content": f"Error: {error_message}"
                }

            except requests.Timeout:

                assistant_message = {
                    "role": "assistant",
                    "content": (
                        "The request timed out. Please try again."
                    )
                }

            except requests.ConnectionError:

                assistant_message = {
                    "role": "assistant",
                    "content": (
                        "Cannot connect to the FastAPI backend."
                    )
                }

            except requests.RequestException as error:

                assistant_message = {
                    "role": "assistant",
                    "content": f"Request failed: {error}"
                }

        # --------------------------------------------------
        # DISPLAY AND STORE ASSISTANT RESPONSE
        # --------------------------------------------------

        if assistant_message:

            st.session_state.chat_history.append(
                assistant_message
            )

            display_chat_message(assistant_message)
