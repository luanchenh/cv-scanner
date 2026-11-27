"""
R = số bắt buộc khớp / tổng bắt buộc
P = số ưu tiên khớp  / tổng ưu tiên

điểm_cơ_bản = 100 × (0.75 × R + 0.25 × P)
thưởng      = min(số_skill_thừa × 1, 5)        # tối đa +5 điểm
điểm        = min(điểm_cơ_bản + thưởng, 100)

"""

SKILL_WEIGHT = 0.70
EXPERIENCE_WEIGHT = 0.20
PROJECT_WEIGHT = 0.10


def calculate_score(
    match_result: dict,
) -> dict:

    matched_required = match_result["matched_required"]
    required_skills = match_result["required_skills"]

    matched_preferred = match_result["matched_preferred"]
    preferred_skills = match_result["preferred_skills"]

    extra_skills = match_result["extra_skills"]

    if required_skills:
        R = len(matched_required) / len(required_skills)
    else:
        R = 1.0

    
    if preferred_skills:
        P = len(matched_preferred) / len(preferred_skills)
    else:
        P = 0.0

    if not preferred_skills:
        base_score = 100 * R
    elif not required_skills:
        base_score = 100 * P
    else:
        base_score = 100 * (0.75 * R + 0.25 * P)

    bonus = min(len(extra_skills) * 1, 5)

    score = min(base_score + bonus, 100)

    if R < 0.5:
        score = min(score, 60)

    score = round(score, 2)


    return {
        "required_ratio": round(R * 100, 2),
        "preferred_ratio": round(P * 100, 2),
        "base_score": round(base_score, 2),
        "bonus": bonus,
        "final_score": score,
        
    }


def _scale_similarity(
    similarity: float | None,
    low: float,
    high: float,
) -> float | None:

    if similarity is None:
        return None

    ratio = (similarity - low) / (high - low)
    return 100 * min(1.0, max(0.0, ratio))


def calculate_overall_score(
    skill_score: float | None,
    semantic_result: dict[str, float | None],
    *,
    low: float,
    high: float,
) -> dict[str, float | None]:

    if not -1 <= low < high <= 1:
        raise ValueError("Cần thỏa mãn -1 <= low < high <= 1")

    experience_score = _scale_similarity(
        semantic_result["experience_similarity"],
        low,
        high,
    )

    project_score = _scale_similarity(
        semantic_result["project_similarity"],
        low,
        high
    )

    overall_score = None

    if (
        skill_score is not None
        and experience_score is not None
        and project_score is not None
    ):
        overall_score = round(
            SKILL_WEIGHT * skill_score
            + EXPERIENCE_WEIGHT * experience_score
            + PROJECT_WEIGHT * project_score,
            2,
        )

    return {
        "skill_score": skill_score,
        "experience_score": experience_score,
        "project_score": project_score,
        "overall_score": overall_score,
    }
