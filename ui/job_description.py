"""Ô nhập JD và các mô tả công việc mẫu tiếng Anh."""

from textwrap import dedent

import streamlit as st

_JOB_DESCRIPTION_KEY = "job_description"

_SAMPLE_JOBS = {
    "Full-Stack Software Engineer": """
        Full-Stack Software Engineer
        Employment type: Full-time

        About the Role
        Join a team building internal tools for logistics operations. You will own web features
        from the first workflow discussion through testing, deployment, and support.

        Responsibilities
        - Build a portal that flags delayed shipments and replaces manual spreadsheet handoffs.
        - Develop Python endpoints and JavaScript dashboards that help staff track exceptions.
        - Improve reporting filters and investigate slow database queries.
        - Test new workflows and document releases and rollback procedures.

        Requirements
        - Hands-on experience building web applications with Python and JavaScript.
        - Experience developing frontend components with React.
        - Ability to translate an operations workflow into a maintainable web feature.

        Preferred Qualifications
        - Experience with FastAPI, PostgreSQL, or Docker.
        - Familiarity with GitHub Actions for automated builds and releases.

        What We Offer
        - A hybrid work schedule, regular code reviews, and time for professional development.

        How to Apply
        Submit a CV and a short description of a web feature or project you helped deliver.
    """,
    "Junior Software Developer": """
        Junior Software Developer
        Employment type: Full-time

        About the Role
        Help a small product team improve enrollment tools for training programs. You will work
        with an experienced developer to turn staff feedback into small, testable improvements.

        Responsibilities
        - Automate checks for incomplete enrollment records and summarize results for staff.
        - Improve browser-based registration forms with clear inline validation messages.
        - Maintain a workshop attendance dashboard and verify that its filters work correctly.
        - Reproduce issues from support tickets and document steps for verifying fixes.

        Requirements
        - Ability to write small Python scripts and modify browser behavior with JavaScript.
        - Experience from coursework, an internship, or a personal software project.
        - Ability to explain how you investigated a bug or verified a change.

        Preferred Qualifications
        - Familiarity with Git or Docker in a shared development environment.
        - Exposure to Playwright for browser testing.

        What We Offer
        - Pairing sessions, regular feedback, and a structured onboarding plan.

        How to Apply
        Submit a CV and describe a small tool or bug fix you worked on.
    """,
    "Java Backend Engineer": """
        Java Backend Engineer
        Employment type: Full-time

        About the Role
        Build backend services that help field teams track maintenance requests. The role focuses
        on reliable status updates, predictable releases, and clear operational diagnostics.

        Responsibilities
        - Build service endpoints that track work orders from creation through completion.
        - Make status updates resilient to transient failures by handling retries safely.
        - Add structured logs and alerts for failures, and investigate recurring incidents.
        - Package the service for local development and document how to reproduce failures.

        Requirements
        - Experience building backend services with Java and Spring Boot.
        - Ability to test request validation and troubleshoot failures in a service.
        - Ability to describe trade-offs in a retry or incident recovery design.

        Preferred Qualifications
        - Experience packaging or running applications with Docker.
        - Familiarity with Kubernetes deployments and service monitoring.

        What We Offer
        - Flexible working hours, shared on-call responsibilities, and technical mentoring.

        How to Apply
        Submit a CV and describe a backend service or reliability improvement you delivered.
    """,
}


def _load_sample_job(text: str) -> None:
    st.session_state[_JOB_DESCRIPTION_KEY] = dedent(text).strip()


def render_job_description() -> str:
    st.caption("JD mẫu tiếng Anh")
    with st.container(horizontal=True, gap="small"):
        for title, text in _SAMPLE_JOBS.items():
            st.button(title, key=f"sample_jd_{title}", on_click=_load_sample_job, args=(text,))

    return st.text_area(
        "Mô tả công việc (JD)",
        key=_JOB_DESCRIPTION_KEY,
        height=176,
        placeholder="Chọn JD mẫu hoặc dán mô tả công việc của bạn…",
        label_visibility="collapsed",
    )
