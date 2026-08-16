"""
app.py
Singing Bowl Export Desk — a single-dashboard lead generation & outreach tool.
Search the web for leads, score them, and send templated bulk outreach email
with an attached catalog PDF.
"""

import os
import re
import smtplib
from email.message import EmailMessage

from flask import (
    Flask, render_template, request, redirect, url_for, flash, jsonify, Response
)

import config
import db
from utils import (
    unique_emails, scrape_page, score_lead, leads_to_csv,
)

# ---------------------------------------------------------------------------
# APP CONFIG
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = config.FLASK_SECRET_KEY

BASE_DIR = os.path.dirname(__file__)
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
CATALOG_PATH = os.path.join(UPLOAD_FOLDER, "catalog.pdf")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

db.init_db()

MERGE_TAG_RE = re.compile(r"\{\{\s*(\w+)\s*\}\}")

DEFAULT_TEMPLATE = (
    "<p>Hello {{ownerName}},</p>"
    "<p>We export handcrafted singing bowls and Tibetan wellness items for {{businessName}}.</p>"
    "<p>I have attached our product catalog PDF for your review.</p>"
    "<p>WhatsApp: {{whatsappNumber}}</p>"
    "<p><a href='{{unsubscribeUrl}}'>Unsubscribe</a></p>"
)


def render_template_tags(template_html, lead):
    """Replace {{mergeTag}} placeholders with values for this lead."""
    values = {
        "ownerName": lead["owner"] or "there",
        "businessName": lead["business_name"] or "your business",
        "whatsappNumber": config.WHATSAPP_NUMBER or "N/A",
        "unsubscribeUrl": url_for("unsubscribe", lead_id=lead["id"], _external=True),
    }
    return MERGE_TAG_RE.sub(lambda m: str(values.get(m.group(1), "")), template_html)


# ---------------------------------------------------------------------------
# DASHBOARD
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template(
        "index.html",
        stats=db.stats(),
        leads=db.all_leads(),
        search_connected=config.is_search_connected(),
        mail_connected=config.is_mail_connected(),
        mail_account=config.EMAIL,
        catalog_uploaded=os.path.isfile(CATALOG_PATH),
        default_subject="Handcrafted Singing Bowl Export Catalog",
        default_template=DEFAULT_TEMPLATE,
    )


# ---------------------------------------------------------------------------
# LEAD SEARCH
# ---------------------------------------------------------------------------
@app.route("/search", methods=["POST"])
def search_leads():
    if not config.is_search_connected():
        flash("Add your SerpAPI key in Settings before searching.", "error")
        return redirect(url_for("index"))

    keywords = request.form.get("keywords", "").strip()
    countries = request.form.get("countries", "").strip()
    limit = int(request.form.get("limit") or 5)
    seed_urls_raw = request.form.get("seed_urls", "").strip()
    seed_urls = [u.strip() for u in seed_urls_raw.split(",") if u.strip()]

    targets = [(u, "seed_url") for u in seed_urls]

    if keywords:
        try:
            import requests as req

            params = {
                "engine": "google",
                "q": keywords,
                "gl": (countries.split(",")[0].strip().lower() if countries else "us"),
                "num": limit,
                "api_key": config.SERPAPI_KEY,
            }
            resp = req.get("https://serpapi.com/search", params=params, timeout=10)
            data = resp.json()
            for result in data.get("organic_results", [])[:limit]:
                link = result.get("link")
                if link:
                    targets.append((link, "business_website"))
        except Exception as exc:  # noqa: BLE001
            flash(f"SerpAPI search failed: {exc}", "error")

    emails_extracted = 0
    leads_imported = 0
    country_value = countries.split(",")[0].strip() if countries else ""

    for url, source in targets:
        scraped = scrape_page(url)
        found = unique_emails(scraped["emails"])
        emails_extracted += len(found)
        for email in found:
            score = score_lead(email, scraped["phone"], url)
            inserted = db.insert_lead(
                business_name=scraped["title"] or url,
                website=url,
                owner="",
                email=email,
                phone=scraped["phone"],
                country=country_value,
                source=source,
                score=score,
            )
            if inserted:
                leads_imported += 1

    flash(
        f"Search complete. Extracted {emails_extracted} emails and imported {leads_imported} leads.",
        "success",
    )
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# CATALOG UPLOAD
# ---------------------------------------------------------------------------
@app.route("/upload", methods=["POST"])
def upload_catalog():
    file = request.files.get("catalog")
    if not file or file.filename == "":
        flash("Please choose a PDF file to upload.", "error")
        return redirect(url_for("index"))
    if not file.filename.lower().endswith(".pdf"):
        flash("Only PDF files are accepted.", "error")
        return redirect(url_for("index"))
    file.save(CATALOG_PATH)
    flash("Catalog uploaded. Emails will attach this PDF directly.", "success")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# SEND MAIL (single lead — called by the frontend, once per recipient, so the
