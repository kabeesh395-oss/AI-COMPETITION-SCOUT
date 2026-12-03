"""Repository-grounded project matcher, improvement planner, and application drafter."""

from __future__ import annotations

from .models import (
    CLASSIFICATION_DEADLINE_PASSED,
    CLASSIFICATION_NOT_ELIGIBLE,
    Opportunity,
)
from .projects import PROJECTS, USER_PROFILE, ProjectProfile, score_projects


def _select_project(opp: Opportunity) -> tuple[ProjectProfile | None, bool]:
    """Pick the strongest verified project; bool indicates a direct domain match (score >= 16)."""
    text = f"{opp.title} {opp.summary}"
    ordered, scores = score_projects(text)
    if not ordered and opp.project_matches:
        ordered = [m for m in opp.project_matches if m in PROJECTS]
    if ordered:
        best_name = ordered[0]
        if best_name in PROJECTS:
            return PROJECTS[best_name], scores.get(best_name, 0) >= 16

    low = text.lower()
    if any(k in low for k in ("video", "film", "reel", "animation", "youtube", "podcast")):
        return PROJECTS["BENXAUTOMATION"], False
    if any(k in low for k in ("edtech", "education", "exam", "flashcard", "literacy", "curriculum", "classroom")):
        return PROJECTS["STUDY-MATE"], False
    if any(k in low for k in ("career", "resume", "employability", "interview", "hiring", "workforce")):
        return PROJECTS["Career Hub"], False
    if any(k in low for k in ("agent", "agentic", "automation", "workflow", "orchestration", "devtools")):
        return PROJECTS["Personal AI OS"], False
    return None, False


def _competition_specific_gaps(opp: Opportunity, project: ProjectProfile | None, direct_match: bool) -> list[str]:
    gaps: list[str] = []
    if opp.fresh_repo_required:
        gaps.append(
            "FRESH REPOSITORY REQUIRED: Do not submit or extend pre-existing commits — build a brand-new "
            "repository during the official competition window using your architectural experience."
        )
    if project is None:
        gaps.append(
            "No existing repository directly matches this competition domain — scope a new greenfield prototype "
            "using free/open-source Python or TypeScript tools."
        )
    else:
        if not direct_match:
            gaps.append(
                f"Low direct theme overlap: {project.name} does not natively cover all competition requirements; "
                f"build a dedicated prototype/adapter rather than pitching unrelated existing features."
            )
        gaps.extend(project.verified_gaps)

    text = f"{opp.title} {opp.summary} {' '.join(opp.deliverables)}".lower()
    if "forge" in text or "atlassian" in text:
        gaps.append("Build an Atlassian Forge app integration using Forge CLI and connect it to the selected workflow")
    if any(k in text for k in ("zindi", "drivendata", "submission.csv", "dataset", "prediction", "benchmark")):
        gaps.append("Develop and validate a reproducible ML training + inference pipeline against the official competition dataset and evaluation metric")
    if any(k in text for k in ("demo video", "video", "reel", "short film")):
        gaps.append("Record an authentic 2–3 minute live walkthrough or output demo showing real implemented behavior")
    if any(k in text for k in ("pitch", "startup", "entrepreneurship", "idea")):
        gaps.append("Prepare a concise 5–7 slide pitch deck covering problem, verified prototype evidence, target users, and free/sustainable unit economics")
    if "team required" in opp.team_requirement.lower():
        gaps.append(f"Form a compliant team ({opp.team_requirement}) before registering, since solo entries are not allowed")
    return gaps


