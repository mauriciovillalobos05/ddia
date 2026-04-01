import requests
import time
import random

#A timeout is a client-side guess. The server's actual state is unknown after silence.


def test_put_key(key_id, val, max_retries=5):
    url = f"http://127.0.0.1:5000/keys/{key_id}"
    payload = {"value": val}
    
    # We set a threshold for our patience. 
    threshold = 3.0 
    retries=0
    while retries<max_retries:
        try:
            print(f"Sending request... (Timeout set to {threshold}s)")
            response = requests.put(url, json=payload, timeout=threshold)
            # If we get here, the server responded before the timeout
            print(f"Success! Server took {response.elapsed.total_seconds():.2f}s")
            print(f"Response: {response.json()}")

            return

        except requests.exceptions.ConnectTimeout:
            print("Error: Request never reached the server")
            
        except requests.exceptions.ReadTimeout:
            print(f"Error: Server received it but crashed before storing or received it, stored it, and crashed before responding.")
            retries+=1
            if retries<max_retries:
                time.sleep(2+(random.uniform(0.5, 10.0)))
                print(f"It took longer than expected to get a response, attempt {retries}")
            
        except requests.exceptions.RequestException as e:
            print(f"An unexpected error occurred: {e}")
            retries+=1
            if retries<max_retries:
                time.sleep(2+(random.uniform(0.5, 10.0)))
                print(f"It took longer than expected to get a response, attempt {retries}")

    print("Max retries reached. Failing.")
    return

if __name__ == "__main__":
    for i in range(10):
        print(f"\n--- Test Run {i+1} ---")
        test_put_key("my_item", f"value_{i}")