# page can show a live "Sending email to X..." status line)
# ---------------------------------------------------------------------------
@app.route("/api/send/<int:lead_id>", methods=["POST"])
def api_send(lead_id):
    lead = db.get_lead(lead_id)
    if not lead:
        return jsonify({"ok": False, "message": "Lead not found."}), 404

    if not config.is_mail_connected():
        return jsonify({"ok": False, "message": "Mail is not connected. Add credentials in Settings."}), 400

    subject = request.json.get("subject") if request.is_json else request.form.get("subject")
    template_html = request.json.get("template") if request.is_json else request.form.get("template")
    subject = subject or "Handcrafted Singing Bowl Export Catalog"
    template_html = template_html or DEFAULT_TEMPLATE

    body_html = render_template_tags(template_html, lead)

    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f'{config.SENDER_NAME} <{config.EMAIL}>'
        msg["To"] = lead["email"]
        # Strip tags for a plain-text fallback, keep HTML as the real body
        plain = re.sub("<[^<]+?>", "", body_html)
        msg.set_content(plain)
        msg.add_alternative(body_html, subtype="html")

        if os.path.isfile(CATALOG_PATH):
            with open(CATALOG_PATH, "rb") as f:
                msg.add_attachment(
                    f.read(), maintype="application", subtype="pdf",
                    filename="singing-bowl-catalog.pdf",
                )

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(config.EMAIL, config.APP_PASS)
            smtp.send_message(msg)

        db.mark_contacted(lead_id)
        db.log_send(lead_id, lead["email"], subject, "sent")
        return jsonify({"ok": True, "message": f"Sent to {lead['email']}"})
    except Exception as exc:  # noqa: BLE001
        db.log_send(lead_id, lead["email"], subject, "failed")
        return jsonify({"ok": False, "message": f"Failed for {lead['email']}: {exc}"}), 500


@app.route("/api/uncontacted-ids")
def api_uncontacted_ids():
    """Used by the frontend to build the queue for 'Send Bulk Email'."""
    ids = [row["id"] for row in db.all_leads() if not row["contacted"] and not row["unsubscribed"]]
    return jsonify({"ids": ids})


# ---------------------------------------------------------------------------
# DELETE LEAD
# ---------------------------------------------------------------------------
@app.route("/api/delete/<int:lead_id>", methods=["POST"])
def api_delete(lead_id):
    db.delete_lead(lead_id)
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# UNSUBSCRIBE
# ---------------------------------------------------------------------------
@app.route("/unsubscribe/<int:lead_id>")
def unsubscribe(lead_id):
    db.mark_unsubscribed(lead_id)
    return "<p style='font-family:sans-serif;padding:40px;'>You have been unsubscribed.</p>"


# ---------------------------------------------------------------------------
# EXPORT CSV
# ---------------------------------------------------------------------------
@app.route("/export.csv")
def export_csv():
    csv_data = leads_to_csv(db.all_leads())
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=leads.csv"},
    )


# ---------------------------------------------------------------------------
# RESET DATABASE
# ---------------------------------------------------------------------------
@app.route("/reset", methods=["POST"])
def reset_database():
    db.reset_db()
    flash("Database reset. All leads and send history cleared.", "success")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# SETTINGS
# ---------------------------------------------------------------------------
@app.route("/settings", methods=["GET", "POST"])
def settings():
    if request.method == "POST":
        new_values = {
            "SERPAPI_KEY": request.form.get("serpapi_key", "").strip(),
            "EMAIL": request.form.get("email", "").strip(),
            "APP_PASS": request.form.get("app_pass", "").strip(),
            "WHATSAPP_NUMBER": request.form.get("whatsapp_number", "").strip(),
            "SENDER_NAME": request.form.get("sender_name", "").strip(),
        }
        config.save_local_settings(new_values)
        for key, value in new_values.items():
            if value:
                setattr(config, key, value)
        flash("Settings saved.", "success")
        return redirect(url_for("settings"))

    return render_template(
        "settings.html",
        serpapi_key=config.SERPAPI_KEY,
        email=config.EMAIL,
        whatsapp_number=config.WHATSAPP_NUMBER,
        sender_name=config.SENDER_NAME,
        search_connected=config.is_search_connected(),
        mail_connected=config.is_mail_connected(),
    )


if __name__ == "__main__":
    app.run(debug=True)
