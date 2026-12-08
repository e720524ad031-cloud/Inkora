
import os
import secrets
import hmac
import re
from functools import wraps

from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    abort,
    redirect,
    url_for,
    session
)

from werkzeug.utils import secure_filename
from database import get_connection


# ==========================================
# FLASK CONFIGURATION
# ==========================================

app = Flask(__name__)

app.config.update(
    SECRET_KEY=os.environ["INKORA_SECRET"],
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=5 * 1024 * 1024,
    UPLOAD_FOLDER=os.path.join(
        app.root_path,
        "static",
        "images"
    )
)

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

ADMIN_USER = os.environ["INKORA_ADMIN_USER"]
ADMIN_PASSWORD = os.environ["INKORA_ADMIN_PASSWORD"]

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
ARTICLE_STATUSES = {"draft", "published"}


# ==========================================
# IMAGE VALIDATION
# ==========================================

def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )


def save_uploaded_image(file):

    if not file or not file.filename:
        return None

    if not allowed_file(file.filename):
        raise ValueError(
            "Only JPG, JPEG, PNG and WEBP images are allowed"
        )

    original_name = secure_filename(file.filename)

    if not original_name:
        raise ValueError("Invalid image filename")

    extension = original_name.rsplit(".", 1)[1].lower()

    unique_name = secrets.token_hex(8) + "." + extension

    save_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        unique_name
    )

    file.save(save_path)

    return unique_name


# ==========================================
# CSRF PROTECTION
# ==========================================

def csrf_token():

    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)

    return session["_csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def verify_csrf():

    if request.method == "POST":

        token = (
            request.form.get("_csrf")
            or request.form.get("csrf_token")
            or request.headers.get("X-CSRF-Token", "")
        )

        saved = session.get("_csrf", "")

        if not saved or not hmac.compare_digest(token, saved):
            abort(403)


# ==========================================
# ADMIN AUTHENTICATION
# ==========================================

def admin_required(view):

    @wraps(view)
    def wrapper(*args, **kwargs):

        if not session.get("admin_logged_in"):
            return redirect(url_for("login"))

        return view(*args, **kwargs)

    return wrapper


# ==========================================
# ADMIN LOGIN
# ==========================================

@app.route("/admin/login", methods=["GET", "POST"])
def login():

    error = None

    if request.method == "POST":

        username = request.form.get("username", "")
        password = request.form.get("password", "")

        valid_user = hmac.compare_digest(
            username.encode("utf-8"),
            ADMIN_USER.encode("utf-8")
        )

        valid_password = hmac.compare_digest(
            password.encode("utf-8"),
            ADMIN_PASSWORD.encode("utf-8")
        )

        if valid_user and valid_password:

            session.clear()
            session["admin_logged_in"] = True

            return redirect(url_for("admin"))

        error = "Invalid username or password"

    return render_template(
        "login.html",
        error=error
    )


# ==========================================
# ADMIN LOGOUT
# ==========================================

@app.route("/admin/logout", methods=["POST"])
@admin_required
def logout():

    session.clear()

    return redirect(url_for("login"))


# ==========================================
# PUBLIC PAGES
# ==========================================

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")


# ==========================================
# CONTACT FORM API
# ==========================================

@app.route("/api/contact", methods=["POST"])
def save_contact_message():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid request"
        }), 400

    name = data.get("name", "")
    email = data.get("email", "")
    subject = data.get("subject", "")
    message = data.get("message", "")

    if not all(
        isinstance(value, str)
        for value in [name, email, subject, message]
    ):
        return jsonify({
            "error": "Invalid form data"
        }), 400

    name = name.strip()
    email = email.strip()
    subject = subject.strip()
    message = message.strip()

    if not all([name, email, subject, message]):
        return jsonify({
            "error": "Please fill in all fields."
        }), 400

    if (
        len(name) > 100
        or len(email) > 150
        or len(subject) > 200
        or len(message) > 5000
    ):
        return jsonify({
            "error": "One or more fields exceed the allowed length."
        }), 400

    if not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        email
    ):
        return jsonify({
            "error": "Enter a valid email address."
        }), 400

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                INSERT INTO contact_messages
                (name, email, subject, message, status)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (name, email, subject, message, "unread")
            )

        connection.commit()

        return jsonify({
            "message": "Contact message saved successfully."
        }), 201

    except Exception:

        connection.rollback()

        app.logger.exception(
            "Contact message save failed"
        )

        return jsonify({
            "error": "Unable to save your message. Please try again."
        }), 500

    finally:
        connection.close()


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.route("/admin")
@admin_required
def admin():

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT *
                FROM articles
                ORDER BY created_at DESC
                """
            )

            articles = cursor.fetchall()

            cursor.execute(
                """
                SELECT *
                FROM contact_messages
                ORDER BY created_at DESC
                """
            )

            contact_messages = cursor.fetchall()

            cursor.execute(
                """
                SELECT COUNT(*) AS total
                FROM contact_messages
                """
            )

            total_messages = cursor.fetchone()["total"]

            cursor.execute(
                """
                SELECT COUNT(*) AS total
                FROM contact_messages
                WHERE status = 'unread'
                """
            )

            unread_messages = cursor.fetchone()["total"]

    finally:
        connection.close()

    total_articles = len(articles)

    categories = {
        article["category"]
        for article in articles
        if article["category"]
    }

    total_categories = len(categories)

    total_published = sum(
        1 for article in articles
        if article.get("status") == "published"
    )

    total_drafts = sum(
        1 for article in articles
        if article.get("status") == "draft"
    )

    return render_template(
        "admin.html",
        articles=articles,
        total_articles=total_articles,
        total_categories=total_categories,
        total_published=total_published,
        total_drafts=total_drafts,
        contact_messages=contact_messages,
        total_messages=total_messages,
        unread_messages=unread_messages
    )


# ==========================================
# MARK CONTACT MESSAGE AS READ
# ==========================================

@app.route(
    "/admin/contact-message/read/<int:message_id>",
    methods=["POST"]
)
@admin_required
def mark_contact_read(message_id):

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                UPDATE contact_messages
                SET status = 'read'
                WHERE id = %s
                """,
                (message_id,)
            )

            if cursor.rowcount == 0:
                abort(404)

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:
        connection.close()

    return redirect(
        url_for("admin") + "#contactMessages"
    )


