
import os
import hmac
import hashlib
import secrets
import smtplib
import re

from email.message import EmailMessage

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    current_app
)

from werkzeug.security import generate_password_hash


password_reset_bp = Blueprint(
    "password_reset",
    __name__
)


# --------------------------------------------------
# HASH OTP AND RESET TOKEN
# --------------------------------------------------

def secure_hash(value):

    secret = current_app.config["SECRET_KEY"]

    return hmac.new(
        secret.encode("utf-8"),
        value.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()


# --------------------------------------------------
# SEND OTP THROUGH GMAIL
# --------------------------------------------------

def send_otp_email(receiver_email, otp):

    sender_email = os.getenv("MAIL_USERNAME")
    app_password = os.getenv("MAIL_PASSWORD")
    mail_server = os.getenv("MAIL_SERVER","smtp.gmail.com")
    mail_port = int(os.getenv("MAIL_PORT","587"))
    if not sender_email or not app_password:
        raise RuntimeError("Gmail SMTP credentials are missing.")

    message = EmailMessage()

    message["Subject"] = "CivicVote - Password Reset OTP"
    message["From"] = sender_email
    message["To"] = receiver_email

    message.set_content(
        f"""
Hello,

You requested to reset your CivicVote account password.

Your verification code is:

{otp}

This code is valid for 5 minutes.

If you did not request this password reset,
please ignore this email.

Regards,
CivicVote Team
"""
    )

    with smtplib.SMTP(mail_server,mail_port) as server:

        server.starttls()

        server.login(
            sender_email,
            app_password
        )

        server.send_message(message)


# --------------------------------------------------
# FORGOT PASSWORD
# --------------------------------------------------

@password_reset_bp.route(
    "/forgot-password",
    methods=["GET", "POST"]
)
def forgot_password():

    message = None

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        if not email:

            message = "Please enter your registered email."

            return render_template(
                "forgot_password.html",
                message=message
            )

        otp = str(
            secrets.randbelow(900000) + 100000
        )

        otp_hash = secure_hash(otp)

        conn = current_app.config["GET_DB"]()

        user_id = None
        otp_created = False

        try:

            user = conn.execute("""
                SELECT user_id, email
                FROM newuser
                WHERE LOWER(email) = LOWER(%s)
            """, (email,)).fetchone()

            if user:

                user_id = user["user_id"]

                result = conn.execute("""
                    INSERT INTO password_reset_otps (
                        user_id,
                        otp_hash,
                        expires_at,
                        attempts,
                        created_at,
                        last_sent_at,
                        used_at,
                        reset_token_hash,
                        reset_expires_at,
                        reset_completed_at
                    )
                    VALUES (
                        %s,
                        %s,
                        NOW() + INTERVAL '5 minutes',
                        0,
                        NOW(),
                        NOW(),
                        NULL,
                        NULL,
                        NULL,
                        NULL
                    )

                    ON CONFLICT (user_id)

                    DO UPDATE SET
                        otp_hash = EXCLUDED.otp_hash,
                        expires_at = EXCLUDED.expires_at,
                        attempts = 0,
                        created_at = NOW(),
                        last_sent_at = NOW(),
                        used_at = NULL,
                        reset_token_hash = NULL,
                        reset_expires_at = NULL,
                        reset_completed_at = NULL

                    WHERE password_reset_otps.last_sent_at
                        <= NOW() - INTERVAL '60 seconds'

                    RETURNING otp_id
                """, (
                    user_id,
                    otp_hash
                )).fetchone()

                otp_created = bool(result)

            conn.commit()

        except Exception:

            conn.rollback()
            raise

        finally:

            conn.close()

        if otp_created:

            try:

                send_otp_email(email, otp)

            except Exception:

                # Invalidate the OTP if email delivery fails.
                conn = current_app.config["GET_DB"]()

                try:

                    conn.execute("""
                        UPDATE password_reset_otps
                        SET used_at = NOW()
                        WHERE user_id = %s
                          AND otp_hash = %s
                    """, (
                        user_id,
                        otp_hash
                    ))

                    conn.commit()

                finally:

                    conn.close()

                current_app.logger.exception(
                    "Password reset email could not be sent."
                )

                message = (
                    "Unable to send the verification email. "
                    "Please try again later."
                )

                return render_template(
                    "forgot_password.html",
                    message=message
                )

        message = (
            "If the account exists and the resend cooldown "
            "has passed, a verification code has been sent."
        )
        if otp_created:
            return redirect(url_for("password_reset.verify_reset_otp",email=email))

    return render_template(
        "forgot_password.html",
        message=message
    )


# --------------------------------------------------
# VERIFY OTP
# --------------------------------------------------

@password_reset_bp.route(
    "/verify-reset-otp",
    methods=["GET", "POST"]
)
def verify_reset_otp():

    message = None
    email = request.args.get("email","").strip().lower()
    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        otp = request.form.get(
            "otp", ""
        ).strip()

        if not re.fullmatch(r"\d{6}", otp):

            message = "Enter a valid six-digit OTP."

            return render_template(
                "verify_otp.html",
                message=message
            )

        conn = current_app.config["GET_DB"]()

        try:

            user = conn.execute("""
                SELECT user_id
                FROM newuser
                WHERE LOWER(email) = LOWER(%s)
            """, (email,)).fetchone()

            if not user:

                message = "Invalid or expired OTP."

                return render_template(
                    "verify_otp.html",
                    message=message
                )

            record = conn.execute("""
                SELECT
                    otp_hash,
                    expires_at > NOW() AS is_not_expired,
                    attempts,
                    used_at

                FROM password_reset_otps

                WHERE user_id = %s

                FOR UPDATE
            """, (user["user_id"],)).fetchone()

            if (
                not record
                or record["used_at"] is not None
                or not record["is_not_expired"]
                or record["attempts"] >= 5
            ):

                conn.rollback()

                message = "Invalid or expired OTP."

                return render_template(
                    "verify_otp.html",
                    message=message
                )

            submitted_hash = secure_hash(otp)

            if not hmac.compare_digest(
                submitted_hash,
                record["otp_hash"]
            ):

                conn.execute("""
                    UPDATE password_reset_otps
                    SET attempts = attempts + 1
                    WHERE user_id = %s
                """, (user["user_id"],))

                conn.commit()

                message = "Incorrect OTP. Please try again."

                return render_template(
                    "verify_otp.html",
                    message=message
                )

            # OTP is correct.
            # Generate a separate one-time reset token.

            reset_token = secrets.token_urlsafe(32)

            reset_token_hash = secure_hash(reset_token)

            conn.execute("""
                UPDATE password_reset_otps

                SET
                    used_at = NOW(),
                    reset_token_hash = %s,
                    reset_expires_at =
                        NOW() + INTERVAL '10 minutes',
                    reset_completed_at = NULL

                WHERE user_id = %s
            """, (
                reset_token_hash,
                user["user_id"]
            ))

            conn.commit()

            session["password_reset_token"] = reset_token

        except Exception:

            conn.rollback()
            raise

        finally:

            conn.close()

        return redirect(
            url_for("password_reset.reset_password")
        )

    return render_template(
        "verify_otp.html",
        message=message,
        email=email
    )


# --------------------------------------------------
# RESET PASSWORD
# --------------------------------------------------

@password_reset_bp.route(
    "/reset-password",
    methods=["GET", "POST"]
)
def reset_password():

    reset_token = session.get(
        "password_reset_token"
    )

    if not reset_token:

        return redirect(
            url_for("password_reset.forgot_password")
        )

    reset_token_hash = secure_hash(reset_token)

    conn = current_app.config["GET_DB"]()

    try:

        if request.method == "GET":

            record = conn.execute("""
                SELECT user_id

                FROM password_reset_otps

                WHERE reset_token_hash = %s
                  AND reset_expires_at > NOW()
                  AND reset_completed_at IS NULL
            """, (reset_token_hash,)).fetchone()

            if not record:

                session.pop(
                    "password_reset_token",
                    None
                )

                return redirect(
                    url_for("password_reset.forgot_password")
                )

            return render_template(
                "reset_password.html"
            )

        password = request.form.get(
            "password", ""
        )

        confirm_password = request.form.get(
            "confirm_password", ""
        )

        if len(password) < 8 or len(password) > 128:

            return render_template(
                "reset_password.html",
                message="Password must be between 8 and 128 characters."
            )

        if password != confirm_password:

            return render_template(
                "reset_password.html",
                message="Passwords do not match."
            )

        # Lock and validate the reset authorization.
        record = conn.execute("""
            SELECT user_id

            FROM password_reset_otps

            WHERE reset_token_hash = %s
              AND reset_expires_at > NOW()
              AND reset_completed_at IS NULL

            FOR UPDATE
        """, (reset_token_hash,)).fetchone()

        if not record:

            conn.rollback()

            session.pop(
                "password_reset_token",
                None
            )

            return redirect(
                url_for("password_reset.forgot_password")
            )

        hashed_password = generate_password_hash(password)

        updated_user = conn.execute("""
            UPDATE newuser

            SET password = %s

            WHERE user_id = %s

            RETURNING user_id
        """, (
            hashed_password,
            record["user_id"]
        )).fetchone()

        if not updated_user:

            conn.rollback()

            return render_template(
                "reset_password.html",
                message="Unable to update your password."
            )

        # Consume the reset authorization.
        conn.execute("""
            UPDATE password_reset_otps

            SET
                reset_completed_at = NOW(),
                reset_token_hash = NULL,
                reset_expires_at = NULL

            WHERE user_id = %s
        """, (record["user_id"],))

        conn.commit()

        session.pop(
            "password_reset_token",
            None
        )

        return render_template(
            "reset_password.html",
            success="Your password has been reset successfully. You can now sign in."
        )

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# --------------------------------------------------
# REGISTER BLUEPRINT
# --------------------------------------------------

def register_password_reset(app, get_db):

    app.config["GET_DB"] = get_db

    app.register_blueprint(password_reset_bp)
    
