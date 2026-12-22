
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, abort
)
from datetime import datetime, timedelta


def register_owner_management(app, get_db, owner_required):

    owner_bp = Blueprint(
        "owner_management",
        __name__,
        url_prefix="/owner"
    )

    # ----------------------------------
    # 1. OWNER MANAGEMENT DASHBOARD
    # ----------------------------------

    @owner_bp.route("/manage")
    @owner_required
    def owner_manage():

        conn = get_db()

        try:
            elections = conn.execute("""
                SELECT *
                FROM election
                ORDER BY election_id DESC
            """).fetchall()

            voters = conn.execute("""
                SELECT
                    u.user_id,
                    u.username,
                    u.first_name,
                    u.last_name,
                    u.email,
                    u.date_joined,
                    u.is_verified,
                    u.application_status,
                    v.phone,
                    v.adress,
                    v.city,
                    v.state,
                    v.country,
                    v.is_active
                FROM newuser u
                LEFT JOIN voters v
                    ON u.user_id = v.user_id
                WHERE u.role = 'voter'
                ORDER BY u.user_id DESC
            """).fetchall()

            candidates = conn.execute("""
                SELECT
                    c.candidate_id,
                    c.user_id,
                    c.election_id,
                    c.name,
                    c.party,
                    c.manifesto,
                    c.approval_status,
                    c.vote_count,
                    e.title AS election_title,
                    u.username,
                    u.email
                FROM candidate c
                LEFT JOIN election e
                    ON c.election_id = e.election_id
                LEFT JOIN newuser u
                    ON c.user_id = u.user_id
                ORDER BY c.candidate_id DESC
            """).fetchall()

        finally:
            conn.close()

        return render_template(
            "owner_manage.html",
            elections=elections,
            voters=voters,
            candidates=candidates
        )

    # ----------------------------------
    # 2. DELETE CANDIDATE
    # ----------------------------------

    @owner_bp.route(
        "/candidates/<int:candidate_id>/delete",
        methods=["POST"]
    )
    @owner_required
    def delete_candidate(candidate_id):

        conn = get_db()

        try:
            candidate = conn.execute("""
                SELECT candidate_id
                FROM candidate
                WHERE candidate_id = %s
                FOR UPDATE
            """, (candidate_id,)).fetchone()

            if not candidate:
                abort(404)

            votes = conn.execute("""
                SELECT COUNT(*) AS total
                FROM vote
                WHERE candidate_id = %s
            """, (candidate_id,)).fetchone()

            if votes["total"] > 0:
                abort(
                    409,
                    description="Candidate has recorded votes."
                )

            conn.execute("""
                DELETE FROM candidate
                WHERE candidate_id = %s
            """, (candidate_id,))

            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()

        return redirect(
            url_for("owner_management.owner_manage")
        )

    # ----------------------------------
    # 3. DELETE VOTER
    # ----------------------------------

    @owner_bp.route(
        "/voters/<int:user_id>/delete",
        methods=["POST"]
    )
    @owner_required
    def delete_voter(user_id):

        conn = get_db()

        try:
            voter = conn.execute("""
                SELECT user_id, is_owner
                FROM newuser
                WHERE user_id = %s
                  AND role = 'voter'
                FOR UPDATE
            """, (user_id,)).fetchone()

            if not voter:
                abort(404)

            if voter["is_owner"] == 1:
                abort(403)

            # Remove the voter's recorded votes.
            conn.execute("""
                DELETE FROM vote
                WHERE user_id = %s
            """, (user_id,))

            # Recalculate candidate vote totals.
            conn.execute("""
                UPDATE candidate c
                SET vote_count = (
                    SELECT COUNT(*)
                    FROM vote v
                    WHERE v.candidate_id = c.candidate_id
                      AND v.is_valid = TRUE
                )
            """)

            # Remove voter profile.
            conn.execute("""
                DELETE FROM voters
                WHERE user_id = %s
            """, (user_id,))

            # Remove voter account.
            conn.execute("""
                DELETE FROM newuser
                WHERE user_id = %s
                  AND role = 'voter'
            """, (user_id,))

            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()

        return redirect(
            url_for("owner_management.owner_manage")
        )

    # ----------------------------------
    # 4. DELETE ELECTION
    # ----------------------------------

    @owner_bp.route(
        "/elections/<int:election_id>/delete",
        methods=["POST"]
    )
    @owner_required
    def delete_election(election_id):

        conn = get_db()

        try:
            election = conn.execute("""
                SELECT election_id
                FROM election
                WHERE election_id = %s
                FOR UPDATE
            """, (election_id,)).fetchone()

            if not election:
                abort(404)

            # Delete election votes.
            conn.execute("""
                DELETE FROM vote
                WHERE election_id = %s
            """, (election_id,))

            # Delete associated candidates.
            conn.execute("""
                DELETE FROM candidate
                WHERE election_id = %s
            """, (election_id,))

            # Delete election.
            conn.execute("""
                DELETE FROM election
                WHERE election_id = %s
            """, (election_id,))

            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()

        return redirect(
            url_for("owner_management.owner_manage")
        )
    
    # ----------------------------------
    # 5. EDIT ELECTION
    # ----------------------------------

    @owner_bp.route(
        "/elections/<int:election_id>/edit",
        methods=["GET", "POST"]
    )
    @owner_required
    def edit_election(election_id):

        conn = get_db()

        try:
            election = conn.execute("""
                SELECT *
                FROM election
                WHERE election_id = %s
            """, (election_id,)).fetchone()

            if not election:
                abort(404)

            if request.method == "GET":
                return render_template(
                    "edit_election.html",
                    election=election
                )

            title = request.form.get("title", "").strip()
            des = request.form.get("des", "").strip()
            start_raw = request.form.get("start_date", "")
            end_raw = request.form.get("end_date", "")
            result_raw = request.form.get("result_date", "")
            election_type = request.form.get("election_type", "")
            elg = request.form.get("elg", "").strip()

            if not all([
                title, des, start_raw, end_raw,
                result_raw, election_type, elg
            ]):
                abort(400, description="All fields are required.")

            if election_type not in (
                "local", "state", "national", "org"
            ):
                abort(400, description="Invalid election type.")

            try:
                start_date = datetime.strptime(
                    start_raw, "%Y-%m-%dT%H:%M"
                )
                end_date = datetime.strptime(
                    end_raw, "%Y-%m-%dT%H:%M"
                )
                result_date = datetime.strptime(
                    result_raw, "%Y-%m-%dT%H:%M"
                )
            except ValueError:
                abort(400, description="Invalid date format.")

            if start_date >= end_date:
                abort(400, description="Start must be before end.")

            if result_date < end_date:
                abort(
                    400,
                    description="Result date cannot be before election end."
                )

            # Preserve the existing cancelled status.
            now = datetime.utcnow() + timedelta(hours=5, minutes=30)

            if election["status"] == "cancelled":
                status = "cancelled"
            elif now < start_date:
                status = "upcoming"
            elif now < end_date:
                status = "ongoing"
            else:
                status = "completed"

            conn.execute("""
                UPDATE election
                SET title = %s,
                    des = %s,
                    start_date = %s,
                    end_date = %s,
                    result_date = %s,
                    election_type = %s,
                    elg = %s,
                    status = %s
                WHERE election_id = %s
            """, (
                title,
                des,
                start_date,
                end_date,
                result_date,
                election_type,
                elg,
                status,
                election_id
            ))

            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()

        return redirect(
            url_for("owner_management.owner_manage")
        )

    # Register the Blueprint.
    app.register_blueprint(owner_bp)
