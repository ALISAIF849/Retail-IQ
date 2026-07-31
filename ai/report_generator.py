"""Report generation: composes several business questions into a single
Markdown report — each section runs the full NL-to-SQL -> execute ->
insight pipeline, then adds a short connective narrative.

A section that fails (e.g. the LLM generates SQL the guard rejects, or the
question doesn't map to anything in the schema) is skipped and logged
rather than aborting the whole report — one bad question shouldn't cost the
other three answers a stakeholder actually wanted.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine

from ai.exceptions import AIError
from ai.insight_generator import BusinessInsightGenerator
from ai.llm_client import complete
from ai.prompts import REPORT_NARRATIVE_PROMPT, render
from ai.sql_generator import NaturalLanguageToSQL
from configs.settings import REPO_ROOT

logger = logging.getLogger(__name__)

REPORTS_DIR = REPO_ROOT / "ai" / "reports"

# A sensible default set of questions covering sales, product, store, and
# inventory performance — the same four angles Sprint 4's Executive KPIs
# queries (Q53-Q57) and Sprint 5's Executive Dashboard cover, just asked in
# plain English through the AI assistant instead of a fixed SQL query.
DEFAULT_REPORT_QUESTIONS = [
    "What are total revenue, total orders, and overall gross margin so far?",
    "Which products generate the most revenue?",
    "Which stores and regions are performing best by revenue?",
    "What is the current inventory position, including products below reorder point?",
]


@dataclass
class ReportSection:
    """One question's full pipeline output — kept as a dataclass (not just
    the rendered Markdown) so callers other than generate_report() can use
    the structured result (e.g. an API endpoint returning JSON).
    """

    question: str
    sql: str
    result: pd.DataFrame
    insight: str
    narrative: str


class ReportGenerator:
    """Builds multi-section business reports by running each question
    through NL-to-SQL and insight generation.
    """

    def __init__(self, engine: Engine):
        self.engine = engine
        self.sql_generator = NaturalLanguageToSQL(engine)
        self.insight_generator = BusinessInsightGenerator()

    def build_section(self, question: str) -> ReportSection:
        sql, result = self.sql_generator.generate_and_execute(question)
        insight = self.insight_generator.generate(question, result)
        system, human = render(REPORT_NARRATIVE_PROMPT, question=question, insight=insight)
        narrative = complete(system, human)
        return ReportSection(
            question=question, sql=sql, result=result, insight=insight, narrative=narrative
        )

    def generate_report(
        self,
        questions: list[str] | None = None,
        *,
        title: str = "RetailIQ Business Report",
    ) -> str:
        """Return the report as a Markdown string."""
        questions = questions if questions is not None else DEFAULT_REPORT_QUESTIONS
        sections: list[ReportSection] = []
        for question in questions:
            try:
                sections.append(self.build_section(question))
            except AIError as exc:
                logger.warning("Skipping report section %r: %s", question, exc)

        if not sections:
            raise AIError("Every requested report section failed — nothing to report.")

        return _render_markdown(title, sections)

    def generate_and_save(
        self,
        questions: list[str] | None = None,
        *,
        title: str = "RetailIQ Business Report",
    ) -> Path:
        """Generate the report and persist it under ai/reports/, returning
        the file path.
        """
        markdown = self.generate_report(questions, title=title)
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = REPORTS_DIR / f"report_{timestamp}.md"
        path.write_text(markdown, encoding="utf-8")
        logger.info("Saved report to %s", path)
        return path


def _render_markdown(title: str, sections: list[ReportSection]) -> str:
    generated_at = datetime.now(timezone.utc).isoformat()
    lines = [f"# {title}", "", f"_Generated {generated_at}_", ""]
    for section in sections:
        lines.append(f"## {section.question}")
        lines.append("")
        lines.append(section.insight)
        lines.append("")
        lines.append(section.narrative)
        lines.append("")
        lines.append("<details><summary>Query</summary>")
        lines.append("")
        lines.append("```sql")
        lines.append(section.sql)
        lines.append("```")
        lines.append("")
        lines.append("</details>")
        lines.append("")
    return "\n".join(lines)
