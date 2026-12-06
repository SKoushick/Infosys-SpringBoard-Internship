"""
Transactional Service Layer for Phase 2 Learning Platform.
Implements:
1. Safe transactional learning-path deletion (delete_goal_path).
2. Safe transactional learning-goal deletion (delete_learning_goal).
3. Resilient, idempotent video heartbeat recording (record_talk_heartbeat).
"""

import time
import random
import uuid
import logging
from datetime import timedelta
from typing import Optional, Dict, Any, Union, Sequence, List, Set

from django.db import transaction, models, IntegrityError, OperationalError
from django.utils import timezone
from django.contrib.auth import get_user_model

from .models import (
    LearningGoal,
    GoalPath,
    GoalPathItem,
    TalkProgress,
    TalkProgressHeartbeatEvent,
    UserInteraction,
    UserFeedback,
)

logger = logging.getLogger(__name__)
User = get_user_model()

MAX_HEARTBEAT_DWELL_INCREMENT = 300
HEARTBEAT_BURST_WINDOW_SECONDS = 10
HEARTBEAT_BURST_MAX_EVENTS = 5
HEARTBEAT_BURST_MAX_DWELL = 600


def _talk_exists_in_catalog(talk_id: int) -> bool:
    """
    Verify talk existence using lightweight Layer A CatalogService without triggering ML init.
    Returns True if the catalog is unavailable or if the talk exists in the catalog.
    """
    try:
        from apps.talks.catalog import get_catalog_service

        catalog = get_catalog_service()
        if catalog and catalog.is_ready:
            return catalog.get_talk_by_id(talk_id) is not None
    except Exception:
        return True
    return True


# ==============================================================================
# Domain Exceptions
# ==============================================================================

class LearningServiceError(Exception):
    """Base exception for learning service errors."""
    pass


class GoalPathNotFoundError(LearningServiceError):
    """Raised when a requested GoalPath does not exist or is inaccessible."""
    pass


class LearningGoalNotFoundError(LearningServiceError):
    """Raised when a requested LearningGoal does not exist or is inaccessible."""
    pass


class GoalAccessDeniedError(LearningServiceError):
    """Raised when a user attempts to access or modify resources owned by another user."""
    pass


class InvalidHeartbeatError(LearningServiceError):
    """Raised when heartbeat telemetry contains invalid parameters."""
    pass


class HeartbeatConflictError(LearningServiceError):
    """Raised when a client_event_id is reused with a conflicting payload."""
    pass


class HeartbeatRateLimitError(LearningServiceError):
    """Raised when heartbeat telemetry exceeds burst rate limits."""
    pass


class InvalidFeedbackError(LearningServiceError):
    """Raised when user feedback/interaction parameters are invalid."""
    pass


# ==============================================================================
# Helper / Validation Functions
# ==============================================================================

def _resolve_user_id(user: Any) -> int:
    """Extract integer user ID from User instance or int."""
    if hasattr(user, "id"):
        return user.id
    if isinstance(user, int) and user > 0:
        return user
    raise ValueError(f"Invalid user specification: {user}")


def validate_dwell_increment(dwell_increment: Any) -> int:
    """
    Validate that dwell increment is a genuine positive Python integer in [1, MAX_HEARTBEAT_DWELL_INCREMENT].
    Strictly rejects bool (True/False), float (1.0), numeric strings ("15"), zero, negative values, and oversized spikes.
    """
    if type(dwell_increment) is not int or dwell_increment < 1:
        raise InvalidHeartbeatError(
            f"dwell_increment must be a genuine positive Python integer >= 1, got {dwell_increment!r} ({type(dwell_increment).__name__})"
        )
    if dwell_increment > MAX_HEARTBEAT_DWELL_INCREMENT:
        raise InvalidHeartbeatError(
            f"dwell_increment ({dwell_increment}s) exceeds maximum allowed per heartbeat ({MAX_HEARTBEAT_DWELL_INCREMENT}s)."
        )
    return dwell_increment


def validate_talk_id(talk_id: Any) -> int:
    """
    Validate that talk_id is a genuine positive Python integer >= 1.
    Strictly rejects bool (True/False), float (1.0), numeric strings ("15"), zero, and negative values.
    """
    if type(talk_id) is not int or talk_id < 1:
        raise InvalidHeartbeatError(
            f"talk_id must be a genuine positive Python integer >= 1, got {talk_id!r} ({type(talk_id).__name__})"
        )
    return talk_id


