from flask import *
from datetime import datetime,timedelta
from getpass import getpass
from backend.owner_setup import create_initial_owner
from backend.auth import approved_required, owner_required,voter_required
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect
from backend.owner_management import register_owner_management
from backend.password_reset import register_password_reset
import os
import psycopg2
from psycopg2.extras import RealDictCursor
import re
import click


from werkzeug.security import generate_password_hash,check_password_hash
 

app = Flask(__name__)
load_dotenv()
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY")
if not app.config["SECRET_KEY"]:
    raise RuntimeError("set the FLASK_SECRET_KEY environment variable before starting the app")

app.config.update(SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SECURE=(os.getenv("SESSION_COOKIE_SECURE","True").lower() == "true"),
                  SESSION_COOKIE_SAMESITE="Lax",
                  PERMANENT_SESSION_LIFETIME=timedelta(minutes=30))
csrf = CSRFProtect(app)

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is missing")


class DBConnection:

    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, params=None):
        cursor = self.connection.cursor()
        cursor.execute(query, params)
        return cursor

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        self.connection.close()


def get_db():
    connection = psycopg2.connect(
        DATABASE_URL,
        cursor_factory=RealDictCursor
    )
    return DBConnection(connection)

def check_region_eligibility(voter_state, election_elg):

    if not voter_state or not election_elg:
        return False

    voter_region = voter_state.strip().lower().replace(" ", "_")

    eligible_regions = [
        region.strip().lower().replace(" ", "_")
        for region in election_elg.split(",")
    ]

    return "all" in eligible_regions or voter_region in eligible_regions
        
def refresh_election_status():
    now = datetime.utcnow() + timedelta(hours=5, minutes=30)

    conn = get_db()
    try:
        conn.execute("""
            UPDATE election
            SET status = CASE
                WHEN status = 'cancelled' THEN 'cancelled'
                WHEN start_date > %s THEN 'upcoming'
                WHEN end_date > %s THEN 'ongoing'
                ELSE 'completed'
            END
        """, (now, now))

        conn.commit()
    finally:
        conn.close()

@app.before_request
def update_election_status():
    refresh_election_status()
    
approved_required = approved_required(get_db)
owner_required = owner_required(get_db)
voter_required = voter_required(get_db)

@app.cli.command("create-owner")
def create_owner():
    create_initial_owner(get_db)
    
@app.route("/")
@app.route("/public/<section>")
def home_page(section="home"):

    allowed_sections = {
        "home", "about", "completed",
        "ongoing", "upcoming", "results","public_dashboard"
    }

    if section not in allowed_sections:
        abort(404)

    now = datetime.utcnow() + timedelta(hours=5, minutes=30)
    elections = []
    results = []
    stats = {}
    conn = get_db()
    try:
        # Automatically update election statuses.
        conn.execute("""
            UPDATE election
            SET status = CASE
                WHEN status = 'cancelled' THEN 'cancelled'
                WHEN start_date > %s THEN 'upcoming'
                WHEN end_date > %s THEN 'ongoing'
                ELSE 'completed'
            END
        """, (now, now))

        conn.commit()

        # Fetch election information.
        if section in ("completed", "ongoing", "upcoming"):

            elections = conn.execute("""
                SELECT election_id, title, des,
                       start_date, end_date, result_date,
                       status, election_type, elg
                FROM election
                WHERE status = %s
                ORDER BY start_date DESC
            """, (section,)).fetchall()

        # Fetch announced results.
        elif section == "results":

            results = conn.execute("""
                SELECT
                    e.election_id,
                    e.title,
                    e.result_date,
                    c.candidate_id,
                    c.name,
                    c.party,
                    c.vote_count
                FROM election e
                JOIN candidate c
                    ON c.election_id = e.election_id
                WHERE e.status = 'completed'
                  AND e.result_date <= %s
                  AND c.approval_status = 'approved'
                ORDER BY e.election_id,
                         c.vote_count DESC
            """, (now,)).fetchall()
            
                # Public dashboard statistics
        if section in ("home","public_dashboard"):

            stats["total_voters"] = conn.execute("""
                SELECT COUNT(*) AS total
                FROM newuser
                WHERE role = 'voter'
            """).fetchone()["total"]

            stats["total_votes"] = conn.execute("""
                SELECT COUNT(*) AS total
                FROM vote
                WHERE is_valid = TRUE
            """).fetchone()["total"]

            stats["total_elections"] = conn.execute("""
                SELECT COUNT(*) AS total
                FROM election
                WHERE status != 'cancelled'
            """).fetchone()["total"]

            stats["upcoming"] = conn.execute("""
                SELECT COUNT(*) AS total
                FROM election
                WHERE status = 'upcoming'
            """).fetchone()["total"]

            stats["ongoing"] = conn.execute("""
                SELECT COUNT(*) AS total
                FROM election
                WHERE status = 'ongoing'
            """).fetchone()["total"]

            stats["completed"] = conn.execute("""
                SELECT COUNT(*) AS total
                FROM election
                WHERE status = 'completed'
            """).fetchone()["total"]
    finally:
        conn.close()
        

    return render_template(
        "home_page.html",
        section=section,
        elections=elections,
        results=results,
        stats=stats
    )
    
