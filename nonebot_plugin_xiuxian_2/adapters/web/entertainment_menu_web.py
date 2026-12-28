from nonebot.log import logger

from .core import (
    api_error,
    api_success,
    app,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from ...features.entertainment.help_menu import (
    EntertainmentHelpMenuApplication,
    HelpMenuConfigError,
)


_LOAD_ERROR = "娱乐帮助菜单配置无法读取，下方按默认完整菜单展示；点击「恢复默认」可重建配置"
_SAVE_ERROR = "娱乐帮助菜单配置无法读取或保存，请检查服务日志；配置损坏时可先「恢复默认」"


@app.route("/entertainment_menu")
def entertainment_menu():
    if "admin_id" not in session:
        return redirect(url_for("login"))

    application = EntertainmentHelpMenuApplication()
    load_error = ""
    try:
        hidden = application.hidden_keys()
    except (OSError, HelpMenuConfigError) as exc:
        logger.opt(exception=exc).error("娱乐帮助菜单配置读取失败：{}", application.repository.path)
        load_error = _LOAD_ERROR
        hidden = frozenset()

    sections = application.sections_view(hidden)
    view = application.render(hidden)
    total = sum(section["total"] for section in sections)
    visible = sum(section["visible_count"] for section in sections)
    return render_template(
        "entertainment_menu.html",
        sections=sections,
        preview_text=f"{view.text}\n\n{view.footer}",
        preview_buttons=view.buttons,
        load_error=load_error,
        stats={"sections": len(sections), "total": total, "hidden": total - visible},
    )


@app.route("/api/entertainment_menu/visibility", methods=["POST"])
def api_entertainment_menu_visibility():
    if "admin_id" not in session:
        return api_error("未登录", status=401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return api_error("JSON 必须是对象", status=400)
    if set(data) - {"keys", "visible"}:
        return api_error("不支持的参数", status=400)
    keys = data.get("keys")
    if not isinstance(keys, list) or not keys or any(not isinstance(key, str) or not key.strip() for key in keys):
        return api_error("条目列表必须为非空字符串数组", status=400)
    if not isinstance(data.get("visible"), bool):
        return api_error("visible 必须是布尔值", status=400)

    application = EntertainmentHelpMenuApplication()
    try:
        changed = application.set_visibility(keys, visible=data["visible"])
    except HelpMenuConfigError as exc:
        logger.opt(exception=exc).error("娱乐帮助菜单配置读取失败：{}", application.repository.path)
        return api_error(_SAVE_ERROR, status=500)
    except ValueError as exc:
        return api_error(str(exc), status=400)
    except OSError as exc:
        logger.opt(exception=exc).error("娱乐帮助菜单配置保存失败：{}", application.repository.path)
        return api_error(_SAVE_ERROR, status=500)
    return api_success(keys=changed, visible=data["visible"], count=len(changed))


@app.route("/api/entertainment_menu/reset", methods=["POST"])
def api_entertainment_menu_reset():
    if "admin_id" not in session:
        return api_error("未登录", status=401)

    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return api_error("JSON 必须是对象", status=400)
    if data:
        return api_error("不支持的参数", status=400)

    application = EntertainmentHelpMenuApplication()
    try:
        application.reset()
    except OSError as exc:
        logger.opt(exception=exc).error("娱乐帮助菜单配置保存失败：{}", application.repository.path)
        return api_error(_SAVE_ERROR, status=500)
    return api_success(hidden=[])