def validate_client_event_id(client_event_id: Any) -> str:
    """
    Validate that client_event_id is a valid, non-empty UUID string.
    Rejects missing, empty, whitespace-only, and malformed UUID values.
    """
    if not client_event_id or not isinstance(client_event_id, str) or not client_event_id.strip():
        raise InvalidHeartbeatError(
            "client_event_id is required and cannot be empty or pure whitespace."
        )
    trimmed = client_event_id.strip()
    try:
        val = uuid.UUID(trimmed)
    except (ValueError, AttributeError, TypeError):
        raise InvalidHeartbeatError(
            f"client_event_id must be a valid UUID string, got {client_event_id!r}"
        )
    return str(val)


# ==============================================================================
# Safe Path & Goal Deletion Services
# ==============================================================================

def _merge_single_progress_record(user_id: int, p: TalkProgress) -> TalkProgress:
    """
    Safely merge a path-specific TalkProgress record into general catalog progress.
    Preserves cumulative dwell time, highest completion percentage, latest timestamps,
    and valid ratings.
    """
    general = TalkProgress.objects.select_for_update().filter(
        user_id=user_id,
        talk_id=p.talk_id,
        goal_path__isnull=True,
    ).first()

    if general is None:
        # Create general progress with the path record's existing values
        general = TalkProgress.objects.create(
            user_id=user_id,
            talk_id=p.talk_id,
            goal_path=None,
            status=p.status,
            dwell_time_seconds=p.dwell_time_seconds,
            completion_percent=p.completion_percent,
            learner_rating=p.learner_rating,
            rated_at=p.rated_at,
            last_engaged_at=p.last_engaged_at,
            completed_at=p.completed_at,
        )
        return general

    # General progress already exists -> merge atomically
    general.dwell_time_seconds = general.dwell_time_seconds + p.dwell_time_seconds
    general.completion_percent = max(general.completion_percent, p.completion_percent)

    # Resolve status & completion
    if (
        general.completion_percent >= 100.0
        or general.status == "completed"
        or p.status == "completed"
    ):
        general.status = "completed"
        general.completion_percent = 100.0
        if not general.completed_at:
            general.completed_at = p.completed_at or timezone.now()
    elif general.completion_percent > 0.0 or general.dwell_time_seconds > 0:
        general.status = "in_progress"
        general.completed_at = None
    else:
        general.status = "not_started"
        general.completed_at = None

    # Resolve timestamps
    general.last_engaged_at = max(general.last_engaged_at, p.last_engaged_at)

    # Resolve rating & rated_at
    if p.learner_rating is not None and general.learner_rating is not None:
        # Both rated: pick latest rated_at
        if p.rated_at and general.rated_at:
            if p.rated_at > general.rated_at:
                general.learner_rating = p.learner_rating
                general.rated_at = p.rated_at
        elif p.rated_at and not general.rated_at:
            general.learner_rating = p.learner_rating
            general.rated_at = p.rated_at
    elif p.learner_rating is not None and general.learner_rating is None:
        general.learner_rating = p.learner_rating
        general.rated_at = p.rated_at or timezone.now()

    general.save()
    return general


def delete_goal_path(
    user: Any,
    path_id: int,
    *,
    max_retries: int = 3,
    backoff_base: float = 0.05,
) -> Dict[str, Any]:
    """
    Safely and transactionally delete a GoalPath.
    1. Validates user ownership.
    2. Locks the path and its associated TalkProgress records.
    3. Merges path-specific progress into general catalog progress without loss or double-counting.
    4. Deletes path-specific progress records.
    5. Deletes the GoalPath record.
    """
    user_id = _resolve_user_id(user)

    for attempt in range(max_retries):
        try:
            with transaction.atomic():
                path = GoalPath.objects.select_for_update().filter(id=path_id).first()
                if path is None:
                    raise GoalPathNotFoundError(f"GoalPath #{path_id} not found.")

                if path.goal.user_id != user_id:
                    raise GoalPathNotFoundError(
                        f"GoalPath #{path_id} not found or access denied."
                    )

                path_progress_list = list(
                    TalkProgress.objects.select_for_update().filter(goal_path=path)
                )

                # Merge each path-specific progress record into general progress
                for p in path_progress_list:
                    _merge_single_progress_record(user_id, p)

                # Delete all path-specific progress records
                TalkProgress.objects.filter(goal_path=path).delete()

                # Delete the GoalPath itself
                path.delete()

                return {
                    "path_id": path_id,
                    "deleted": True,
                    "merged_records_count": len(path_progress_list),
                }

        except OperationalError as exc:
            if "locked" in str(exc).lower() and attempt < max_retries - 1:
                sleep_time = backoff_base * (2 ** attempt) + random.uniform(0, 0.05)
                logger.warning(
                    "SQLite database locked in delete_goal_path (attempt %d/%d). Retrying in %.3fs...",
                    attempt + 1,
                    max_retries,
                    sleep_time,
                )
                time.sleep(sleep_time)
                continue
            raise


def delete_learning_goal(
    user: Any,
    goal_id: int,
    *,
    max_retries: int = 3,
    backoff_base: float = 0.05,
) -> Dict[str, Any]:
    """
    Safely and transactionally delete a LearningGoal and all its child GoalPaths.
    1. Validates user ownership.
    2. Locks the goal and all child paths.
    3. Safely merges progress across all child paths into general catalog progress.
    4. Deletes all child path progress records, child paths, and the goal.
    """
    user_id = _resolve_user_id(user)

    for attempt in range(max_retries):
        try:
            with transaction.atomic():
                goal = LearningGoal.objects.select_for_update().filter(id=goal_id).first()
                if goal is None:
                    raise LearningGoalNotFoundError(f"LearningGoal #{goal_id} not found.")

                if goal.user_id != user_id:
                    raise LearningGoalNotFoundError(
                        f"LearningGoal #{goal_id} not found or access denied."
                    )

                paths = list(goal.paths.select_for_update().all())
                total_merged = 0

                for path in paths:
                    path_progress_list = list(
                        TalkProgress.objects.select_for_update().filter(goal_path=path)
                    )
                    for p in path_progress_list:
                        _merge_single_progress_record(user_id, p)
                        total_merged += 1

                    TalkProgress.objects.filter(goal_path=path).delete()
                    path.delete()

                goal.delete()

                return {
                    "goal_id": goal_id,
                    "deleted": True,
                    "deleted_paths_count": len(paths),
                    "merged_records_count": total_merged,
                }

        except OperationalError as exc:
            if "locked" in str(exc).lower() and attempt < max_retries - 1:
                sleep_time = backoff_base * (2 ** attempt) + random.uniform(0, 0.05)
                logger.warning(
                    "SQLite database locked in delete_learning_goal (attempt %d/%d). Retrying in %.3fs...",
                    attempt + 1,
                    max_retries,
                    sleep_time,
                )
                time.sleep(sleep_time)
                continue
            raise


# ==============================================================================
# Resilient & Idempotent Heartbeat Recording
# ==============================================================================

