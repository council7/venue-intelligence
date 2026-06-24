"""
agents/marketing_agent.py
--------------------------
Marketing Intelligence Agent — takes insights from the Event Intelligence
Agent and uses Claude to draft Instagram/social copy for upcoming events.

USAGE:
    from agents.marketing_agent import MarketingAgent
    from agents.event_intelligence_agent import EventIntelligenceAgent

    results = EventIntelligenceAgent().run()
    marketing = MarketingAgent()
    output = marketing.generate_promotions(
        event_summary=results["summary"],
        recommendations=results["recommendations"],
    )

REQUIRES:
    ANTHROPIC_API_KEY environment variable (or set in .streamlit/secrets.toml
    as anthropic_api_key).
"""

from app.utils.config import get_secret

import anthropic


class MarketingAgent:
    """Generates Instagram/social promotion copy using Claude."""

    def __init__(self) -> None:
        self._api_key = get_secret("ANTHROPIC_API_KEY")

    def _build_prompt(self, event_summary: dict, recommendations: list[str]) -> str:
        rec_text = "\n".join(f"- {r}" for r in recommendations)

        return f"""You are a social media copywriter for a lively neighborhood bar/lounge in Downtown Durham, NC (capacity ~100).
The venue draws a creative, local crowd — musicians, artists, young professionals — who care about authenticity over hype.
Your job: turn event analytics into punchy Instagram captions and story ideas the owner can post immediately.

Here is what the data shows about recent events:

PERFORMANCE SUMMARY
- Events analyzed: {event_summary.get('event_count', 'N/A')}
- Total attendance: {event_summary.get('total_attendance', 'N/A'):,}
- Total sales: ${event_summary.get('total_sales', 0):,.0f}
- Avg spend per guest: ${event_summary.get('avg_spend_per_guest', 0):.2f}
- Best-performing event: {event_summary.get('best_event_name', 'N/A')} ({event_summary.get('best_event_type', '')}) — ${event_summary.get('best_event_sales', 0):,.0f} in sales
- Weakest event: {event_summary.get('weakest_event_name', 'N/A')} ({event_summary.get('weakest_event_type', '')}) — ${event_summary.get('weakest_event_sales', 0):,.0f} in sales

ANALYST RECOMMENDATIONS
{rec_text}

Based on these insights, produce the following marketing assets:

1. **Instagram caption for the best-performing event type** — Promote an upcoming version of this event. 2–4 sentences, casual/fun tone, end with a call to action and 5–8 relevant hashtags. Weave in the Downtown Durham vibe where it fits naturally.

2. **Instagram Story idea** — A 3-slide story concept for the upcoming event (slide 1: hook, slide 2: details/vibe, slide 3: CTA). Keep each slide to 1 short sentence + an emoji.

3. **"Turnaround" caption for the weakest event** — A fresh angle to re-promote that event type with more energy. 2–3 sentences, same casual tone, 4–6 hashtags.

4. **One growth insight** — A single sentence the owner can use as a caption overlay on an analytics screenshot (e.g. "Last month's Jazz Night sold out at 94% capacity 🔥").

Keep the voice warm, confident, and local — rooted in Durham's creative scene, not corporate marketing speak. No filler phrases like "We're thrilled to announce." Write as if texting a friend about a great night out."""

    def generate_promotions(
        self,
        event_summary: dict | None = None,
        recommendations: list[str] | None = None,
    ) -> dict:
        """
        Generate Instagram/social copy from event analytics.

        Returns a dict with keys:
          - status: "ok" | "no_data" | "no_api_key" | "error"
          - copy: str  (the generated marketing text, when status == "ok")
          - message: str  (human-readable status message)
        """
        if not event_summary:
            return {
                "status": "no_data",
                "copy": "",
                "message": "No event data available. Run the Event Intelligence agent first.",
            }

        if not self._api_key:
            return {
                "status": "no_api_key",
                "copy": "",
                "message": (
                    "ANTHROPIC_API_KEY is not set. Add it to your environment or "
                    ".streamlit/secrets.toml as anthropic_api_key, then reload."
                ),
            }

        try:
            client = anthropic.Anthropic(api_key=self._api_key)
            prompt = self._build_prompt(event_summary, recommendations or [])

            with client.messages.stream(
                model="claude-opus-4-8",
                max_tokens=1024,
                thinking={"type": "adaptive"},
                messages=[{"role": "user", "content": prompt}],
            ) as stream:
                message = stream.get_final_message()

            copy = next(
                (block.text for block in message.content if block.type == "text"),
                "",
            )

            return {"status": "ok", "copy": copy, "message": ""}

        except anthropic.AuthenticationError:
            return {
                "status": "error",
                "copy": "",
                "message": "Invalid ANTHROPIC_API_KEY. Check that the key is correct and active.",
            }
        except anthropic.APIError as exc:
            return {
                "status": "error",
                "copy": "",
                "message": f"Claude API error: {exc}",
            }
