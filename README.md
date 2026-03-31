# Flask Latency & Timeout Simulator

This project is designed to demonstrate how distributed systems behave when network latency is unpredictable (Phase 2). It includes a **Flask Server** (from Phase 1) that simulates "flaky" performance and a **Python Client** that implements timeout logic.

## The "Silent Failure" Problem

In the `requests` library, if you do not provide a `timeout` argument, the client will **wait forever**. 

### Why this is catastrophic:
1. **Thread Starvation:** Most web servers (like Gunicorn or Flask) have a limited number of "workers" or threads. If all workers are stuck waiting for a response that never comes, the entire application stops responding to *new* users.
2. **The "Black Hole" Effect:** Your monitoring might show the server is "Up," but because no requests are completing, the system is functionally dead. 
3. **Ghost Resources:** Database connections and file handles stay open while the request is "waiting," leading to resource exhaustion across your entire infrastructure.

## The Danger of Poor Thresholds

Choosing the wrong timeout value is often as dangerous as having no timeout at all.

### 1. The Aggressive Threshold (Too Short)
If your server takes 2.1 seconds to process a complex query, but your client timeout is set to 2.0 seconds:
- The server **still does the work** (wasting CPU/RAM).
- The client **drops the connection** and reports a failure.
- This creates a loop where the server is overworked but the user never sees a result.

### 2. The Lenient Threshold (Too Long)
If your timeout is 30 seconds but your average response time is 100ms:
- During a service outage, your threads will sit idle for 29.9 seconds longer than necessary.
- This causes "backpressure" to build up, crashing upstream services.

---

## Code Implementation

### The Server (`app.py`)
```python
@app.route("/keys/<id>", methods=["PUT"])
def add_value(id):
    # Intentional random delay between 0.5 and 10 seconds
    time.sleep(random.uniform(0.5, 10.0))
    # ... logic ...
