"""Azure OpenAI GPT-4o client for task extraction.

Uses JSON mode (response_format={"type":"json_object"}) with temperature=0.1
for deterministic, structured output.

Long transcripts are split into chunks via prompts.split_transcript_into_chunks(),
results are merged and deduplicated across chunks.
"""

from __future__ import annotations

import json

import httpx
from openai import (APIConnectionError, APIStatusError, AsyncAzureOpenAI,
                    RateLimitError)

from app.config.settings import settings
from app.core.logging import get_logger
from app.integrations.azure_openai.prompts import (
    SYSTEM_PROMPT, build_chunk_user_prompt, build_user_prompt,
    deduplicate_decisions, deduplicate_list, deduplicate_tasks,
    split_transcript_into_chunks)
from app.integrations.azure_openai.schemas import (ExtractedDecision,
                                                   ExtractedFollowUp,
                                                   ExtractedRisk,
                                                   ExtractedTask,
                                                   ExtractionResult)

log = get_logger(__name__)

# Retry settings for rate-limit / transient errors
_MAX_RETRIES = 3
_RETRY_STATUSES = {429, 500, 502, 503}

# Map string confidence labels to float midpoints (fallback when LLM returns a string)
_CONFIDENCE_MAP = {"high": 0.85, "medium": 0.55, "low": 0.25}


class AzureOpenAIClient:
    """Thin async wrapper around the Azure OpenAI GPT-4o deployment."""

    def __init__(self) -> None:
        self._client: AsyncAzureOpenAI | None = None

    def _get_client(self) -> AsyncAzureOpenAI:
        if self._client is None:
            self._client = AsyncAzureOpenAI(
                azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
                api_key=settings.AZURE_OPENAI_KEY,
                api_version=settings.AZURE_OPENAI_API_VERSION,
                max_retries=_MAX_RETRIES,
                http_client=httpx.AsyncClient(
                    limits=httpx.Limits(
                        max_keepalive_connections=5,
                        max_connections=10,
                        keepalive_expiry=20,
                    ),
                    timeout=httpx.Timeout(120.0, connect=15.0),
                ),
            )
        return self._client

    # ── Public API ─────────────────────────────────────────────────────────────

    async def extract_from_transcript(
        self,
        transcript: str,
        attendees: list[dict[str, str]] | None = None,
    ) -> ExtractionResult:
        """Extract tasks, decisions, follow-ups, risks and summary from a transcript.

        Automatically chunks transcripts that exceed the token budget and
        merges + deduplicates results across chunks.

        Args:
            transcript: Formatted transcript text ("Speaker: text\\n...").
            attendees: Optional list of {"name": ..., "email": ...}.

        Returns:
            ExtractionResult populated with all extracted data.
        """
        chunks = split_transcript_into_chunks(transcript)
        log.info(
            "openai.extract.start",
            chunks=len(chunks),
            transcript_len=len(transcript),
        )

        if len(chunks) == 1:
            return await self._extract_single(build_user_prompt(transcript, attendees))

        # Multi-chunk: collect partial results then merge
        all_task_dicts: list[dict] = []
        all_decision_lists: list[list[dict]] = []
        all_follow_ups: list[dict] = []
        all_risks: list[dict] = []
        summaries: list[str] = []

        for idx, chunk in enumerate(chunks):
            user_prompt = build_chunk_user_prompt(chunk, idx, len(chunks), attendees)
            partial = await self._extract_single(user_prompt)
            all_task_dicts.extend(self._tasks_to_dicts(partial.tasks))
            all_decision_lists.append(
                [
                    {"decision": d.decision, "context": d.context}
                    for d in partial.decisions
                ]
            )
            all_follow_ups.extend(
                {
                    "item": f.item,
                    "owner": f.owner,
                    "assignee_email": f.assignee_email,
                    "due": f.due,
                    "trigger_type": f.trigger_type,
                    "trigger_condition": f.trigger_condition,
                    "expected_outcome": f.expected_outcome,
                }
                for f in partial.follow_ups
            )
            all_risks.extend(
                {"issue": r.issue, "impact": r.impact} for r in partial.risks_or_gaps
            )
            if partial.summary:
                summaries.append(partial.summary)

        deduped_tasks = deduplicate_tasks(all_task_dicts)
        deduped_decisions = deduplicate_decisions(all_decision_lists)
        deduped_follow_ups = deduplicate_list(all_follow_ups, "item")
        deduped_risks = deduplicate_list(all_risks, "issue")

        # Use the last chunk's summary (most likely to reflect overall context)
        merged_summary = summaries[-1] if summaries else ""

        log.info(
            "openai.extract.complete",
            raw_tasks=len(all_task_dicts),
            deduped_tasks=len(deduped_tasks),
            decisions=len(deduped_decisions),
            follow_ups=len(deduped_follow_ups),
            risks=len(deduped_risks),
        )

        return ExtractionResult(
            tasks=[self._dict_to_task(t) for t in deduped_tasks],
            decisions=[
                ExtractedDecision(
                    decision=d.get("decision", ""),
                    context=d.get("context", ""),
                )
                for d in deduped_decisions
            ],
            follow_ups=[
                ExtractedFollowUp(
                    item=f.get("item", ""),
                    owner=f.get("owner", ""),
                    assignee_email=f.get("assignee_email"),
                    due=f.get("due", ""),
                    trigger_type=f.get("trigger_type", "date"),
                    trigger_condition=f.get("trigger_condition", ""),
                    expected_outcome=f.get("expected_outcome", ""),
                )
                for f in deduped_follow_ups
            ],
            risks_or_gaps=[
                ExtractedRisk(
                    issue=r.get("issue", ""),
                    impact=r.get("impact", ""),
                )
                for r in deduped_risks
            ],
            summary=merged_summary,
        )

    # ── Internal helpers ───────────────────────────────────────────────────────

    async def _extract_single(self, user_prompt: str) -> ExtractionResult:
        """Call GPT-4o once and parse the JSON response."""
        client = self._get_client()

        try:
            response = await client.chat.completions.create(
                model=settings.AZURE_OPENAI_DEPLOYMENT,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.1,
                max_tokens=4096,
            )
        except APIConnectionError as exc:
            log.warning(
                "openai.connection_error",
                endpoint=settings.AZURE_OPENAI_ENDPOINT,
                deployment=settings.AZURE_OPENAI_DEPLOYMENT,
                error=str(exc),
            )
            self._client = None  # force fresh client + connection pool on next retry
            raise
        except RateLimitError:
            log.warning("openai.rate_limit")
            raise
        except APIStatusError as exc:
            if exc.status_code in _RETRY_STATUSES:
                log.warning("openai.api_error", status=exc.status_code)
            raise

        raw_content = response.choices[0].message.content or "{}"

        try:
            data = json.loads(raw_content)
        except json.JSONDecodeError as exc:
            log.error("openai.json_parse_error", error=str(exc), raw=raw_content[:200])
            return ExtractionResult()

        return self._parse_response(data)

    def _parse_response(self, data: dict) -> ExtractionResult:
        """Convert raw GPT-4o JSON dict into an ExtractionResult."""
        tasks: list[ExtractedTask] = []
        for raw_task in data.get("tasks", []):
            try:
                task = self._dict_to_task(raw_task)
                tasks.append(task)
            except (KeyError, TypeError, ValueError) as exc:
                log.warning("openai.task_parse_skip", error=str(exc), raw=raw_task)

        # Decisions: new format is list of {decision, context} objects
        decisions: list[ExtractedDecision] = []
        for raw_dec in data.get("decisions", []):
            if isinstance(raw_dec, dict):
                decisions.append(
                    ExtractedDecision(
                        decision=str(raw_dec.get("decision", "")).strip(),
                        context=str(raw_dec.get("context", "")).strip(),
                    )
                )
            elif isinstance(raw_dec, str) and raw_dec.strip():
                # Backwards compat: plain string decisions
                decisions.append(ExtractedDecision(decision=raw_dec.strip()))

        # Follow-ups (richer format: trigger_type, trigger_condition, expected_outcome)
        follow_ups: list[ExtractedFollowUp] = []
        for raw_fu in data.get("follow_ups", []):
            if isinstance(raw_fu, dict) and raw_fu.get("item"):
                trigger_type = str(raw_fu.get("trigger_type", "date") or "date").lower()
                if trigger_type not in ("date", "event"):
                    trigger_type = "date"
                follow_ups.append(
                    ExtractedFollowUp(
                        item=str(raw_fu.get("item", "")).strip(),
                        owner=str(raw_fu.get("owner", "")).strip(),
                        assignee_email=raw_fu.get("assignee_email") or None,
                        due=str(raw_fu.get("due", "") or "").strip(),
                        trigger_type=trigger_type,
                        trigger_condition=str(
                            raw_fu.get("trigger_condition", "") or ""
                        ).strip(),
                        expected_outcome=str(
                            raw_fu.get("expected_outcome", "") or ""
                        ).strip(),
                    )
                )

        # Risks / gaps
        risks: list[ExtractedRisk] = []
        for raw_risk in data.get("risks_or_gaps", []):
            if isinstance(raw_risk, dict) and raw_risk.get("issue"):
                risks.append(
                    ExtractedRisk(
                        issue=str(raw_risk.get("issue", "")).strip(),
                        impact=str(raw_risk.get("impact", "")).strip(),
                    )
                )

        summary = str(data.get("summary", "")).strip()

        return ExtractionResult(
            tasks=tasks,
            decisions=decisions,
            follow_ups=follow_ups,
            risks_or_gaps=risks,
            summary=summary,
        )

    @staticmethod
    def _dict_to_task(raw: dict) -> ExtractedTask:
        """Convert a raw task dict (from GPT-4o or dedup list) to ExtractedTask."""
        # Confidence: accept float or string "High"/"Medium"/"Low"
        raw_conf = raw.get("confidence", 0.5)
        if isinstance(raw_conf, str):
            confidence = _CONFIDENCE_MAP.get(raw_conf.lower(), 0.5)
        else:
            confidence = float(raw_conf)
        confidence = max(0.0, min(1.0, confidence))

        owner_reason = str(raw.get("owner_reason", "ambiguous"))
        valid_reasons = {
            "explicit_mention",
            "linguistic_cue",
            "context_inference",
            "ambiguous",
        }
        if owner_reason not in valid_reasons:
            owner_reason = "ambiguous"

        priority = str(raw.get("priority", "Medium")).strip()
        if priority not in ("High", "Medium", "Low"):
            priority = "Medium"

        # The new prompt uses "task" as the description key; fall back to "description"
        description = str(raw.get("task") or raw.get("description", "")).strip()

        # The new prompt uses "owner" as the name key; fall back to "assignee_name"
        assignee_name = raw.get("owner") or raw.get("assignee_name") or None
        if assignee_name == "Unassigned":
            assignee_name = None

        return ExtractedTask(
            description=description,
            assignee_email=raw.get("assignee_email") or None,
            assignee_name=assignee_name,
            due_date=raw.get("deadline") or raw.get("due_date") or None,
            confidence=confidence,
            owner_reason=owner_reason,
            source_text=str(raw.get("source_text", ""))[:120],
            priority=priority,
            context=str(raw.get("context", "")).strip(),
        )

    @staticmethod
    def _tasks_to_dicts(tasks: list[ExtractedTask]) -> list[dict]:
        """Serialise ExtractedTask list back to dicts for deduplication."""
        return [
            {
                "task": t.description,
                "assignee_email": t.assignee_email,
                "owner": t.assignee_name,
                "deadline": t.due_date,
                "confidence": t.confidence,
                "owner_reason": t.owner_reason,
                "source_text": t.source_text,
                "priority": t.priority,
                "context": t.context,
            }
            for t in tasks
        ]


# ── Module-level singleton ─────────────────────────────────────────────────────

azure_openai_client = AzureOpenAIClient()
