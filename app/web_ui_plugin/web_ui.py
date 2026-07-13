from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
import db
import core
import os
import re
from urllib.parse import urlparse, parse_qs
from datetime import datetime
from functools import wraps
from logger import get_logger

# Get logger for this module
logger = get_logger(__name__)

# Create Flask app
app = Flask(
    __name__,
    template_folder=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "templates"
    ),
    static_folder=os.path.join(os.path.dirname(os.path.abspath(__file__)), "static"),
)

# Secret key for session management
app.secret_key = os.urandom(24)

# Default credentials (fallback if not in DB)
DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "vintedadmin"


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("authenticated"):
            return f(*args, **kwargs)
        return redirect(url_for("login"))
    return decorated_function


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        db_username = db.get_parameter("web_username") or DEFAULT_USERNAME
        db_password = db.get_parameter("web_password") or DEFAULT_PASSWORD

        if username == db_username and password == db_password:
            session["authenticated"] = True
            session["username"] = username
            return redirect(url_for("index"))
        else:
            return render_template("login.html", error="Invalid username or password")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.context_processor
def inject_version_info():
    is_up_to_date, current_ver, latest_version, github_url = core.check_version()
    return {
        "github_url": github_url,
        "current_version": current_ver,
        "latest_version": latest_version,
        "is_up_to_date": is_up_to_date,
    }


@app.context_processor
def inject_current_year():
    return {"current_year": datetime.now().year}


@app.route("/")
@login_required
def index():
    # Get parameters
    params = db.get_all_parameters()

    # Get queries
    queries = db.get_queries()
    formatted_queries = []
    for i, query in enumerate(queries):
        parsed_query = urlparse(query[1])
        query_params = parse_qs(parsed_query.query)
        query_name = (
            query[3]
            if query[3] is not None
            else query_params.get("search_text", [None])[0]
        )

        # Get the last timestamp for this query
        try:
            last_timestamp = db.get_last_timestamp(query[0])
            last_found_item = datetime.fromtimestamp(last_timestamp).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        except Exception as e:
            logger.debug(f"Error getting last timestamp for query {query[0]}: {e}")
            last_found_item = "Never"

        formatted_queries.append(
            {
                "id": i + 1,
                "query_id": query[0],
                "query": query[1],
                "display": query_name if query_name else query[1],
                "last_found_item": last_found_item,
            }
        )

    # Get recent items
    items = db.get_items(limit=10)
    formatted_items = []
    for item in items:
        formatted_items.append(
            {
                "title": item[1],
                "price": item[2],
                "currency": item[3],
                "timestamp": datetime.fromtimestamp(item[4]).strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                "query": item[5],
                "photo_url": item[6],
                "url": f"{urlparse(item[5]).scheme}://{urlparse(item[5]).netloc}/items/{item[0]}",
            }
        )

    # Get process status from the database
    telegram_running = db.get_parameter("telegram_process_running") == "True"
    rss_running = db.get_parameter("rss_process_running") == "True"

    # Get statistics for the dashboard
    stats = {
        "total_items": db.get_total_items_count(),
        "total_queries": db.get_total_queries_count(),
        "items_per_day": db.get_items_per_day(),
    }

    # Get the last found item
    last_item = db.get_last_found_item()
    if last_item:
        stats["last_item"] = {
            "title": last_item[1],
            "price": last_item[2],
            "currency": last_item[3],
            "timestamp": datetime.fromtimestamp(last_item[4]).strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            "query": last_item[5],
            "photo_url": last_item[6],
            "url": f"{urlparse(last_item[5]).scheme}://{urlparse(last_item[5]).netloc}/items/{last_item[0]}"
        }
    else:
        stats["last_item"] = None

    return render_template(
        "index.html",
        params=params,
        queries=formatted_queries,
        items=formatted_items,
        telegram_running=telegram_running,
        rss_running=rss_running,
        stats=stats,
    )


@app.route("/queries")
@login_required
def queries():
    # Get queries
    all_queries = db.get_queries()
    formatted_queries = []
    for i, query in enumerate(all_queries):
        parsed_query = urlparse(query[1])
        query_params = parse_qs(parsed_query.query)
        query_name = (
            query[3]
            if query[3] is not None
            else query_params.get("search_text", [None])[0]
        )

        # Get the last timestamp for this query
        try:
            last_timestamp = db.get_last_timestamp(query[0])
            last_found_item = datetime.fromtimestamp(last_timestamp).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        except Exception as e:
            logger.debug(f"Error getting last timestamp for query {query[0]}: {e}")
            last_found_item = "Never"

        formatted_queries.append(
            {
                "id": i + 1,
                "query_id": query[0],
                "query": query[1],
                "display": query_name if query_name else query[1],
                "last_found_item": last_found_item,
            }
        )

    return render_template("queries.html", queries=formatted_queries)


