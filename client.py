import requests
import time
import random
import uuid
import itertools

PORTS = ["5000", "5001"]
# Module-level cycle: each *call* grabs one starting port, advancing the
# counter for the next call so successive calls alternate 5000→5001→5000…
_port_cycle = itertools.cycle(range(len(PORTS)))


def test_put_key(key_id, val, max_retries=3):
    threshold = 5.0
    # Generate the idempotency key ONCE per unique intent
    idempotency_key = str(uuid.uuid4())
    payload = {"value": val}

    # Grab this call's starting index from the shared cycle
    start_index = next(_port_cycle)

    for attempt in range(max_retries):
        port = PORTS[(start_index + attempt) % len(PORTS)]
        url = f"http://127.0.0.1:{port}/keys/{key_id}/{idempotency_key}"

        try:
            print(f"Attempt {attempt + 1}/{max_retries} → port {port} | "
                  f"value={val!r} | key={idempotency_key}")
            response = requests.put(url, json=payload, timeout=threshold)

            if response.status_code == 409:
                print("Server is still processing this request. Waiting...")
                time.sleep(2)
                # FIX 3: on a 409 we must continue the loop so the next
                # iteration picks the next port; `continue` already does that.
                continue

            print(f"Success! Response: {response.json()}")
            for p in PORTS:
                try:
                    r = requests.get(
                        f"http://127.0.0.1:{p}/keys/{key_id}", timeout=2
                    )
                    print(f"Server {p} data: {r.json()}")
                except Exception:
                    print(f"Server {p} is unreachable for verification.")
            return

        except (requests.exceptions.ReadTimeout,
                requests.exceptions.ConnectTimeout):
            # FIX 1: use `attempt` (already tracked by the loop) in the message
            wait = 2 + random.uniform(0, 1)
            print(f"Timeout. Retrying attempt {attempt + 1}/{max_retries} "
                  f"in {wait:.2f}s…")
            time.sleep(wait)

        except requests.exceptions.ConnectionError:
            print(f"Port {port} unreachable, trying next port.")

    print("Max retries reached.")


if __name__ == "__main__":
    for i in range(3):
        test_put_key("my_item", f"value_{i}")