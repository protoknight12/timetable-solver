"""Temporary admin page: how many tokens the AI used and roughly how much credit is left."""

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from app import llm_usage
from app.auth import admin_required

bp = Blueprint("llm_usage", __name__, url_prefix="/admin/ai-usage")

LABELS = {
    "input_tokens": "Входни",
    "output_tokens": "Изходни",
    "cache_read_input_tokens": "Прочетени от кеша",
    "cache_creation_input_tokens": "Записани в кеша",
}
SPANS = {"today": "Днес (UTC)", "month": "Последните 30 дни", "all": "Общо"}


@bp.get("/")
@admin_required
def index():
    cap = current_app.config["LLM_DAILY_CAP"]
    return render_template(
        "admin/llm_usage.html",
        s=llm_usage.summary(),
        labels=LABELS,
        spans=SPANS,
        cap=cap,
        model=current_app.config["LLM_MODEL"],
        priced=current_app.config["LLM_MODEL"] in llm_usage.PRICES,
        active="ai-usage",
    )


@bp.post("/budget")
@admin_required
def set_budget():
    raw = request.form.get("balance", "").replace(",", ".").strip()
    try:
        balance = float(raw)
    except ValueError:
        balance = -1
    if balance < 0:
        flash("Въведете сума в долари, например 12.50.", "danger")
    else:
        llm_usage.set_budget(balance)
        flash("Наличният кредит е записан.", "success")
    return redirect(url_for("llm_usage.index"))
