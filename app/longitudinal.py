import json
import os
from decimal import Decimal
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.orm import Session
from app.models import SkinAnalysis, SkinFeature, ProgressRecord, as_utc, utc_iso

DEFAULT_UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"


def get_upload_dir() -> Path:
    """Return the configured upload directory (env UPLOAD_DIR or project uploads/)."""
    configured = (os.getenv("UPLOAD_DIR") or "").strip()
    return Path(configured) if configured else DEFAULT_UPLOAD_DIR


def resolve_safe_upload_path(raw_path: str, upload_dir: Optional[Path] = None) -> Optional[Path]:
    """
    Resolve a stored image_file_path safely inside upload_dir.
    Returns None for traversal attempts, symlinks escaping upload_dir, null bytes,
    sentinel values, or paths outside upload_dir.
    """
    if not raw_path or "\x00" in raw_path:
        return None
    cleaned = raw_path.strip()
    if not cleaned or cleaned.lower() == "uploads/in-memory":
        return None

    base_dir = (upload_dir or get_upload_dir()).resolve(strict=False)
    normalized = cleaned.replace("\\", "/")

    # Reject Windows drive-letter paths unless they resolve strictly inside base_dir
    raw_candidate = Path(cleaned)
    if raw_candidate.is_absolute() or (len(cleaned) >= 2 and cleaned[1] == ":"):
        candidate = raw_candidate
    else:
        rel = normalized
        if rel.lower().startswith("uploads/"):
            rel = rel[len("uploads/"):]
        if not rel or rel.startswith("/"):
            return None
        candidate = base_dir / rel

    # Reject symlinks along candidate path inside base_dir
    try:
        if candidate.is_symlink():
            return None
    except OSError:
        return None

    resolved = candidate.resolve(strict=False)
    if resolved == base_dir or not resolved.is_relative_to(base_dir):
        return None

    # Double-check intermediate parents between resolved and base_dir for symlinks
    cur = candidate
    while True:
        try:
            if cur.is_symlink():
                return None
        except OSError:
            return None
        if cur.parent == cur:
            break
        cur_resolved = cur.resolve(strict=False)
        if cur_resolved == base_dir:
            break
        cur = cur.parent

    return resolved


def get_analysis_photo_status(raw_path: Optional[str], upload_dir: Optional[Path] = None) -> Tuple[bool, str]:
    """Classify an analysis record's photo state without exposing filesystem paths."""
    cleaned = (raw_path or "").strip()
    if not cleaned:
        return False, "deleted"
    if cleaned.lower() == "uploads/in-memory":
        return False, "in_memory"
    safe_path = resolve_safe_upload_path(cleaned, upload_dir=upload_dir)
    if safe_path is None:
        return False, "unsafe"
    if safe_path.is_file():
        return True, "stored"
    return False, "missing"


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
        days_elapsed = max(0, (as_utc(current_analysis.created_at) - as_utc(baseline_analysis.created_at)).days)

    return {
        "baseline_analysis_id": baseline_analysis.id,
        "baseline_date": utc_iso(baseline_analysis.created_at) or None,
        "current_analysis_id": current_analysis.id,
        "current_date": utc_iso(current_analysis.created_at) or None,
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
        has_photo, photo_status = get_analysis_photo_status(a.image_file_path)
        history_points.append({
            "analysis_id": a.id,
            "date": utc_iso(a.created_at) or None,
            "skin_type": a.detected_skin_type,
            "quality_score": float(a.quality_score),
            "features": f_map,
            "concerns": a.notes.split(",") if a.notes else [],
            "has_photo": has_photo,
            "photo_status": photo_status,
        })

    if analysis_count == 1:
        return {
            "has_data": True,
            "analysis_count": 1,
            "baseline_analysis_id": baseline.id,
            "baseline_date": utc_iso(baseline.created_at) or None,
            "latest_analysis_id": latest.id,
            "latest_date": utc_iso(latest.created_at) or None,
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