# ==========================================
# DELETE CONTACT MESSAGE
# ==========================================

@app.route(
    "/admin/contact-message/delete/<int:message_id>",
    methods=["POST"]
)
@admin_required
def delete_contact_message(message_id):

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                DELETE FROM contact_messages
                WHERE id = %s
                """,
                (message_id,)
            )

            if cursor.rowcount == 0:
                abort(404)

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:
        connection.close()

    return redirect(
        url_for("admin") + "#contactMessages"
    )


# ==========================================
# VIEW CONTACT MESSAGE DETAILS
# ==========================================

@app.route(
    "/admin/contact-message/<int:message_id>",
    methods=["GET"]
)
@admin_required
def view_contact_message(message_id):

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT *
                FROM contact_messages
                WHERE id = %s
                """,
                (message_id,)
            )

            message = cursor.fetchone()

            if not message:
                abort(404)

            cursor.execute(
                """
                UPDATE contact_messages
                SET status = 'read'
                WHERE id = %s
                """,
                (message_id,)
            )

        connection.commit()

        message["status"] = "read"

    except Exception:

        connection.rollback()
        raise

    finally:
        connection.close()

    return render_template(
        "contact_message_detail.html",
        message=message
    )


# ==========================================
# ADD ARTICLE PAGE
# ==========================================

@app.route("/admin/add-article")
@admin_required
def admin_add_article():

    return render_template("add_article.html")


# ==========================================
# PUBLIC ARTICLE API
# ==========================================