@app.route("/login", methods=["POST","GET"])
def login():
    if request.method == "GET":
        return render_template("index.html")
        
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    conn = get_db()

    try:
        user = conn.execute("""
            SELECT user_id, username, password, role,
                   is_verified, application_status, is_owner
            FROM newuser
            WHERE username = %s
        """, (username,)).fetchone()

        if not user:
            return render_template(
                "index.html",
                error="Invalid username or password."
            ), 401

        stored_password = user["password"]

        # Support old plaintext passwords during transition.
        # New passwords must always be hashed.
        try:
            password_matches = check_password_hash(
                stored_password, password
            )
        except (ValueError, TypeError):
            password_matches = False

        is_hash = stored_password.startswith(("pbkdf2:","scrypt:"))
        if not password_matches and not is_hash and  stored_password == password:
            password_matches = True
            conn.execute("""
                UPDATE newuser
                SET password = %s
                WHERE user_id = %s
            """, (
                generate_password_hash(password),
                user["user_id"]
            ))
            conn.commit()

        if not password_matches:
            return render_template(
                "index.html",
                error="Invalid username or password."
            ), 401

        # Only the designated owner may use the admin account.
        if user["role"] == "admin" and user["is_owner"] != 1:
            return render_template(
                "index.html",
                error="This admin account is not the designated owner."
            ), 403

        if user["application_status"] == "rejected":
            return render_template("index.html",
                                    error="Your application was rejected. Please contact the owner."), 403

        # Candidates and admins must still be approved before login.
        # Voters can log in while their approval is pending.
        if user["role"] != "voter":
            if (user["application_status"] != "approved" or not user["is_verified"]):
                return render_template("index.html",
                                       error="Your application is pending approval. Please try again later."), 403
        session.clear()
        session.permanent = True
        session["user_id"] = user["user_id"]
        session["role"] = user["role"]
        conn.execute("""
            UPDATE newuser
            SET last_login = CURRENT_TIMESTAMP
            WHERE user_id = %s
        """, (user["user_id"],))
        conn.commit()

        if user["role"] == "voter":
            profile = conn.execute("""
                SELECT profile_id, is_active
                FROM voters
                WHERE user_id = %s
            """, (user["user_id"],)).fetchone()

            if not profile:
                return render_template(
                    "voter.html",
                    username=user["username"]
                )

            if (not profile["is_active"] and user["application_status"] == "approved"):
                session.clear()
                return render_template("index.html",
                                       error="Your voter profile is inactive. Contact the owner."), 403

            return redirect(url_for("voter_dashboard"))

        if user["role"] == "admin":
            return redirect(url_for("manager"))

        if user["role"] == "candidate":
            return redirect(url_for("candidate"))

        session.clear()
        return render_template(
            "index.html",
            error="This account has an invalid role."
        ), 403

    finally:
        conn.close()

@app.route("/logout", methods=["POST"])
def logout():
    if "user_id" not in session:
        return redirect(url_for("home_page"))

    session.clear()
    return redirect(url_for("home_page"))
    
@app.route("/manager")
@owner_required
def manager():
    conn = get_db()
    try:
        user = conn.execute("""
            SELECT username FROM newuser
            WHERE user_id = %s
        """, (session["user_id"],)).fetchone()
    finally:
        conn.close()

    return render_template("manager.html", username=user["username"])
            
