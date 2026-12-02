from flask import Flask, jsonify
import mysql.connector
from mysql.connector import Error
import config

app = Flask(__name__)


def error(code, message, status):
    return jsonify({"error": {"code": code, "message": message}}), status


@app.errorhandler(404)
def handle_404(e):
    return error("NOT_FOUND", "Route not found", 404)


@app.errorhandler(405)
def handle_405(e):
    return error("VALIDATION_ERROR", "Method not allowed", 405)


@app.errorhandler(Exception)
def handle_unexpected(e):
    return error("INTERNAL_ERROR", "Unexpected server error", 500)


def get_conn():
    return mysql.connector.connect(**config.DB_CONFIG)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": "billing", "status": "UP"}), 200


@app.route("/api/billing/plans/<plan_code>", methods=["GET"])
def get_plan(plan_code):
    try:
        conn = get_conn()
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT plan_code, plan_name, coverage_percent, max_coverage "
                "FROM insurance_plans WHERE plan_code = %s",
                (plan_code,),
            )
            row = cursor.fetchone()
        finally:
            conn.close()
    except Error:
        return error("SERVICE_UNAVAILABLE", "Database is unavailable", 503)

    if row is None:
        return error("NOT_FOUND", f"Plan {plan_code} not found", 404)

    # DECIMAL -> float so jsonify can handle it
    row["coverage_percent"] = float(row["coverage_percent"])
    row["max_coverage"] = float(row["max_coverage"])
    return jsonify(row), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PORT)
