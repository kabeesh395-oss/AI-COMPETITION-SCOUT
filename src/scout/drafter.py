"""Repository-grounded project matcher, improvement planner, and application drafter."""

from __future__ import annotations

import re

from .models import (
    CLASSIFICATION_DEADLINE_PASSED,
    CLASSIFICATION_NOT_ELIGIBLE,
    Opportunity,
)
from .projects import PROJECTS, USER_PROFILE, ProjectProfile


def _select_project(opp: Opportunity) -> tuple[ProjectProfile, bool]:
    """Pick the strongest verified project for the opportunity; bool indicates direct domain match."""
    if opp.project_matches:
        best_name = opp.project_matches[0]
        if best_name in PROJECTS:
            return PROJECTS[best_name], True
    # Fallback based on competition category / keywords
    low = f"{opp.title} {opp.summary} {opp.category}".lower()
    if any(k in low for k in ("video", "film", "reel", "media", "youtube", "creator", "audio")):
        return PROJECTS["BENXAUTOMATION"], False
    if any(k in low for k in ("learn", "student", "quiz", "edu", "literacy", "exam", "school")):
        return PROJECTS["STUDY-MATE"], False
    if any(k in low for k in ("job", "career", "resume", "hire", "work", "interview", "startup")):
        return PROJECTS["Career Hub"], False
    return PROJECTS["Personal AI OS"], False


def _competition_specific_gaps(opp: Opportunity, project: ProjectProfile, direct_match: bool) -> list[str]:
    gaps = list(project.verified_gaps)
    text = f"{opp.title} {opp.summary} {' '.join(opp.deliverables)}".lower()

    if not direct_match:
        gaps.insert(
            0,
            f"Adaptation required: {project.name} does not natively target this exact theme; build a scoped competition prototype/module on top of its existing {project.tech_stack.split(',')[0]} core",
        )
    if "forge" in text or "atlassian" in text:
        gaps.append("Build an Atlassian Forge app integration using Forge CLI and connect it to the selected project workflow")
    if any(k in text for k in ("zindi", "drivendata", "submission.csv", "dataset", "prediction", "benchmark")):
        gaps.append("Develop and validate a reproducible ML training + inference pipeline against the official competition dataset and evaluation metric")
    if any(k in text for k in ("demo video", "video", "reel", "short film")):
        gaps.append("Record an authentic 2–3 minute live walkthrough or output demo showing real implemented behavior")
    if any(k in text for k in ("pitch", "startup", "entrepreneurship", "idea")):
        gaps.append("Prepare a concise 5–7 slide pitch deck covering problem, verified prototype evidence, target users, and free/sustainable unit economics")
    if "team required" in opp.team_requirement.lower():
        gaps.append(f"Form a compliant team ({opp.team_requirement}) before registering, since solo entries are not allowed")
    return gaps


