"""AI Data Assistant: ask questions in plain language, answered by the active engine."""

import streamlit as st

from ai.registry import get_provider
from components import charts
from components.layout import page_header, require_dataset
from components.tables import show_dataframe
from utils.config import AI_PROVIDER
from utils.state import KEY_CHAT

page_header("AI data assistant", "Ask questions about your data in plain language.", "💬")
df = require_dataset()
provider, notice = get_provider(AI_PROVIDER)

if provider.is_llm:
    st.success(f"Engine: {provider.label}")
else:
    st.info(
        f"**Engine: {provider.label}.** It recognises a fixed set of question types and runs real calculations on your data. "
        "It cannot answer open-ended questions. A language-model engine can be connected later."
    )
if notice:
    st.warning(notice)


def render_response(item: dict) -> None:
    st.markdown(item["answer"])
    if item.get("table") is not None:
        show_dataframe(item["table"])
    chart = item.get("chart")
    if chart and item.get("table") is not None and chart["x"] in item["table"] and chart["y"] in item["table"]:
        build = charts.line_from_table if chart["kind"] == "line" else charts.bar_from_table
        st.plotly_chart(build(item["table"], chart["x"], chart["y"]), key=f"chat_chart_{item['id']}")
    if item.get("steps"):
        with st.expander("How this was calculated"):
            for step in item["steps"]:
                st.markdown(f"- {step}")


def ask(question: str) -> None:
    response = provider.answer(question, df)
    history = st.session_state[KEY_CHAT]
    history.append({"id": len(history), "question": question, "answer": response.answer, "table": response.table, "chart": response.chart, "steps": response.steps})
    del history[:-20]


with st.expander("Example questions", expanded=not st.session_state[KEY_CHAT]):
    st.caption("Use your exact column names. Click an example to run it.")
    examples = provider.example_questions(df)
    for index, example in enumerate(examples):
        if st.button(example, key=f"example_{index}"):
            ask(example)

for item in st.session_state[KEY_CHAT]:
    with st.chat_message("user"):
        st.write(item["question"])
    with st.chat_message("assistant"):
        render_response(item)

question = st.chat_input("Ask a question about your data")
if question:
    ask(question)
    st.rerun()
if st.session_state[KEY_CHAT] and st.button("Clear conversation", key="chat_clear"):
    st.session_state[KEY_CHAT] = []
    st.rerun()
