import json
import os
import re
import requests
import traceback
from html import escape
from datetime import datetime
from functools import wraps
from typing import Optional
from pathlib import Path
from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "injah-dev-secret-change-me")

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data.json"

# Resend / Email
# Variables Render nécessaires :
# RESEND_API_KEY = clé API Resend commençant par re_
# MAIL_ADMIN = adresse qui reçoit les demandes du formulaire
# SECRET_KEY = clé secrète Flask
# Optionnel : MAIL_FROM_EMAIL = onboarding@resend.dev ou une adresse de domaine vérifié Resend
MAIL_ADMIN = os.getenv("MAIL_ADMIN", "").strip()
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
MAIL_FROM_NAME = os.getenv("MAIL_FROM_NAME", "Cabinet INJAH Consulting").strip()
MAIL_FROM_EMAIL = os.getenv("MAIL_FROM_EMAIL", "onboarding@resend.dev").strip()

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def load_data():
    if not DATA_PATH.exists():
        return {}
    with DATA_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_data(data):
    with DATA_PATH.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def split_lines(text):
    return [line.strip() for line in (text or "").splitlines() if line.strip()]


def slugify(text):
    text = (text or "").strip().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or f"item-{int(datetime.now().timestamp())}"


def current_user():
    return session.get("admin_user")


def is_admin():
    return current_user() is not None


def is_super_admin():
    user = current_user() or {}
    return user.get("role") == "super_admin"


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not is_admin():
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper


def super_admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not is_admin():
            return redirect(url_for("admin_login"))
        if not is_super_admin():
            flash("Accès réservé au Super Admin.")
            return redirect(url_for("admin_dashboard"))
        return fn(*args, **kwargs)
    return wrapper


def password_change_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return redirect(url_for("admin_login"))
        if user.get("must_change_password") and request.endpoint not in ["admin_change_password", "admin_logout"]:
            return redirect(url_for("admin_change_password"))
        return fn(*args, **kwargs)
    return wrapper


def log_activity(action):
    data = load_data()
    user = current_user() or {"username": "system", "name": "Système"}
    data.setdefault("activity_log", []).insert(0, {
        "date": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "user": user.get("name") or user.get("username"),
        "username": user.get("username"),
        "action": action
    })
    data["activity_log"] = data["activity_log"][:80]
    save_data(data)


def build_modal_data(data):
    modal = {}
    for item in data.get("expertises", []):
        if item.get("active", True):
            modal[item["key"]] = {
                "kicker": "Expertise",
                "title": item.get("title", ""),
                "intro": item.get("intro", ""),
                "aTitle": item.get("a_title", "Ce que nous faisons"),
                "bTitle": item.get("b_title", "Ce que vous gagnez"),
                "a": item.get("a", []),
                "b": item.get("b", []),
                "extra": ""
            }
    for member in data.get("team", []):
        if member.get("active", True):
            extra = ""
            if member.get("linkedin"):
                extra = f'<a class="btn btn-secondary" href="{member["linkedin"]}" target="_blank" rel="noopener">Voir LinkedIn</a>'
            modal[member["key"]] = {
                "kicker": "Notre équipe",
                "title": member.get("name", ""),
                "intro": member.get("intro", ""),
                "aTitle": member.get("a_title", "Expertise"),
                "bTitle": member.get("b_title", "Parcours"),
                "a": member.get("a", []),
                "b": member.get("b", []),
                "extra": extra
            }
    for case in data.get("cases", []):
        if case.get("active", True):
            modal[case["key"]] = {
                "kicker": "Cas client",
                "title": case.get("title", ""),
                "intro": case.get("intro", ""),
                "aTitle": case.get("a_title", "Intervention"),
                "bTitle": case.get("b_title", "Résultat"),
                "a": case.get("a", []),
                "b": case.get("b", []),
                "extra": ""
            }
    return modal


def send_email(to_email: str, subject: str, html_body: str, reply_to: Optional[str] = None):
    """Envoie un email via Resend API."""
    if not RESEND_API_KEY:
        raise RuntimeError("RESEND_API_KEY manquante dans les variables Render")
    if not MAIL_ADMIN:
        raise RuntimeError("MAIL_ADMIN manquante dans les variables Render")

    payload = {
        "from": f"{MAIL_FROM_NAME} <{MAIL_FROM_EMAIL}>",
        "to": [to_email],
        "subject": subject,
        "html": html_body,
    }

    if reply_to:
        payload["reply_to"] = reply_to

    response = requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {RESEND_API_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=20,
    )

    if response.status_code >= 400:
        raise RuntimeError(f"Resend error {response.status_code}: {response.text}")

    return response.json()