@app.route("/add_query", methods=["POST"])
@login_required
def add_query():
    query = request.form.get("query")
    query_name = request.form.get("query_name", "").strip()
    if query:
        message, is_new_query = core.process_query(
            query, name=query_name if query_name != "" else None
        )
        if is_new_query:
            flash(f"Query added: {query}", "success")
        else:
            flash(message, "warning")
    else:
        flash("No query provided", "error")

    return redirect(url_for("queries"))


@app.route("/remove_query/<int:query_id>", methods=["POST"])
@login_required
def remove_query(query_id):
    message, success = core.process_remove_query(str(query_id))
    if success:
        flash("Query removed", "success")
    else:
        flash(message, "error")

    return redirect(url_for("queries"))


@app.route("/remove_query/all", methods=["POST"])
@login_required
def remove_all_queries():
    message, success = core.process_remove_query("all")
    if success:
        flash("All queries removed", "success")
    else:
        flash(message, "error")

    return redirect(url_for("queries"))


@app.route("/update_query/<int:query_id>", methods=["POST"])
@login_required
def update_query(query_id):
    query = request.form.get("query")
    query_name = request.form.get("query_name", "").strip()

    if query:
        message, success = core.process_update_query(
            query_id, query, name=query_name if query_name != "" else None
        )
        if success:
            flash("Query updated", "success")
        else:
            flash(message, "error")
    else:
        flash("No query provided", "error")

    return redirect(url_for("queries"))


@app.route("/items")
@login_required
def items():
    query_id = request.args.get("query", "")  # Default to empty string instead of None
    limit = int(request.args.get("limit", 50))
    if limit == 0:
        limit = 999999

    # Get items
    query_string = None
    if query_id:
        # Get the actual query string for the given ID
        queries = db.get_queries()
        for q in queries:
            if str(q[0]) == query_id:
                query_string = q[1]
                break

    items_data = db.get_items(limit=limit, query=query_string)
    formatted_items = []

    for item in items_data:
        item_url = f"{urlparse(item[5]).scheme}://{urlparse(item[5]).netloc}/items/{item[0]}"
        formatted_items.append(
            {
                "id": item[0],
                "title": item[1],
                "price": item[2],
                "currency": item[3],
                "timestamp": datetime.fromtimestamp(item[4]).strftime(
                    "%Y-%m-%d %H:%M:%S"
                ),
                # Ugly Ugly Ugly very Ugly eeew but I have to do a proper migration of existing db later else it'll break
                # Eeew bad me >:c
                "query": (
                    item[7] if item[7] else parse_qs(urlparse(item[5]).query).get("search_text", [None])[0]
                    if parse_qs(urlparse(item[5]).query).get("search_text", [None])[0]
                    else item[5]
                ),
                "url": item_url,
                "photo_url": item[6],
                "favorited": db.is_item_favorited(item[0]),
            }
        )

    # Get queries for filter dropdown
    queries = db.get_queries()
    formatted_queries = []
    selected_query_display = None
    for i, q in enumerate(queries):
        parsed_query = urlparse(q[1])
        query_params = parse_qs(parsed_query.query)
        query_name = (
            q[3] if q[3] is not None else query_params.get("search_text", [None])[0]
        )
        display_name = query_name if query_name else q[0]
        # Store display name for selected query
        if query_id == str(q[0]):
            selected_query_display = display_name
        formatted_queries.append(
            {"id": i + 1, "query_id": q[0], "query": q[1], "display": display_name}
        )

    return render_template(
        "items.html",
        items=formatted_items,
        queries=formatted_queries,
        selected_query=query_id,
        selected_query_display=selected_query_display,
        limit=limit,
    )


@app.route("/config")
@login_required
def config():
    params = db.get_all_parameters()
    return render_template("config.html", params=params)


