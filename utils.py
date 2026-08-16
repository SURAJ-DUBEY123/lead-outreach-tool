"""
utils.py
Shared helpers: email/phone extraction, page scraping, lead scoring.
"""

import csv
import io
import re

import requests

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_REGEX = re.compile(r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}")
TITLE_REGEX = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)


def unique_emails(email_list):
    """Remove duplicates while preserving order, lowercase-normalized."""
    seen = set()
    result = []
    for email in email_list:
        e = email.strip().lower()
        if e and e not in seen:
            seen.add(e)
            result.append(e)
    return result


def extract_emails_from_text(text):
    return EMAIL_REGEX.findall(text or "")


def extract_phone_from_text(text):
    matches = PHONE_REGEX.findall(text or "")
    for m in matches:
        digits = re.sub(r"\D", "", m)
        if 9 <= len(digits) <= 15:
            return m.strip()
    return ""


def extract_title_from_html(html):
    match = TITLE_REGEX.search(html or "")
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip()
    return ""


def scrape_page(url, timeout=8):
    """
    Fetch a URL and pull out whatever lead signal we can find:
    emails, a phone number, and a page title to use as the business name.
    Returns a dict; all fields default to empty on failure.
    """
    result = {"emails": [], "phone": "", "title": ""}
    try:
        resp = requests.get(
            url,
            timeout=timeout,
            headers={"User-Agent": "Mozilla/5.0 (LeadFinderBot/1.0)"},
        )
        if resp.status_code == 200:
            result["emails"] = extract_emails_from_text(resp.text)
            result["phone"] = extract_phone_from_text(resp.text)
            result["title"] = extract_title_from_html(resp.text)
    except requests.RequestException:
        pass
    return result


def score_lead(email, phone, website):
    """Simple completeness score out of 100: email + phone + website found."""
    score = 0
    if email:
        score += 40
    if phone:
        score += 30
    if website:
        score += 30
    return score


def leads_to_csv(rows):
    """Build a CSV string from a list of sqlite3.Row leads."""
    buf = io.StringIO()
    fieldnames = [
        "id", "business_name", "website", "owner", "email", "phone",
        "country", "source", "score", "contacted", "created_at",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow({k: row[k] for k in fieldnames})
    return buf.getvalue()
