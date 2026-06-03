"""
agents/customer_flow_agent.py
-----------------------------
PLACEHOLDER — not implemented in this version.

PLANNED ROLE:
Analyze camera / video data to understand how people move through the venue:
arrival patterns, queue build-up at the door/bar, dwell time by zone, and
real-time occupancy for safety and staffing.

WHY IT'S A STUB NOW:
Per the MVP scope we are NOT connecting live cameras yet. This file exists so
the structure is ready: when a video pipeline (or even manual headcounts) is
available, it will feed this agent the same way the Event agent reads CSVs.

DESIGNED SEAM:
When ready, add a `load_traffic_stream()` to database/db.py and implement
`run()` below to return a metrics dict shaped like EventIntelligenceAgent's,
so the dashboard can display it with minimal changes.
"""


class CustomerFlowAgent:
    """Stub for future camera/video-based foot-traffic analysis."""

    def __init__(self) -> None:
        self.implemented = False

    def run(self) -> dict:
        """Returns a placeholder result until the agent is built."""
        return {
            "status": "not_implemented",
            "message": (
                "Customer Flow Agent is planned for a later version. It will "
                "analyze camera/video data for occupancy, dwell time, and "
                "queue patterns. No live camera is connected in this MVP."
            ),
        }
