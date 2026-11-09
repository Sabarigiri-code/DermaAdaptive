import json
from decimal import Decimal
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from app.models import SkinAnalysis, SkinFeature, ProgressRecord


def evaluate_feature_comparison(
    baseline_analysis: SkinAnalysis,
    current_analysis: SkinAnalysis
) -> Dict[str, Any]:
    """
    Compares current image-derived skin features with baseline reference.
    Delta = current - baseline.
    """
    base_features = {f.feature_name: float(f.feature_value) for f in baseline_analysis.features}
    curr_features = {f.feature_name: float(f.feature_value) for f in current_analysis.features}

    deltas: List[Dict[str, Any]] = []
    improved_count = 0
    worsened_count = 0

    all_keys = sorted(list(set(base_features.keys()) | set(curr_features.keys())))
    for key in all_keys:
        b_val = base_features.get(key, 0.0)
        c_val = curr_features.get(key, 0.0)
        diff = round(c_val - b_val, 4)

        if abs(diff) <= 0.02:
            direction = "stable"
        elif diff > 0.02:
            direction = "increased"
        else:
            direction = "decreased"

        # Context-aware clinical interpretation for cosmetic proxy features:
        # For hydration: increase is favorable.
        # For redness, oiliness, texture: decrease is favorable.
        if key == "hydration":
            if direction == "increased":
                improved_count += 1
            elif direction == "decreased":
                worsened_count += 1
        elif key in ("redness", "oiliness", "texture"):
            if direction == "decreased":
                improved_count += 1
            elif direction == "increased":
                worsened_count += 1

        deltas.append({
            "feature_name": key,
            "baseline_value": b_val,
            "current_value": c_val,
            "delta": diff,
            "direction": direction
        })

    # Overall progress status
    if improved_count > worsened_count:
        status = "improved"
    elif worsened_count > improved_count:
        status = "needs_adjustment"
    else:
        status = "maintained"

    days_elapsed = 0
    if baseline_analysis.created_at and current_analysis.created_at:
        days_elapsed = max(0, (current_analysis.created_at - baseline_analysis.created_at).days)

    return {
        "baseline_analysis_id": baseline_analysis.id,
        "baseline_date": baseline_analysis.created_at.isoformat() if baseline_analysis.created_at else None,
        "current_analysis_id": current_analysis.id,
        "current_date": current_analysis.created_at.isoformat() if current_analysis.created_at else None,
        "days_elapsed": days_elapsed,
        "deltas": deltas,
        "overall_status": status,
        "deltas_json": json.dumps(deltas)
    }


def record_progress(
    db: Session,
    user_id: int,
    previous_analysis: SkinAnalysis,
    current_analysis: SkinAnalysis
) -> ProgressRecord:
    """
    Creates and saves a ProgressRecord in the progress_records table.
    """
    comp = evaluate_feature_comparison(previous_analysis, current_analysis)
    rec = ProgressRecord(
        user_id=user_id,
        previous_analysis_id=previous_analysis.id,
        current_analysis_id=current_analysis.id,
        feature_deltas_json=comp["deltas_json"],
        days_elapsed=comp["days_elapsed"],
        overall_progress_status=comp["overall_status"],
        evaluation_notes=f"Progress evaluated across {comp['days_elapsed']} days."
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def get_user_progress_summary(db: Session, user_id: int) -> Dict[str, Any]:
    """
    Retrieves baseline vs latest analysis comparison and historical points.
    """
    analyses = (
        db.query(SkinAnalysis)
        .filter(SkinAnalysis.user_id == user_id)
        .order_by(SkinAnalysis.created_at.asc())
        .all()
    )

    if not analyses:
        return {
            "has_data": False,
            "analysis_count": 0,
            "message": "No skin analyses recorded yet. Upload a facial image to start longitudinal tracking."
        }

    baseline = analyses[0]
    latest = analyses[-1]
    analysis_count = len(analyses)

    # Build chronological historical points for charts
    history_points = []
    for a in analyses:
        f_map = {f.feature_name: float(f.feature_value) for f in a.features}
        history_points.append({
            "analysis_id": a.id,
            "date": a.created_at.isoformat() if a.created_at else None,
            "skin_type": a.detected_skin_type,
            "quality_score": float(a.quality_score),
            "features": f_map,
            "concerns": a.notes.split(",") if a.notes else []
        })

    if analysis_count == 1:
        return {
            "has_data": True,
            "analysis_count": 1,
            "baseline_analysis_id": baseline.id,
            "baseline_date": baseline.created_at.isoformat() if baseline.created_at else None,
            "latest_analysis_id": latest.id,
            "latest_date": latest.created_at.isoformat() if latest.created_at else None,
            "days_elapsed": 0,
            "deltas": [],
            "overall_status": "baseline_established",
            "message": "Baseline established. Additional analyses will unlock delta tracking and trend comparison.",
            "history_points": history_points
        }

    comp = evaluate_feature_comparison(baseline, latest)
    return {
        "has_data": True,
        "analysis_count": analysis_count,
        "baseline_analysis_id": baseline.id,
        "baseline_date": comp["baseline_date"],
        "latest_analysis_id": latest.id,
        "latest_date": comp["current_date"],
        "days_elapsed": comp["days_elapsed"],
        "deltas": comp["deltas"],
        "overall_status": comp["overall_status"],
        "message": f"Longitudinal evaluation across {comp['days_elapsed']} days across {analysis_count} analyses.",
        "history_points": history_points
    }
