import json
import uuid
import logging
import boto3
from datetime import datetime, timezone
from decimal import Decimal

logger = logging.getLogger()
logger.setLevel(logging.INFO)

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("transactions_table")

REQUIRED_FIELDS = [
    "customer_id", "merchant_name", "transaction_amount",
    "currency", "payment_method", "city", "device_type",
]

MERCHANT_CATEGORIES = {
    "Amazon":            "E-Commerce",
    "Walmart":           "E-Commerce",
    "Flipkart":          "E-Commerce",
    "Myntra":            "E-Commerce",
    "Meesho":            "E-Commerce",
    "Starbucks":         "Food & Beverage",
    "McDonald's":        "Food & Beverage",
    "Haldiram's":        "Food & Beverage",
    "Domino's Pizza":    "Food & Beverage",
    "Swiggy":            "Food Delivery",
    "Zomato":            "Food Delivery",
    "DMart":             "Grocery",
    "BigBasket":         "Grocery",
    "Indian Oil":        "Fuel",
    "HP Petrol Pump":    "Fuel",
    "Uber":              "Transportation",
    "Ola":               "Transportation",
    "IRCTC":             "Travel",
    "MakeMyTrip":        "Travel",
    "Netflix":           "Entertainment",
    "Spotify":           "Entertainment",
    "BookMyShow":        "Entertainment",
    "JioCinema":         "Entertainment",
    "Apollo Pharmacy":   "Healthcare",
    "Tata 1mg":          "Healthcare",
}


def lambda_handler(event, context):
    try:
        body = json.loads(event.get("body", "{}"))
    except (json.JSONDecodeError, TypeError):
        return _response(400, {"error": "Invalid JSON in request body"})

    if "transaction_id" in body:
        return _handle_update(body)
    return _handle_create(body)


def _handle_create(body):
    missing = [f for f in REQUIRED_FIELDS if f not in body]
    if missing:
        return _response(400, {"error": f"Missing required fields: {missing}"})

    transaction_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    item = {
        "transaction_id":    transaction_id,
        "timestamp":         timestamp,
        "customer_id":       body["customer_id"],
        "merchant_name":     body["merchant_name"],
        "merchant_category": MERCHANT_CATEGORIES.get(body["merchant_name"], "Other"),
        "transaction_amount": Decimal(str(body["transaction_amount"])),
        "currency":          body["currency"],
        "payment_method":    body["payment_method"],
        "card_network":      body.get("card_network", "N/A"),
        "transaction_status": body.get("transaction_status", "pending"),
        "city":              body["city"],
        "device_type":       body["device_type"],
    }

    table.put_item(Item=item)

    logger.info("INSERT  txn=%s  merchant=%s  status=%s",
                transaction_id[:8], body["merchant_name"],
                item["transaction_status"])

    return _response(201, {
        "message": "Transaction created",
        "transaction_id": transaction_id,
        "timestamp": timestamp,
        "transaction_status": item["transaction_status"],
    })


def _handle_update(body):
    transaction_id = body["transaction_id"]
    new_status = body.get("transaction_status")

    if not new_status:
        return _response(400, {"error": "transaction_status is required for updates"})

    updated_at = datetime.now(timezone.utc).isoformat()

    table.update_item(
        Key={"transaction_id": transaction_id},
        UpdateExpression="SET transaction_status = :s, updated_at = :u",
        ExpressionAttributeValues={
            ":s": new_status,
            ":u": updated_at,
        },
    )

    logger.info("MODIFY  txn=%s  new_status=%s", transaction_id[:8], new_status)

    return _response(200, {
        "message": "Transaction updated",
        "transaction_id": transaction_id,
        "transaction_status": new_status,
        "updated_at": updated_at,
    })


def _response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }
