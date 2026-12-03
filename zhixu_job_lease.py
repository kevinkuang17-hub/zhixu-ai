"""MySQL 8 atomic leases for jobs running across workers and hosts.

All timestamps are naive application-local datetimes, matching the project's
existing MySQL DateTime convention. Callers must use one consistent app clock.
"""
from sqlalchemy import text


def acquire_lease(session, lease_key, owner_token, now, ttl_seconds=240):
    """Atomically acquire an absent/expired lease or renew this owner's lease."""
    if not isinstance(lease_key, str) or not lease_key or len(lease_key) > 100:
        raise ValueError("invalid_lease_key")
    if not isinstance(owner_token, str) or not owner_token or len(owner_token) > 64:
        raise ValueError("invalid_lease_owner")
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 15 <= ttl_seconds <= 3600:
        raise ValueError("invalid_lease_ttl")

    expires_at = __import__("datetime").timedelta(seconds=ttl_seconds) + now
    params = {
        "lease_key": lease_key,
        "owner_token": owner_token,
        "now": now,
        "expires_at": expires_at,
    }
    try:
        session.execute(text("""
            INSERT IGNORE INTO zhixu_job_lease
                (lease_key, owner_token, expires_at, updated_at)
            VALUES (:lease_key, :owner_token, :expires_at, :now)
        """), params)
        session.execute(text("""
            UPDATE zhixu_job_lease
               SET owner_token = :owner_token,
                   expires_at = :expires_at,
                   updated_at = :now
             WHERE lease_key = :lease_key
               AND (expires_at <= :now OR owner_token = :owner_token)
        """), params)
        current_owner = session.execute(text("""
            SELECT owner_token FROM zhixu_job_lease WHERE lease_key = :lease_key
        """), {"lease_key": lease_key}).scalar_one_or_none()
        session.commit()
        return current_owner == owner_token
    except Exception:
        session.rollback()
        raise


def renew_lease(session, lease_key, owner_token, now, ttl_seconds=240):
    """Renew only a live lease held by this owner; return False after expiry/loss."""
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 15 <= ttl_seconds <= 3600:
        raise ValueError("invalid_lease_ttl")
    expires_at = __import__("datetime").timedelta(seconds=ttl_seconds) + now
    try:
        result = session.execute(text("""
            UPDATE zhixu_job_lease
               SET expires_at = :expires_at, updated_at = :now
             WHERE lease_key = :lease_key
               AND owner_token = :owner_token
               AND expires_at > :now
        """), {
            "lease_key": lease_key, "owner_token": owner_token,
            "now": now, "expires_at": expires_at,
        })
        session.commit()
        return result.rowcount == 1
    except Exception:
        session.rollback()
        raise


def release_lease(session, lease_key, owner_token):
    """Release only the lease still owned by the caller."""
    try:
        result = session.execute(text("""
            DELETE FROM zhixu_job_lease
             WHERE lease_key = :lease_key AND owner_token = :owner_token
        """), {"lease_key": lease_key, "owner_token": owner_token})
        session.commit()
        return result.rowcount == 1
    except Exception:
        session.rollback()
        raise
