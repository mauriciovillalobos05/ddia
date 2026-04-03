# Idempotent API Implementation with Request Locking

This project demonstrates a robust pattern for handling **Idempotency** in distributed systems. It ensures that making the same request multiple times has the same effect as making it once, preventing duplicate data entries or "double-writes" during network failures or client retries.

## 1. The Core Concept: Idempotency

In network communications, a request might reach the server and be processed, but the response might be lost due to a network timeout. The client, not knowing if the server succeeded, will retry. 

Without idempotency, a retry would result in:
- Duplicate log entries.
- Incorrect state transitions (e.g., charging a customer twice).
- "Lost updates" where older data overwrites newer data.

## 2. Challenges & Limitations

Implementing idempotency introduces several technical challenges:

### A. The "In-Progress" Race Condition
If a client sends a request and retries before the first one finishes (due to high latency), the server might start two parallel processes for the same unique intent. 
* **Risk:** Both threads might check the database, see no record exists, and both insert data simultaneously.

### B. Storage Growth
To remember that we have already processed a request, we must store the `idempotency_key` and the resulting response.
* **Risk:** Without a cleanup (TTL) strategy, the `idempotency_store` will grow indefinitely, eventually consuming all available RAM.

### C. Client Clock Drift vs. Unique Keys
If the client generates keys based on timestamps, clock drift can cause collisions or incorrect ordering.
* **Solution:** We use UUIDs (Universally Unique Identifiers) generated per intent, not per retry.

## 3. The Solution Architecture

The implementation uses a **State Machine** approach for each request key, managed by a thread-safe locking mechanism.



### Server-Side Logic
1.  **Thread Safety (`threading.Lock`):** We use a global lock to ensure the "Check-then-Act" phase is atomic. This prevents two threads from claiming the same key at the same time.
2.  **Request States:**
    * `executing`: The server is currently working on this request. If a retry arrives now, we return a `409 Conflict`.
    * `completed`: The server has already finished. We return the cached response immediately without re-running logic.
3.  **Atomic Recovery:** If the processing fails (an Exception is raised), we delete the key from the store so the client is allowed to try again from scratch.

### Client-Side Logic
1.  **Key Persistence:** The `idempotency_key` is generated *outside* the retry loop. This ensures that every retry carries the exact same signature.
2.  **Exponential Backoff:** When a timeout or a `409 Conflict` occurs, the client waits for a randomized period before retrying to prevent "Thundering Herd" issues on the server.



## 4. How to Run

### Prerequisites
- Python 3.x
- Flask
- Requests

### Step 1: Start the Server
```bash
python server.py