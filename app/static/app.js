const examples = [
  "How many weeks of annual leave are most employees entitled to?",
  "Is parental leave paid?",
  "What is the minimum wage for a 17 year old?",
  "How many days of paid sick leave do employees get in the United Kingdom?",
  "What is the USC rate on a salary of 45000 euro?",
];

const form = document.getElementById("ask-form");
const questionBox = document.getElementById("question");
const askButton = document.getElementById("ask-button");

function percent(value) {
  return `${Math.round(value * 1000) / 10}%`;
}

function renderExamples() {
  const holder = document.getElementById("examples");
  holder.innerHTML = "";
  examples.forEach((text) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = text;
    button.addEventListener("click", () => {
      questionBox.value = text;
      form.requestSubmit();
    });
    holder.appendChild(button);
  });
}

function renderAnswer(result) {
  document.getElementById("answer-empty").hidden = true;
  const body = document.getElementById("answer-body");
  body.hidden = false;
  const status = document.getElementById("answer-status");
  status.textContent = result.status;
  status.className = `status ${result.status}`;
  document.getElementById("answer-quote").textContent = result.answer;
  const reason = document.getElementById("answer-reason");
  reason.textContent = result.reason || result.note || "";

  const meta = document.getElementById("answer-meta");
  meta.innerHTML = "";
  const rows = [];
  if (result.source_title) {
    rows.push(["Source", `${result.source_title} · ${result.source_heading}`]);
  }
  if (result.page_updated) {
    rows.push(["Page updated", result.page_updated]);
  }
  if (result.source_url) {
    rows.push(["Original page", result.source_url]);
  }
  rows.forEach(([label, value]) => {
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = label;
    if (label === "Original page") {
      const link = document.createElement("a");
      link.href = value;
      link.target = "_blank";
      link.rel = "noreferrer";
      link.textContent = value;
      dd.appendChild(link);
    } else {
      dd.textContent = value;
    }
    meta.appendChild(dt);
    meta.appendChild(dd);
  });

  const list = document.getElementById("candidate-list");
  list.innerHTML = "";
  (result.candidates || []).forEach((item) => {
    const li = document.createElement("li");
    li.textContent = `${item.title} · ${item.heading}`;
    list.appendChild(li);
  });
}

async function askQuestion(question) {
  askButton.disabled = true;
  askButton.textContent = "Checking the saved pages…";
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    if (!response.ok) {
      throw new Error("The question could not be checked.");
    }
    renderAnswer(await response.json());
  } catch (error) {
    document.getElementById("answer-empty").hidden = false;
    document.getElementById("answer-empty").textContent = error.message;
  } finally {
    askButton.disabled = false;
    askButton.textContent = "Get a cited answer";
  }
}

async function loadEvaluation() {
  const response = await fetch("/api/evaluation");
  const report = await response.json();
  const method = report.config.method;
  document.getElementById("method-name").textContent = method;
  document.getElementById("decision-note").textContent =
    `Embedding retrieval with refusal threshold ${report.config.threshold}. Chosen on ${report.validation_choice.questions} validation questions.`;

  const kpis = document.getElementById("kpis");
  const cards = [
    ["Held-out test", percent(report.test.accuracy), `${report.test.questions} questions`],
    ["Challenge set", percent(report.challenge.accuracy), `${report.challenge.questions} harder questions`],
    ["False answers on test", String(report.test.false_answers), "Unsupported questions that were answered"],
    ["Citations on test", `${report.test.citation_correct}/${report.test.answerable}`, "Answerable questions cited to the right page"],
  ];
  kpis.innerHTML = cards.map(([label, value, note]) => (
    `<article><p>${label}</p><p class="value">${value}</p><p>${note}</p></article>`
  )).join("");

  const body = document.getElementById("comparison-body");
  body.innerHTML = "";
  Object.entries(report.comparisons).forEach(([name, row]) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${name}</td>
      <td>${percent(row.accuracy)}</td>
      <td>${row.answerable_correct}/${row.answerable}</td>
      <td>${row.unanswerable_correct}/${row.unanswerable}</td>
      <td>${row.false_answers}</td>
      <td>${row.threshold}</td>
    `;
    body.appendChild(tr);
  });
}

async function loadCorpus() {
  const response = await fetch("/api/corpus");
  const corpus = await response.json();
  document.getElementById("corpus-note").textContent =
    `Citizens Information employment pages saved on ${corpus.fetched_at}.`;
  const body = document.getElementById("corpus-body");
  body.innerHTML = "";
  corpus.pages.forEach((page) => {
    const tr = document.createElement("tr");
    const link = document.createElement("a");
    link.href = page.url;
    link.target = "_blank";
    link.rel = "noreferrer";
    link.textContent = page.title;
    const title = document.createElement("td");
    title.appendChild(link);
    const updated = document.createElement("td");
    updated.textContent = page.page_updated || "Not stated";
    const sections = document.createElement("td");
    sections.textContent = String(page.sections);
    tr.appendChild(title);
    tr.appendChild(updated);
    tr.appendChild(sections);
    body.appendChild(tr);
  });
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const question = questionBox.value.trim();
  if (question) {
    askQuestion(question);
  }
});

renderExamples();
loadEvaluation();
loadCorpus();