@app.route("/voter", methods=["POST"])
@voter_required
def voter():

    user_id = session["user_id"]

    # Get form values safely
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    city = request.form.get("city", "").strip()
    state = request.form.get("state", "").strip()
    country = request.form.get("country", "").strip()

    # Helper for displaying validation errors
    def validation_error(message):
        return render_template(
            "voter.html",
            username=session.get("username", "Voter"),
            error=message
        ), 400

    # 1. Required field validation
    if not all([phone, address, city, state, country]):
        return validation_error("Please complete all required fields.")

    # 2. Phone validation
    phone_digits = re.sub(r"\D", "", phone)

    if (
        not re.fullmatch(r"\+?[0-9][0-9\s()-]*", phone)
        or len(phone_digits) < 7
        or len(phone_digits) > 15
    ):
        return validation_error(
            "Enter a valid phone number containing 7 to 15 digits."
        )

    # 3. Address validation
    if (
        len(address) < 5
        or len(address) > 200
        or not any(char.isalnum() for char in address)
    ):
        return validation_error(
            "Address must be between 5 and 200 characters."
        )

    # 4. City validation
    if (
        len(city) < 2
        or len(city) > 80
        or not city[0].isalpha()
        or not all(
            char.isalpha() or char in " .'-"
            for char in city
        )
    ):
        return validation_error("Please enter a valid city name.")

    # 5. State validation
    allowed_states = {
        "Andhra Pradesh",
        "Arunachal Pradesh",
        "Assam",
        "Bihar",
        "Chhattisgarh",
        "Goa",
        "Gujarat",
        "Haryana",
        "Himachal Pradesh",
        "Jharkhand",
        "Karnataka",
        "Kerala",
        "Madhya Pradesh",
        "Maharashtra",
        "Manipur",
        "Meghalaya",
        "Mizoram",
        "Nagaland",
        "Odisha",
        "Punjab",
        "Rajasthan",
        "Sikkim",
        "Tamil Nadu",
        "Telangana",
        "Tripura",
        "Uttar Pradesh",
        "Uttarakhand",
        "West Bengal"
    }

    if state not in allowed_states:
        return validation_error("Please select a valid Indian state.")

    # 6. Country validation
    if (
        len(country) < 2
        or len(country) > 56
        or not country[0].isalpha()
        or not all(
            char.isalpha() or char in " .'-"
            for char in country
        )
    ):
        return validation_error("Please enter a valid country name.")

    # 7. Save voter profile
    conn = get_db()

    try:
        conn.execute("""
            INSERT INTO voters (
                user_id,
                phone,
                adress,
                city,
                state,
                country
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            user_id,
            phone,
            address,
            city,
            state,
            country
        ))

        conn.commit()

    except psycopg2.IntegrityError:
        conn.rollback()
        return validation_error(
            "A voter profile may already exist for this account."
        )

    except psycopg2.Error:
        conn.rollback()
        return validation_error(
            "Unable to save your profile due to a database error."
        )

    finally:
        conn.close()

    return render_template(
        "status.html",
        title="Profile Updated",
        message="Your voter profile has been saved successfully.",
        link_url=url_for("voter_dashboard"),
        link_text="Go to Dashboard"
    )
    
@app.route("/admin", methods=["POST"])
@owner_required
def admin():

    # Get form values safely
    title = request.form.get("title", "").strip()
    des = request.form.get("des", "").strip()
    start_date = request.form.get("start_date", "").strip()
    end_date = request.form.get("end_date", "").strip()
    result_date = request.form.get("result_date", "").strip()
    option = request.form.get("option", "").strip().lower()
    regions = request.form.getlist("elg")

    # Helper to display backend validation errors
    def validation_error(message):
        return render_template(
            "manager.html",
            username=session.get("username", "Owner"),
            error=message
        ), 400

    # 1. Required field validation
    if not all([title, des, start_date, end_date, result_date, option]):
        return validation_error("Please complete all required fields.")

    if not regions:
        return validation_error("Please select at least one eligible region.")

    # 2. Title validation
    if len(title) < 3 or len(title) > 120:
        return validation_error(
            "Election title must contain 3 to 120 characters."
        )

    # 3. Description validation
    if len(des) < 10 or len(des) > 2000:
        return validation_error(
            "Description must contain 10 to 2000 characters."
        )

    # 4. Election type validation
    allowed_types = ("local", "state", "national", "org")

    if option not in allowed_types:
        return validation_error("Please select a valid election type.")

    # 5. Eligible region validation
    allowed_regions = {
        "all",
        "andhra_pradesh",
        "arunachal_pradesh",
        "assam",
        "bihar",
        "chhattisgarh",
        "goa",
        "gujarat",
        "haryana",
        "himachal_pradesh",
        "jharkhand",
        "karnataka",
        "kerala",
        "madhya_pradesh",
        "maharashtra",
        "manipur",
        "meghalaya",
        "mizoram",
        "nagaland",
        "odisha",
        "punjab",
        "rajasthan",
        "sikkim",
        "tamil_nadu",
        "telangana",
        "tripura",
        "uttar_pradesh",
        "uttarakhand",
        "west_bengal"
    }

    # Reject invalid or manipulated region values
    if not set(regions).issubset(allowed_regions):
        return validation_error("One or more selected regions are invalid.")

    # All India must be selected alone
    if "all" in regions and len(regions) > 1:
        return validation_error(
            "All India cannot be selected together with individual states."
        )

    # Store multiple selected regions in the existing text column
    if "all" in regions:
        elg = "all"
    else:
        elg = ",".join(regions)

    # 6. Date validation
    try:
        start_date = datetime.strptime(start_date, "%Y-%m-%dT%H:%M")
        end_date = datetime.strptime(end_date, "%Y-%m-%dT%H:%M")
        result_date = datetime.strptime(result_date, "%Y-%m-%dT%H:%M")

    except ValueError:
        return validation_error("Please enter valid election dates and times.")

    # 7. Date order validation
    if start_date >= end_date:
        return validation_error(
            "Election end date and time must be after the start date and time."
        )

    if result_date < end_date:
        return validation_error(
            "Result date and time cannot be before the election end date and time."
        )

    # 8. Calculate current time in India (IST, UTC+5:30)
    # This avoids comparing Indian form dates with a UTC server clock.
    now = datetime.utcnow() + timedelta(hours=5, minutes=30)

    # 9. Determine election status
    if now < start_date:
        status = "upcoming"

    elif now < end_date:
        status = "ongoing"

    else:
        status = "completed"

    # 10. Insert election into database
    conn = get_db()

    try:
        conn.execute("""
            INSERT INTO election (
                title,
                start_date,
                end_date,
                des,
                elg,
                result_date,
                status,
                election_type
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            title,
            start_date,
            end_date,
            des,
            elg,
            result_date,
            status,
            option
        ))

        conn.commit()

    except psycopg2.Error:
        conn.rollback()
        return validation_error(
            "The election could not be created because of a database error."
        )

    finally:
        conn.close()

    return render_template(
        "status.html",
        title="Election Created",
        message="The election has been created successfully",
        link_url=url_for("home_page"),
        link_text="Return to home"
    )
    