@app.route("/")
def home():
    data = load_data()
    return render_template("index.html", data=data, modal_data=build_modal_data(data))


@app.route("/contact", methods=["POST"])
def contact():
    data_form = request.get_json(silent=True) or {}

    name = data_form.get("name", "").strip()
    company = data_form.get("company", "").strip()
    email = data_form.get("email", "").strip()
    phone = data_form.get("phone", "").strip()
    address = data_form.get("address", "").strip()
    service = data_form.get("service", "").strip()
    urgency = data_form.get("urgency", "").strip()
    message = data_form.get("message", "").strip()

    if not name or not email or not message:
        return jsonify({
            "success": False,
            "message": "Veuillez remplir votre nom, votre email et votre message."
        }), 400

    if not EMAIL_REGEX.match(email):
        return jsonify({"success": False, "message": "Adresse email invalide."}), 400

    def clean(value):
        value = (value or "").strip()
        return escape(value) if value else "Non renseigné"

    safe_name = clean(name)
    safe_company = clean(company)
    safe_email = clean(email)
    safe_phone = clean(phone)
    safe_address = clean(address)
    safe_service = clean(service)
    safe_urgency = clean(urgency)
    safe_message = escape(message)

    admin_html = f"""
    <div style="font-family:Arial,sans-serif;background:#f6f8fb;padding:28px;">
      <div style="max-width:760px;margin:auto;background:white;border-radius:18px;border:1px solid #dce7f5;padding:26px;color:#101735;">
        <h2 style="margin-top:0;">Nouvelle demande depuis le site INJAH</h2>

        <table style="width:100%;border-collapse:collapse;margin-top:18px;">
          <tr>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;font-weight:bold;width:180px;">Nom</td>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;">{safe_name}</td>
          </tr>
          <tr>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;font-weight:bold;">Entreprise</td>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;">{safe_company}</td>
          </tr>
          <tr>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;font-weight:bold;">Email</td>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;"><a href="mailto:{safe_email}">{safe_email}</a></td>
          </tr>
          <tr>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;font-weight:bold;">Téléphone</td>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;">{safe_phone}</td>
          </tr>
          <tr>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;font-weight:bold;">Adresse / Ville</td>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;">{safe_address}</td>
          </tr>
          <tr>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;font-weight:bold;">Besoin</td>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;">{safe_service}</td>
          </tr>
          <tr>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;font-weight:bold;">Urgence</td>
            <td style="padding:10px;border-bottom:1px solid #e5eef9;">{safe_urgency}</td>
          </tr>
        </table>

        <p style="margin:24px 0 10px;font-weight:bold;">Message :</p>
        <div style="white-space:pre-wrap;background:#f4f8ff;border:1px solid #dbeafe;border-radius:12px;padding:16px;">{safe_message}</div>
      </div>
    </div>
    """

    try:
        # Option B : envoi uniquement au cabinet.
        # Aucun email automatique n'est envoyé au client.
        send_email(MAIL_ADMIN, "Nouvelle demande site INJAH", admin_html, reply_to=email)
    except Exception as exc:
        print("Erreur email:", repr(exc))
        traceback.print_exc()
        return jsonify({
            "success": False,
            "message": "Le serveur a reçu la demande, mais l'envoi email a échoué. Vérifie RESEND_API_KEY et MAIL_ADMIN dans Render, puis regarde les logs Render."
        }), 500

    return jsonify({
        "success": True,
        "message": "Votre demande a bien été enregistrée. Un consultant INJAH vous recontactera sous 48 heures ouvrées."
    })


@app.route("/health")
def health():
    return jsonify({
        "success": True,
        "status": "ok",
        "resend_api_key_configured": bool(RESEND_API_KEY),
        "mail_admin_configured": bool(MAIL_ADMIN),
        "mail_from_email": MAIL_FROM_EMAIL
    })


