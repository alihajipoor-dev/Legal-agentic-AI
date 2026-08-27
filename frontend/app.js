const form = document.getElementById("query-form");
const questionInput = document.getElementById("question");
const topKInput = document.getElementById("top-k");
const submitButton = document.getElementById("submit-button");
const state = document.getElementById("state");
const answerCard = document.getElementById("answer-card");
const statusBadge = document.getElementById("status-badge");
const contextCount = document.getElementById("context-count");
const answerList = document.getElementById("answer-list");
const sources = document.getElementById("sources");

const statusLabels = {
  answered: "پاسخ آماده است",
  insufficient_evidence: "شواهد کافی نیست",
  retrieval_failed: "بازیابی ناموفق بود",
};

function clearAnswer() {
  answerList.replaceChildren();
  sources.replaceChildren();
  answerCard.classList.add("hidden");
}

function renderResult(result) {
  answerCard.classList.remove("hidden");
  statusBadge.textContent = statusLabels[result.status] || result.status;
  statusBadge.className = "badge";
  if (result.status === "insufficient_evidence") {
    statusBadge.classList.add("warning");
  }
  if (result.status === "retrieval_failed") {
    statusBadge.classList.add("danger");
  }

  contextCount.textContent = `زمینه‌های بازیابی‌شده: ${result.num_contexts}`;
  answerList.replaceChildren();
  for (const claim of result.answer || []) {
    const item = document.createElement("p");
    item.className = "answer-item";
    item.textContent = claim.text;
    answerList.appendChild(item);
  }

  sources.textContent = result.sources?.length
    ? `منابع: ${result.sources.join("، ")}`
    : "منبع قابل استفاده‌ای پیدا نشد.";
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearAnswer();
  state.textContent = "در حال بازیابی و تولید پاسخ...";
  submitButton.disabled = true;

  try {
    const response = await fetch("/api/query", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        question: questionInput.value.trim(),
        top_k: Number(topKInput.value),
      }),
    });
    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.detail || "خطا در دریافت پاسخ");
    }
    state.textContent = "";
    renderResult(result);
  } catch (error) {
    state.textContent = error.message || "خطای غیرمنتظره رخ داد.";
  } finally {
    submitButton.disabled = false;
  }
});
