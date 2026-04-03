# Distributed Key-Value Store — Learning Lab

A hands-on progression through the core problems of distributed systems, built from scratch in Python/Flask. Each phase lives in its own branch and introduces exactly one new failure mode or solution.

---

## Branch Map

| Branch | Phase | Goal |
|---|---|---|
| `phase/1-single-node` | 1 | Single-node key-value server |
| `phase/2-client-timeouts` | 2 | Client with timeouts |
| `phase/3-retries` | 3 | Retries |
| `phase/4-idempotency` | 4 | Idempotency |
| `phase/5-multi-node` | 5 | Multi-node system |

---

## Phases

### Phase 1 — Single-Node Key-Value Server

**Branch:** `simple_server`

The foundation. A single Flask server that accepts `PUT /keys/<id>` and `GET /keys/<id>` requests and holds state in memory.

The focus here is on getting the basics right before introducing any network complexity:

- How state is stored and retrieved
- What the request/response contract looks like
- How the server handles missing keys and malformed input

Everything works perfectly here because there is only one node, one client, and no network to fail.

---

### Phase 2 — Client with Timeouts

**Branch:** `timeout`

A client is introduced that talks to the server with a configured timeout threshold. The server now simulates latency with a random sleep, so some requests will not respond in time.

The focus is on **observing uncertainty** — a timed-out request does not mean the server did nothing. The write may have completed, partially completed, or not started at all. The client cannot tell.

Key questions this phase surfaces:

- What should a client do when it gets no response?
- Is silence the same as failure?
- What state is the server in after the client gives up?

---

### Phase 3 — Retries

**Branch:** `retries`

The client now retries on timeout. This is the obvious fix — and immediately creates a new problem.

If the original request completed on the server before the timeout, retrying sends the same write a second time. The server has no way to distinguish a new intent from a repeated one, so it applies the write again. For non-idempotent operations this produces **duplicate side effects**: double-charges, double-inserts, double-log-entries.

The focus is on understanding why retrying without coordination is dangerous, and building intuition for what "at-least-once delivery" actually means in practice.

---

### Phase 4 — Idempotency

**Branch:** `idempotency`

The fix for Phase 3. The client now generates a **UUID idempotency key once per logical intent** and includes it in every retry of that same request. The server tracks seen keys and their state:

- `executing` — request is in-flight; return `409` if seen again
- `completed` — request already succeeded; return the cached result

A retry carrying the same key is absorbed safely. The operation is applied **exactly once** regardless of how many times the request arrives.

The lock discipline around the idempotency store is also introduced here — without it, two concurrent requests with the same key could both slip past the gate simultaneously.

---

### Phase 5 — Multi-Node System

**Branch:** `replication`

Two server instances run side by side. The client round-robins across them and retries on a different port when one is slow or unreachable. After a successful write, the primary replicates asynchronously to the peer in a background thread.

This phase introduces the fundamental tension of distributed systems: **you cannot have both availability and immediate consistency at the same time.**

Because replication is async and fire-and-forget:

- A read on the node that accepted the write returns the fresh value immediately.
- A read on the peer may return a stale or missing value until replication completes.
- If replication fails silently, the peer stays diverged indefinitely.

This is **eventual consistency** — replicas converge given enough time and no further failures, but there is no bound on how long that takes, and no mechanism here to detect or repair divergence.

---

## Concepts Progression

```
Phase 1          Phase 2          Phase 3          Phase 4          Phase 5
────────         ────────         ────────         ────────         ────────
State            Timeout          At-least-once    Exactly-once     Replication
management       ambiguity        delivery         delivery         lag

Request          Silence ≠        Duplicate        Idempotency      Eventual
handling         failure          side effects     keys             consistency
```

---

## Running Any Phase

```bash
git checkout phase/<N>-<name>

# Single-node phases (1–4)
python server.py

# Multi-node phase (5)
python server_5000.py   # terminal 1
python server_5001.py   # terminal 2

# Client (all phases)
python client.py
```

---

## Further Reading

These phases map directly to chapters in *Designing Data-Intensive Applications* (Kleppmann):

| Phase | Relevant sections |
|---|---|
| 2 — Timeouts | Ch. 8 — Unreliable Networks |
| 3 — Retries | Ch. 8 — Timeouts and unbounded delays |
| 4 — Idempotency | Ch. 9 & 12 — Exactly-once semantics |
| 5 — Replication | Ch. 5 — Replication lag, eventual consistency |
