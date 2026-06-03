const form = document.querySelector("#diagnosisForm");
const resetBtn = document.querySelector("#resetBtn");
const bars = document.querySelector("#diagnosisBars");
const xaiLog = document.querySelector("#xaiLog");
const confidenceLabel = document.querySelector("#confidenceLabel");
const routeLabel = document.querySelector("#routeLabel");
const heroExplanation = document.querySelector("#heroExplanation");
const ehrNote = document.querySelector("#ehrNote");
const temperature = document.querySelector("#temperature");
const oxygen = document.querySelector("#oxygen");
const temperatureOut = document.querySelector("#temperatureOut");
const oxygenOut = document.querySelector("#oxygenOut");

function pct(value) {
  return `${(value * 100).toFixed(1)}%`;
}

function clamp01(value) {
  return Math.max(0, Math.min(1, value));
}

function getPayload() {
  const data = new FormData(form);
  const evidence = new Set();

  ["fever", "cough", "chestPain", "fatigue"].forEach((key) => {
    if (data.get(key)) evidence.add(key);
  });

  return {
    evidence: [...evidence],
    ehrNote: ehrNote.value,
    temperature: Number(temperature.value),
    oxygen: Number(oxygen.value),
  };
}

function renderResults(data) {
  const { results, evidence, route, explanation } = data;
  bars.innerHTML = "";
  results.forEach(({ disease, value }) => {
    const row = document.createElement("div");
    row.className = "diagnosis-row";
    row.innerHTML = `
      <span>${disease}</span>
      <strong>${pct(value)}</strong>
      <meter min="0" max="1" value="${value}"></meter>
    `;
    bars.append(row);
  });

  const strongest = results[0];
  routeLabel.textContent = route;
  confidenceLabel.textContent = evidence.length ? route : "Baseline";

  document.querySelector("#heroFlu").textContent = pct(results.find((item) => item.disease === "Flu").value);
  document.querySelector("#heroPneumonia").textContent = pct(results.find((item) => item.disease === "Pneumonia").value);
  document.querySelector("#heroFluMeter").value = results.find((item) => item.disease === "Flu").value;
  document.querySelector("#heroPneumoniaMeter").value = results.find((item) => item.disease === "Pneumonia").value;

  if (!evidence.length) {
    heroExplanation.textContent = "Baseline priors are active until evidence is selected.";
    xaiLog.innerHTML = "<li>No observed evidence yet. The engine is showing prior probabilities.</li>";
    return;
  }

  heroExplanation.textContent = `${strongest.disease} is currently highest after ${evidence.length} evidence node(s).`;
  xaiLog.innerHTML = explanation
    .map((item) => `<li>${item.label} contributes ${pct(item.weight)} likelihood weight toward ${strongest.disease}.</li>`)
    .join("");
}

async function runInference(event) {
  if (event) event.preventDefault();
  const response = await fetch("/api/infer", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(getPayload()),
  });
  renderResults(await response.json());
}

function updateLabs() {
  temperatureOut.value = `${Number(temperature.value).toFixed(1)}°F`;
  oxygenOut.value = `${oxygen.value}%`;
}

function updateBayes() {
  const prior = Number(document.querySelector("#prior").value);
  const likelihood = Number(document.querySelector("#likelihood").value);
  const evidence = Number(document.querySelector("#evidence").value);
  const posterior = clamp01((likelihood * prior) / evidence);
  document.querySelector("#bayesResult").textContent = pct(posterior);
}

form.addEventListener("submit", runInference);
form.addEventListener("input", () => {
  updateLabs();
  runInference();
});

resetBtn.addEventListener("click", () => {
  form.reset();
  updateLabs();
  runInference();
});

["prior", "likelihood", "evidence"].forEach((id) => {
  document.querySelector(`#${id}`).addEventListener("input", updateBayes);
});

updateLabs();
updateBayes();
runInference();
