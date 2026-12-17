"""Explicit P1.5 analysis profiles for offline evaluations only."""
from typing import NamedTuple

from app.modules.chatbot.analysis.dev_profile import hybrid_arm as hybrid_arm
from app.modules.chatbot.prompts.dev_single_answer import single_answer as single_answer


class AnalysisProfile(NamedTuple):
    prompt: str
    model: str
    effort: str


PROFILES = {
    "A": AnalysisProfile("v2", "gpt-6-luna", "low"),
    "B1": AnalysisProfile("v4", "gpt-6-luna", "low"),
    "B2": AnalysisProfile("v4_examples", "gpt-6-luna", "low"),
    "B3": AnalysisProfile("v4_compact", "gpt-6-luna", "low"),
    "L": AnalysisProfile("v4_compact", "gpt-5.6-luna", "low"),
    "M": AnalysisProfile("v4_compact", "gpt-6-luna", "medium"),
}


def profile_for_turn(arm: str, *, has_context: bool) -> AnalysisProfile:
    """D tests medium for follow-ups and low for standalone questions."""
    if arm == "D":
        arm = "M" if has_context else "B3"
    return PROFILES[arm]
