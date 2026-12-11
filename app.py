import os
import secrets
import truststore

truststore.inject_into_ssl()

from flask import Flask, render_template
from backend.routes.grammar import grammar_bp
from backend.routes.analysis import analysis_bp
from backend.routes.word_info import word_info_bp
from backend.routes.context import context_bp

app = Flask(__name__)
app.json.sort_keys = False
app.json.ensure_ascii = False

if os.environ.get("SAMI_CONTEXT_DEV_ENABLED") == "1":
    app.secret_key = secrets.token_hex(32)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Strict"

app.register_blueprint(grammar_bp)
app.register_blueprint(analysis_bp)
app.register_blueprint(word_info_bp)
app.register_blueprint(context_bp)

BRAND = {
    "product_name": "ELLE",
    "default_ui_language": "en",
    "institution_name": "Sámi Allaskuvla",
    "institution_url": "https://samas.no",
    "organization_name": "Sámi AI Lab",
    "organization_url": "https://samiailab.github.io/",
    "contact_name": "Kajsa Møllersen",
    "contact_email": "kajsam@samas.no",
    "address": ["Hánnoluohkká 45", "NO-9520 Guovdageaidnu", "Org.nr: 971 519 363"],
    "license_name": "Apache 2.0",
    "license_url": "https://www.apache.org/licenses/LICENSE-2.0",
    # The certification mark is only shown on expressly enabled installations
    # where the separately authorised image is present (never in public Git).
    "show_sami_made_logo": (
        os.environ.get("ELLE_SAMI_MADE_ENABLED") == "1"
        and os.path.isfile(os.path.join(app.static_folder, "images", "Sami-made-logo.png"))
    ),
}

UI_LANGUAGES = [
    {"code": "sme", "label": "Davvisámegiella"},
    {"code": "no", "label": "Norsk"},
    {"code": "fi", "label": "Suomi"},
    {"code": "ru", "label": "Русский"},
    {"code": "en", "label": "English"},
]


@app.context_processor
def inject_shared_ui():
    return {"brand": BRAND, "ui_languages": UI_LANGUAGES}


@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)