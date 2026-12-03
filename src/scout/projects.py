"""Verified applicant profile and public GitHub repository-grounded project catalog."""

from __future__ import annotations

import re
from dataclasses import dataclass

USER_PROFILE = {
    "age": 18,
    "country": "India",
    "degree": "B.Tech Artificial Intelligence and Machine Learning",
    "level": "Undergraduate student",
    "participation_preference": "Solo preferred; team acceptable when required",
    "budget_policy": "Zero registration fees; free and open-source tools only",
    "interests": [
        "AI/ML",
        "Software development",
        "Automation",
        "Innovation",
        "Entrepreneurship",
        "Open source",
        "Research & technology challenges",
        "Project showcase",
    ],
}


@dataclass(frozen=True)
class ProjectProfile:
    """Repository-verified summary of one of the user's existing public projects."""

    name: str
    repo_url: str
    domain: str
    tech_stack: str
    verified_summary: str
    verified_features: tuple[str, ...]
    verified_gaps: tuple[str, ...]
    strong_terms: tuple[str, ...]
    supporting_terms: tuple[str, ...]
    best_categories: tuple[str, ...]


PROJECTS: dict[str, ProjectProfile] = {
    "STUDY-MATE": ProjectProfile(
        name="STUDY-MATE",
        repo_url="https://github.com/kabeesh395-oss/STUDY-MATE",
        domain="EdTech & AI-assisted exam preparation",
        tech_stack="Android (Kotlin, Jetpack Compose), Room DB, Firebase Auth, Gemini API (Retrofit)",
        verified_summary=(
            "Native Android study companion built with Kotlin and Jetpack Compose that organizes subjects, "
            "uploaded notes, and question papers with local Room storage and Gemini-assisted study workflows."
        ),
        verified_features=(
            "Kotlin + Jetpack Compose mobile UI covering Home, Upload Notes, Exam Mode, Flashcards, Quiz, Revision Planner, Question Paper Bank, Smart Search, Dashboard Analytics, and Gamification screens",
            "Local persistence via Room database (AppDatabase, AppDao, Subject/Unit/Note/Flashcard/Quiz/QuestionPaper entities)",
            "Document ingestion and subject organization workflow in StudyRepository (processAndSaveUploadedDocuments)",
            "Firebase Authentication integration (Login, SignUp, ForgotPassword) and Gemini API Retrofit client",
        ),
        verified_gaps=(
            "No README.md exists on the GitHub repository yet (currently returns 404) — write architecture, setup, and screenshots README before submitting",
            "Automated tests are still starter templates (ExampleUnitTest.kt only asserts 2 + 2 == 4) — add real ViewModel/Repository unit tests",
            "Provide a pre-built release APK, live walkthrough video, and clear documentation of Gemini API fallback/offline behavior",
        ),
        strong_terms=(
            "education",
            "edtech",
            "learning",
            "study",
            "exam",
            "flashcard",
            "literacy",
            "tutor",
            "classroom",
            "curriculum",
            "k-12",
        ),
        supporting_terms=("quiz", "academic", "notes", "android", "kotlin", "gemini"),
        best_categories=("EdTech", "Student Innovation", "AI/ML", "Project Showcase"),
    ),
    "Career Hub": ProjectProfile(
        name="Career Hub",
        repo_url="https://github.com/kabeesh395-oss/career",
        domain="Career readiness, employability, and skill development",
        tech_stack="React 18 + Vite (TypeScript), Node.js + Express + SQLite, Android (Kotlin/Compose), CI + test suites",
        verified_summary=(
            "Full-stack career-readiness platform spanning a React/Vite web client, TypeScript/Express/SQLite backend, "
            "and Kotlin Android app for resume parsing, job matching, interview practice, and readiness analytics."
        ),
        verified_features=(
            "Multi-platform codebase: React 18/Vite web client (client/), Express + SQLite API (server/), and Jetpack Compose Android app (app/)",
            "Implemented modules for PDF resume extraction (PdfResumeExtractor), resume parsing & bullet rewriting, job matching (JobMatcherEngine), conversational interview engine, and career audit/salary guidance",
            "Backend API architecture with auth, CORS, rate-limit, upload-validation middleware, AI queue persistence, and GitHub integration",
            "Documented architecture & security audits (ARCHITECTURE.md, AI_MODEL.md, EDGE_AI.md, PRIVACY.md, DEMO.md) plus server/client/Android test suites and GitHub Actions CI",
        ),
        verified_gaps=(
            "Edge AI (Snapdragon) benchmarking is explicitly marked pending in docs/DEMO.md — do not claim on-device NPU metrics unless measured",
            "Requires hosted live demo URL or recorded 3–5 minute walkthrough video for judges who cannot run local Node + Vite + Android builds",
            "Firebase sync requires local google-services.json configuration; prepare a zero-config demo mode or seeded SQLite demo",
        ),
        strong_terms=(
            "career",
            "employability",
            "resume",
            "recruitment",
            "hiring",
            "interview",
            "workforce",
            "job",
            "skills",
            "upskilling",
            "placement",
            "talent",
            "hrtech",
        ),
        supporting_terms=("productivity", "react", "typescript", "full-stack"),
        best_categories=("CareerTech", "Startup & Entrepreneurship", "Software Development", "AI/ML"),
    ),
    "BENXAUTOMATION": ProjectProfile(
        name="BENXAUTOMATION",
        repo_url="https://github.com/kabeesh395-oss/BENXAUTOMATION",
        domain="Automated video content creation, 2D mascot animation, and podcast-to-Shorts tooling",
        tech_stack="Python 3.11+, FastAPI, Pillow, NumPy, edge-tts, FFmpeg, Faster-Whisper/Ollama (AutoClip), Ruff, Pytest",
        verified_summary=(
            "Modular Python video-automation suite with an original 2D mascot animation engine, story-to-video "
            "narration pipeline, mathematical motion validation, and local podcast/livestream-to-Shorts clipping."
        ),
        verified_features=(
            "Original 2D mascot rig and animation engines (mascot_engine.py, stickman_engine.py, puppet_engine.py) with lip-sync visemes, blinks, and gestures",
            "Mathematical MotionValidator that measures inter-frame pixel deltas to reject static slideshows",
            "Story-to-animation pipeline with neural TTS (edge-tts), burned .srt/.vtt subtitles, i18n registry, and deterministic offline story catalog",
            "Podcast-to-Shorts AutoClip worker (Faster-Whisper transcription, Ollama highlight selection, FFmpeg 9:16 rendering) with private-upload and rights gates",
            "Production engineering setup: MIT license, Ruff linting, CodeRabbit config, GitHub Actions CI (Python 3.11/3.12), and 41 pytest test files",
        ),
        verified_gaps=(
            "Media rendering and FFmpeg-marked tests require FFmpeg/FFprobe installed on the host machine",
            "Attach 2–3 rendered sample MP4 clips (9:16 Short + 16:9 story) and real benchmark metrics (render time, MotionValidator scores) for judges",
            "Add a concise 1-page architecture diagram and live FastAPI/UI demo walkthrough",
        ),
        strong_terms=(
            "video",
            "creator",
            "media",
            "youtube",
            "shorts",
            "reel",
            "short film",
            "animation",
            "podcast",
            "audio",
            "speech",
            "subtitle",
            "dubbing",
            "generative media",
        ),
        supporting_terms=("storytelling", "ffmpeg", "multimodal", "creative"),
        best_categories=("CreatorTech", "Open Source", "AI/ML", "Automation"),
    ),
    "Personal AI OS": ProjectProfile(
        name="Personal AI OS",
        repo_url="https://github.com/kabeesh395-oss/automation",
        domain="Agentic AI orchestration, workflow automation, and approval-gated tooling",
        tech_stack="Node.js 20+ JARVIS orchestrator + Playwright (github.com/kabeesh395-oss/automation); Python 3.11 competition scout (github.com/kabeesh395-oss/AI-COMPETITION-SCOUT)",
        verified_summary=(
            "Public multi-agent automation ecosystem combining the Node.js JARVIS software-development orchestrator "
            "(github.com/kabeesh395-oss/automation) and the Python AI Competition Scout agent "
            "(github.com/kabeesh395-oss/AI-COMPETITION-SCOUT) with strict human-approval boundaries."
        ),
        verified_features=(
            "JARVIS multi-agent software orchestration workspace (github.com/kabeesh395-oss/automation) with protocol validation (core/protocol/validator.js), Node tests, and Playwright web/backend/Android acceptance suites",
            "AI Competition Scout (github.com/kabeesh395-oss/AI-COMPETITION-SCOUT): automated official competition discovery, eligibility verification, and repo-grounded application drafting",
            "Explicit approval-gated safety policy preventing autonomous external submissions, account logins, fee payments, or legal term acceptance",
        ),
        verified_gaps=(
            "github.com/kabeesh395-oss/automation currently lacks a public README.md and uses feature/jarvis-init as its default branch — merge/document main branch",
            "Any separate local-only personal executive prototype is unpublished — do not reference unpublished local code in public submissions unless published with verified tests and documentation",
            "Record an end-to-end demo video showing reproducible test runs and approval-gated agent workflows",
        ),
        strong_terms=(
            "agent",
            "agents",
            "agentic",
            "multi-agent",
            "orchestration",
            "autonomous",
            "workflow automation",
            "mcp",
            "evals",
            "guardrails",
            "copilot",
            "developer tool",
            "devtools",
        ),
        supporting_terms=(
            "artificial intelligence",
            "ai",
            "automation",
            "assistant",
            "llm",
            "genai",
            "generative ai",
            "rag",
            "ai safety",
            "forge",
        ),
        best_categories=("AI/ML", "Automation", "Open Source", "Hackathon"),
    ),
}


