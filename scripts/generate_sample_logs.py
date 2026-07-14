"""Generate sample log files."""

from pathlib import Path

from backend.ingestion.generator import write_sample_log_file

PLATFORM_SAMPLES = {
    "sample_logs/k8s.log": """2026-07-14T10:15:30.123456789Z stdout F {"level":"INFO","service":"payment-api","message":"Request processed successfully","latency_ms":120,"status_code":200,"trace_id":"k8s-trace-001"}
2026-07-14T10:15:31.456789012Z stderr F {"level":"ERROR","service":"payment-api","message":"Connection timeout to downstream service","latency_ms":3200,"status_code":503,"trace_id":"k8s-trace-002"}
2026-07-14T10:15:32.789012345Z stdout F {"level":"WARN","service":"order-service","message":"Slow database query detected","latency_ms":890,"status_code":200,"trace_id":"k8s-trace-003"}
{"log":"{\\"level\\":\\"ERROR\\",\\"service\\":\\"gateway\\",\\"message\\":\\"Upstream service unavailable\\",\\"status_code\\":502}\\n","stream":"stderr","time":"2026-07-14T10:15:33.012345678Z"}
{"log":"{\\"level\\":\\"INFO\\",\\"service\\":\\"auth-service\\",\\"message\\":\\"Session validated\\",\\"latency_ms\\":45,\\"status_code\\":200}\\n","stream":"stdout","time":"2026-07-14T10:15:34.345678901Z"}
""",
    "sample_logs/cloudwatch.log": """2026-07-14T10:15:30.123Z\tabc123-request-id-001\tINFO\tSTART RequestId: abc123-request-id-001 Version: $LATEST
2026-07-14T10:15:30.456Z\tabc123-request-id-001\tERROR\tConnection timeout to downstream payment service
2026-07-14T10:15:30.789Z\tabc123-request-id-001\tINFO\tEND RequestId: abc123-request-id-001
2026-07-14T10:15:31.012Z\tdef456-request-id-002\tWARN\tSlow query detected on orders table
{"@timestamp":"2026-07-14T10:15:32.345Z","@message":"{\\"level\\":\\"ERROR\\",\\"service\\":\\"inventory-api\\",\\"message\\":\\"Database deadlock detected\\",\\"latency_ms\\":2100,\\"status_code\\":500,\\"trace_id\\":\\"cw-json-001\\"}","@logStream":"inventory-api/production"}
{"@timestamp":"2026-07-14T10:15:33.678Z","@message":"{\\"level\\":\\"INFO\\",\\"service\\":\\"gateway\\",\\"message\\":\\"Health check passed\\",\\"latency_ms\\":25,\\"status_code\\":200}","@logStream":"gateway/production","requestId":"cw-req-789"}
""",
    "sample_logs/azure.log": """{"time":"2026-07-14T10:15:30.123Z","resourceId":"/subscriptions/sub-001/resourceGroups/rg-prod/providers/Microsoft.Web/sites/payment-api","category":"AppServiceHTTPLogs","operationName":"GET /api/payments","level":"Information","properties":{"CsUriStem":"/api/payments","ScStatus":200,"TimeTaken":145,"RequestId":"azure-req-001"}}
{"time":"2026-07-14T10:15:31.456Z","resourceId":"/subscriptions/sub-001/resourceGroups/rg-prod/providers/Microsoft.Web/sites/payment-api","category":"AppServiceHTTPLogs","operationName":"POST /api/charge","level":"Error","message":"Payment gateway timeout","properties":{"CsUriStem":"/api/charge","ScStatus":503,"TimeTaken":5200,"RequestId":"azure-req-002"}}
{"time":"2026-07-14T10:15:32.789Z","resourceId":"/subscriptions/sub-001/resourceGroups/rg-prod/providers/Microsoft.Web/sites/order-service","category":"AppServiceConsoleLogs","level":"Warning","message":"Retry attempt 2 for order fulfillment","properties":{"RoleInstance":"order-service_001"}}
""",
}


def write_platform_sample_files() -> None:
    """Write representative platform-native sample log files."""
    for path, content in PLATFORM_SAMPLES.items():
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content.strip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    write_sample_log_file("sample_logs/app.log", count=500)
    write_platform_sample_files()
    print("Wrote sample_logs/app.log, k8s.log, cloudwatch.log, azure.log")
