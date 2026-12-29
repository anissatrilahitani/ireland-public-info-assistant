"""Public demo for the Ireland Public Information Assistant."""

from __future__ import annotations

import html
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

PAGE_CSS = """
<style>
  :root {
    --ink: #1b2832;
    --muted: #5d6d78;
    --line: #d5e0e4;
    --paper: #f3f6f4;
    --card: #ffffff;
    --navy: #0e3b3a;
    --teal: #0f6e6b;
    --amber: #9a5b12;
    --hold: #8d2f2f;
  }

  html, body, [data-testid="stAppViewContainer"], .stApp {
    background: var(--paper);
    color: var(--ink);
    font-family: "Segoe UI", sans-serif;
  }

  [data-testid="stHeader"],
  [data-testid="stToolbar"],
  [data-testid="stDecoration"],
  [data-testid="stStatusWidget"],
  #MainMenu,
  footer {
    display: none !important;
  }

  [data-testid="stAppViewContainer"] > .main,
  [data-testid="stMain"],
  [data-testid="stMainBlockContainer"],
  .block-container {
    max-width: 100% !important;
    width: 100% !important;
    padding-left: 0 !important;
    padding-right: 0 !important;
    padding-top: 0 !important;
  }

  [data-testid="stMainBlockContainer"],
  .block-container {
    padding-bottom: 48px !important;
  }

  .hero {
    display: grid;
    grid-template-columns: 1.6fr 0.8fr;
    gap: 24px;
    padding: 32px 40px;
    background: var(--navy);
    color: white;
    margin: 0 0 22px;
  }

  .eyebrow, .label {
    margin: 0 0 8px;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    font-size: 12px;
  }

  .eyebrow { color: #c5ddd8; }
  .hero h1 { margin: 0 0 8px; font-size: 32px; font-weight: 650; color: white; }
  .hero .lede, .hero .decision-note { color: #d7e6e3; margin: 0; }
  .decision {
    background: rgba(255, 255, 255, 0.08);
    padding: 18px;
  }
  .threshold {
    margin: 6px 0;
    font-size: 28px;
    font-weight: 650;
    color: white;
  }

  .notice, .panel, .kpi {
    background: var(--card);
    border: 1px solid var(--line);
  }

  .notice {
    padding: 14px 16px;
    margin: 0 40px 22px;
    border-left: 4px solid var(--amber);
  }

  .section {
    padding: 0 40px;
    margin-bottom: 28px;
  }

  .section h2, .panel h2 {
    margin: 0 0 8px;
    font-size: 22px;
    font-weight: 650;
  }

  .section-note, .reason, .kpi p { color: var(--muted); }
  .section-note { margin: 0 0 14px; }

  .panel { padding: 20px; min-height: 100%; }

  div[data-testid="stHorizontalBlock"] {
    padding: 0 40px;
    gap: 18px;
    margin-bottom: 28px;
  }

  div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:first-child {
    background: var(--card);
    border: 1px solid var(--line);
    padding: 20px 20px 8px;
  }

  div[data-testid="stTextArea"] textarea {
    border: 1px solid var(--line);
    border-radius: 0;
    background: white;
    color: var(--ink);
    font-family: "Segoe UI", sans-serif;
  }

  div[data-testid="stButton"] button {
    border-radius: 0;
    font-family: "Segoe UI", sans-serif;
  }

  div[data-testid="stButton"] button[kind="primary"] {
    background: var(--teal);
    color: white;
    border: 0;
  }

  div[data-testid="stButton"] button[kind="secondary"] {
    background: #e7f1ef;
    color: var(--navy);
    border: 0;
    white-space: normal !important;
    text-align: left;
    height: auto !important;
    min-height: 0;
    padding: 8px 10px;
    overflow: visible !important;
  }

  div[data-testid="stButton"] button[kind="secondary"] .stMarkdownEllipsis,
  div[data-testid="stButton"] button[kind="secondary"] .stMarkdownEllipsis p {
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: unset !important;
    height: auto !important;
  }

  .status {
    display: inline-block;
    margin: 0 0 12px;
    padding: 4px 8px;
    font-size: 13px;
    font-weight: 650;
    text-transform: uppercase;
  }
  .status.answered { background: #e5f4ef; color: var(--teal); }
  .status.refused { background: #f8e8e6; color: var(--hold); }

  blockquote {
    margin: 0 0 12px;
    padding: 0 0 0 14px;
    border-left: 3px solid var(--teal);
  }

  .meta {
    display: grid;
    grid-template-columns: 140px 1fr;
    gap: 6px 12px;
    margin: 0 0 12px;
  }
  .meta dt { color: var(--muted); }
  .meta dd { margin: 0; overflow-wrap: anywhere; }
  .candidates { padding-left: 18px; margin: 0; }

  .kpis {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
    margin: 16px 0;
  }
  .kpi { padding: 14px; }
  .kpi p { margin: 0; }
  .kpi .value { font-size: 26px; font-weight: 650; color: var(--ink); }

  .table-wrap { overflow-x: auto; background: white; border: 1px solid var(--line); }
  table { width: 100%; border-collapse: collapse; }
  th, td { padding: 10px 12px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
  th { background: #eef4f2; font-size: 13px; }
  a { color: var(--teal); overflow-wrap: anywhere; }

  @media (max-width: 860px) {
    .hero, .kpis, .meta { grid-template-columns: 1fr; }
    .hero, .section, .notice, div[data-testid="stHorizontalBlock"] {
      padding-left: 18px;
      padding-right: 18px;
    }
    .notice { margin-left: 18px; margin-right: 18px; }
    .hero h1 { font-size: 26px; }
  }
</style>
"""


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
    return f"{round(value * 1000) / 10:g}%"