@app.route("/register")
def register_page():
    return render_template("register.html")

@app.route("/register/data", methods=["POST"])
def data():
    first_name = request.form.get("first name", "").strip()
    last_name = request.form.get("last name", "").strip()
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    role = request.form.get("option", "").strip().lower()

    if role not in ("voter", "candidate"):
        return render_template(
            "register.html",
            error="You can register only as a voter or candidate."
        ), 400

    if not all([first_name, last_name, username, email, password]):
        return render_template(
            "register.html",
            error="Please complete all required fields."
        ), 400

    # Name validation
    for name in (first_name, last_name):
        if (len(name) > 50 or not all(char.isalpha() or char in " '-" for char in name)):
            return render_template(
            "register.html",
            error="Please enter a valid name."
        ), 400

    # Username validation
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.]{2,29}", username):
        return render_template(
        "register.html",
        error="Username must be 3–30 characters and contain only letters, numbers, dots or underscores."
    ), 400

    # Email validation
    if (len(email) > 254 or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",
        email)):
        return render_template(
        "register.html",
        error="Please enter a valid email address."
    ), 400
    
    if len(password) < 8 or len(password) > 128:
        return render_template(
            "register.html",
            error="Password must be between 8 and 128 characters."
        ), 400

    conn = get_db()

    try:
        existing = conn.execute("""
            SELECT user_id
            FROM newuser
            WHERE username = %s OR email = %s
        """, (username, email)).fetchone()

        if existing:
            return render_template(
                "register.html",
                error="That username or email is already registered."
            ), 400

        conn.execute("""
            INSERT INTO newuser (
                first_name, last_name, username,
                email, password, role,
                is_verified, application_status, is_owner
            )
            VALUES (%s, %s, %s, %s, %s, %s, FALSE, 'pending', 0)
        """, (
            first_name,
            last_name,
            username,
            email,
            generate_password_hash(password),
            role
        ))

        conn.commit()

    finally:
        conn.close()

    if role == "voter":
        return render_template(
        "status.html",
        title="Account Created Successfully",
        message=(
            "Your voter account has been created successfully. "
            "You can now sign in and view available elections. "
            "Admin approval is required only before you can vote."
        ),
        link_url=url_for("home_page"),
        link_text="Sign in"
    )

    else:
        return render_template(
        "status.html",
        title="Application Submitted",
        message=(
            "Your candidate application has been submitted. "
            "You can sign in after the owner approves it."
        ),
        link_url=url_for("home_page"),
        link_text="Return to sign in"
    )

