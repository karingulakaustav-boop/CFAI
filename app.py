from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from urllib.parse import parse_qs


ROOT = Path(__file__).resolve().parent

PRIORS = {
    "Flu": 0.05,
    "Pneumonia": 0.01,
    "CardiacRisk": 0.03,
}

LIKELIHOODS = {
    "fever": {"Flu": 0.85, "Pneumonia": 0.92, "CardiacRisk": 0.08},
    "cough": {"Flu": 0.75, "Pneumonia": 0.68, "CardiacRisk": 0.12},
    "chestPain": {"Flu": 0.08, "Pneumonia": 0.38, "CardiacRisk": 0.72},
    "fatigue": {"Flu": 0.48, "Pneumonia": 0.52, "CardiacRisk": 0.46},
    "highTemp": {"Flu": 0.82, "Pneumonia": 0.9, "CardiacRisk": 0.06},
    "lowOxygen": {"Flu": 0.22, "Pneumonia": 0.74, "CardiacRisk": 0.4},
}

ODDS_MULTIPLIERS = {
    "fever": {"Flu": 4.314, "Pneumonia": 8.84, "CardiacRisk": 0.9},
    "cough": {"Flu": 7.918, "Pneumonia": 1.84, "CardiacRisk": 0.7},
    "chestPain": {"Flu": 0.72, "Pneumonia": 2.4, "CardiacRisk": 9.2},
    "fatigue": {"Flu": 1.55, "Pneumonia": 1.62, "CardiacRisk": 1.45},
    "highTemp": {"Flu": 3.2, "Pneumonia": 3.8, "CardiacRisk": 0.82},
    "lowOxygen": {"Flu": 1.3, "Pneumonia": 4.9, "CardiacRisk": 2.6},
}

FEATURE_LABELS = {
    "fever": "fever",
    "cough": "persistent cough",
    "chestPain": "chest pain",
    "fatigue": "fatigue",
    "highTemp": "elevated temperature",
    "lowOxygen": "low oxygen saturation",
}


def clamp01(value):
    return max(0, min(1, value))


def posterior_for(disease, evidence):
    prior = PRIORS[disease]
    posterior_odds = prior / (1 - prior)
    for key in evidence:
        posterior_odds *= ODDS_MULTIPLIERS.get(key, {}).get(disease, 1)
    return clamp01(posterior_odds / (1 + posterior_odds))


def route_case(evidence):
    if "chestPain" in evidence and "cough" not in evidence:
        return "Cardio Sub-BN"
    return "Respiratory Sub-BN"


def parse_evidence(payload):
    evidence = set(payload.get("evidence", []))
    ehr_note = payload.get("ehrNote", "").lower()
    temperature = float(payload.get("temperature", 98.6) or 98.6)
    oxygen = float(payload.get("oxygen", 98) or 98)

    if "fever" in ehr_note or "temperature" in ehr_note:
        evidence.add("fever")
    if "cough" in ehr_note:
        evidence.add("cough")
    if "chest" in ehr_note or "pain" in ehr_note:
        evidence.add("chestPain")
    if "fatigue" in ehr_note or "weak" in ehr_note:
        evidence.add("fatigue")
    if temperature >= 100.4:
        evidence.add("highTemp")
    if oxygen <= 93:
        evidence.add("lowOxygen")

    return list(evidence)


def run_inference(payload):
    evidence = parse_evidence(payload)
    diseases = ["CardiacRisk", "Pneumonia", "Flu"] if route_case(evidence) == "Cardio Sub-BN" else ["Flu", "Pneumonia", "CardiacRisk"]
    results = sorted(
        [{"disease": disease, "value": posterior_for(disease, evidence)} for disease in diseases],
        key=lambda item: item["value"],
        reverse=True,
    )

    if evidence:
        strongest = results[0]["disease"]
        explanation = [
            {
                "label": FEATURE_LABELS[key],
                "weight": LIKELIHOODS.get(key, {}).get(strongest, 0.5),
                "disease": strongest,
            }
            for key in evidence
            if key in FEATURE_LABELS
        ]
        explanation.sort(key=lambda item: item["weight"], reverse=True)
    else:
        explanation = []

    return {
        "evidence": evidence,
        "route": route_case(evidence),
        "results": results,
        "explanation": explanation[:4],
    }


class AppHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        clean_path = path.split("?", 1)[0].split("#", 1)[0]
        if clean_path in ("", "/"):
            clean_path = "/index.html"
        return str(ROOT / clean_path.lstrip("/"))

    def do_POST(self):
        if self.path != "/api/infer":
            self.send_error(404)
            return

        length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(length).decode("utf-8")
        content_type = self.headers.get("Content-Type", "")

        if "application/json" in content_type:
            payload = json.loads(raw_body or "{}")
        else:
            parsed = parse_qs(raw_body)
            payload = {key: value[-1] for key, value in parsed.items()}

        response = json.dumps(run_inference(payload)).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4173
    server = ThreadingHTTPServer(("127.0.0.1", port), AppHandler)
    print(f"Python Bayesian diagnosis app running at http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
