from functools import wraps
from flask import session, abort
def approved_required(get_db):
    def decorator(*allowed_roles):
        def wrapper(view_function):
            @wraps(view_function)
            def wrapped(*args, **kwargs):
                user_id = session.get("user_id")

                if not user_id:
                    abort(401, description="Please sign in first.")

                conn = get_db()
                try:
                    user = conn.execute("""
                        SELECT user_id, role, is_verified,
                               application_status, is_owner
                        FROM newuser
                        WHERE user_id = %s
                    """, (user_id,)).fetchone()
                finally:
                    conn.close()

                if not user:
                    session.clear()
                    abort(401, description="Account not found.")

                if (user["application_status"] != "approved"
                        or not user["is_verified"]):
                    session.clear()
                    abort(403, description="Your account is not approved.")

                if user["role"] not in allowed_roles:
                    abort(403, description="You are not allowed to access this feature.")

                if user["role"] == "admin" and user["is_owner"] != 1:
                    abort(403, description="Owner access required.")

                return view_function(*args, **kwargs)
            return wrapped
        return wrapper
    return decorator
    
def owner_required(get_db):
    def decorator(view_function):
        @wraps(view_function)
        def wrapped(*args, **kwargs):
            user_id = session.get("user_id")

            if not user_id:
                abort(401, description="Please sign in first.")

            conn = get_db()

            try:
                owner = conn.execute("""
                    SELECT user_id
                    FROM newuser
                    WHERE user_id = %s
                      AND role = 'admin'
                      AND is_owner = 1
                      AND is_verified = TRUE
                      AND application_status = 'approved'
                """, (user_id,)).fetchone()
            finally:
                conn.close()

            if not owner:
                abort(403, description="Only the designated owner can do this.")

            return view_function(*args, **kwargs)

        return wrapped
    return decorator

def voter_required(get_db):
    def decorator(view_function):
        @wraps(view_function)
        def wrapped(*args, **kwargs):
            user_id = session.get("user_id")

            if not user_id:
                abort(401, description="Please sign in first.")

            conn = get_db()
            try:
                user = conn.execute("""
                    SELECT user_id, role, application_status
                    FROM newuser
                    WHERE user_id = %s
                """, (user_id,)).fetchone()
            finally:
                conn.close()

            if not user or user["role"] != "voter":
                abort(403, description="Voter access required.")

            if user["application_status"] == "rejected":
                session.clear()
                abort(403, description="Your voter application was rejected.")

            return view_function(*args, **kwargs)

        return wrapped
    return decorator