def escape(value: object) -> str:
    return html.escape("" if value is None else str(value))


def ask_current_question() -> None:
    question = st.session_state.get("question", "").strip()
    if question:
        st.session_state.result = assistant.ask(question)


def use_example(text: str) -> None:
    st.session_state.question = text
    st.session_state.result = assistant.ask(text)


def render_answer(result: dict | None) -> None:
    if not result:
        st.markdown(
            '<div class="panel"><h2>Answer</h2>'
            '<p class="section-note">Ask a question to see the quote, the source page, '
            "and the sections that were considered.</p></div>",
            unsafe_allow_html=True,
        )
        return

    status = escape(result.get("status", ""))
    parts = [
        '<div class="panel"><h2>Answer</h2>',
        f'<p class="status {status}">{status}</p>',
        f"<blockquote>{escape(result.get('answer'))}</blockquote>",
    ]
    reason = result.get("reason") or result.get("note") or ""
    if reason:
        parts.append(f'<p class="reason">{escape(reason)}</p>')

    rows = []
    if result.get("source_title"):
        rows.append(
            ("Source", f"{result['source_title']} · {result.get('source_heading') or ''}")
        )
    if result.get("page_updated"):
        rows.append(("Page updated", result["page_updated"]))
    source_url = result.get("source_url") or ""
    if source_url.startswith("https://www.citizensinformation.ie/"):
        rows.append(("Original page", source_url))

    if rows:
        parts.append('<dl class="meta">')
        for label, value in rows:
            if label == "Original page":
                parts.append(
                    f"<dt>{escape(label)}</dt><dd><a href=\"{escape(value)}\" "
                    'target="_blank" rel="noreferrer">Open the Citizens Information page</a></dd>'
                )
            else:
                parts.append(f"<dt>{escape(label)}</dt><dd>{escape(value)}</dd>")
        parts.append("</dl>")

    candidates = result.get("candidates") or []
    if candidates:
        parts.append("<h3>Sections considered</h3><ul class=\"candidates\">")
        for item in candidates:
            parts.append(
                f"<li>{escape(item.get('title'))} · {escape(item.get('heading'))}</li>"
            )
        parts.append("</ul>")
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


st.set_page_config(page_title="Ireland Public Information Assistant", layout="wide")
load_assistant()
report = load_evaluation()
pages = load_corpus()

if "question" not in st.session_state:
    st.session_state.question = ""
if "result" not in st.session_state:
    st.session_state.result = None

