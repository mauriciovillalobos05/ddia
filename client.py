import requests
import time
import random
import uuid

def test_put_key(key_id, val, max_retries=3):    
    threshold = 5.0 
    retries = 0
    # Generate the key ONCE per unique intent
    idempotency_key = str(uuid.uuid4()) 
    url = f"http://127.0.0.1:5000/keys/{key_id}/{idempotency_key}"
    payload = {"value": val}

    while retries < max_retries:
        try:
            print(f"Sending: {val} (Key: {idempotency_key})")
            response = requests.put(url, json=payload, timeout=threshold)
            
            if response.status_code == 409:
                print("Server is still processing this request. Waiting...")
                time.sleep(2)
                continue

            print(f"Success! Response: {response.json()}")
            return

        except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectTimeout):
            retries += 1
            wait = 2 + random.uniform(0, 1)
            print(f"Timeout. Retrying {retries}/{max_retries} in {wait:.2f}s...")
            time.sleep(wait)
            
    print("Max retries reached.")

if __name__ == "__main__":
    # Test updating the same resource with different values/keys
    for i in range(3):
        test_put_key("my_item", f"value_{i}")