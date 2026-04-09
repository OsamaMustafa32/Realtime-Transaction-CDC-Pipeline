import random
import time
import logging
from collections import deque
import requests

# Configuration
API_URL = "https://<your-api-id>.execute-api.us-east-1.amazonaws.com/prod/transactions"
SLEEP_INTERVAL = 2

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

INDIA_MERCHANTS = [
    "Flipkart", "Myntra", "Meesho",
    "Haldiram's", "Swiggy", "Zomato",
    "DMart", "BigBasket",
    "Indian Oil", "HP Petrol Pump", "Ola",
    "IRCTC", "BookMyShow", "JioCinema",
    "Apollo Pharmacy", "Tata 1mg",
]

GLOBAL_MERCHANTS = [
    "Amazon", "Walmart", "Starbucks", "McDonald's",
    "Domino's Pizza", "Uber", "MakeMyTrip",
    "Netflix", "Spotify",
]

_INDIA_SET = set(INDIA_MERCHANTS)

INDIA_CITIES = [
    "Mumbai", "Delhi", "Bangalore", "Hyderabad", "Chennai",
    "Kolkata", "Pune", "Ahmedabad", "Jaipur", "Lucknow",
]

INTL_CITIES = {
    "New York": "USD",
    "London": "GBP",
    "Dubai": "USD",
    "Singapore": "USD",
    "Tokyo": "USD",
}

PAYMENT_METHODS = ["credit_card", "debit_card", "upi", "net_banking", "wallet"]
PAYMENT_WEIGHTS = [35, 30, 20, 10, 5]

CARD_NETWORKS = ["Visa", "Mastercard", "Amex", "RuPay"]

DEVICE_TYPES = ["mobile", "web", "pos_terminal"]
DEVICE_WEIGHTS = [50, 35, 15]

pending_queue = deque(maxlen=50)


def generate_transaction_amount():
    # log-normal so most amounts are small, few are large
    raw = random.lognormvariate(mu=3.5, sigma=1.2)
    return round(min(raw, 9999.99), 2)


def build_transaction_payload():
    # build a new transaction and all new transactions start as 'pending'
    merchant = random.choice(INDIA_MERCHANTS + GLOBAL_MERCHANTS)

    if merchant in _INDIA_SET:
        city = random.choice(INDIA_CITIES)
        currency = "INR"
    else:
        all_cities = INDIA_CITIES + list(INTL_CITIES.keys())
        city = random.choice(all_cities)
        currency = INTL_CITIES.get(city, "INR")

    payment_method = random.choices(PAYMENT_METHODS, weights=PAYMENT_WEIGHTS, k=1)[0]

    card_network = (
        random.choice(CARD_NETWORKS)
        if payment_method in ("credit_card", "debit_card")
        else "N/A"
    )

    return {
        "customer_id": f"CUST_{random.randint(1, 5000):05d}",
        "merchant_name": merchant,
        "transaction_amount": generate_transaction_amount(),
        "currency": currency,
        "payment_method": payment_method,
        "card_network": card_network,
        "city": city,
        "device_type": random.choices(DEVICE_TYPES, weights=DEVICE_WEIGHTS, k=1)[0],
    }


def create_transaction(payload):
    # sends a new transaction to the API, triggers an INSERT in DynamoDB
    resp = requests.post(API_URL, json=payload, timeout=10)

    if resp.status_code == 201:
        data = resp.json()
        txn_id = data["transaction_id"]
        pending_queue.append(txn_id)
        logger.info(
            "INSERT   txn=%s  merchant=%-20s  amount=%8.2f %s  status=pending",
            txn_id[:8],
            payload["merchant_name"],
            payload["transaction_amount"],
            payload["currency"],
        )
    else:
        logger.error("API error %d: %s", resp.status_code, resp.text)


def settle_transaction():
    # picks a pending txn and updates its status, triggers a MODIFY in DynamoDB
    if not pending_queue:
        return

    txn_id = pending_queue.popleft()
    new_status = random.choices(["success", "failed"], weights=[85, 15], k=1)[0]

    resp = requests.post(
        API_URL,
        json={"transaction_id": txn_id, "transaction_status": new_status},
        timeout=10,
    )

    if resp.status_code == 200:
        logger.info("MODIFY   txn=%s  status → %s", txn_id[:8], new_status)
    else:
        logger.error("Update error %d: %s", resp.status_code, resp.text)


def main():
    create_count = 0
    update_count = 0
    logger.info("Starting transaction simulator → %s", API_URL)

    try:
        while True:
            payload = build_transaction_payload()
            create_transaction(payload)
            create_count += 1
            time.sleep(SLEEP_INTERVAL)

            if pending_queue and random.random() < 0.6:
                settle_transaction()
                update_count += 1
                time.sleep(1)

    except KeyboardInterrupt:
        logger.info(
            "Stopped. Created: %d  |  Updated: %d  |  Still pending: %d",
            create_count, update_count, len(pending_queue),
        )


if __name__ == "__main__":
    main()
