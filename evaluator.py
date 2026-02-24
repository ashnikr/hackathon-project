from config import generate_response

_EVAL_PROMPT = """You are a strict research quality evaluator.

Research query: {query}

Research plan (every sub-question below must be addressed):
{plan}

Collected information:
{info}

Carefully check whether each numbered sub-question in the plan is concretely and specifically answered by the collected information.

Respond in EXACTLY this format — no extra text before or after:

VERDICT: SUFFICIENT
MISSING: None
WEAK: None

or

VERDICT: INSUFFICIENT
MISSING: <specific description of what information is missing>
WEAK: <comma-separated sub-question numbers with missing or vague coverage, e.g. "2, 4">

Rules:
- SUFFICIENT only if every sub-question has specific, concrete, fact-based coverage
- Vague, surface-level, or absent answers count as WEAK
- If 2 or more sub-questions are WEAK → verdict must be INSUFFICIENT
- Be strict — this is for a research-grade output"""


def evaluate_information(user_query: str, plan_text: str, collected_info: str) -> dict:
    prompt = _EVAL_PROMPT.format(query=user_query, plan=plan_text, info=collected_info)
    raw = generate_response(prompt, temperature=0.1).strip()

    result = {
        "verdict": "INSUFFICIENT",
        "missing_aspects": "",
        "weak_subquestions": [],
    }

    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("VERDICT:"):
            text = line.split(":", 1)[1].strip()
            result["verdict"] = (
                "SUFFICIENT"
                if "SUFFICIENT" in text and "INSUFFICIENT" not in text
                else "INSUFFICIENT"
            )
        elif line.startswith("MISSING:"):
            val = line.split(":", 1)[1].strip()
            result["missing_aspects"] = "" if val.lower() == "none" else val
        elif line.startswith("WEAK:"):
            val = line.split(":", 1)[1].strip()
            if val.lower() != "none" and val:
                result["weak_subquestions"] = [w.strip() for w in val.split(",") if w.strip()]

    return result