def record_talk_heartbeat(
    user: Any,
    talk_id: int,
    goal_path_id: Optional[int] = None,
    dwell_increment: int = 15,
    client_event_id: Optional[str] = None,
    *,
    max_retries: int = 3,
    backoff_base: float = 0.05,
) -> Dict[str, Any]:
    """
    Record an idempotent video viewing heartbeat telemetry event.
    Requirements:
    - Stable, client-supplied event UUID (client_event_id).
    - Positive integer dwell increment >= 1.
    - Verified user and talk_id.
    - Path context verification: if goal_path_id is given, path must exist and belong to user.
      Never redirects a heartbeat to general progress if its specified path is deleted/missing.
    - Atomic persistence of heartbeat event and progress dwell time increment.
    - Idempotent deduplication on (user, client_event_id).
    - Rejects identical client_event_id with differing payload.
    - Retry wrapper on SQLite database-lock errors with exponential backoff.
    """
    user_id = _resolve_user_id(user)
    valid_talk_id = validate_talk_id(talk_id)
    valid_inc = validate_dwell_increment(dwell_increment)
    valid_client_id = validate_client_event_id(client_event_id)

    if not _talk_exists_in_catalog(valid_talk_id):
        raise InvalidHeartbeatError(f"Talk ID {valid_talk_id} does not exist in the catalog.")

    for attempt in range(max_retries):
        try:
            with transaction.atomic():
                # 1. Path ownership & membership validation (if path context is specified)
                if goal_path_id is not None:
                    path = GoalPath.objects.select_for_update().filter(id=goal_path_id).first()
                    if path is None:
                        raise GoalPathNotFoundError(
                            f"GoalPath #{goal_path_id} not found or has been deleted."
                        )
                    if path.goal.user_id != user_id:
                        raise GoalAccessDeniedError(
                            f"GoalPath #{goal_path_id} does not belong to user #{user_id}."
                        )
                    if path.items.exists() and not path.items.filter(talk_id=valid_talk_id).exists():
                        raise InvalidHeartbeatError(
                            f"Talk ID {valid_talk_id} is not assigned to GoalPath #{goal_path_id}."
                        )

                # 2. Check for existing event with this client_event_id for this user
                existing_event = TalkProgressHeartbeatEvent.objects.filter(
                    user_id=user_id,
                    client_event_id=valid_client_id,
                ).first()

                if existing_event is not None:
                    # Payload comparison
                    payload_matches = (
                        existing_event.talk_id == valid_talk_id
                        and existing_event.goal_path_id == goal_path_id
                        and existing_event.dwell_increment == valid_inc
                    )
                    if payload_matches:
                        # Idempotent replay: return existing progress without incrementing
                        progress = TalkProgress.objects.filter(
                            user_id=user_id,
                            talk_id=valid_talk_id,
                            goal_path_id=goal_path_id,
                        ).first()
                        return {
                            "status": "duplicate",
                            "progress": progress,
                            "event_id": str(existing_event.event_id),
                            "increment_applied": False,
                        }
                    else:
                        raise HeartbeatConflictError(
                            f"Heartbeat client_event_id '{valid_client_id}' already registered with different payload."
                        )

                # 2b. Per-(user, talk) burst throttle check on fresh events
                window_start = timezone.now() - timedelta(seconds=HEARTBEAT_BURST_WINDOW_SECONDS)
                recent_agg = TalkProgressHeartbeatEvent.objects.filter(
                    user_id=user_id,
                    talk_id=valid_talk_id,
                    created_at__gte=window_start,
                ).aggregate(
                    event_count=models.Count("event_id"),
                    total_dwell=models.Sum("dwell_increment"),
                )
                recent_count = recent_agg.get("event_count") or 0
                recent_dwell = recent_agg.get("total_dwell") or 0
                if (
                    recent_count >= HEARTBEAT_BURST_MAX_EVENTS
                    or (recent_dwell + valid_inc) > HEARTBEAT_BURST_MAX_DWELL
                ):
                    raise HeartbeatRateLimitError(
                        "Too many heartbeat telemetry updates in a short window. Please wait before sending more."
                    )

                # 3. Register heartbeat event
                try:
                    event = TalkProgressHeartbeatEvent.objects.create(
                        user_id=user_id,
                        client_event_id=valid_client_id,
                        talk_id=valid_talk_id,
                        goal_path_id=goal_path_id,
                        dwell_increment=valid_inc,
                    )
                except (IntegrityError, models.ProtectedError):
                    # Concurrent duplicate race caught by unique constraint
                    existing_event = TalkProgressHeartbeatEvent.objects.filter(
                        user_id=user_id,
                        client_event_id=valid_client_id,
                    ).first()
                    if existing_event is not None:
                        if (
                            existing_event.talk_id == valid_talk_id
                            and existing_event.goal_path_id == goal_path_id
                            and existing_event.dwell_increment == valid_inc
                        ):
                            progress = TalkProgress.objects.filter(
                                user_id=user_id,
                                talk_id=valid_talk_id,
                                goal_path_id=goal_path_id,
                            ).first()
                            return {
                                "status": "duplicate",
                                "progress": progress,
                                "event_id": str(existing_event.event_id),
                                "increment_applied": False,
                            }
                        raise HeartbeatConflictError(
                            f"Heartbeat client_event_id '{valid_client_id}' already registered with different payload."
                        )
                    raise

                # 4. Apply dwell increment to TalkProgress
                qs = TalkProgress.objects.filter(
                    user_id=user_id,
                    talk_id=valid_talk_id,
                    goal_path_id=goal_path_id,
                )
                now = timezone.now()

                if qs.exists():
                    # Atomic F-expression increment
                    qs.update(
                        dwell_time_seconds=models.F("dwell_time_seconds") + valid_inc,
                        last_engaged_at=now,
                    )
                    progress = qs.first()
                    if progress.status == "not_started":
                        progress.status = "in_progress"
                        progress.save(update_fields=["status"])
                else:
                    # First heartbeat: create new progress record
                    try:
                        progress = TalkProgress.objects.create(
                            user_id=user_id,
                            talk_id=valid_talk_id,
                            goal_path_id=goal_path_id,
                            dwell_time_seconds=valid_inc,
                            status="in_progress",
                            completion_percent=0.0,
                            last_engaged_at=now,
                        )
                    except IntegrityError:
                        # Concurrently created by another transaction
                        qs.update(
                            dwell_time_seconds=models.F("dwell_time_seconds") + valid_inc,
                            last_engaged_at=now,
                        )
                        progress = qs.first()

                return {
                    "status": "success",
                    "progress": progress,
                    "event_id": str(event.event_id),
                    "increment_applied": True,
                }

        except OperationalError as exc:
            if "locked" in str(exc).lower() and attempt < max_retries - 1:
                sleep_time = backoff_base * (2 ** attempt) + random.uniform(0, 0.05)
                logger.warning(
                    "SQLite database locked in record_talk_heartbeat (attempt %d/%d). Retrying in %.3fs...",
                    attempt + 1,
                    max_retries,
                    sleep_time,
                )
                time.sleep(sleep_time)
                continue
            raise


