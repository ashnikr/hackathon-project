import re
from config import generate_response

_SYNTH_PROMPT = """You are a research synthesis expert.

Using ONLY the collected information provided below, write a structured research report.
Do NOT introduce facts, statistics, or claims absent from the sources.

Research query: {query}

Collected information:
{info}

Write your report in EXACTLY this structure:

## Key Findings
- Bullet points of the most important facts from the sources

## Detailed Answer
Thorough, well-organized answer based strictly on the collected information.

## Contradictions or Uncertainties
Note any conflicting data, missing evidence, or uncertain claims. If none, write exactly: None identified.

## Final Summary
Concise 2–3 sentence summary of the overall answer.

## Confidence Assessment
Source Agreement: <High / Medium / Low>
Self-Rating: <0–100>

Report:"""


def _count_sources(text: str) -> int:
    return len(re.findall(r"^Title:", text, re.MULTILINE))


def _extract_self_rating(report: str) -> int | None:
    m = re.search(r"Self-Rating:\s*(\d{1,3})", report)
    return min(int(m.group(1)), 100) if m else None


def _extract_agreement(report: str) -> tuple[int, str]:
    m = re.search(r"Source Agreement:\s*(High|Medium|Low)", report, re.IGNORECASE)
    if m:
        label = m.group(1).capitalize()
        score = {"High": 30, "Medium": 18, "Low": 8}.get(label, 15)
        return score, label
    return 15, "Medium"


def _has_real_contradictions(report: str) -> bool:
    m = re.search(r"## Contradictions or Uncertainties\n([\s\S]+?)(?=\n##|\Z)", report)
    if not m:
        return False
    content = m.group(1).strip().lower()
    return "none identified" not in content and len(content) > 20


def _compute_confidence(
    source_count: int,
    eval_result: dict | None,
    report: str,
    retry_count: int,
) -> tuple[int, str, str]:
    lines = []

    # Component 1: Source quantity (0–30)
    if source_count >= 15:
        src = 30
    elif source_count >= 10:
        src = 25
    elif source_count >= 5:
        src = 18
    elif source_count >= 3:
        src = 12
    else:
        src = max(0, source_count * 3)
    lines.append(f"- Source quantity ({source_count} sources): **{src} / 30**")

    # Component 2: Plan coverage completeness (0–25)
    weak_list = eval_result.get("weak_subquestions", []) if eval_result else []
    weak = len(weak_list)
    if weak == 0:
        cov = 25
    elif weak == 1:
        cov = 18
    elif weak == 2:
        cov = 10
    else:
        cov = 3
    weak_note = f"sub-questions {', '.join(weak_list)} weakly covered" if weak_list else "all sub-questions covered"
    lines.append(f"- Plan coverage completeness ({weak_note}): **{cov} / 25**")

    # Component 3: Source agreement consistency (0–30)
    agree, agree_label = _extract_agreement(report)
    lines.append(f"- Source agreement consistency ({agree_label}): **{agree} / 30**")

    # Component 4: LLM self-rating blend (0–15 = 15% of LLM's 0–100 rating)
    llm_raw = _extract_self_rating(report) or 70
    llm_blend = int(llm_raw * 0.15)
    lines.append(f"- LLM self-rating blend ({llm_raw}% self-assessed): **{llm_blend} / 15**")

    subtotal = src + cov + agree + llm_blend
    lines.append(f"\n**Subtotal: {subtotal} / 100**")

    # Penalties
    contra_pen = -15 if _has_real_contradictions(report) else 0
    retry_pen = min(10, retry_count * 5) * -1

    if contra_pen:
        lines.append(f"- Contradictions detected penalty: **{contra_pen}**")
    if retry_pen:
        lines.append(f"- Retry penalty ({retry_count} retries × −5): **{retry_pen}**")

    final = max(0, min(100, subtotal + contra_pen + retry_pen))
    label = "High" if final >= 80 else ("Medium" if final >= 60 else "Low")
    lines.append(f"\n**Final Score: {final}% — {label}**")

    return final, label, "\n".join(lines)


def synthesize_answer(
    user_query: str,
    collected_info: str,
    retry_count: int = 0,
    eval_result: dict | None = None,
) -> str:
    prompt = _SYNTH_PROMPT.format(query=user_query, info=collected_info)
    report = generate_response(prompt, temperature=0.4)

    # Remove the LLM's Confidence Assessment block (we replace it analytically)
    report = re.sub(r"\n## Confidence Assessment[\s\S]*$", "", report).rstrip()

    source_count = _count_sources(collected_info)
    final_score, label, explanation = _compute_confidence(
        source_count, eval_result, report, retry_count
    )

    report += (
        f"\n\n## Confidence Score\n**{final_score}% — {label}**\n\n"
        f"## Confidence Explanation\n{explanation}"
    )

    return report