@app.errorhandler(404)
def json_404(error):
    if request.path.startswith("/contact") or request.path.startswith("/health"):
        return jsonify({"success": False, "message": "Route introuvable sur Flask. Vérifie Render: Web Service, Root Directory, Start Command gunicorn app:app."}), 404
    return render_template("index.html", data=load_data(), modal_data=build_modal_data(load_data())), 404


@app.errorhandler(500)
def json_500(error):
    if request.path.startswith("/contact") or request.path.startswith("/health"):
        return jsonify({"success": False, "message": "Erreur serveur Flask. Regarde les logs Render pour le détail."}), 500
    return error


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        data = load_data()
        for user in data.get("users", []):
            if user.get("active", True) and user.get("username", "").lower() == username and user.get("password") == password:
                session["admin_user"] = {
                    "username": user.get("username"),
                    "name": user.get("name"),
                    "role": user.get("role"),
                    "must_change_password": user.get("must_change_password", False)
                }
                log_activity("Connexion à l’administration")
                if user.get("must_change_password", False):
                    return redirect(url_for("admin_change_password"))
                return redirect(url_for("admin_dashboard"))
        flash("Identifiant ou mot de passe incorrect.")
    return render_template("admin_login.html")


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


@app.route("/admin")
@admin_required
def admin():
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/dashboard")
@admin_required
@password_change_required
def admin_dashboard():
    data = load_data()
    return render_template("admin_dashboard.html", data=data, user=current_user(), super_admin=is_super_admin())


@app.route("/admin/hero")
@admin_required
@password_change_required
def admin_hero():
    data = load_data()
    return render_template("admin_hero.html", data=data, user=current_user(), super_admin=is_super_admin())


@app.route("/admin/stats")
@admin_required
@password_change_required
def admin_stats():
    data = load_data()
    return render_template("admin_stats.html", data=data, user=current_user(), super_admin=is_super_admin())


@app.route("/admin/expertises")
@admin_required
@password_change_required
def admin_expertises():
    data = load_data()
    return render_template("admin_collection.html", data=data, collection="expertises", title="Expertises", user=current_user(), super_admin=is_super_admin())


@app.route("/admin/team")
@admin_required
@password_change_required
def admin_team():
    data = load_data()
    return render_template("admin_collection.html", data=data, collection="team", title="Équipe", user=current_user(), super_admin=is_super_admin())


@app.route("/admin/cases")
@admin_required
@password_change_required
def admin_cases():
    data = load_data()
    return render_template("admin_collection.html", data=data, collection="cases", title="Cas clients", user=current_user(), super_admin=is_super_admin())


@app.route("/admin/contact")
@admin_required
@password_change_required
def admin_contact():
    data = load_data()
    return render_template("admin_contact.html", data=data, user=current_user(), super_admin=is_super_admin())


@app.route("/admin/settings")
@admin_required
@password_change_required
def admin_settings():
    data = load_data()
    return render_template("admin_settings.html", data=data, user=current_user(), super_admin=is_super_admin())


@app.route("/admin/users")
@super_admin_required
@password_change_required
def admin_users():
    data = load_data()
    return render_template("admin_users.html", data=data, user=current_user(), super_admin=True)


@app.route("/admin/activity")
@admin_required
@password_change_required
def admin_activity():
    data = load_data()
    return render_template("admin_activity.html", data=data, user=current_user(), super_admin=is_super_admin())


@app.route("/admin/save/settings", methods=["POST"])
@admin_required
def admin_save_settings():
    data = load_data()
    data["settings"]["whatsapp"] = request.form.get("whatsapp", "").strip()
    data["settings"]["footer_email"] = request.form.get("footer_email", "").strip()
    data["settings"]["location"] = request.form.get("location", "").strip()
    save_data(data)
    log_activity("Modification des réglages généraux")
    flash("Paramètres mis à jour.")
    return redirect(request.referrer or url_for("admin_settings"))


@app.route("/admin/save/hero", methods=["POST"])
@admin_required
def admin_save_hero():
    data = load_data()
    data["hero"]["eyebrow"] = request.form.get("eyebrow", "").strip()
    data["hero"]["title_lines"] = split_lines(request.form.get("title_lines", ""))
    data["hero"]["subtitle"] = request.form.get("subtitle", "").strip()
    data["hero"]["primary_cta"] = request.form.get("primary_cta", "").strip()
    data["hero"]["secondary_cta"] = request.form.get("secondary_cta", "").strip()
    save_data(data)
    log_activity("Modification du Hero")
    flash("Hero mis à jour.")
    return redirect(request.referrer or url_for("admin_hero"))


