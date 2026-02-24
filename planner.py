from config import generate_response

_PLAN_PROMPT = """You are a research planning assistant.

Given a research query, break it down into 3 to 5 specific, searchable sub-questions.

Rules:
- Each sub-question must be self-contained and directly searchable
- Cover different angles: background, current state, examples, challenges, future
- No vague or overlapping questions
- Output a numbered list only — no preamble, no explanation

Research query: {query}

Sub-questions:"""


def create_research_plan(user_query: str) -> str:
    prompt = _PLAN_PROMPT.format(query=user_query)
    return generate_response(prompt, temperature=0.3)