@app.route("/candidate", methods=["GET", "POST"])
@approved_required("candidate")
def candidate():

    conn = get_db()

    try:
        now = datetime.utcnow() + timedelta(hours=5, minutes=30)

        if request.method == "GET":

            elections = conn.execute("""
                SELECT election_id, title
                FROM election
                WHERE status = 'upcoming'
                  AND start_date > %s
                ORDER BY start_date
            """, (now,)).fetchall()

            applications = conn.execute("""
                SELECT c.name, c.party, c.approval_status,
                       e.title
                FROM candidate c
                JOIN election e
                    ON c.election_id = e.election_id
                WHERE c.user_id = %s
                ORDER BY c.candidate_id DESC
            """, (session["user_id"],)).fetchall()

            return render_template(
                "candidate.html",
                elections=elections,
                applications=applications
            )

        election_id = request.form.get("election_id", "").strip()
        name = request.form.get("name", "").strip()
        party = request.form.get("party", "").strip()
        manifesto = request.form.get("manifesto", "").strip()

        if not election_id.isdigit() or not name:
            abort(400, description="Invalid candidate application.")

        if len(name) < 2 or len(name) > 80:
            abort(400, description="Invalid candidate name.")

        if len(party) > 80 or len(manifesto) > 1000:
            abort(400, description="Candidate details exceed allowed limits.")

        election = conn.execute("""
            SELECT election_id
            FROM election
            WHERE election_id = %s
              AND status = 'upcoming'
              AND start_date > %s
        """, (election_id, now)).fetchone()

        if not election:
            abort(400, description="This election is not accepting applications.")

        conn.execute("""
            INSERT INTO candidate (
                user_id,
                election_id,
                name,
                party,
                manifesto,
                approval_status
            )
            VALUES (%s, %s, %s, %s, %s, 'pending')
        """, (
            session["user_id"],
            election_id,
            name,
            party,
            manifesto
        ))

        conn.commit()

    except psycopg2.IntegrityError:
        conn.rollback()
        abort(409, description="You have already applied to this election.")

    finally:
        conn.close()

    return render_template(
        "status.html",
        title="Application Submitted",
        message="Your candidate application is waiting for owner approval.",
        link_url=url_for("candidate"),
        link_text="Back to candidate dashboard"
    )
    
@app.route("/voter/dashboard")
@voter_required
def voter_dashboard():
    conn = get_db()
    now = datetime.utcnow() + timedelta(hours=5, minutes=30)
    conn.execute("""
    UPDATE election
    SET status = CASE
        WHEN status = 'cancelled' THEN 'cancelled'
        WHEN start_date > %s THEN 'upcoming'
        WHEN end_date > %s THEN 'ongoing'
        ELSE 'completed'
    END
    """, (now, now))

    conn.commit()
    try:
        profile = conn.execute("""SELECT is_active
                                  FROM voters
                                  WHERE user_id = %s""", (session["user_id"],)).fetchone()
        if not profile:
            abort(403, description="Please complete your voter profile.")
        elections = conn.execute("""
            SELECT *
            FROM election
            WHERE status IN ('upcoming','ongoing') ORDER BY start_date ASC
        """).fetchall()
        user_status = conn.execute("""SELECT application_status, is_verified
                                      FROM newuser
                                      WHERE user_id = %s""", (session["user_id"],)).fetchone()
    finally:
        conn.close()

    return render_template(
        "voter_dashboard.html",
        elections=elections,
        voter_approved=(user_status["application_status"] == "approved" and user_status["is_verified"]))
    
