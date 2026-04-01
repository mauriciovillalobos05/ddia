# Distributed Systems: The Danger of Retries & The Thundering Herd

This project demonstrates a classic distributed systems problem: **The Retry Storm**. While retries are intended to make systems more resilient, they can inadvertently act as a Denial of Service (DoS) attack against an already struggling server if not implemented correctly.

## 1. The Uncertainty of a Timeout
A timeout is merely a client-side guess. When a client times out, it is impossible to distinguish between three distinct scenarios:
1. **The request never arrived:** The network dropped the packet.
2. **The server is still processing:** The operation is underway, but the server is slow.
3. **The operation finished, but the response failed:** The server successfully wrote the data but crashed (or the network failed) before sending the `200 OK`.

Because of this ambiguity, **retrying can cause the server to execute the same operation multiple times.** In the provided `app.py`, you can see this in action by checking the `/logs/keys/<id>` endpoint, which tracks every write attempt.

## 2. Thundering Herds vs. Backpressure
It is important to distinguish between these two often-confused concepts:

* **Backpressure:** A proactive signal from a server to producers (clients) to slow down because the server is at capacity.
* **Thundering Herd:** A reactive failure mode where many clients, all failing at the same time, retry simultaneously. This creates a "storm" of traffic that prevents a struggling server from ever recovering.

## 3. The Solution: Exponential Backoff with Jitter

To prevent a Thundering Herd, we use **Exponential Backoff with Jitter**.

### Why Jitter (Randomness) Matters?
If 100 clients all time out at exactly $t = 0$ and have a static retry logic of 2 seconds, they will all hit the server again at exactly $t = 2s$. This creates synchronized spikes of traffic that keep the server under water.

**Jitter** introduces randomness to spread these requests out over time. Instead of everyone hitting at $t = 2s$, clients might hit at $t = 1.8s$, $t = 2.1s$, $t = 2.5s$, etc.

The mathematical pattern follows:
$$delay = \text{base} \times 2^{\text{attempt}} + \text{random\_jitter}$$

---

## Code Overview

### `app.py` (The Server)
A simple Flask server with a simulated variable delay.
* **PUT `/keys/<id>`**: Updates a value but includes a `random.uniform(0.5, 10.0)` sleep timer. This forces the client to hit its 3.0s timeout frequently.
* **GET `/logs/keys/<id>`**: Returns a history of all writes. This allows you to see how many "duplicate" writes occurred because of client retries.

### `client.py` (The Client)
A test script that attempts to write to the server.
* **Timeout:** Set to 3.0s.
* **Retry Logic:** If a `ReadTimeout` occurs, the client waits and tries again.
* **Jitter Implementation:** The client uses `time.sleep(2 + random.uniform(0.5, 10.0))` to attempt to de-synchronize from other potential clients.