"""Vérifier la chaîne API → Prometheus/Grafana et API → Alloy/Loki sur des références de train."""

import argparse
import base64
import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from prometheus_client.parser import text_string_to_metric_families

ROOT = Path(__file__).resolve().parents[1]


def request(base, path, payload=None, authorization=None):
    headers = {"Content-Type": "application/json"}
    if authorization:
        headers["Authorization"] = authorization
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    try:
        response = urllib.request.urlopen(urllib.request.Request(base + path, data=body, headers=headers), timeout=10)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, response.read(), dict(response.headers)


def json_request(base, path, **kwargs):
    status, body, _ = request(base, path, **kwargs)
    if status != 200:
        raise RuntimeError(f"Réponse HTTP {status} pour {path.split('?')[0]}")
    return json.loads(body)


def wait_for(check, description, timeout=90):
    deadline = time.monotonic() + timeout
    while True:
        try:
            value = check()
            if value:
                return value
        except (OSError, ValueError, RuntimeError):
            pass
        if time.monotonic() >= deadline:
            raise TimeoutError(description)
        time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycles", type=int, default=3)
    parser.add_argument("--delay", type=float, default=0.15)
    args = parser.parse_args()
    if not 1 <= args.cycles <= 10 or not 0 <= args.delay <= 1:
        raise ValueError("Utiliser de 1 à 10 cycles et un délai de 0 à 1 seconde")
    destination = ROOT / "reports/monitoring"
    destination.mkdir(parents=True, exist_ok=True)
    proof_file = destination / "verification.json"
    proof = {"verified_at_utc": datetime.now(timezone.utc).isoformat(), "success": False}
    proof_file.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    api, prom, loki, grafana = ["http://127.0.0.1:" + port for port in ["8001", "9090", "3100", "3000"]]
    for base, path in [(api, "/ready"), (prom, "/-/ready"), (loki, "/ready"), (grafana, "/api/health")]:
        wait_for(lambda: request(base, path)[0] == 200, f"Service indisponible : {base}")
    password = (ROOT / "runtime/grafana_admin_password.txt").read_text(encoding="utf-8").strip()
    authorization = "Basic " + base64.b64encode(("admin:" + password).encode("utf-8")).decode("ascii")
    dashboard = json_request(grafana, "/api/dashboards/uid/cyber-iot", authorization=authorization)["dashboard"]
    datasource_health = {}
    for uid in ["prometheus", "loki"]:
        datasource_health[uid] = wait_for(lambda: json_request(grafana, f"/api/datasources/uid/{uid}/health", authorization=authorization), f"Source Grafana {uid}")
        if datasource_health[uid].get("status") != "OK":
            raise RuntimeError(f"Source Grafana {uid} non saine")

    def metric(name, **labels):
        _, content, _ = request(api, "/metrics")
        return sum(sample.value for family in text_string_to_metric_families(content.decode("utf-8")) for sample in family.samples
                   if sample.name == name and all(sample.labels.get(k) == v for k, v in labels.items()))

    def query(expression):
        result = json_request(prom, "/api/v1/query?" + urllib.parse.urlencode({"query": expression}))
        if result.get("status") != "success":
            raise RuntimeError("Requête PromQL invalide")
        return result["data"]["result"]

    wait_for(lambda: query('up{job="cyber-iot-api"}') and float(query('up{job="cyber-iot-api"}')[0]["value"][1]) == 1, "Scrape API non disponible")
    initial = metric("cyber_iot_predictions_total")
    reference = json.loads((ROOT / "reports/mlflow/reference_predictions.json").read_text(encoding="utf-8"))
    decisions = Counter()
    first_id = None
    for _ in range(args.cycles):
        for features, score, decision in zip(reference["inputs"], reference["scores"], reference["predictions"], strict=True):
            status, body, headers = request(api, "/predict", payload={"features": features})
            result = json.loads(body)
            if status != 200 or abs(result["attack_score"] - score) > 1e-12 or result["prediction"] != decision:
                raise RuntimeError("Prédiction de référence non conforme")
            if result["request_id"] != headers.get("X-Request-ID", headers.get("x-request-id")):
                raise RuntimeError("Identifiant de corrélation incohérent")
            first_id = first_id or result["request_id"]
            decisions[result["label"]] += 1
            time.sleep(args.delay)
        if request(api, "/predict", payload={})[0] != 422:
            raise RuntimeError("Une entrée invalide doit être refusée")
    final = metric("cyber_iot_predictions_total")
    if final - initial < sum(decisions.values()):
        raise RuntimeError("Les prédictions ne sont pas comptées")
    wait_for(lambda: query('sum(cyber_iot_predictions_total{job="cyber-iot-api"})') and
             float(query('sum(cyber_iot_predictions_total{job="cyber-iot-api"})')[0]["value"][1]) >= final,
             "Métriques non collectées dans Prometheus")
    expressions = ['up{job="cyber-iot-api"}', 'cyber_iot_model_ready{job="cyber-iot-api"}',
                   'process_resident_memory_bytes{job="cyber-iot-api"}', 'process_cpu_seconds_total{job="cyber-iot-api"}',
                   'sum(cyber_iot_http_requests_total{route="/predict",status="422"})']
    expression_results = {expression: query(expression) for expression in expressions}
    if any(not result or float(result[0]["value"][1]) <= 0 for result in expression_results.values()):
        raise RuntimeError("Une métrique technique attendue est absente ou nulle")
    panels_checked = 0
    for panel in dashboard["panels"]:
        if panel.get("datasource", {}).get("uid") == "prometheus":
            for target in panel.get("targets", []):
                query(target["expr"])
                panels_checked += 1

    def correlated_logs():
        parameters = {"query": '{job="cyber-iot-api"} |= "' + first_id + '"', "limit": 20,
                      "start": str(time.time_ns() - 600_000_000_000), "end": str(time.time_ns())}
        result = json_request(loki, "/loki/api/v1/query_range?" + urllib.parse.urlencode(parameters))
        logs = [json.loads(line) for stream in result["data"]["result"] for _, line in stream["values"]]
        events = {line.get("event") for line in logs}
        return logs if {"prediction", "http_request"} <= events else None

    logs = wait_for(correlated_logs, "Logs non corrélés dans Loki")
    rules = json_request(prom, "/api/v1/rules")["data"]["groups"]
    rule_names = [rule["name"] for group in rules for rule in group["rules"]]
    if len(rule_names) != 4:
        raise RuntimeError("Les quatre règles d'alerte doivent être chargées")
    _, raw_metrics, _ = request(api, "/metrics")
    (destination / "api_metrics.txt").write_bytes(raw_metrics)
    proof.update(success=True, reference_source="20 exemples de train, rejoués ; aucune évaluation du test final",
                 cycles=args.cycles, successful_predictions=sum(decisions.values()), decisions=dict(decisions),
                 invalid_requests_422=args.cycles, prediction_counter_before=initial, prediction_counter_after=final,
                 grafana_version=json_request(grafana, "/api/health")["version"], dashboard_uid=dashboard["uid"],
                 dashboard_panels=len(dashboard["panels"]), prometheus_panel_queries_checked=panels_checked,
                 datasource_health=datasource_health, prometheus_checks=expression_results,
                 correlation_request_id=first_id, correlated_logs=logs, alert_rules=rule_names,
                 configuration_sha256={p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                       for p in sorted((ROOT / "monitoring").rglob("*")) if p.is_file()})
    proof_file.write_text(json.dumps(proof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Supervision vérifiée :", proof_file)
    print("Prédictions :", dict(decisions), "— requêtes invalides refusées :", args.cycles)
    print("Prometheus, les deux sources Grafana, les panneaux et la corrélation Loki sont vérifiés.")


if __name__ == "__main__":
    main()
