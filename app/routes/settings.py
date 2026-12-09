"""Admin settings page (solver time limit)."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from app import settings
from app.auth import admin_required

bp = Blueprint("settings", __name__, url_prefix="/admin/settings")


@bp.route("/", methods=["GET", "POST"])
@admin_required
def index():
    if request.method == "POST":
        value = request.form.get("solver_time_limit_s", type=int)
        lo, hi = settings.SOLVER_LIMIT_MIN_S, settings.SOLVER_LIMIT_MAX_S
        if value is None or not lo <= value <= hi:
            flash(f"Въведете цяло число секунди от {lo} до {hi}.", "danger")
        else:
            settings.set_solver_time_limit(value)
            flash(f"Времето за търсене е {value} секунди.", "success")
            return redirect(url_for("settings.index"))
    return render_template(
        "admin/settings.html",
        limit=settings.solver_time_limit(),
        lo=settings.SOLVER_LIMIT_MIN_S,
        hi=settings.SOLVER_LIMIT_MAX_S,
        active="settings",
    )