def enrich_with_application_pack(opp: Opportunity) -> Opportunity:
    """Populate project recommendation, reasoning, improvements, and draft application package."""
    project, direct_match = _select_project(opp)
    opp.recommended_project = project.name

    if direct_match:
        opp.project_reasoning = (
            f"{project.name} ({project.repo_url}) aligns directly with this competition's focus on "
            f"{opp.category or 'AI/software innovation'}. Implemented stack: {project.tech_stack}. "
            f"Verified foundation: {project.verified_summary}"
        )
    else:
        opp.project_reasoning = (
            f"No exact pre-built domain match; {project.name} ({project.repo_url}) is the strongest adaptable "
            f"starting foundation ({project.tech_stack}) and requires a scoped competition module before submission."
        )

    improvements = _competition_specific_gaps(opp, project, direct_match)
    opp.required_improvements = improvements

    if opp.classification in (CLASSIFICATION_NOT_ELIGIBLE, CLASSIFICATION_DEADLINE_PASSED):
        opp.application_pack = {
            "status": f"Skipped full draft ({opp.classification})",
            "official_registration_link": opp.official_url or opp.url,
            "verified_eligibility": opp.eligibility_verified,
            "deadline_with_timezone": f"{opp.deadline_signal} ({opp.deadline_timezone})".strip(" ()"),
            "entry_fee": opp.entry_fee,
            "project_recommendation": f"{opp.recommended_project} — {opp.project_reasoning}",
            "required_improvements": improvements,
            "draft_project_description": "N/A — opportunity is marked ineligible or expired.",
            "draft_application_answers": {},
            "pitch_outline": [],
            "submission_checklist": [f"Do not apply: {opp.eligibility_verified}"],
        }
        return opp

    verified_bullets = "\n".join(f"- {feat}" for feat in project.verified_features)
    gap_note = improvements[0] if improvements else "Complete final competition packaging"
    deadline_display = (
        f"{opp.deadline_signal} ({opp.deadline_timezone})"
        if opp.deadline_timezone and opp.deadline_timezone not in opp.deadline_signal
        else opp.deadline_signal
    )

    draft_description = (
        f"{project.name} is an open, student-built {project.domain} project ({project.tech_stack}) "
        f"hosted at {project.repo_url}. {project.verified_summary}\n\n"
        f"Implemented & verified capabilities:\n{verified_bullets}\n\n"
        f"Competition adaptation plan for '{opp.title}': {gap_note}. "
        f"(Only features present in the repository or added and verified prior to submission should be claimed.)"
    )

    draft_answers = {
        "1_problem_statement": (
            f"Students and creators often struggle with fragmented, expensive, or unreliable AI tools for {project.domain}. "
            f"{project.name} addresses this using a free-first, modular architecture built for real-world reliability."
        ),
        "2_solution_and_architecture": (
            f"{project.name} uses {project.tech_stack}. Current verified components include: "
            + "; ".join(project.verified_features[:3])
            + "."
        ),
        "3_competition_fit": (
            f"For '{opp.title}', we are extending {project.name} to deliver the required outputs "
            f"({', '.join(opp.deliverables) if opp.deliverables else 'working prototype, repository, and demo'}) "
            f"while maintaining verifiable tests and transparent documentation."
        ),
        "4_applicant_background": (
            f"18-year-old {USER_PROFILE['degree']} undergraduate in {USER_PROFILE['country']} "
            f"({USER_PROFILE['participation_preference']}), building practical AI/ML and automation tools with open-source stacks."
        ),
    }

    pitch_outline = [
        f"1. Hook & Problem: Concrete user pain point in {project.domain} relevant to '{opp.title}'.",
        f"2. Live Solution ({project.name}): Show implemented workflow from {project.repo_url} (no mockups presented as finished features).",
        f"3. Technical Architecture: Walk through {project.tech_stack} and reliability/safety/test guardrails.",
        f"4. Differentiation & Verification: Highlight concrete implemented components ({project.verified_features[0]}).",
        f"5. Pre-Submission Roadmap: Address key competition gap ({gap_note}) and explain free-tier sustainability.",
    ]

    checklist = [
        f"[ ] Open official registration & rules page manually: {opp.official_url or opp.url}",
        f"[ ] Confirm eligibility ({opp.eligibility_verified}), deadline ({deadline_display}), and entry fee ({opp.entry_fee})",
        f"[ ] Review IP, licensing, and publicity terms personally: {opp.terms_and_ip}",
        f"[ ] Complete required project improvements on {project.name}: {improvements[0]}",
        f"[ ] Verify deliverables ready: {', '.join(opp.deliverables) if opp.deliverables else 'Check official deliverables list'}",
        "[ ] Obtain explicit human review and submit the application manually (agent never auto-submits)",
    ]

    opp.application_pack = {
        "official_registration_link": opp.official_url or opp.url,
        "verified_eligibility": opp.eligibility_verified,
        "deadline_with_timezone": deadline_display,
        "entry_fee": opp.entry_fee,
        "project_recommendation": f"{opp.recommended_project} — {opp.project_reasoning}",
        "required_improvements": improvements,
        "draft_project_description": draft_description,
        "draft_application_answers": draft_answers,
        "pitch_outline": pitch_outline,
        "submission_checklist": checklist,
    }
    return opp