def _build_quiz_pack(opp: Opportunity, deadline_display: str) -> Opportunity:
    opp.recommended_project = "N/A (Online Quiz / Assessment)"
    opp.project_reasoning = (
        "Online timed knowledge assessment — no codebase submission, repository extension, or startup pitch deck is required."
    )
    improvements = [
        "Review core AI/ML concepts, prompt engineering, and safety fundamentals relevant to the quiz syllabus",
        "Verify exact quiz window, proctoring rules, and single-attempt timing on the official page",
    ]
    opp.required_improvements = improvements
    opp.application_pack = {
        "official_registration_link": opp.official_url or opp.url,
        "verified_eligibility": opp.eligibility_verified,
        "deadline_with_timezone": deadline_display,
        "entry_fee": opp.entry_fee,
        "project_recommendation": "N/A — Online quiz/assessment (no software project submission required).",
        "required_improvements": improvements,
        "draft_project_description": "N/A — Online quiz format requires completing the assessment directly rather than submitting a project repository.",
        "draft_application_answers": {
            "1_applicant_background": (
                f"18-year-old {USER_PROFILE['degree']} undergraduate in {USER_PROFILE['country']} "
                "building practical AI/ML and software engineering projects."
            ),
        },
        "pitch_outline": [],
        "submission_checklist": [
            f"[ ] Open official quiz page manually: {opp.official_url or opp.url}",
            f"[ ] Confirm eligibility ({opp.eligibility_verified}), quiz window/deadline ({deadline_display}), and entry fee ({opp.entry_fee})",
            "[ ] Review rules/proctoring terms and register manually (agent never auto-registers)",
        ],
    }
    return opp