@app.route("/admin/save/stats", methods=["POST"])
@admin_required
def admin_save_stats():
    data = load_data()
    stats = []
    count = int(request.form.get("count", 0))
    for i in range(count):
        stats.append({
            "value": int(request.form.get(f"value_{i}", 0) or 0),
            "suffix": request.form.get(f"suffix_{i}", "").strip(),
            "label": request.form.get(f"label_{i}", "").strip()
        })
    data["stats"] = stats
    save_data(data)
    log_activity("Modification des chiffres de crédibilité")
    flash("Chiffres mis à jour.")
    return redirect(request.referrer or url_for("admin_stats"))


@app.route("/admin/add/stat", methods=["POST"])
@admin_required
def admin_add_stat():
    data = load_data()
    data.setdefault("stats", []).append({"value": 0, "suffix": "", "label": "Nouveau chiffre"})
    save_data(data)
    log_activity("Ajout d’un chiffre")
    return redirect(url_for("admin_stats"))


@app.route("/admin/delete/stat/<int:index>", methods=["POST"])
@admin_required
def admin_delete_stat(index):
    data = load_data()
    if 0 <= index < len(data.get("stats", [])):
        data["stats"].pop(index)
    save_data(data)
    log_activity("Suppression d’un chiffre")
    return redirect(url_for("admin_stats"))


def save_collection(collection):
    data = load_data()
    items = []
    count = int(request.form.get("count", 0))
    for i in range(count):
        key = request.form.get(f"key_{i}", "").strip() or slugify(request.form.get(f"title_{i}", ""))
        item = {
            "number": request.form.get(f"number_{i}", "").strip(),
            "key": key,
            "title": request.form.get(f"title_{i}", "").strip(),
            "summary": request.form.get(f"summary_{i}", "").strip(),
            "intro": request.form.get(f"intro_{i}", "").strip(),
            "a_title": request.form.get(f"a_title_{i}", "").strip() or "Ce que nous faisons",
            "b_title": request.form.get(f"b_title_{i}", "").strip() or "Ce que vous gagnez",
            "a": split_lines(request.form.get(f"a_{i}", "")),
            "b": split_lines(request.form.get(f"b_{i}", "")),
            "active": request.form.get(f"active_{i}") == "on"
        }
        if collection == "team":
            item.update({
                "name": request.form.get(f"name_{i}", "").strip(),
                "role": request.form.get(f"role_{i}", "").strip(),
                "tag": request.form.get(f"tag_{i}", "").strip(),
                "photo": request.form.get(f"photo_{i}", "").strip(),
                "linkedin": request.form.get(f"linkedin_{i}", "").strip(),
            })
            item["title"] = item["name"]
        items.append(item)
    data[collection] = items
    save_data(data)


@app.route("/admin/save/<collection>", methods=["POST"])
@admin_required
def admin_save_collection(collection):
    if collection not in ["expertises", "team", "cases"]:
        return redirect(url_for("admin_dashboard"))
    save_collection(collection)
    log_activity(f"Modification de la section {collection}")
    flash(f"{collection} mis à jour.")
    return redirect(request.referrer or url_for("admin_dashboard"))


@app.route("/admin/add/<collection>", methods=["POST"])
@admin_required
def admin_add_collection(collection):
    if collection not in ["expertises", "team", "cases"]:
        return redirect(url_for("admin_dashboard"))
    data = load_data()
    if collection == "team":
        new = {
            "key": f"membre-{len(data.get(collection, [])) + 1}",
            "name": "Nouveau membre",
            "role": "Poste",
            "tag": "Expertise",
            "photo": "",
            "linkedin": "",
            "intro": "Description du profil.",
            "a_title": "Expertise",
            "b_title": "Parcours",
            "a": ["Point 1"],
            "b": ["Point 1"],
            "active": True
        }
    else:
        new = {
            "number": f"{len(data.get(collection, [])) + 1:02d}",
            "key": f"item-{len(data.get(collection, [])) + 1}",
            "title": "Nouveau contenu",
            "summary": "Résumé court.",
            "intro": "Description détaillée.",
            "a_title": "Ce que nous faisons",
            "b_title": "Ce que vous gagnez",
            "a": ["Point 1"],
            "b": ["Point 1"],
            "active": True
        }
    data.setdefault(collection, []).append(new)
    save_data(data)
    log_activity(f"Ajout dans la section {collection}")
    return redirect(request.referrer or url_for("admin_dashboard"))


