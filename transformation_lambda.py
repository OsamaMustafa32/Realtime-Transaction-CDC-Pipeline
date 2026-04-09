import base64
import json
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def _extract_field(new_image, field_name, dynamo_type="S", default=None):
    # pulls a value from DynamoDB's typed format like {"S": "value"}
    field = new_image.get(field_name)
    if field is None:
        return default
    value = field.get(dynamo_type)
    if value is None:
        return default
    if dynamo_type == "N":
        return float(value)
    return value


def _classify_amount(amount):
    # bucket amounts so we can group by size in Athena
    if amount < 10:
        return "micro"
    if amount < 100:
        return "small"
    if amount < 1000:
        return "medium"
    return "large"


def _transform_record(payload_json):
    # flatten the DynamoDB stream record into clean JSON + add computed fields
    event_name = payload_json.get("eventName", "INSERT")
    new_image = payload_json["dynamodb"]["NewImage"]

    amount = _extract_field(new_image, "transaction_amount", "N", 0.0)
    timestamp = _extract_field(new_image, "timestamp", "S", "")

    transformed = {
        "event_type":        event_name,
        "transaction_id":    _extract_field(new_image, "transaction_id", "S", ""),
        "timestamp":         timestamp,
        "transaction_date":  timestamp[:10] if len(timestamp) >= 10 else "",
        "customer_id":       _extract_field(new_image, "customer_id", "S", ""),
        "merchant_name":     _extract_field(new_image, "merchant_name", "S", ""),
        "merchant_category": _extract_field(new_image, "merchant_category", "S", ""),
        "transaction_amount": amount,
        "currency":          _extract_field(new_image, "currency", "S", ""),
        "payment_method":    _extract_field(new_image, "payment_method", "S", ""),
        "card_network":      _extract_field(new_image, "card_network", "S", "N/A"),
        "transaction_status": _extract_field(new_image, "transaction_status", "S", ""),
        "city":              _extract_field(new_image, "city", "S", ""),
        "device_type":       _extract_field(new_image, "device_type", "S", ""),
        "amount_category":   _classify_amount(amount),
        "updated_at":        _extract_field(new_image, "updated_at", "S", ""),
    }
    return transformed


def lambda_handler(event, context):
    output_records = []

    for record in event["records"]:
        try:
            payload = base64.b64decode(record["data"])
            payload_json = json.loads(payload)

            transformed = _transform_record(payload_json)

            encoded = base64.b64encode(
                (json.dumps(transformed) + "\n").encode("utf-8")
            ).decode("utf-8")

            output_records.append({
                "recordId": record["recordId"],
                "result": "Ok",
                "data": encoded,
            })

        except Exception as exc:
            logger.error("Failed to process record %s: %s", record.get("recordId"), exc)
            output_records.append({
                "recordId": record["recordId"],
                "result": "ProcessingFailed",
                "data": record["data"],
            })

    logger.info("Processed %d records: %d Ok, %d Failed",
                len(output_records),
                sum(1 for r in output_records if r["result"] == "Ok"),
                sum(1 for r in output_records if r["result"] == "ProcessingFailed"))

    return {"records": output_records}
