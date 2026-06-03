"""
agents/marketing_agent.py
--------------------------
PLACEHOLDER — not implemented in this version.

PLANNED ROLE:
Take the insights from the Event Intelligence Agent (which event types win,
what spend-per-guest looks like, where demand is unmet) and generate marketing
output: event promotion ideas, suggested posting copy, and recommendations on
which events to repeat or push.

WHY IT'S A STUB NOW:
Per the MVP scope we are NOT connecting social media APIs or an LLM yet. This
file reserves the structure. The cleanest future design is to pass the Event
agent's `summary` + `recommendations` straight into this agent, and have it
call the Anthropic Claude API to draft promotion copy.

DESIGNED SEAM:
Implement `generate_promotions(event_summary)` to accept the dict returned by
EventIntelligenceAgent.summarize() and return ready-to-post marketing text.
"""


class MarketingAgent:
    """Stub for future event-promotion and marketing-copy generation."""

    def __init__(self) -> None:
        self.implemented = False

    def generate_promotions(self, event_summary: dict | None = None) -> dict:
        """Returns a placeholder result until the agent is built."""
        return {
            "status": "not_implemented",
            "message": (
                "Marketing Intelligence Agent is planned for a later version. "
                "It will turn event insights into promotion ideas and posting "
                "copy (likely via the Claude API). No social APIs are connected "
                "in this MVP."
            ),
        }