def compile_term_pattern(term: str) -> re.Pattern[str]:
    """Compile a boundary-aware regex for a project or eligibility keyword."""
    escaped = re.escape(term.lower())
    if term.lower() == "learning":
        return re.compile(
            r"(?<!machine\s)(?<!deep\s)(?<!reinforcement\s)(?<!transfer\s)(?<!federated\s)(?<![a-z0-9])learning(?![a-z0-9])",
            re.I,
        )
    return re.compile(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", re.I)


_PROJECT_PATTERNS: dict[str, tuple[list[re.Pattern[str]], list[re.Pattern[str]]]] = {
    name: (
        [compile_term_pattern(t) for t in proj.strong_terms],
        [compile_term_pattern(t) for t in proj.supporting_terms],
    )
    for name, proj in PROJECTS.items()
}


def score_projects(text: str) -> tuple[list[str], dict[str, int]]:
    """Score each of the 4 verified projects against competition text without substring bugs."""
    scores: dict[str, int] = {}
    for name, (strong_pats, support_pats) in _PROJECT_PATTERNS.items():
        strong_hits = sum(1 for p in strong_pats if p.search(text))
        support_hits = sum(1 for p in support_pats if p.search(text))
        pts = min(60, strong_hits * 16 + support_hits * 6)
        if pts > 0:
            scores[name] = pts
    ordered = [name for name, _ in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)]
    return ordered, scores