# ==============================================================================
# Phase 2 — Goal & Pathway Generation Services
# ==============================================================================

def create_goal_with_path(
    user: Any,
    title: str,
    target_topics: Sequence[str],
    target_stage: str = "all",
    target_completion_date: Optional[Any] = None,
    talk_count: int = 6,
    path_title: Optional[str] = None,
    description: str = "",
) -> Dict[str, Any]:
    """
    Transactional service that creates a LearningGoal, synthesizes a multi-stage
    pedagogical pathway via PedagogicalPathGenerator, and persists GoalPath and GoalPathItem records.

    Ensures atomic consistency: if path or item creation fails, goal creation is rolled back.
    """
    user_id = _resolve_user_id(user)

    if not title or not title.strip():
        raise LearningServiceError("Goal title cannot be empty.")
    if not target_topics or len(target_topics) == 0:
        raise LearningServiceError("At least one target topic is required.")

    # 1. Synthesize pathway using core PedagogicalPathGenerator
    from ted_recommender.learning import PedagogicalPathGenerator

    recommender = None
    try:
        from apps.recommendations.services import get_recommender_service
        rec_service = get_recommender_service()
        if rec_service and rec_service.is_initialized:
            recommender = rec_service.hybrid_rec
    except Exception as exc:
        logger.debug("Could not attach RecommenderService: %s", exc)

    generator = PedagogicalPathGenerator(recommender=recommender)
    try:
        proposal = generator.generate_path(
            goal_title=title.strip(),
            target_topics=target_topics,
            target_stage=target_stage,
            talk_count=talk_count,
        )
    except Exception as exc:
        logger.error("Path generation failed: %s", exc, exc_info=True)
        raise LearningServiceError(f"Failed to generate learning path: {exc}")

    # 2. Persist records in atomic transaction
    with transaction.atomic():
        goal = LearningGoal.objects.create(
            user_id=user_id,
            title=title.strip(),
            description=description.strip(),
            target_topics=list(target_topics),
            target_stage=target_stage,
            status="active",
            is_active=True,
            target_completion_date=target_completion_date,
        )

        stage_focus = "mixed" if target_stage == "all" else target_stage
        p_title = (path_title.strip() if path_title and path_title.strip() else f"Roadmap: {title.strip()}")
        goal_path = GoalPath.objects.create(
            goal=goal,
            title=p_title,
            description=f"Curated {len(proposal.items)}-talk progressive pathway for {title.strip()}.",
            stage_focus=stage_focus,
            is_adaptive=True,
            status="active",
        )

        persisted_items = []
        for p_item in proposal.items:
            item = GoalPathItem.objects.create(
                goal_path=goal_path,
                talk_id=p_item.talk_id,
                sequence_order=p_item.sequence_order,
                assigned_stage=p_item.assigned_stage,
                estimated_complexity=p_item.estimated_complexity,
                evidence_quality=p_item.evidence_quality,
                rationale=p_item.rationale,
            )
            persisted_items.append(item)

        logger.info(
            "Created LearningGoal %d with GoalPath %d (%d items) for user %d.",
            goal.id,
            goal_path.id,
            len(persisted_items),
            user_id,
        )

        return {
            "goal": goal,
            "path": goal_path,
            "items": persisted_items,
            "proposal": proposal,
        }


