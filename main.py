import re
from planner import create_research_plan
from search_tool import tavily_search
from evaluator import evaluate_information
from synthesizer import synthesize_answer
from database import save_session

MAX_RETRIES = 2
_MAX_CONTENT_CHARS = 400
_SEP = "═" * 60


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
        reasons.append(f"insufficient sources ({source_count} collected, minimum 3)")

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
    return "additional supporting evidence"


def _run_search_round(queries: list[str], prefix: str) -> str:
    chunks = []
    for i, q in enumerate(queries, 1):
        print(f'  [{prefix}.{i}] Query: "{q}"')
        try:
            results = tavily_search(q)
            chunks.append(f"--- Sub-question: {q} ---\n{_format_results(results)}")
            print(f"         → {len(results)} sources retrieved")
        except RuntimeError as e:
            print(f"         ⚠ Search failed: {e}")
    return "\n\n".join(chunks)


def main():
    print(_SEP)
    print("         AUTONOMOUS RESEARCH AGENT")
    print(_SEP)

    query = input("\nEnter your research question: ").strip()
    if not query:
        print("No question provided. Exiting.")
        return

    # STEP 1: PLANNING
    print(f"\n{_SEP}")
    print("STEP 1 ▸ PLANNING RESEARCH STRATEGY")
    print(_SEP)

    plan_text = create_research_plan(query)
    sub_questions = _extract_sub_questions(plan_text)
    print(f"  Generated {len(sub_questions)} sub-questions:\n")
    for i, q in enumerate(sub_questions, 1):
        print(f"  Q{i}. {q}")

    if not sub_questions:
        print("\n  Could not extract sub-questions. Exiting.")
        return

    # STEP 2: SEARCH
    print(f"\n{_SEP}")
    print("STEP 2 ▸ EXECUTING SEARCH TASKS")
    print(_SEP)
    print(f"  Running {len(sub_questions)} search queries...\n")

    collected_info = _run_search_round(sub_questions, "2")
    source_count = _count_sources(collected_info)
    print(f"\n  Total sources collected: {source_count}")

    # STEP 3: EVALUATE
    print(f"\n{_SEP}")
    print("STEP 3 ▸ EVALUATING INFORMATION SUFFICIENCY")
    print(_SEP)

    eval_result = evaluate_information(query, plan_text, collected_info)
    prelim_conf = _preliminary_confidence(source_count, eval_result)

    print(f"  Verdict           : {eval_result['verdict']}")
    print(f"  Missing aspects   : {eval_result['missing_aspects'] or 'None'}")
    weak_display = ", ".join(eval_result["weak_subquestions"]) if eval_result["weak_subquestions"] else "None"
    print(f"  Weak sub-questions: {weak_display}")
    print(f"  Sources collected : {source_count}")
    print(f"  Preliminary confidence: {prelim_conf}%")

    # RETRY LOOP
    retries = 0
    do_retry, retry_reasons = _should_retry(eval_result, source_count, prelim_conf)

    while do_retry and retries < MAX_RETRIES:
        retries += 1
        reason_str = " | ".join(retry_reasons)
        target = _retry_target(eval_result)

        print(f"\n{_SEP}")
        print(f"STEP 4 ▸ RETRY TRIGGERED ({retries} of {MAX_RETRIES})")
        print(_SEP)
        print(f"  ⚠ Reason       : {reason_str}")
        print(f'  Targeted query : "{target}"\n')

        retry_text = _run_search_round([target], f"4.{retries}")
        collected_info += "\n\n" + retry_text
        source_count = _count_sources(collected_info)

        print(f"\n  Re-evaluating after retry {retries}...")
        eval_result = evaluate_information(query, plan_text, collected_info)
        prelim_conf = _preliminary_confidence(source_count, eval_result)

        print(f"  New verdict     : {eval_result['verdict']}")
        print(f"  Updated sources : {source_count}")
        print(f"  Updated preliminary confidence: {prelim_conf}%")

        do_retry, retry_reasons = _should_retry(eval_result, source_count, prelim_conf)

    # STEP 5: STOPPING CRITERIA
    print(f"\n{_SEP}")
    print("STEP 5 ▸ STOPPING CRITERIA")
    print(_SEP)

    if retries >= MAX_RETRIES and do_retry:
        print(f"  ✗ Max retries ({MAX_RETRIES}) reached")
        print("  ⚠ Proceeding with best available information")
        print("  Stopping reason: max retry limit enforced")
    else:
        print(f"  ✓ Sufficiency  : {eval_result['verdict']}")
        print(f"  ✓ Sources      : {source_count} collected")
        print(f"  ✓ Preliminary confidence: {prelim_conf}%")
        print("  Stopping reason: sufficiency confirmed and confidence threshold met")
        print("  → Proceeding to final synthesis")

    # STEP 6: SYNTHESIS
    print(f"\n{_SEP}")
    print("STEP 6 ▸ FINAL SYNTHESIS")
    print(_SEP)
    print("  Generating structured research report...")
    print("  Computing weighted confidence score...")

    report = synthesize_answer(
        query, collected_info, retry_count=retries, eval_result=eval_result
    )

    print(f"\n{'=' * 60}")
    print("              FINAL RESEARCH REPORT")
    print("=" * 60)
    print(report)
    print("=" * 60)

    session_id = save_session(query, plan_text, report)
    print(f"\n  ✓ Session saved to database (id={session_id})")


if __name__ == "__main__":
    main()