st.markdown(PAGE_CSS, unsafe_allow_html=True)
st.markdown(
    f"""
    <header class="hero">
      <div>
        <p class="eyebrow">Grounded retrieval portfolio · Anissa Tri Lahitani</p>
        <h1>Ireland Public Information Assistant</h1>
        <p class="lede">Can a staff member get a cited answer on Irish employment leave and pay, and will the tool refuse when the saved pages do not support the question?</p>
      </div>
      <div class="decision">
        <p class="label">Selected method</p>
        <p class="threshold">{escape(report["config"]["method"])}</p>
        <p class="decision-note">Embedding retrieval with refusal threshold {escape(report["config"]["threshold"])}. Chosen on {escape(report["validation_choice"]["questions"])} validation questions.</p>
      </div>
    </header>
    <section class="notice">
      This tool quotes saved Citizens Information pages. It is not legal advice, and it does not replace the Workplace Relations Commission or a qualified adviser.
    </section>
    """,
    unsafe_allow_html=True,
)

left, right = st.columns(2)
with left:
    st.markdown(
        "<h2>Ask a question</h2>"
        '<p class="section-note">The answer is a quote from one saved page. If the pages do not support the question, the tool refuses.</p>',
        unsafe_allow_html=True,
    )
    st.text_area(
        "Question",
        key="question",
        height=120,
        placeholder="For example: How many weeks of annual leave are most employees entitled to?",
        label_visibility="visible",
    )
    st.button("Get a cited answer", type="primary", on_click=ask_current_question)
    for example in EXAMPLES:
        st.button(example, key=f"example-{example}", on_click=use_example, args=(example,))

with right:
    render_answer(st.session_state.result)

kpi_cards = [
    ("Held-out test", percent(report["test"]["accuracy"]), f"{report['test']['questions']} questions"),
    ("Challenge set", percent(report["challenge"]["accuracy"]), f"{report['challenge']['questions']} harder questions"),
    ("False answers on test", str(report["test"]["false_answers"]), "Unsupported questions that were answered"),
    (
        "Citations on test",
        f"{report['test']['citation_correct']}/{report['test']['answerable']}",
        "Answerable questions cited to the right page",
    ),
]
comparison_rows = []
for name, row in report["comparisons"].items():
    comparison_rows.append(
        "<tr>"
        f"<td>{escape(name)}</td>"
        f"<td>{percent(row['accuracy'])}</td>"
        f"<td>{row['answerable_correct']}/{row['answerable']}</td>"
        f"<td>{row['unanswerable_correct']}/{row['unanswerable']}</td>"
        f"<td>{row['false_answers']}</td>"
        f"<td>{escape(row['threshold'])}</td>"
        "</tr>"
    )

page_rows = []
for page in pages:
    page_rows.append(
        "<tr>"
        f'<td><a href="{escape(page["url"])}" target="_blank" rel="noreferrer">{escape(page["title"])}</a></td>'
        f"<td>{escape(page.get('page_updated') or 'Not stated')}</td>"
        f"<td>{len(page['sections'])}</td>"
        "</tr>"
    )

st.markdown(
    f"""
    <section class="section">
      <h2>Evaluation</h2>
      <p class="section-note">Validation chose the method. The held-out test set and the later challenge set were scored after that choice. These question sets are small and hand-written from the same pages.</p>
      <div class="kpis">
        {''.join(f'<article class="kpi"><p>{escape(label)}</p><p class="value">{escape(value)}</p><p>{escape(note)}</p></article>' for label, value, note in kpi_cards)}
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Method</th>
              <th>Test accuracy</th>
              <th>Answerable correct</th>
              <th>Unsupported questions refused</th>
              <th>False answers</th>
              <th>Threshold</th>
            </tr>
          </thead>
          <tbody>
            {''.join(comparison_rows)}
          </tbody>
        </table>
      </div>
    </section>
    <section class="section">
      <h2>Saved pages</h2>
      <p class="section-note">Citizens Information employment pages saved on {escape(pages[0].get("fetched_at"))}.</p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Page</th>
              <th>Page updated</th>
              <th>Sections</th>
            </tr>
          </thead>
          <tbody>
            {''.join(page_rows)}
          </tbody>
        </table>
      </div>
    </section>
    """,
    unsafe_allow_html=True,
)