def get_adaptive_path_progress(user: Any, goal_path_id: int) -> Dict[str, Any]:
    """
    Evaluates real-time learning progress for a specific GoalPath and user,
    providing dynamic 'next best talk' recommendations based on completed items and dwell times.
    """
    user_id = _resolve_user_id(user)
    try:
        path = GoalPath.objects.select_related("goal").get(id=goal_path_id)
    except GoalPath.DoesNotExist:
        raise GoalPathNotFoundError(f"GoalPath #{goal_path_id} not found.")

    if path.goal.user_id != user_id:
        raise GoalAccessDeniedError("You do not have permission to view progress for this path.")

    items = list(path.items.all().order_by("sequence_order"))
    if not items:
        return {
            "path_id": path.id,
            "goal_id": path.goal_id,
            "status": "empty",
            "next_recommended_talk_id": None,
            "completed_count": 0,
            "total_items": 0,
            "overall_completion_percent": 0.0,
            "pacing_feedback": "This pathway has no talks assigned.",
            "items_progress": [],
        }

    # Query path-specific progress
    path_progress_qs = TalkProgress.objects.filter(
        user_id=user_id,
        goal_path_id=goal_path_id,
    )
    progress_map = {
        p.talk_id: {
            "status": p.status,
            "dwell_time_seconds": p.dwell_time_seconds,
            "completion_percent": p.completion_percent,
        }
        for p in path_progress_qs
    }

    # Also query general progress as fallback
    talk_ids = [item.talk_id for item in items]
    general_progress_qs = TalkProgress.objects.filter(
        user_id=user_id,
        goal_path_id__isnull=True,
        talk_id__in=talk_ids,
    )
    for gp in general_progress_qs:
        if gp.talk_id not in progress_map or progress_map[gp.talk_id]["status"] == "not_started":
            progress_map[gp.talk_id] = {
                "status": gp.status,
                "dwell_time_seconds": gp.dwell_time_seconds,
                "completion_percent": gp.completion_percent,
            }

    # Run adaptive re-ranking engine
    from ted_recommender.learning import PedagogicalPathGenerator, PathItemProposal

    generator = PedagogicalPathGenerator()
    proposal_items = [
        PathItemProposal(
            talk_id=item.talk_id,
            title=f"Talk #{item.talk_id}",
            speaker="TED Speaker",
            sequence_order=item.sequence_order,
            assigned_stage=item.assigned_stage,
            estimated_complexity=item.estimated_complexity if item.estimated_complexity is not None else 0.5,
            evidence_quality=item.evidence_quality,
            relevance_score=1.0,
            rationale=item.rationale,
        )
        for item in items
    ]

    adaptive = generator.adaptive_re_rank(proposal_items, progress_map)

    # Detailed item-by-item breakdown
    items_progress = []
    for item in items:
        p_data = progress_map.get(item.talk_id, {
            "status": "not_started",
            "dwell_time_seconds": 0,
            "completion_percent": 0.0,
        })
        items_progress.append({
            "item_id": item.id,
            "talk_id": item.talk_id,
            "sequence_order": item.sequence_order,
            "assigned_stage": item.assigned_stage,
            "estimated_complexity": item.estimated_complexity,
            "evidence_quality": item.evidence_quality,
            "rationale": item.rationale,
            "status": p_data["status"],
            "dwell_time_seconds": p_data["dwell_time_seconds"],
            "completion_percent": p_data["completion_percent"],
        })

    return {
        "path_id": path.id,
        "path_title": path.title,
        "goal_id": path.goal_id,
        "goal_title": path.goal.title,
        "status": adaptive["status"],
        "next_recommended_talk_id": adaptive["next_recommended_talk_id"],
        "current_stage": adaptive["current_stage"],
        "completed_count": adaptive["completed_count"],
        "in_progress_count": adaptive["in_progress_count"],
        "total_items": adaptive["total_items"],
        "total_dwell_seconds": adaptive["total_dwell_seconds"],
        "overall_completion_percent": adaptive["overall_completion_percent"],
        "pacing_feedback": adaptive["pacing_feedback"],
        "items_progress": items_progress,
    }


