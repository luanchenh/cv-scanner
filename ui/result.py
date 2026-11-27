"""Trình bày điểm và trạng thái từng yêu cầu trong JD."""

from html import escape

import streamlit as st

from core.matching.scoring import EXPERIENCE_WEIGHT, PROJECT_WEIGHT, SKILL_WEIGHT


def render_score_summary(scores: dict[str, float | None]) -> None:
    with st.container(key="score_panel"):
        total = scores["overall_score"]
        if total is None:
            st.markdown("**Điểm tổng**")
            st.caption("Chưa đủ dữ liệu để tính điểm tổng.")
        else:
            st.metric("Điểm tổng", f"{total:g}/100")
            st.progress(total / 100)

        rows = []
        for label, key, weight in (
            ("Kỹ năng", "skill_score", SKILL_WEIGHT),
            ("Kinh nghiệm", "experience_score", EXPERIENCE_WEIGHT),
            ("Dự án", "project_score", PROJECT_WEIGHT),
        ):
            score = scores[key]
            value = "Chưa đủ dữ liệu" if score is None else f"{score:.2f}/100"
            rows.append(f"<dt>{label} · {weight:.0%}</dt><dd>{value}</dd>")

        st.html(f'<dl class="workspace-score-breakdown">{"".join(rows)}</dl>')


def _render_requirements(match_result: dict[str, list[str]]) -> None:
    groups = []
    for label, key in (("Bắt buộc", "required"), ("Ưu tiên", "preferred"), ("Khác", "other")):
        skills = match_result[f"{key}_skills"]
        if not skills:
            continue

        matched = set(match_result[f"matched_{key}"])
        rows = []
        for skill in skills:
            if skill in matched:
                status = '<span class="workspace-status-found">Tìm thấy trong CV</span>'
            else:
                status = '<span class="workspace-status-unknown">Chưa tìm thấy</span>'
            rows.append(f'<tr><th scope="row">{escape(skill)}</th><td>{status}</td></tr>')

        groups.append(
            f"""
            <tbody>
              <tr class="workspace-requirement-group">
                <th scope="rowgroup" colspan="2">{label} · Khớp {len(matched)}/{len(skills)}</th>
              </tr>
              {"".join(rows)}
            </tbody>
            """
        )

    if groups:
        st.html(
            f"""
            <div class="workspace-table-region" role="region" tabindex="0"
                 aria-label="Yêu cầu kỹ năng trong JD">
              <table class="workspace-evidence-table" aria-label="Yêu cầu kỹ năng trong JD">
                <thead>
                  <tr><th scope="col">Kỹ năng trong JD</th><th scope="col">Trạng thái</th></tr>
                </thead>
                {"".join(groups)}
              </table>
            </div>
            """
        )


def render_skill_requirements(match_result: dict[str, list[str]]) -> None:
    _render_requirements(match_result)
    if match_result["job_skills"]:
        st.html(
            '<p class="workspace-note">Trạng thái phản ánh kỹ năng nhận diện được trong CV. '
            'Người dùng cần xác minh lại các kết quả sau phân tích.</p>'
        )
