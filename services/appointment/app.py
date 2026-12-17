from flask import Flask, jsonify

import config
from booking import booking
from lifecycle import lifecycle
from queries import queries
from reschedule import reschedule
from service_client import ServiceError

app = Flask(__name__)
app.register_blueprint(booking)
app.register_blueprint(lifecycle)
app.register_blueprint(queries)
app.register_blueprint(reschedule)


def error(code, message, status):
    return jsonify({"error": {"code": code, "message": message}}), status


@app.errorhandler(ServiceError)
def handle_service_error(e):
    return error(e.code, str(e), e.status)


@app.errorhandler(404)
def handle_404(e):
    return error("NOT_FOUND", "Route not found", 404)


@app.errorhandler(405)
def handle_405(e):
    return error("VALIDATION_ERROR", "Method not allowed", 405)


@app.errorhandler(Exception)
def handle_unexpected(e):
    return error("INTERNAL_ERROR", "Unexpected server error", 500)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"service": "appointment", "status": "UP"}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PORT)