def mark_talk_completed(
    user: Any,
    talk_id: int,
    goal_path_id: Optional[int] = None,
    *,
    max_retries: int = 3,
    backoff_base: float = 0.05,
) -> Dict[str, Any]:
    """
    Atomically mark a talk as completed (100%) for the user, optionally scoped to a GoalPath.
    When all assigned talks in the GoalPath reach completed status, updates GoalPath (and
    the parent LearningGoal if all its paths are completed) to 'completed'.
    """
    user_id = _resolve_user_id(user)
    valid_talk_id = validate_talk_id(talk_id)

    if not _talk_exists_in_catalog(valid_talk_id):
        raise InvalidHeartbeatError(f"Talk ID {valid_talk_id} does not exist in the catalog.")

    now = timezone.now()
    for attempt in range(max_retries):
        try:
            with transaction.atomic():
                path = None
                if goal_path_id is not None:
                    path = GoalPath.objects.select_for_update().filter(id=goal_path_id).first()
                    if path is None:
                        raise GoalPathNotFoundError(
                            f"GoalPath #{goal_path_id} not found or has been deleted."
                        )
                    if path.goal.user_id != user_id:
                        raise GoalAccessDeniedError(
                            f"GoalPath #{goal_path_id} does not belong to user #{user_id}."
                        )
                    if path.items.exists() and not path.items.filter(talk_id=valid_talk_id).exists():
                        raise InvalidHeartbeatError(
                            f"Talk ID {valid_talk_id} is not assigned to GoalPath #{goal_path_id}."
                        )

                progress = TalkProgress.objects.select_for_update().filter(
                    user_id=user_id,
                    talk_id=valid_talk_id,
                    goal_path_id=goal_path_id,
                ).first()

                if progress is None:
                    progress = TalkProgress.objects.create(
                        user_id=user_id,
                        talk_id=valid_talk_id,
                        goal_path_id=goal_path_id,
                        status="completed",
                        completion_percent=100.0,
                        completed_at=now,
                        last_engaged_at=now,
                    )
                else:
                    progress.status = "completed"
                    progress.completion_percent = 100.0
                    if not progress.completed_at:
                        progress.completed_at = now
                    progress.last_engaged_at = now
                    progress.save()

                path_completed = False
                goal_completed = False
                if path is not None:
                    item_talk_ids = list(path.items.values_list("talk_id", flat=True))
                    if item_talk_ids:
                        completed_ids = set(
                            TalkProgress.objects.filter(
                                user_id=user_id,
                                goal_path_id=goal_path_id,
                                status="completed",
                                talk_id__in=item_talk_ids,
                            ).values_list("talk_id", flat=True)
                        )
                        if len(completed_ids) == len(set(item_talk_ids)):
                            path_completed = True
                            if path.status != "completed":
                                path.status = "completed"
                                path.save()

                            goal = LearningGoal.objects.select_for_update().filter(id=path.goal_id).first()
                            if goal and not goal.paths.exclude(status__in=["completed", "archived"]).exists():
                                goal_completed = True
                                if goal.status != "completed":
                                    goal.status = "completed"
                                    goal.save()

                return {
                    "status": "completed",
                    "talk_id": valid_talk_id,
                    "goal_path_id": goal_path_id,
                    "progress": progress,
                    "path_completed": path_completed,
                    "goal_completed": goal_completed,
                }
        except OperationalError as exc:
            if "locked" in str(exc).lower() and attempt < max_retries - 1:
                sleep_time = backoff_base * (2 ** attempt) + random.uniform(0, 0.05)
                time.sleep(sleep_time)
                continue
            raise


# ==============================================================================
# Unified Feedback & Interaction Persistence (UserInteraction single source)
# ==============================================================================

_FEEDBACK_TO_INTERACTION = {
    "like": "like",
    "more_like_this": "like",
    "dislike": "dislike",
    "not_interested": "dislike",
    "save": "save",
    "watched": "watched",
    "rate": "rate",
    "feedback": "feedback",
}