@app.route("/view_election", methods=["POST"])
@voter_required
def view_election():

    election_id = request.form.get("election_id")

    if not election_id or not election_id.isdigit():
        abort(400)

    conn = get_db()

    try:
        user_id = session["user_id"]

        profile = conn.execute("""
            SELECT state, is_active
            FROM voters
            WHERE user_id = %s
        """, (user_id,)).fetchone()

        if not profile:
            abort(403, description="Please complete your voter profile.")
        user_status = conn.execute("""
                                   SELECT application_status, is_verified
                                   FROM newuser
                                   WHERE user_id = %s
                                   """, (user_id,)).fetchone()

        voter_approved = (user_status["application_status"] == "approved" and user_status["is_verified"])
        
        election = conn.execute("""
            SELECT *
            FROM election
            WHERE election_id = %s
        """, (election_id,)).fetchone()

        if not election:
            abort(404)

        candidates = conn.execute("""
            SELECT candidate_id, name, party, manifesto
            FROM candidate
            WHERE election_id = %s
              AND approval_status = 'approved'
            ORDER BY candidate_id
        """, (election_id,)).fetchall()

        has_voted = conn.execute("""
            SELECT vote_id
            FROM vote
            WHERE user_id = %s
              AND election_id = %s
        """, (user_id, election_id)).fetchone()

        now = datetime.utcnow() + timedelta(hours=5, minutes=30)

        eligible = check_region_eligibility(
            profile["state"],
            election["elg"]
        )

        can_vote = (
    voter_approved
    and profile["is_active"]
    and eligible
    and election["start_date"] <= now < election["end_date"]
    and election["status"] != "cancelled"
    and not has_voted
)

    finally:
        conn.close()

    return render_template(
        "view_election.html",
        election=election,
        candidates=candidates,
        can_vote=can_vote,
        has_voted=bool(has_voted),
        eligible=eligible,
        voter_approved=voter_approved
    )

@app.route("/cast_vote", methods=["POST"])
@voter_required
def cast_vote():

    election_id = request.form.get("election_id", "")
    candidate_id = request.form.get("candidate_id", "")

    if not election_id.isdigit() or not candidate_id.isdigit():
        abort(400, description="Invalid voting request.")

    user_id = session["user_id"]
    # Check one-time voter approval before accepting a vote.
    conn = get_db()

    try:
        user_status = conn.execute("""
        SELECT application_status, is_verified
        FROM newuser
        WHERE user_id = %s
          AND role = 'voter'
    """, (user_id,)).fetchone()

        if (
        not user_status
        or user_status["application_status"] != "approved"
        or not user_status["is_verified"]
    ):
            abort(
            403,
            description=(
                "Your voter approval is pending. "
                "Please wait for admin approval before voting."
            )
        )
    finally:
        conn.close()

    conn = get_db()

    try:
        # Check voter profile
        voter = conn.execute("""
            SELECT state, is_active
            FROM voters
            WHERE user_id = %s
        """, (user_id,)).fetchone()

        if not voter or not voter["is_active"]:
            abort(403, description="Active voter profile required.")

        # Check election and voting window
        election = conn.execute("""
            SELECT election_id, start_date, end_date, status, elg
            FROM election
            WHERE election_id = %s
        """, (election_id,)).fetchone()

        if not election:
            abort(404, description="Election not found.")

        now = datetime.utcnow() + timedelta(hours=5, minutes=30)

        if not (
            election["start_date"] <= now < election["end_date"]
        ) or election["status"] == "cancelled":

            abort(400, description="Voting is not currently open.")

        # Check geographical eligibility
        if not check_region_eligibility(
            voter["state"],
            election["elg"]
        ):
            abort(403, description="You are not eligible for this election.")

        # Check selected candidate belongs to this election
        # and has been approved
        candidate = conn.execute("""
            SELECT candidate_id
            FROM candidate
            WHERE candidate_id = %s
              AND election_id = %s
              AND approval_status = 'approved'
        """, (candidate_id, election_id)).fetchone()

        if not candidate:
            abort(400, description="Invalid or unapproved candidate.")

        # Application-level duplicate check
        existing_vote = conn.execute("""
            SELECT vote_id
            FROM vote
            WHERE user_id = %s
              AND election_id = %s
        """, (user_id, election_id)).fetchone()

        if existing_vote:
            abort(409, description="You have already voted.")

        # Record vote
        conn.execute("""
            INSERT INTO vote (
                user_id,
                election_id,
                candidate_id,
                is_valid
            )
            VALUES (%s, %s, %s, TRUE)
        """, (
            user_id,
            election_id,
            candidate_id
        ))

        # Update existing candidate vote count
        conn.execute("""
            UPDATE candidate
            SET vote_count = COALESCE(vote_count, 0) + 1
            WHERE candidate_id = %s
        """, (candidate_id,))

        conn.commit()

    except psycopg2.errors.UniqueViolation:
        conn.rollback()

        abort(409, description="You have already voted.")

    finally:
        conn.close()

    return render_template(
        "status.html",
        title="Vote Successfully Recorded",
        message="Your vote has been recorded successfully.",
        link_url=url_for("voter_dashboard"),
        link_text="Return to dashboard"
    )
    