@app.route("/api/articles", methods=["GET"])
def get_articles():

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT *
                FROM articles
                WHERE status = 'published'
                ORDER BY created_at DESC
                """
            )

            articles = cursor.fetchall()

        return jsonify(articles)

    finally:
        connection.close()


# ==========================================
# ADD ARTICLE API
# ==========================================

@app.route("/api/articles", methods=["POST"])
@admin_required
def add_article():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid JSON"
        }), 400

    fields = ["title", "category", "content", "image"]

    if any(
        not isinstance(data.get(field, ""), str)
        for field in fields
    ):
        return jsonify({
            "error": "Invalid article data"
        }), 400

    title = data.get("title", "").strip()
    category = data.get("category", "").strip()
    content = data.get("content", "").strip()
    image = data.get("image", "").strip()

    status = data.get("status", "published")

    if (
        not isinstance(status, str)
        or status not in ARTICLE_STATUSES
    ):
        return jsonify({
            "error": "Invalid article status"
        }), 400

    if not title or not content:
        return jsonify({
            "error": "Title and content required"
        }), 400

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                INSERT INTO articles
                (title, category, content, image, status)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (title, category, content, image, status)
            )

            article_id = cursor.lastrowid

        connection.commit()

        return jsonify({
            "message": "Article saved successfully",
            "article_id": article_id,
            "status": status
        }), 201

    except Exception:

        connection.rollback()

        app.logger.exception("Article save failed")

        return jsonify({
            "error": "Article save failed"
        }), 500

    finally:
        connection.close()


# ==========================================
# ARTICLE DETAILS
# ==========================================

@app.route("/article/<int:article_id>")
def article_detail(article_id):

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT *
                FROM articles
                WHERE id = %s
                """,
                (article_id,)
            )

            article = cursor.fetchone()

    finally:
        connection.close()

    if not article:
        abort(404)

    if (
        article["status"] == "draft"
        and not session.get("admin_logged_in")
    ):
        abort(404)

    return render_template(
        "article.html",
        article=article
    )


# ==========================================
# EDIT ARTICLE
# ==========================================

@app.route(
    "/admin/edit-article/<int:article_id>",
    methods=["GET", "POST"]
)
@admin_required
def edit_article(article_id):

    connection = get_connection()
    uploaded_image = None

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT *
                FROM articles
                WHERE id = %s
                """,
                (article_id,)
            )

            article = cursor.fetchone()

            if not article:
                abort(404)

            if request.method == "POST":

                title = request.form.get(
                    "title", ""
                ).strip()

                category = request.form.get(
                    "category", ""
                ).strip()

                content = request.form.get(
                    "content", ""
                ).strip()

                status = request.form.get(
                    "status", ""
                ).strip()

                if not title or not content:
                    return "Title and content required", 400

                if status not in ARTICLE_STATUSES:
                    return "Invalid article status", 400

                image = article.get("image") or ""

                image_file = request.files.get("image_file")

                if image_file and image_file.filename:

                    uploaded_image = save_uploaded_image(
                        image_file
                    )

                    image = uploaded_image

                cursor.execute(
                    """
                    UPDATE articles
                    SET title = %s,
                        category = %s,
                        content = %s,
                        image = %s,
                        status = %s
                    WHERE id = %s
                    """,
                    (
                        title,
                        category,
                        content,
                        image,
                        status,
                        article_id
                    )
                )

                connection.commit()

                return redirect(url_for("admin"))

        return render_template(
            "edit_article.html",
            article=article
        )

    except ValueError as error:
        return str(error), 400

    except Exception:

        connection.rollback()

        if uploaded_image:

            image_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                uploaded_image
            )

            if os.path.exists(image_path):
                os.remove(image_path)

        raise

    finally:
        connection.close()


# ==========================================
# PUBLISH / UNPUBLISH ARTICLE
# ==========================================

@app.route(
    "/admin/toggle-status/<int:article_id>",
    methods=["POST"]
)
@admin_required
def toggle_status(article_id):

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT status
                FROM articles
                WHERE id = %s
                """,
                (article_id,)
            )

            article = cursor.fetchone()

            if not article:
                abort(404)

            new_status = (
                "published"
                if article["status"] == "draft"
                else "draft"
            )

            cursor.execute(
                """
                UPDATE articles
                SET status = %s
                WHERE id = %s
                """,
                (new_status, article_id)
            )

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:
        connection.close()

    return redirect(url_for("admin"))


# ==========================================
# DELETE ARTICLE
# ==========================================

@app.route(
    "/admin/delete-article/<int:article_id>",
    methods=["POST"]
)
@admin_required
def delete_article(article_id):

    connection = get_connection()

    try:

        with connection.cursor() as cursor:

            cursor.execute(
                """
                DELETE FROM articles
                WHERE id = %s
                """,
                (article_id,)
            )

            if cursor.rowcount == 0:
                abort(404)

        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:
        connection.close()

    return redirect(url_for("admin"))


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