@app.route("/admin/delete/<collection>/<int:index>", methods=["POST"])
@admin_required
def admin_delete_collection(collection, index):
    if collection not in ["expertises", "team", "cases"]:
        return redirect(url_for("admin_dashboard"))
    data = load_data()
    if 0 <= index < len(data.get(collection, [])):
        data[collection].pop(index)
    save_data(data)
    log_activity(f"Suppression dans la section {collection}")
    return redirect(request.referrer or url_for("admin_dashboard"))


@app.route("/admin/save/contact", methods=["POST"])
@admin_required
def admin_save_contact():
    data = load_data()
    data["contact"]["title"] = request.form.get("title", "").strip()
    data["contact"]["subtitle"] = request.form.get("subtitle", "").strip()
    data["contact"]["button"] = request.form.get("button", "").strip()
    save_data(data)
    log_activity("Modification du bloc contact")
    flash("Contact mis à jour.")
    return redirect(request.referrer or url_for("admin_contact"))


@app.route("/admin/save/users", methods=["POST"])
@super_admin_required
def admin_save_users():
    data = load_data()
    users = []
    count = int(request.form.get("count", 0))
    for i in range(count):
        username = request.form.get(f"username_{i}", "").strip().lower()
        if not username:
            continue
        users.append({
            "username": username,
            "password": request.form.get(f"password_{i}", "").strip(),
            "name": request.form.get(f"name_{i}", "").strip(),
            "role": request.form.get(f"role_{i}", "admin").strip(),
            "active": request.form.get(f"active_{i}") == "on",
            "must_change_password": request.form.get(f"must_change_password_{i}") == "on"
        })
    data["users"] = users
    save_data(data)
    log_activity("Modification des comptes utilisateurs")
    flash("Utilisateurs mis à jour.")
    return redirect(url_for("admin_users"))


@app.route("/admin/add/user", methods=["POST"])
@super_admin_required
def admin_add_user():
    data = load_data()
    data.setdefault("users", []).append({
        "username": "nouveau",
        "password": "motdepasse",
        "name": "Nouvel utilisateur",
        "role": "admin",
        "active": True,
        "must_change_password": True
    })
    save_data(data)
    log_activity("Ajout d’un utilisateur")
    return redirect(url_for("admin_users"))


@app.route("/admin/delete/user/<int:index>", methods=["POST"])
@super_admin_required
def admin_delete_user(index):
    data = load_data()
    if 0 <= index < len(data.get("users", [])):
        data["users"].pop(index)
    save_data(data)
    log_activity("Suppression d’un utilisateur")
    return redirect(url_for("admin_users"))


@app.route("/admin/change-password", methods=["GET", "POST"])
@admin_required
def admin_change_password():
    user_session = current_user()
    data = load_data()

    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(new_password) < 8:
            flash("Le nouveau mot de passe doit contenir au moins 8 caractères.")
            return render_template("admin_change_password.html", user=user_session, forced=user_session.get("must_change_password", False))

        if new_password != confirm_password:
            flash("Les deux mots de passe ne correspondent pas.")
            return render_template("admin_change_password.html", user=user_session, forced=user_session.get("must_change_password", False))

        for account in data.get("users", []):
            if account.get("username") == user_session.get("username"):
                if account.get("password") != current_password:
                    flash("Mot de passe actuel incorrect.")
                    return render_template("admin_change_password.html", user=user_session, forced=user_session.get("must_change_password", False))

                account["password"] = new_password
                account["must_change_password"] = False
                save_data(data)

                session["admin_user"]["must_change_password"] = False
                log_activity("Modification de son mot de passe")
                flash("Mot de passe modifié avec succès.")
                return redirect(url_for("admin_dashboard"))

        flash("Compte introuvable.")
    return render_template("admin_change_password.html", user=user_session, forced=user_session.get("must_change_password", False))


if __name__ == "__main__":
    app.run(debug=True)
