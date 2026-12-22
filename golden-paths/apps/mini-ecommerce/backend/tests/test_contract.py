from fastapi.testclient import TestClient


def test_openapi_declares_shared_shapes_errors_and_protected_checkout(
    client: TestClient,
) -> None:
    document = client.get("/openapi.json").json()
    checkout = document["paths"]["/api/v1/checkout"]["post"]
    assert checkout["security"] == [{"HTTPBearer": []}]
    assert checkout["responses"]["201"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/CheckoutSuccess"
    )
    assert checkout["responses"]["402"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/PaymentDeclined"
    )
    assert checkout["parameters"][0]["name"] == "Idempotency-Key"
    assert checkout["parameters"][0]["required"]
    assert document["components"]["schemas"]["CheckoutInput"]["additionalProperties"] is False
    assert document["components"]["schemas"]["StatusEventResponse"]["properties"]["to_status"][
        "enum"
    ] == ["Accepted", "Processing", "Scheduled", "Delivered"]
    assert "/api/v1/internal/fulfillment/tick" not in document["paths"]
    assert not [path for path in document["paths"] if path.endswith("/image")]
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ok"}