def record_unified_feedback(
    *,
    user: Any = None,
    session_key: Optional[str] = None,
    talk_id: Any = None,
    feedback_type: str = "",
    reason: str = "",
    rating_value: Optional[float] = None,
    recommendation_source: str = "direct",
    trigger_cf_refresh: bool = True,
) -> Dict[str, Any]:
    """
    Persist user feedback strictly into UserInteraction (single authoritative table)
    without writing duplicate UserFeedback rows, and trigger controlled CF refresh.
    """
    try:
        tid = int(talk_id)
        if isinstance(talk_id, bool) or tid < 1:
            raise ValueError("Non-positive talk_id")
    except (ValueError, TypeError):
        raise InvalidFeedbackError("A valid positive integer talk_id is required.")

    if not _talk_exists_in_catalog(tid):
        raise InvalidFeedbackError(f"Talk ID {tid} does not exist in the catalog.")

    raw_type = str(feedback_type or "").strip().lower()
    mapped_type = _FEEDBACK_TO_INTERACTION.get(raw_type)
    if not mapped_type:
        raise InvalidFeedbackError(
            "Invalid feedback_type. Allowed values: like, dislike, not_interested, more_like_this, save, watched, rate, feedback."
        )

    is_authenticated = bool(user and getattr(user, "is_authenticated", False))
    if not is_authenticated and not session_key:
        raise InvalidFeedbackError("Authenticated user or active session_key is required.")

    notes_parts = []
    if raw_type in {"not_interested", "more_like_this"}:
        notes_parts.append(f"[{raw_type}]")
    if reason:
        notes_parts.append(str(reason).strip())
    notes_str = " ".join(notes_parts)[:255]

    validated_rating = None
    if mapped_type == "rate":
        try:
            validated_rating = float(rating_value)
            if not (1.0 <= validated_rating <= 5.0):
                raise ValueError
        except (ValueError, TypeError):
            raise InvalidFeedbackError("rating_value must be a number between 1.0 and 5.0 for 'rate'.")

    with transaction.atomic():
        # Clear opposing sentiment when switching between like and dislike
        opposite_type = "dislike" if mapped_type == "like" else ("like" if mapped_type == "dislike" else None)

        if is_authenticated:
            if opposite_type:
                UserInteraction.objects.filter(
                    user=user, talk_id=tid, interaction_type=opposite_type
                ).delete()
            interaction, _ = UserInteraction.objects.update_or_create(
                user=user,
                talk_id=tid,
                interaction_type=mapped_type,
                defaults={
                    "rating_value": validated_rating,
                    "recommendation_source": str(recommendation_source or "direct")[:50],
                    "notes": notes_str,
                },
            )
        else:
            if opposite_type:
                UserInteraction.objects.filter(
                    user__isnull=True,
                    session_key=session_key,
                    talk_id=tid,
                    interaction_type=opposite_type,
                ).delete()
            existing = UserInteraction.objects.filter(
                user__isnull=True,
                session_key=session_key,
                talk_id=tid,
                interaction_type=mapped_type,
            ).first()
            if existing:
                existing.rating_value = validated_rating
                existing.recommendation_source = str(recommendation_source or "direct")[:50]
                existing.notes = notes_str
                existing.save()
                interaction = existing
            else:
                interaction = UserInteraction.objects.create(
                    session_key=session_key,
                    talk_id=tid,
                    interaction_type=mapped_type,
                    rating_value=validated_rating,
                    recommendation_source=str(recommendation_source or "direct")[:50],
                    notes=notes_str,
                )

    if trigger_cf_refresh:
        try:
            from apps.recommendations.services import RecommenderService, get_recommender_service

            if RecommenderService.is_ml_loaded():
                get_recommender_service(initialize_ml=False).maybe_refresh_collaborative()
        except Exception as exc:
            logger.debug("Non-fatal CF refresh check failure: %s", exc)

    return {
        "interaction": interaction,
        "talk_id": tid,
        "interaction_type": mapped_type,
        "raw_feedback_type": raw_type,
    }


def get_user_disliked_talk_ids(
    user: Any = None,
    session_key: Optional[str] = None,
) -> Set[int]:
    """
    Collect disliked/not-interested talk IDs from UserInteraction plus legacy UserFeedback rows,
    minus any talk explicitly re-liked in UserInteraction.
    """
    disliked: Set[int] = set()
    liked: Set[int] = set()

    if user and getattr(user, "is_authenticated", False):
        disliked.update(
            UserInteraction.objects.filter(
                user=user, interaction_type="dislike"
            ).values_list("talk_id", flat=True)
        )
        disliked.update(
            UserFeedback.objects.filter(
                user=user, feedback_type__in=["dislike", "not_interested"]
            ).values_list("talk_id", flat=True)
        )
        liked.update(
            UserInteraction.objects.filter(
                user=user, interaction_type="like"
            ).values_list("talk_id", flat=True)
        )
    elif session_key:
        disliked.update(
            UserInteraction.objects.filter(
                user__isnull=True, session_key=session_key, interaction_type="dislike"
            ).values_list("talk_id", flat=True)
        )
        disliked.update(
            UserFeedback.objects.filter(
                user__isnull=True,
                session_key=session_key,
                feedback_type__in=["dislike", "not_interested"],
            ).values_list("talk_id", flat=True)
        )
        liked.update(
            UserInteraction.objects.filter(
                user__isnull=True, session_key=session_key, interaction_type="like"
            ).values_list("talk_id", flat=True)
        )

    return disliked - liked
