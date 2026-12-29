"""Public demo for the Ireland Public Information Assistant."""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

import assistant

ROOT = Path(__file__).resolve().parent
EVAL_PATH = ROOT / "outputs" / "evaluation.json"
CORPUS_PATH = ROOT / "data" / "corpus.json"

EXAMPLES = [
    "How many weeks of annual leave are most employees entitled to?",
    "Is parental leave paid?",
    "What is the minimum wage for a 17 year old?",
    "How many days of paid sick leave do employees get in the United Kingdom?",
    "What is the USC rate on a salary of 45000 euro?",
]


@st.cache_resource(show_spinner="Loading the saved pages and the retrieval model…")
def load_assistant():
    assistant.get_index()
    assistant.get_model()
    return True


@st.cache_data
def load_evaluation() -> dict:
    return json.loads(EVAL_PATH.read_text(encoding="utf-8"))


@st.cache_data
def load_corpus() -> list[dict]:
    return json.loads(CORPUS_PATH.read_text(encoding="utf-8"))


def percent(value: float) -> str:
    return f"{value * 100:.1f}%"


st.set_page_config(page_title="Ireland Public Information Assistant", layout="wide")
load_assistant()
report = load_evaluation()
pages = load_corpus()

st.caption("Grounded retrieval portfolio · Anissa Tri Lahitani")
st.title("Ireland Public Information Assistant")
st.write(
    "Can a staff member get a cited answer on Irish employment leave and pay, "
    "and will the tool refuse when the saved pages do not support the question?"
)
st.info(
    "This tool quotes saved Citizens Information pages. It is not legal advice, "
    "and it does not replace the Workplace Relations Commission or a qualified adviser."
)

left, right = st.columns(2)
with left:
    st.subheader("Ask a question")
    st.write("The answer is a quote from one saved page. If the pages do not support the question, the tool refuses.")
    example = st.selectbox("Example questions", ["Write my own question", *EXAMPLES])
    default = "" if example == "Write my own question" else example
    question = st.text_area("Question", value=default, height=110)
    asked = st.button("Get a cited answer", type="primary")

with right:
    st.subheader("Answer")
    if asked and question.strip():
        result = assistant.ask(question.strip())
        if result["status"] == "answered":
            st.success("Answered")
        else:
            st.error("Refused")
        st.write(result["answer"])
        if result.get("reason"):
            st.caption(result["reason"])
        st.caption(result.get("note", ""))
        if result.get("source_url"):
            st.write(f"**Source:** {result['source_title']} · {result['source_heading']}")
            st.write(f"**Page updated:** {result.get('page_updated') or 'Not stated'}")
            st.markdown(f"[Open the Citizens Information page]({result['source_url']})")
        if result.get("candidates"):
            st.write("**Sections considered**")
            for item in result["candidates"]:
                st.write(f"- {item['title']} · {item['heading']}")
    else:
        st.write("Ask a question to see the quote, the source page, and the sections that were considered.")

st.subheader("Evaluation")
st.write(
    "Validation chose the method. The held-out test set and the later challenge set "
    "were scored after that choice. These question sets are small and hand-written from the same pages."
)
metric_cols = st.columns(4)
metric_cols[0].metric("Held-out test", percent(report["test"]["accuracy"]), f"{report['test']['questions']} questions")
metric_cols[1].metric("Challenge set", percent(report["challenge"]["accuracy"]), f"{report['challenge']['questions']} questions")
metric_cols[2].metric("False answers on test", str(report["test"]["false_answers"]))
metric_cols[3].metric("Citations on test", f"{report['test']['citation_correct']}/{report['test']['answerable']}")

st.write(
    f"Selected method: **{report['config']['method']}**, refusal threshold **{report['config']['threshold']}**."
)
comparison_rows = []
for name, row in report["comparisons"].items():
    comparison_rows.append(
        {
            "Method": name,
            "Test accuracy": percent(row["accuracy"]),
            "Answerable correct": f"{row['answerable_correct']}/{row['answerable']}",
            "Unsupported questions refused": f"{row['unanswerable_correct']}/{row['unanswerable']}",
            "False answers": row["false_answers"],
            "Threshold": row["threshold"],
        }
    )
st.dataframe(comparison_rows, hide_index=True, width="stretch")

st.subheader("Saved pages")
st.write(f"Citizens Information employment pages saved on {pages[0].get('fetched_at')}.")
st.dataframe(
    [
        {
            "Page": page["title"],
            "Page updated": page.get("page_updated") or "Not stated",
            "Sections": len(page["sections"]),
            "URL": page["url"],
        }
        for page in pages
    ],
    hide_index=True,
    width="stretch",
)