@app.route("/update_config", methods=["POST"])
@login_required
def update_config():
    # Update Telegram parameters
    telegram_enabled = "telegram_enabled" in request.form
    db.set_parameter("telegram_enabled", str(telegram_enabled))
    db.set_parameter("telegram_token", request.form.get("telegram_token", ""))
    db.set_parameter("telegram_chat_id", request.form.get("telegram_chat_id", ""))

    # Update RSS parameters
    rss_enabled = "rss_enabled" in request.form
    db.set_parameter("rss_enabled", str(rss_enabled))
    db.set_parameter("rss_port", request.form.get("rss_port", "8080"))
    db.set_parameter("rss_max_items", request.form.get("rss_max_items", "100"))

    # Update System parameters
    db.set_parameter("items_per_query", request.form.get("items_per_query", "20"))
    db.set_parameter(
        "query_refresh_delay", request.form.get("query_refresh_delay", "60")
    )
    db.set_parameter("new_item_minutes", request.form.get("new_item_minutes", "20"))
    show_old_articles = "show_old_articles" in request.form
    db.set_parameter("show_old_articles", str(show_old_articles))
    db.set_parameter("banwords", request.form.get("banwords", ""))

    # Update Proxy parameters
    check_proxies = "check_proxies" in request.form
    db.set_parameter("check_proxies", str(check_proxies))
    db.set_parameter("proxy_list", request.form.get("proxy_list", ""))
    db.set_parameter("proxy_list_link", request.form.get("proxy_list_link", ""))

    # Update Advanced parameters
    db.set_parameter("message_template", request.form.get("message_template", ""))
    db.set_parameter("user_agents", request.form.get("user_agents", "[]"))
    db.set_parameter("default_headers", request.form.get("default_headers", "{}"))

    # Reset proxy cache to force refresh on next use
    db.set_parameter("last_proxy_check_time", "1")
    logger.info("Proxy settings updated, cache reset")

    flash("Configuration updated", "success")
    return redirect(url_for("config"))


@app.route("/test_telegram", methods=["POST"])
@login_required
def test_telegram():
    telegram_token = db.get_parameter("telegram_token")
    telegram_chat_id = db.get_parameter("telegram_chat_id")

    if not telegram_token or not telegram_chat_id:
        return jsonify({
            "status": "error",
            "message": "Please set Telegram token and chat ID before testing"
        })

    try:
        import requests as req
        url = f"https://api.telegram.org/bot{telegram_token}/sendMessage"
        payload = {
            "chat_id": telegram_chat_id,
            "text": "Test message from Vin Tele Bot!\n\nIf you see this, your Telegram configuration is working correctly.",
            "parse_mode": "HTML"
        }
        response = req.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            return jsonify({"status": "success", "message": "Test message sent successfully!"})
        else:
            data = response.json()
            error_msg = data.get("description", "Unknown error")
            return jsonify({"status": "error", "message": f"Telegram API error: {error_msg}"})
    except Exception as e:
        logger.error(f"Error sending test Telegram message: {str(e)}", exc_info=True)
        return jsonify({"status": "error", "message": f"Error: {str(e)}"})


@app.route("/search_now", methods=["POST"])
@login_required
def search_now():
    """Trigger an immediate search of all queries and store results in DB."""
    try:
        from pyVintedVN import Vinted

        all_queries = db.get_queries()
        if not all_queries:
            return jsonify({"status": "error", "message": "No queries configured"})

        vinted = Vinted()
        items_per_query = int(db.get_parameter("items_per_query"))
        show_old_articles = db.get_parameter("show_old_articles") == "True"
        new_item_minutes_str = db.get_parameter("new_item_minutes")
        new_item_minutes = int(new_item_minutes_str) if new_item_minutes_str else 20

        total_found = 0
        total_new = 0
        for query in all_queries:
            try:
                all_items = vinted.items.search(query[1], nbr_items=items_per_query)
                if show_old_articles:
                    data = all_items
                else:
                    data = [item for item in all_items if item.is_new_item(minutes=new_item_minutes)]
                total_found += len(data)

                for item in data:
                    if not db.is_item_in_db_by_id(item.id):
                        db.add_item_to_db(
                            id=item.id,
                            timestamp=item.raw_timestamp,
                            price=item.price,
                            title=item.title,
                            photo_url=item.photo,
                            query_id=query[0],
                            currency=item.currency,
                        )
                        total_new += 1

                db.update_last_timestamp(query[0], data[0].raw_timestamp if data else None)
            except Exception as e:
                logger.error(f"Error searching query {query[1]}: {str(e)}", exc_info=True)

        return jsonify({
            "status": "success",
            "message": f"Search complete! Found {total_found} items, {total_new} new."
        })
    except Exception as e:
        logger.error(f"Error in search_now: {str(e)}", exc_info=True)
        return jsonify({"status": "error", "message": f"Error: {str(e)}"})


