import re
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from planner import create_research_plan
from search_tool import tavily_search
from evaluator import evaluate_information
from synthesizer import synthesize_answer
from database import save_session

app = FastAPI(title="Autonomous Research Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_RETRIES = 2
_MAX_CONTENT_CHARS = 400
_SEP = "═" * 52


class ResearchRequest(BaseModel):
    query: str


# ── Helpers ────────────────────────────────────────────────────────────────

def _extract_sub_questions(plan_text: str) -> list[str]:
    questions = []
    for line in plan_text.strip().splitlines():
        line = line.strip()
        if line and line[0].isdigit():
            parts = line.split(".", 1)
            if len(parts) == 2:
                questions.append(parts[1].strip())
    return questions


def _format_results(results: list[dict]) -> str:
    blocks = []
    for r in results:
        content = r["content"][:_MAX_CONTENT_CHARS].rsplit(" ", 1)[0] + "..."
        blocks.append(f"Title: {r['title']}\nURL: {r['url']}\nContent: {content}")
    return "\n\n".join(blocks)


def _count_sources(text: str) -> int:
    return len(re.findall(r"^Title:", text, re.MULTILINE))


def _extract_sources(collected_info: str) -> list[dict]:
    sources = []
    seen: set[str] = set()
    for block in collected_info.split("Title:")[1:]:
        lines = block.strip().splitlines()
        title = lines[0].strip() if lines else ""
        url = ""
        for line in lines:
            if line.startswith("URL:"):
                url = line.replace("URL:", "").strip()
                break
        if url and url not in seen:
            seen.add(url)
            sources.append({"title": title, "url": url})
    return sources


def _extract_confidence_str(report: str) -> str:
    m = re.search(r"\*\*(\d{1,3}%)\s*[—–-]", report)
    if m:
        return m.group(1)
    m = re.search(r"(\d{1,3})%", report)
    return m.group(1) + "%" if m else "N/A"


def _preliminary_confidence(source_count: int, eval_result: dict) -> int:
    src = min(30, source_count * 3)
    weak = len(eval_result.get("weak_subquestions", []))
    cov = max(0, 25 - weak * 8)
    verdict_bonus = 30 if eval_result.get("verdict") == "SUFFICIENT" else 10
    return min(100, src + cov + verdict_bonus)


def _should_retry(
    eval_result: dict, source_count: int, prelim_conf: int
) -> tuple[bool, list[str]]:
    reasons = []

    if eval_result["verdict"] == "INSUFFICIENT":
        msg = "evaluator verdict INSUFFICIENT"
        if eval_result.get("missing_aspects"):
            msg += f" — missing: {eval_result['missing_aspects']}"
        reasons.append(msg)

    if source_count < 3:
        reasons.append(
            f"insufficient sources ({source_count} collected, minimum 3 required)"
        )

    weak = eval_result.get("weak_subquestions", [])
    if len(weak) >= 2:
        reasons.append(f"weak coverage of sub-questions: {', '.join(weak)}")

    if prelim_conf < 75 and not reasons:
        reasons.append(f"preliminary confidence too low ({prelim_conf}%)")

    return bool(reasons), reasons


def _retry_target(eval_result: dict) -> str:
    if eval_result.get("missing_aspects"):
        return eval_result["missing_aspects"]
    if eval_result.get("weak_subquestions"):
        return f"detailed analysis for sub-questions: {', '.join(eval_result['weak_subquestions'])}"
    return "additional supporting evidence and sources"


def _run_search_round(
    queries: list[str], log: list[str], prefix: str
) -> tuple[str, int]:
    chunks = []
    total = 0
    for i, q in enumerate(queries, 1):
        log.append(f'  [{prefix}.{i}] Query: "{q}"')
        try:
            results = tavily_search(q)
            chunks.append(f"--- Sub-question: {q} ---\n{_format_results(results)}")
            total += len(results)
            log.append(f"         → {len(results)} sources retrieved")
        except RuntimeError as e:
            log.append(f"         ⚠ Search failed: {e}")
    return "\n\n".join(chunks), total


# ── Endpoint ───────────────────────────────────────────────────────────────

@app.post("/research")
async def run_research(request: ResearchRequest):
    query = request.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    log: list[str] = []

    try:
        # ── STEP 1: PLANNING ──────────────────────────────────────────────
        log.append(_SEP)
        log.append("STEP 1 ▸ PLANNING RESEARCH STRATEGY")
        log.append(_SEP)

        plan_text = create_research_plan(query)
        sub_questions = _extract_sub_questions(plan_text)

        log.append(f'  Query: "{query}"')
        log.append(f"  Generated {len(sub_questions)} sub-questions:\n")
        for i, q in enumerate(sub_questions, 1):
            log.append(f"  Q{i}. {q}")

        if not sub_questions:
            raise HTTPException(status_code=500, detail="Could not extract sub-questions.")

        # ── STEP 2: SEARCH ────────────────────────────────────────────────
        log.append("")
        log.append(_SEP)
        log.append("STEP 2 ▸ EXECUTING SEARCH TASKS")
        log.append(_SEP)
        log.append(f"  Running {len(sub_questions)} search queries...\n")

        search_text, _ = _run_search_round(sub_questions, log, "2")
        collected_info = search_text
        source_count = _count_sources(collected_info)

        log.append(f"\n  Total sources collected: {source_count}")

        # ── STEP 3: EVALUATE ──────────────────────────────────────────────
        log.append("")
        log.append(_SEP)
        log.append("STEP 3 ▸ EVALUATING INFORMATION SUFFICIENCY")
        log.append(_SEP)

        eval_result = evaluate_information(query, plan_text, collected_info)
        prelim_conf = _preliminary_confidence(source_count, eval_result)

        log.append(f"  Verdict           : {eval_result['verdict']}")
        log.append(f"  Missing aspects   : {eval_result['missing_aspects'] or 'None'}")
        weak_display = ", ".join(eval_result["weak_subquestions"]) if eval_result["weak_subquestions"] else "None"
        log.append(f"  Weak sub-questions: {weak_display}")
        log.append(f"  Sources collected : {source_count}")
        log.append(f"  Preliminary confidence: {prelim_conf}%")

        # ── RETRY LOOP ────────────────────────────────────────────────────
        retries = 0
        do_retry, retry_reasons = _should_retry(eval_result, source_count, prelim_conf)

        while do_retry and retries < MAX_RETRIES:
            retries += 1
            reason_str = " | ".join(retry_reasons)
            target = _retry_target(eval_result)

            log.append("")
            log.append(_SEP)
            log.append(f"STEP 4 ▸ RETRY TRIGGERED ({retries} of {MAX_RETRIES})")
            log.append(_SEP)
            log.append(f"  ⚠ Reason       : {reason_str}")
            log.append(f'  Targeted query : "{target}"\n')

            retry_text, _ = _run_search_round([target], log, f"4.{retries}")
            collected_info += "\n\n" + retry_text
            source_count = _count_sources(collected_info)

            log.append(f"\n  Re-evaluating after retry {retries}...")
            eval_result = evaluate_information(query, plan_text, collected_info)
            prelim_conf = _preliminary_confidence(source_count, eval_result)

            log.append(f"  New verdict     : {eval_result['verdict']}")
            log.append(f"  Updated sources : {source_count}")
            log.append(f"  Updated preliminary confidence: {prelim_conf}%")

            do_retry, retry_reasons = _should_retry(eval_result, source_count, prelim_conf)

        # ── STEP 5: STOPPING CRITERIA ─────────────────────────────────────
        log.append("")
        log.append(_SEP)
        log.append("STEP 5 ▸ STOPPING CRITERIA")
        log.append(_SEP)

        if retries >= MAX_RETRIES and do_retry:
            log.append(f"  ✗ Max retries ({MAX_RETRIES}) reached")
            log.append("  ⚠ Proceeding with best available information")
            log.append(f"  Stopping reason: max retry limit enforced")
        else:
            log.append(f"  ✓ Sufficiency  : {eval_result['verdict']}")
            log.append(f"  ✓ Sources      : {source_count} collected")
            log.append(f"  ✓ Preliminary confidence: {prelim_conf}%")
            log.append("  Stopping reason: sufficiency confirmed and confidence threshold met")
            log.append("  → Proceeding to final synthesis")

        # ── STEP 6: SYNTHESIS ─────────────────────────────────────────────
        log.append("")
        log.append(_SEP)
        log.append("STEP 6 ▸ FINAL SYNTHESIS")
        log.append(_SEP)
        log.append("  Generating structured research report...")
        log.append("  Computing weighted confidence score...")

        report = synthesize_answer(
            query, collected_info, retry_count=retries, eval_result=eval_result
        )
        confidence_str = _extract_confidence_str(report)

        log.append(f"\n  ✓ Report generated")
        log.append(f"  ✓ Final confidence: {confidence_str}")

        save_session(query, plan_text, report)

        log.append("")
        log.append(_SEP)
        log.append("  ✓ Session saved to database")
        log.append(_SEP)

        return {
            "plan": plan_text,
            "thinking_log": "\n".join(log),
            "final_report": report,
            "confidence": confidence_str,
            "sources": _extract_sources(collected_info),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
