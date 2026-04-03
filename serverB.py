import flask
import client
import time
import random
from collections import defaultdict
from datetime import datetime
import threading
import requests

app = flask.Flask(__name__)

data = {}
logs = defaultdict(list)
idempotency_store={}
data_lock = threading.Lock()

def replicate_data(url, payload):
    try:
        requests.put(url, json=payload, timeout=5)
    except Exception as e:
        print(f"Replication failed: {e}")

@app.route("/<idempotency_key>/", methods=["PUT"])
def idempotency_rep(idempotency_key):
    body = flask.request.get_json()
    body_value = body.get("value")
    with data_lock:
        idempotency_store[idempotency_key]=('completed', body_value)
    return {
        "status": "replicated",
        "idempotency_key": idempotency_key,
        "stored_value": body_value,
        "current_state": "completed"
    }, 200
    
@app.route("/keys/<id>/<idempotency_key>", methods=["PUT"])
def add_value(id, idempotency_key):
    with data_lock:
        # 1. Check if we have seen this key before
        if idempotency_key in idempotency_store:
            status, saved_response = idempotency_store[idempotency_key]
            
            if status == "completed":
                return ({"value": saved_response, "status": "idempotent_hit"}), 200
            
            if status == "executing":
                return ({"error": "Request still processing"}), 409

        # 2. Mark as executing
        idempotency_store[idempotency_key] = ("executing", None)

    # Simulate heavy work outside the lock if possible, 
    # but here we are updating shared state, so keep it safe.
    start = time.time()
    try:
        time.sleep(random.uniform(1, 3)) # Simulate latency
        
        body = flask.request.get_json()
        value = body.get("value")
        timestamp_ms = int(datetime.now().timestamp() * 1000)   
        
        if time.time() - start > 5:
            raise TimeoutError("Server Unavailable, Try Again Later")
        
        # Update state
        logs[id].append((value, timestamp_ms))
        data[id] = value
        payload = {"value": value}

        # 3. Mark as completed
        with data_lock:
            idempotency_store[idempotency_key] = ("completed", value)

        url = f"http://127.0.0.1:5000/{idempotency_key}"
        threading.Thread(target=replicate_data, args=(url, payload)).start()

        return ({"value": value, "status": "created"}), 200

    except Exception as e:
        with data_lock:
            del idempotency_store[idempotency_key]
        return ({"error": str(e)}), 500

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
    app.run(debug=True, port=5001)