"""End-to-end Playwright walkthrough & screenshot capture of all major CareerBridge pages.

Uses an isolated temporary database (`data/eval_screenshots.db`) and clearly labeled
evaluation fixture accounts (`is_test_fixture=True` / `[Evaluation Fixture]`) so
production data stays clean. Exercises live Nexus AI calls end-to-end.
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
SCREENSHOTS_DIR = ROOT / "screenshots"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)


def make_resume_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    lines = [
        "Evaluation Fixture Candidate — Full-Stack & Backend Track",
        "Skills: Python, FastAPI, PostgreSQL, React, TypeScript, Docker, Pytest",
        "Experience: Built REST APIs using Python and FastAPI backed by PostgreSQL.",
        "Project: Career Readiness Evidence API — Implemented JWT auth, file validation, and pytest suite.",
        "Project: Kubernetes Multi-Region Service Mesh — Designed cluster autoscaling.",
    ]
    y = 770
    for line in lines:
        c.drawString(48, y, line)
        y -= 22
    c.save()
    return buf.getvalue()


def make_diagram_png() -> bytes:
    img = Image.new("RGB", (640, 360), color=(248, 250, 252))
    d = ImageDraw.Draw(img)
    d.rectangle([30, 40, 220, 140], outline=(29, 78, 216), width=3, fill=(239, 246, 255))
    d.text((55, 80), "React + TypeScript UI", fill=(20, 24, 31))
    d.rectangle([250, 40, 440, 140], outline=(4, 120, 87), width=3, fill=(236, 253, 245))
    d.text((275, 80), "FastAPI + Python API", fill=(20, 24, 31))
    d.rectangle([470, 40, 610, 140], outline=(180, 83, 9), width=3, fill=(255, 251, 235))
    d.text((495, 80), "PostgreSQL DB", fill=(20, 24, 31))
    d.text((30, 200), "Verified Architecture Diagram: FastAPI REST API + PostgreSQL + Pytest", fill=(20, 24, 31))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def wait_for_http(url: str, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = httpx.get(url, timeout=2.0)
            if r.status_code < 500:
                return
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Timed out waiting for {url}")


def main() -> None:
    eval_db = ROOT / "data" / "eval_screenshots.db"
    if eval_db.exists():
        eval_db.unlink()

    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "backend")
    env["DATABASE_URL"] = f"sqlite:///{eval_db.as_posix()}"
    env["VITE_PROXY_TARGET"] = "http://127.0.0.1:8010"

    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8010"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    frontend_proc = subprocess.Popen(
        ["cmd", "/c", "npm", "--prefix", str(ROOT / "frontend"), "run", "preview", "--", "--port", "5175", "--host", "127.0.0.1"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    try:
        wait_for_http("http://127.0.0.1:8010/api/v1/system/health")
        wait_for_http("http://127.0.0.1:5175")

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.on("console", lambda msg: print("BROWSER CONSOLE:", msg.type, msg.text))
            page.on("pageerror", lambda err: print("BROWSER ERROR:", err))

            # 1. Landing / Auth Portal
            page.goto("http://127.0.0.1:5175", wait_until="networkidle")
            page.screenshot(path=str(SCREENSHOTS_DIR / "01_landing_auth.png"), full_page=True)

            # Register Evaluation Student via UI
            page.fill("#fullName", "Aarav Sharma (Eval Fixture)")
            page.fill("#email", "aarav.eval@example.edu")
            page.fill("#password", "EvalPass2026!")
            page.check('input[type="checkbox"]')
            page.click('button[type="submit"]')
            page.wait_for_selector("h1:has-text('Student Readiness Workspace')", timeout=15000)
            page.wait_for_load_state("networkidle")

            # Set Target Role on Dashboard
            page.fill("#targetRole", "Software Developers")
            page.fill("#headline", "B.Tech CS Candidate — Backend APIs & Distributed Systems")
            page.fill("#careerGoals", "Verify engineering readiness for backend roles with evidence-backed artifacts.")
            page.click('button:has-text("Save Profile")')
            page.wait_for_timeout(1200)
            page.screenshot(path=str(SCREENSHOTS_DIR / "02_student_dashboard.png"), full_page=True)

            # Seed real PDF resume + MD project doc + PNG architecture screenshot + GitHub via API token from localStorage
            token = page.evaluate("() => localStorage.getItem('cb_access_token')")
            headers = {"Authorization": f"Bearer {token}"}
            with httpx.Client(base_url="http://127.0.0.1:8010/api/v1", timeout=60, headers=headers) as api:
                api.post(
                    "/evidence/upload",
                    data={"kind": "resume", "title": "Eval Fixture Resume PDF"},
                    files={"file": ("eval_resume.pdf", make_resume_pdf(), "application/pdf")},
                ).raise_for_status()
                api.post(
                    "/evidence/upload",
                    data={"kind": "project_doc", "title": "Evidence API Architecture Spec"},
                    files={
                        "file": (
                            "architecture.md",
                            b"# Career Readiness Evidence API\nImplemented using Python, FastAPI, PostgreSQL, React, TypeScript, and Pytest unit tests.",
                            "text/markdown",
                        )
                    },
                ).raise_for_status()
                api.post(
                    "/evidence/upload",
                    data={"kind": "screenshot", "title": "System Architecture Diagram"},
                    files={"file": ("arch_diagram.png", make_diagram_png(), "image/png")},
                ).raise_for_status()

                # Analyze real Job Description
                job_res = api.post(
                    "/jobs/analyze",
                    json={
                        "job_title": "Backend Software Developer",
                        "employer_name": "Sample Evaluation Posting",
                        "description_text": (
                            "We are hiring a Backend Software Developer to build RESTful APIs in Python and FastAPI, "
                            "manage PostgreSQL databases, write comprehensive Pytest suites, containerize services with Docker, "
                            "and deploy workloads on AWS with CI/CD pipelines."
                        ),
                    },
                )
                job_res.raise_for_status()
                job_id = job_res.json()["job"]["id"]

                # Generate Interview Question + 2 Attempts for Comparison
                q_res = api.post(
                    "/interviews/questions/generate",
                    json={"job_target_id": job_id, "category": "technical_depth", "count": 2},
                )
                q_res.raise_for_status()
                qid = q_res.json()["questions"][0]["id"]
                api.post(
                    "/interviews/attempts/text",
                    json={
                        "question_id": qid,
                        "transcript": "I worked on a FastAPI project with PostgreSQL and wrote some tests.",
                    },
                ).raise_for_status()
                api.post(
                    "/interviews/attempts/text",
                    json={
                        "question_id": qid,
                        "transcript": (
                            "In my Evidence API project, I personally designed the FastAPI endpoints and PostgreSQL schema. "
                            "When query latency reached 420ms, I profiled SQLAlchemy queries and added an index, reducing "
                            "p95 response time to 68ms while achieving full pytest coverage across 9 test scenarios."
                        ),
                    },
                ).raise_for_status()

            # 3. Resume & Evidence Intelligence + Graph
            page.goto("http://127.0.0.1:5175/evidence", wait_until="networkidle")
            page.wait_for_timeout(1000)
            page.screenshot(path=str(SCREENSHOTS_DIR / "03_resume_evidence_graph.png"), full_page=True)

            # 4. Job Intelligence & Skill Gaps
            page.goto("http://127.0.0.1:5175/jobs", wait_until="networkidle")
            page.wait_for_timeout(1000)
            page.screenshot(path=str(SCREENSHOTS_DIR / "04_job_intelligence_gaps.png"), full_page=True)

            # 5. AI Interview Studio
            page.goto("http://127.0.0.1:5175/interview", wait_until="networkidle")
            page.wait_for_timeout(1000)
            page.screenshot(path=str(SCREENSHOTS_DIR / "05_ai_interview_studio.png"), full_page=True)

            # 6. Performance & Improvement Centre
            page.goto("http://127.0.0.1:5175/performance", wait_until="networkidle")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(SCREENSHOTS_DIR / "06_performance_centre.png"), full_page=True)

            # 7. Trust, Bias & Provenance (run live Nexus probe + bias audit)
            page.goto("http://127.0.0.1:5175/trust", wait_until="networkidle")
            page.click('button:has-text("Run Live Nexus Capability Probe")')
            page.click('button:has-text("Run Counterfactual Bias Test")')
            page.wait_for_timeout(7000)
            page.screenshot(path=str(SCREENSHOTS_DIR / "08_trust_bias_provenance.png"), full_page=True)

            # 8. Mentor Workspace (Sign up Mentor & review Student dossier + TTS spoken feedback)
            page.click('button[aria-label="Sign out"]')
            page.wait_for_timeout(500)
            page.fill("#fullName", "Dr. Meera Iyer (Mentor)")
            page.select_option("#role", "mentor")
            page.fill("#email", "mentor.eval@example.edu")
            page.fill("#password", "MentorPass2026!")
            page.check('input[type="checkbox"]')
            page.click('button[type="submit"]')
            page.wait_for_selector("h1:has-text('Mentor Review & Coaching Workspace')", timeout=15000)
            page.wait_for_timeout(1500)

            page.fill(
                'textarea[placeholder*="Provide concrete guidance"]',
                "Strong improvement between Attempt 1 and Attempt 2. Your FastAPI and PostgreSQL evidence is solid; add Docker Compose and AWS deployment artifacts next.",
            )
            page.click('button:has-text("Record Mentor Review")')
            page.wait_for_timeout(4500)
            page.screenshot(path=str(SCREENSHOTS_DIR / "07_mentor_workspace.png"), full_page=True)

            browser.close()
        print("All 8 screenshots captured cleanly in", SCREENSHOTS_DIR)
    finally:
        backend_proc.terminate()
        frontend_proc.terminate()
        backend_proc.wait(timeout=5)
        frontend_proc.wait(timeout=5)
        if eval_db.exists():
            eval_db.unlink()


if __name__ == "__main__":
    main()
