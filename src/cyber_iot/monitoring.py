"""Métriques agrégées par application, sans identifiant de requête ni entrée brute."""

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, Info, ProcessCollector, generate_latest


class ServiceMetrics:
    def __init__(self):
        self.registry = CollectorRegistry()
        ProcessCollector(registry=self.registry)
        self.ready = Gauge("cyber_iot_model_ready", "Modèle chargé et prêt", registry=self.registry)
        self.model = Info("cyber_iot_model", "Version du modèle servi", registry=self.registry)
        self.threshold = Gauge("cyber_iot_decision_threshold", "Seuil choisi sur validation", registry=self.registry)
        self.requests = Counter("cyber_iot_http_requests_total", "Requêtes HTTP hors scrape",
                                ["method", "route", "status"], registry=self.registry)
        self.duration = Histogram("cyber_iot_http_request_duration_seconds", "Durée de traitement HTTP",
                                  ["route"], buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
                                  registry=self.registry)
        self.predictions = Counter("cyber_iot_predictions_total", "Décisions servies avec succès", ["label"], registry=self.registry)
        for label in ["normal", "suspect"]:
            self.predictions.labels(label)
        self.score = Histogram("cyber_iot_attack_score", "Distribution du score non calibré",
                               buckets=(0, 0.1, 0.2, 0.3, 0.4, 0.46, 0.5, 0.6, 0.7, 0.8, 0.9, 1), registry=self.registry)
        self.flow_duration = Histogram("cyber_iot_flow_duration_seconds", "Durée des flux analysés",
                                       buckets=(0, 0.01, 0.1, 1, 10, 60, 300, 3600), registry=self.registry)
        self.payload = Histogram("cyber_iot_flow_payload_bytes", "Octets de payload des flux analysés",
                                 buckets=(0, 100, 1000, 10000, 100000, 1000000, 10000000), registry=self.registry)
        self.protocols = Counter("cyber_iot_input_protocol_total", "Protocoles des flux analysés",
                                 ["protocol"], registry=self.registry)

    def loaded(self, detector):
        self.model.info({"name": detector.name, "version": detector.version, "origin": detector.origin})
        self.threshold.set(detector.threshold)
        self.ready.set(1)

    def request(self, method, route, status, duration):
        if route == "/metrics":
            return
        method = method if method in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"} else "OTHER"
        self.requests.labels(method, route, str(status)).inc()
        self.duration.labels(route).observe(duration)

    def prediction(self, score, label, features):
        self.predictions.labels(label).inc()
        self.score.observe(score)
        self.flow_duration.observe(features["flow_duration"])
        self.payload.observe(features["flow_pkts_payload.tot"])
        protocol = features["proto"].lower()
        self.protocols.labels(protocol if protocol in {"tcp", "udp", "icmp"} else "other").inc()

    def render(self):
        return generate_latest(self.registry)