def enrich_with_application_pack(opp: Opportunity) -> Opportunity:
    """Populate project recommendation, reasoning, improvements, and draft application package."""
    deadline_display = (
        f"{opp.deadline_signal} ({opp.deadline_timezone})"
        if opp.deadline_timezone and opp.deadline_timezone not in opp.deadline_signal
        else opp.deadline_signal
    )

    if opp.category == "AI/ML Quiz" and opp.classification not in (
        CLASSIFICATION_NOT_ELIGIBLE,
        CLASSIFICATION_DEADLINE_PASSED,
    ):
        return _build_quiz_pack(opp, deadline_display)

    project, direct_match = _select_project(opp)
    if project is None:
        opp.recommended_project = "New Build (No direct match among 4 repos)"
        opp.project_reasoning = (
            "None of the 4 existing repositories directly targets this domain; recommend building a focused, "
            "standalone prototype from scratch if you decide to enter."
        )
    elif opp.fresh_repo_required:
        opp.recommended_project = f"Fresh Build (experience from {project.name})"
        opp.project_reasoning = (
            f"Official rules require a fresh repository written during the competition window — do NOT extend or "
            f"re-submit commits from {project.name} ({project.repo_url}). Use architectural patterns from {project.name} "
            f"({project.tech_stack}) to build a clean new repository from scratch."
        )
    elif direct_match:
        opp.recommended_project = project.name
        opp.project_reasoning = (
            f"{project.name} ({project.repo_url}) aligns directly with this competition's focus on "
            f"{opp.category or 'AI/software innovation'}. Implemented stack: {project.tech_stack}. "
            f"Verified foundation: {project.verified_summary}"
        )
    else:
        opp.recommended_project = f"Adaptable Base: {project.name} (low overlap)"
        opp.project_reasoning = (
            f"Partial/low domain overlap; {project.name} ({project.repo_url}) is only a reference foundation "
            f"({project.tech_stack}) and requires a dedicated competition-specific module."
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

    gap_note = improvements[0] if improvements else "Complete final competition packaging"

    if project is None:
        draft_description = (
            f"Proposed fresh student-built prototype for '{opp.title}' using free/open-source AI and software tooling. "
            f"No pre-existing repository matches this theme; scope a minimal verifiable MVP with tests and README before submission."
        )
        arch_answer = (
            "Propose a clean, free-first open-source implementation tailored to the competition deliverables "
            f"({', '.join(opp.deliverables) if opp.deliverables else 'working prototype, repository, and demo'})."
        )
        solution_pitch = "2. Live Solution (New MVP): Build and demo a scoped greenfield prototype built specifically for this track."
        tech_pitch = "3. Technical Architecture: Keep stack open-source, reproducible, and verifiable with automated tests."
        diff_pitch = "4. Differentiation & Verification: Present concrete benchmark/test results measured during the competition."
        domain_label = opp.category or "applied AI/software engineering"
        project_label = "a fresh competition build"
    elif opp.fresh_repo_required:
        draft_description = (
            f"Fresh competition build for '{opp.title}' authored strictly during the official build window in a new "
            f"public repository (compliant with commit-history rules; no pre-existing commits from {project.name} reused).\n\n"
            f"Prior engineering patterns informing this fresh build ({project.tech_stack}):\n"
            + "\n".join(f"- Experience from {project.name}: {feat}" for feat in project.verified_features[:3])
        )
        arch_answer = (
            f"We will create a brand-new open-source repository during the build window using proven engineering "
            f"patterns ({project.tech_stack}), automated evaluations, and explicit guardrails—without copying pre-existing commits."
        )
        solution_pitch = f"2. Live Solution (Fresh Build): Demo the new competition-window build (inspired by lessons from {project.name}, written fresh)."
        tech_pitch = f"3. Technical Architecture: Walk through the new repo's stack ({project.tech_stack}), evals, and safety guardrails."
        diff_pitch = "4. Differentiation & Verification: Show baseline vs improved eval scores and clean commit history from the build window."
        domain_label = project.domain
        project_label = f"a fresh build informed by {project.name}"
    else:
        verified_bullets = "\n".join(f"- {feat}" for feat in project.verified_features)
        draft_description = (
            f"{project.name} is an open, student-built {project.domain} project ({project.tech_stack}) "
            f"hosted at {project.repo_url}. {project.verified_summary}\n\n"
            f"Implemented & verified capabilities:\n{verified_bullets}\n\n"
            f"Competition adaptation plan for '{opp.title}': {gap_note}. "
            f"(Only features present in the repository or added and verified prior to submission should be claimed.)"
        )
        arch_answer = (
            f"{project.name} uses {project.tech_stack}. Current verified components include: "
            + "; ".join(project.verified_features[:3])
            + "."
        )
        solution_pitch = f"2. Live Solution ({project.name}): Show implemented workflow from {project.repo_url} (no mockups presented as finished features)."
        tech_pitch = f"3. Technical Architecture: Walk through {project.tech_stack} and reliability/safety/test guardrails."
        diff_pitch = f"4. Differentiation & Verification: Highlight concrete implemented components ({project.verified_features[0]})."
        domain_label = project.domain
        project_label = project.name

    draft_answers = {
        "1_problem_statement": (
            f"Users face fragmented, costly, or unverified AI workflows in {domain_label}. "
            f"This entry addresses that problem with a free-first, reproducible, open-source architecture."
        ),
        "2_solution_and_architecture": arch_answer,
        "3_competition_fit": (
            f"For '{opp.title}', we are preparing {project_label} to deliver the required outputs "
            f"({', '.join(opp.deliverables) if opp.deliverables else 'working prototype, repository, and demo'}) "
            f"while maintaining verifiable tests and transparent documentation."
        ),
        "4_applicant_background": (
            f"18-year-old {USER_PROFILE['degree']} undergraduate in {USER_PROFILE['country']} "
            f"({USER_PROFILE['participation_preference']}), building practical AI/ML and automation tools with open-source stacks."
        ),
    }

    pitch_outline = [
        f"1. Hook & Problem: Concrete user pain point in {domain_label} relevant to '{opp.title}'.",
        solution_pitch,
        tech_pitch,
        diff_pitch,
        f"5. Pre-Submission Roadmap: Address key requirement ({gap_note}) and explain free-tier sustainability.",
    ]

    checklist = [
        f"[ ] Open official registration & rules page manually: {opp.official_url or opp.url}",
        f"[ ] Confirm eligibility ({opp.eligibility_verified}), deadline ({deadline_display}), and entry fee ({opp.entry_fee})",
        f"[ ] Review IP, licensing, and publicity terms personally: {opp.terms_and_ip}",
        f"[ ] Complete top preparation step: {gap_note}",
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
