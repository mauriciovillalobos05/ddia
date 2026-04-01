import flask
import client
import time
import random
from collections import defaultdict
from datetime import datetime

app = flask.Flask(__name__)

# concurrent writes might lead to lost updates, will fix in phase 3
data = {}
logs = defaultdict(list)

@app.route("/keys/<id>", methods=["PUT"])
def add_value(id):
    time.sleep(random.uniform(0.5, 10.0))

    body = flask.request.get_json()
    value = body.get("value")
    timestamp_ms = int(datetime.now().timestamp() * 1000)   
    logs[id].append((value, timestamp_ms))
    data[id] = value
    return {"status": "ok"}

@app.route("/keys/<id>", methods=["GET"])
def get_value(id):
    if id in data:
        return {"value": data.get(id)}, 200
    else:
        return {"error": "key not found"}, 404

@app.route("/logs/keys/<id>", methods=["GET"])
def get_logs(id):
    if id in logs:
        return list(logs[id]), 200
    else:
        return {"error": "key not found"}, 404
    
if __name__ == "__main__":
    app.run(debug=True)