@app.route("/search_now_query", methods=["POST"])
@login_required
def search_now_query():
    """Trigger an immediate search for a single query by query_id."""
    try:
        from pyVintedVN import Vinted

        data = request.get_json()
        query_id = data.get("query_id")
        if not query_id:
            return jsonify({"status": "error", "message": "No query_id provided"})

        queries = db.get_queries()
        target_query = None
        for q in queries:
            if str(q[0]) == str(query_id):
                target_query = q
                break

        if not target_query:
            return jsonify({"status": "error", "message": "Query not found"})

        vinted = Vinted()
        items_per_query = int(db.get_parameter("items_per_query"))
        show_old_articles = db.get_parameter("show_old_articles") == "True"
        new_item_minutes_str = db.get_parameter("new_item_minutes")
        new_item_minutes = int(new_item_minutes_str) if new_item_minutes_str else 20

        all_items = vinted.items.search(target_query[1], nbr_items=items_per_query)
        if show_old_articles:
            data_items = all_items
        else:
            data_items = [item for item in all_items if item.is_new_item(minutes=new_item_minutes)]

        total_new = 0
        for item in data_items:
            if not db.is_item_in_db_by_id(item.id):
                db.add_item_to_db(
                    id=item.id,
                    timestamp=item.raw_timestamp,
                    price=item.price,
                    title=item.title,
                    photo_url=item.photo,
                    query_id=target_query[0],
                    currency=item.currency,
                )
                total_new += 1

        db.update_last_timestamp(target_query[0], data_items[0].raw_timestamp if data_items else None)

        return jsonify({
            "status": "success",
            "message": f"Found {len(data_items)} items, {total_new} new."
        })
    except Exception as e:
        logger.error(f"Error in search_now_query: {str(e)}", exc_info=True)
        return jsonify({"status": "error", "message": f"Error: {str(e)}"})


@app.route("/control/<process_name>/<action>", methods=["POST"])
@login_required
def control_process(process_name, action):
    if process_name not in ["telegram", "rss"]:
        return jsonify({"status": "error", "message": "Invalid process name"})

    if action == "start":
        if process_name == "telegram":
            # Check current status
            if db.get_parameter("telegram_process_running") == "True":
                return jsonify(
                    {"status": "warning", "message": "Telegram bot already running"}
                )

            # Check if telegram_token and telegram_chat_id are set
            telegram_token = db.get_parameter("telegram_token")
            telegram_chat_id = db.get_parameter("telegram_chat_id")
            if not telegram_token or not telegram_chat_id:
                return jsonify(
                    {
                        "status": "error",
                        "message": "Please set Telegram token and chat ID in the configuration panel before starting the Telegram process",
                    }
                )

            # Update process status in the database
            # The manager process will detect this and start the process
            db.set_parameter("telegram_process_running", "True")
            logger.info("Telegram bot process start requested")
            return jsonify(
                {"status": "success", "message": "Telegram bot start requested"}
            )

        elif process_name == "rss":
            # Check current status
            if db.get_parameter("rss_process_running") == "True":
                return jsonify(
                    {"status": "warning", "message": "RSS feed already running"}
                )

            # Update process status in the database
            # The manager process will detect this and start the process
            db.set_parameter("rss_process_running", "True")
            logger.info("RSS feed process start requested")
            return jsonify({"status": "success", "message": "RSS feed start requested"})

    elif action == "stop":
        if process_name == "telegram":
            # Check current status
            if db.get_parameter("telegram_process_running") != "True":
                return jsonify(
                    {"status": "warning", "message": "Telegram bot not running"}
                )

            # Update process status in the database
            # The manager process will detect this and stop the process
            db.set_parameter("telegram_process_running", "False")
            logger.info("Telegram bot process stop requested")
            return jsonify(
                {"status": "success", "message": "Telegram bot stop requested"}
            )

        elif process_name == "rss":
            # Check current status
            if db.get_parameter("rss_process_running") != "True":
                return jsonify({"status": "warning", "message": "RSS feed not running"})

            # Update process status in the database
            # The manager process will detect this and stop the process
            db.set_parameter("rss_process_running", "False")
            logger.info("RSS feed process stop requested")
            return jsonify({"status": "success", "message": "RSS feed stop requested"})

    return jsonify({"status": "error", "message": "Invalid action"})


@app.route("/control/status", methods=["GET"])
@login_required
def process_status():
    # Get process status from the database
    telegram_running = db.get_parameter("telegram_process_running") == "True"
    rss_running = db.get_parameter("rss_process_running") == "True"

    return jsonify({"telegram": telegram_running, "rss": rss_running})


@app.route("/allowlist")
@login_required
def allowlist():
    countries = db.get_allowlist()
    if countries == 0:
        countries = []

    return render_template("allowlist.html", countries=countries)


