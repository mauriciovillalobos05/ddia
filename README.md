# Distributed Key-Value Store — Replication, Staleness & Idempotency Practice

A two-node Flask key-value store that explores the core tensions of distributed systems:
**idempotent writes**, **async replication**, **stale reads**, and **client-side retry logic**.

---

## Architecture

```
┌─────────────┐         PUT /keys/<id>/<idem_key>        ┌──────────────┐
│             │ ──────────────────────────────────────►  │              │
│   client.py │                                           │  server A    │
│             │ ◄──────────────────────────────────────  │  :5001       │
└─────────────┘         200 / 409 / 500                  └──────┬───────┘
      │                                                          │
      │  (round-robin retry on timeout / conn error)             │  async PUT /<idem_key>/
      │                                                          ▼
      └──────────────────────────────────────────────►  ┌──────────────┐
                                                         │  server B    │
                                                         │  :5000       │
                                                         └──────────────┘
```

Both servers are **symmetric** — each can accept primary writes and replicate to the other.
Neither node is a designated leader; the client simply round-robins across them.

---

## Key Concepts

### 1. Idempotency

Every write intent is assigned a **UUID idempotency key** on the client, generated once per logical operation — not once per retry attempt. This means retrying the exact same intent never causes a duplicate write.

Each server maintains an `idempotency_store` dict with three possible states per key:

| State | Meaning | HTTP response |
|---|---|---|
| *(absent)* | Never seen | proceed with write |
| `"executing"` | In-flight on this node | `409 Conflict` |
| `"completed"` | Already done | `200` with cached result |

The `"executing"` state is written **inside a lock** before releasing it to do the actual work. This prevents two concurrent requests with the same key from both proceeding past the gate.

```python
with data_lock:
    if idempotency_key in idempotency_store:
        status, saved = idempotency_store[idempotency_key]
        if status == "completed": return saved, 200
        if status == "executing": return error, 409
    idempotency_store[idempotency_key] = ("executing", None)
# <- lock released; work happens here
```

On any exception the key is **deleted** from the store so a future retry can re-enter. This is a deliberate choice: failed attempts are not cached.

---

### 2. Async Replication & Eventual Consistency

Once a primary write succeeds, the server fires a background thread to replicate to the peer:

```python
threading.Thread(target=replicate_data, args=(url, payload)).start()
```

The replication endpoint (`PUT /<idempotency_key>/`) on the peer simply stores the value and marks the idempotency key as `"completed"` in its own store. It does **not** re-run business logic.

**What this buys you:** the client gets a fast `200` without waiting for the peer to confirm.

**What this costs you:** the replication is fire-and-forget. If it fails, the peer never learns about the write and its copy of the key remains stale or absent.

---

### 3. Staleness

Staleness is a direct consequence of async replication. After a successful write to node A:

- A read on node A → **fresh** value immediately.
- A read on node B → **stale** (old or missing) until replication completes.

The client demonstrates this explicitly after every successful write:

```python
for p in PORTS:
    r = requests.get(f"http://127.0.0.1:{p}/keys/{key_id}", timeout=2)
    print(f"Server {p} data: {r.json()}")
```

You will commonly observe node A returning the new value while node B still returns the old one or a 404. The window of inconsistency closes once the background thread finishes — this is **eventual consistency**.

There is no read-your-writes guarantee across nodes here. A client that writes to A and then reads from B may see an older version.

---

### 4. Client Retry Strategy

The client uses **port-alternating retries** rather than retrying the same node:

```python
_port_cycle = itertools.cycle(range(len(PORTS)))
start_index = next(_port_cycle)          # advance the shared cycle once per intent
port = PORTS[(start_index + attempt) % len(PORTS)]  # rotate on each retry
```

The shared `_port_cycle` advances at the **intent level** (one step per `test_put_key` call), so successive calls start on alternating nodes. Within a single call, each retry attempt shifts to the next port. This means:

- Call 1, attempt 1 → `:5000`; attempt 2 → `:5001`; attempt 3 → `:5000`
- Call 2, attempt 1 → `:5001`; attempt 2 → `:5000`; attempt 3 → `:5001`

The idempotency key guarantees that even if both nodes receive the same request (e.g., a timeout that actually completed on the server), the duplicate is safely absorbed.

**Retry triggers and their handling:**

| Event | Action |
|---|---|
| `ReadTimeout` / `ConnectTimeout` | jittered sleep, then retry on next port |
| `ConnectionError` | skip to next port immediately |
| `409 Conflict` | sleep 2 s, continue loop (request in-flight on that node) |
| `200` | success, break out |

---

### 5. Audit Log

Both servers maintain a per-key log of every value written along with a millisecond timestamp:

```python
logs[id].append((value, timestamp_ms))
```

This is accessible via `GET /logs/keys/<id>` and lets you reconstruct the write history of any key, including duplicate attempts that were absorbed by idempotency (those never reach the log).

---

## Known Limitations & Design Gaps

### Replication URL bug (server :5000)
In `server_5000.py`, the replication target URL contains a typo:
```python
url = f"http://127.0.0.1:500/{idempotency_key}"   # ← missing trailing '1'
```
This means `:5000`'s writes are **never replicated** to `:5001`. All async replication only flows `:5001 → :5000`. The bug is worth keeping visible because it creates a clear one-directional staleness pattern during testing.

### No replication confirmation
The primary does not wait for or verify that replication succeeded. A network partition or crash of the peer goes silently unnoticed.

### No anti-entropy / reconciliation
There is no background sync process to reconcile diverged state. Replicas that missed writes stay diverged indefinitely.

### In-memory state only
All data and idempotency stores live in process memory. A restart drops everything. There is no WAL, no persistent log, no snapshot.

### No linearizability
Two concurrent writes to the same key on different nodes are not coordinated. The last replication to land wins, regardless of wall-clock order. This is a **last-write-wins** model without vector clocks or CAS.

### Lock scope
The `data_lock` protects `idempotency_store` gating but the actual `data` and `logs` dicts are written **outside** the lock. Concurrent writes to the same key on the same node could interleave writes and log entries.

---

## Running the System

```bash
# Terminal 1
python server_5000.py

# Terminal 2
python server_5001.py

# Terminal 3
python client.py
```

Expected output pattern per write:
```
Attempt 1/3 → port 5001 | value='value_0' | key=<uuid>
Success! Response: {'value': 'value_0', 'status': 'created'}
Server 5000 data: {'value': 'value_0'}      # ← may still be stale
Server 5001 data: {'value': 'value_0'}      # ← fresh (wrote here)
```

---

## Concepts Map to DDIA

| This code | DDIA concept |
|---|---|
| `idempotency_store` + UUID key | §9 — idempotent operations, exactly-once semantics |
| async `threading.Thread` replication | §5 — asynchronous replication lag |
| stale read on peer node | §5 — replication lag, read-your-writes consistency |
| port-alternating retry | §8 — handling timeouts, at-least-once delivery |
| `"executing"` / `"completed"` states | §12 — end-to-end idempotency via request deduplication |
| last-write-wins on concurrent writes | §5 — LWW conflict resolution |
| in-memory only, no persistence | §3 — storage engines, durability trade-offs |