@app.route("/owner/applications")
@owner_required
def applications():
    conn = get_db()

    try:
        rows = conn.execute("""
            SELECT user_id, first_name, last_name, username,
                   email, role, date_joined, application_status
            FROM newuser
            WHERE role IN ('voter', 'candidate')
            ORDER BY
                CASE application_status
                    WHEN 'pending' THEN 0
                    WHEN 'approved' THEN 1
                    ELSE 2
                END,
                date_joined DESC
        """).fetchall()
    finally:
        conn.close()

    return render_template("application.html", applications=rows)


@app.route("/owner/applications/<int:user_id>/review", methods=["POST"])
@owner_required
def review_application(user_id):
    action = request.form.get("action", "").strip().lower()

    if action not in ("approve", "reject"):
        abort(400, description="Invalid review action.")

    conn = get_db()

    try:
        applicant = conn.execute("""
            SELECT user_id, role, application_status
            FROM newuser
            WHERE user_id = %s
              AND role IN ('voter', 'candidate')
        """, (user_id,)).fetchone()

        if not applicant:
            abort(404, description="Application not found.")

        if applicant["application_status"] != "pending":
            abort(400, description="This application has already been reviewed.")

        if action == "approve":
            conn.execute("""
                UPDATE newuser
                SET application_status = 'approved',
                    is_verified = TRUE
                WHERE user_id = %s
            """, (user_id,))

            if applicant["role"] == "voter":
                conn.execute("""
                    UPDATE voters
                    SET is_active = TRUE
                    WHERE user_id = %s
                """, (user_id,))

        else:
            conn.execute("""
                UPDATE newuser
                SET application_status = 'rejected',
                    is_verified = FALSE
                WHERE user_id = %s
            """, (user_id,))

            if applicant["role"] == "voter":
                conn.execute("""
                    UPDATE voters
                    SET is_active = FALSE
                    WHERE user_id = %s
                """, (user_id,))

        conn.commit()

    finally:
        conn.close()

    return redirect(url_for("applications"))

@app.route("/owner/candidates")
@owner_required
def owner_candidates():

    conn = get_db()

    try:
        candidates = conn.execute("""
            SELECT
                c.candidate_id,
                c.name,
                c.party,
                c.manifesto,
                c.approval_status,
                e.title,
                u.username
            FROM candidate c
            JOIN election e
                ON c.election_id = e.election_id
            LEFT JOIN newuser u
                ON c.user_id = u.user_id
            WHERE c.user_id IS NOT NULL
            ORDER BY
                CASE c.approval_status
                    WHEN 'pending' THEN 0
                    ELSE 1
                END,
                c.candidate_id DESC
        """).fetchall()

    finally:
        conn.close()

    return render_template(
        "owner_candidates.html",
        candidates=candidates
    )


@app.route(
    "/owner/candidates/<int:candidate_id>/review",
    methods=["POST"]
)
@owner_required
def review_candidate(candidate_id):

    action = request.form.get("action", "").strip().lower()

    if action not in ("approve", "reject"):
        abort(400, description="Invalid review action.")

    status = "approved" if action == "approve" else "rejected"

    conn = get_db()

    try:
        result = conn.execute("""
            UPDATE candidate
            SET approval_status = %s
            WHERE candidate_id = %s
              AND user_id IS NOT NULL
              AND approval_status = 'pending'
            RETURNING candidate_id
        """, (status, candidate_id)).fetchone()

        if not result:
            abort(404, description="Pending candidate application not found.")

        conn.commit()

    finally:
        conn.close()

    return redirect(url_for("owner_candidates"))

register_password_reset(app,get_db)
register_owner_management(app,get_db,owner_required)
    
if __name__ == '__main__':
    app.run(debug=False)