@app.route("/add_country", methods=["POST"])
@login_required
def add_country():
    country = request.form.get("country", "").strip()
    if country:
        message, country_list = core.process_add_country(country)
        flash(message, "success" if "added" in message else "warning")
    else:
        flash("No country provided", "error")

    return redirect(url_for("allowlist"))


@app.route("/remove_country/<country>", methods=["POST"])
@login_required
def remove_country(country):
    message, country_list = core.process_remove_country(country)
    flash(message, "success")

    return redirect(url_for("allowlist"))


@app.route("/clear_allowlist", methods=["POST"])
@login_required
def clear_allowlist():
    db.clear_allowlist()
    flash("Allowlist cleared", "success")

    return redirect(url_for("allowlist"))


@app.route("/change_password", methods=["POST"])
@login_required
def change_password():
    data = request.get_json()
    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")

    db_password = db.get_parameter("web_password") or DEFAULT_PASSWORD

    if current_password != db_password:
        return jsonify({"status": "error", "message": "Current password is incorrect"})

    if len(new_password) < 6:
        return jsonify({"status": "error", "message": "Password must be at least 6 characters"})

    db.set_parameter("web_password", new_password)
    return jsonify({"status": "success", "message": "Password changed successfully"})


@app.route("/favorites")
@login_required
def favorites():
    favs = db.get_favorites()
    from datetime import datetime
    formatted = []
    for f in favs:
        price_changed = f[9] and f[2] and f[9] != f[2]
        formatted.append({
            "id": f[0],
            "item_id": f[1],
            "title": f[2],
            "price": f[3],
            "currency": f[4],
            "photo_url": f[5],
            "url": f[6],
            "query_name": f[7],
            "added_at": datetime.fromtimestamp(f[8]).strftime("%Y-%m-%d %H:%M") if f[8] else "",
            "last_price": f[9],
            "price_changed": price_changed,
        })
    return render_template("favorites.html", favorites=formatted)


@app.route("/toggle_favorite", methods=["POST"])
@login_required
def toggle_favorite():
    data = request.get_json()
    item_id = data.get("item_id")
    title = data.get("title", "")
    price = data.get("price", 0)
    currency = data.get("currency", "EUR")
    photo_url = data.get("photo_url", "")
    url = data.get("url", "")
    query_name = data.get("query_name", "")

    if db.is_item_favorited(item_id):
        db.remove_favorite(item_id)
        return jsonify({"status": "removed", "message": "Removed from favorites"})
    else:
        db.add_favorite(item_id, title, price, currency, photo_url, url, query_name)
        return jsonify({"status": "added", "message": "Added to favorites"})


@app.route("/logs")
@login_required
def logs():
    return render_template("logs.html")


@app.route("/api/logs")
@login_required
def api_logs():
    offset = int(request.args.get("offset", 0))
    limit = int(request.args.get("limit", 100))
    level_filter = request.args.get("level", "all")

    log_file_path = os.path.join("logs", "vinted.log")

    if not os.path.exists(log_file_path):
        return jsonify({"logs": [], "total": 0})

    # Parse log file
    log_entries = []
    total_matching_entries = 0

    try:
        with open(log_file_path, "r", encoding="utf-8") as file:
            # Read all lines from the file
            all_lines = file.readlines()

            # Process lines in reverse order (newest first)
            all_lines.reverse()

            # Regular expression to parse log lines
            # Format: 2023-09-15 12:34:56,789 - module_name - LEVEL - Message
            log_pattern = r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) - ([^-]+) - ([A-Z]+) - (.+)"

            current_entry = 0

            for line in all_lines:
                match = re.match(log_pattern, line.strip())
                if match:
                    timestamp, module, level, message = match.groups()

                    # Apply level filter if specified
                    if level_filter != "all" and level != level_filter:
                        continue

                    total_matching_entries += 1

                    # Skip entries before offset
                    if total_matching_entries <= offset:
                        continue

                    # Add entry if within limit
                    if current_entry < limit:
                        log_entries.append(
                            {
                                "timestamp": timestamp,
                                "module": module.strip(),
                                "level": level,
                                "message": message,
                            }
                        )
                        current_entry += 1

                    # Stop if we've reached the limit
                    if current_entry >= limit:
                        break
    except Exception as e:
        logger.error(f"Error reading log file: {e}")
        return jsonify({"logs": [], "total": 0, "error": str(e)})

    return jsonify({"logs": log_entries, "total": total_matching_entries})


def web_ui_process():
    logger.info("Web UI process started")
    try:
        app.run(host="0.0.0.0", port=8000, debug=False)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Web UI process stopped")
    except Exception as e:
        logger.error(f"Error in web UI process: {e}", exc_info=True)
