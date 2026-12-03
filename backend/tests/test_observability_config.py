from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def _compose(name: str) -> dict:
    return yaml.safe_load((ROOT / name).read_text())


def test_production_nginx_uses_patched_digest_pinned_stable_image() -> None:
    production = _compose("docker-compose.prod.yml")["services"]
    assert production["nginx"]["image"] == (
        "nginx:1.30.7-alpine@sha256:"
        "caf4e1e032a20f9c3c5e28fc7f25ffd768ad8677b4975c54193075997b3a97e3"
    )

    for filename in ("nginx.prod.conf", "support.prod.conf"):
        config = (ROOT / "nginx" / filename).read_text()
        assert "listen 443 ssl;" in config
        assert "http2 on;" in config
    grafana = (ROOT / "nginx" / "grafana.prod.conf.template").read_text()
    assert "listen 443 ssl;" in grafana
    assert "http2 on;" in grafana
    support = (ROOT / "nginx" / "support.prod.conf").read_text()
    assert "include /etc/nginx/ssl/support-allowlist.conf;" in support
    assert "    deny all;" in support
    assert "location = /people { try_files /index.html =404; }" in support
    assert "location / { return 404; }" in support


def test_observability_images_are_digest_pinned_and_ports_are_private() -> None:
    expected_images = {
        "grafana": "grafana/grafana:13.1.1@sha256:",
        "loki": "grafana/loki:3.7.4@sha256:",
        "alloy": "grafana/alloy:v1.18.0@sha256:",
    }
    for filename in ("docker-compose.prod.yml", "docker-compose.staging.yml"):
        services = _compose(filename)["services"]
        for service, prefix in expected_images.items():
            assert services[service]["image"].startswith(prefix)
            assert len(services[service]["image"].split("@sha256:", 1)[1]) == 64
        assert "ports" not in services["loki"]
        assert "ports" not in services["alloy"]

    production = _compose("docker-compose.prod.yml")["services"]
    staging = _compose("docker-compose.staging.yml")["services"]
    assert "ports" not in production["grafana"]
    assert staging["grafana"]["ports"] == ["127.0.0.1:3311:3000"]


def test_grafana_security_database_and_public_urls_are_provisioned() -> None:
    production = _compose("docker-compose.prod.yml")["services"]["grafana"]["environment"]
    staging = _compose("docker-compose.staging.yml")["services"]["grafana"]["environment"]

    for environment in (production, staging):
        assert environment["GF_DATABASE_TYPE"] == "postgres"
        assert environment["GF_DATABASE_NAME"] == "grafana"
        assert environment["GF_USERS_ALLOW_SIGN_UP"] == "false"
        assert environment["GF_AUTH_ANONYMOUS_ENABLED"] == "false"
        assert environment["GF_SECURITY_COOKIE_SECURE"] == "true"
        assert environment["GF_SECURITY_COOKIE_SAMESITE"] == "strict"

    assert production["GF_SERVER_ROOT_URL"] == "https://${GRAFANA_DOMAIN}"
    assert staging["GF_SERVER_ROOT_URL"] == "https://${GRAFANA_DOMAIN}/grafana/"
    assert staging["GF_SERVER_SERVE_FROM_SUB_PATH"] == "true"


def test_alloy_checks_socket_access_as_the_collector_user() -> None:
    alloy = _compose("docker-compose.prod.yml")["services"]["alloy"]
    assert alloy["user"] == "473:473"
    assert alloy["group_add"] == ["${DOCKER_SOCKET_GID:-999}"]
    assert "/var/run/docker.sock:/var/run/docker.sock:ro" in alloy["volumes"]
    assert alloy["healthcheck"]["test"] == [
        "CMD-SHELL",
        "test -S /var/run/docker.sock && test -w /var/run/docker.sock",
    ]


def test_grafana_cloud_logging_defaults_to_no_receiver() -> None:
    off = (ROOT / "observability/alloy-cloud-logs-off.alloy").read_text()
    assert re.search(r"\bvalue\s*=\s*\[\]", off)
    assert "loki.write" not in off

    for name in ("docker-compose.prod.yml", "docker-compose.staging.yml"):
        alloy = _compose(name)["services"]["alloy"]
        assert (
            "./observability/alloy-cloud-logs-off.alloy:/etc/alloy/cloud-logs.alloy:ro"
            in alloy["volumes"]
        )
        assert not any(key.startswith("GRAFANA_CLOUD_LOGS_") for key in alloy["environment"])
        assert "--stability.level=experimental" not in alloy["command"]
        assert "alloydata:/var/lib/alloy" in alloy["volumes"]


def test_grafana_cloud_pilot_adds_only_a_nonblocking_alloy_writer() -> None:
    overlay = _compose("observability/grafana-cloud.compose.yml")
    assert set(overlay) == {"services"}
    assert set(overlay["services"]) == {"alloy"}
    alloy = overlay["services"]["alloy"]
    assert set(alloy) == {"environment", "command", "volumes"}
    base = _compose("docker-compose.prod.yml")["services"]["alloy"]
    assert [arg for arg in alloy["command"] if arg != "--stability.level=experimental"] == base[
        "command"
    ]
    assert set(alloy["environment"]) == {"GRAFANA_CLOUD_LOGS_HOST", "GRAFANA_CLOUD_LOGS_USER"}
    assert alloy["volumes"] == [
        "./observability/alloy-cloud-logs-pilot.alloy:/etc/alloy/cloud-logs.alloy:ro",
        {
            "type": "bind",
            "source": "${GRAFANA_CLOUD_LOGS_TOKEN_HOST_FILE:?Set the host token file path}",
            "target": "/run/secrets/grafana_cloud_logs_write_token",
            "read_only": True,
            "bind": {"create_host_path": False},
        },
    ]
    pilot = (ROOT / "observability/alloy-cloud-logs-pilot.alloy").read_text()
    allowed_host = re.search(r'pilot_host!~"([^"]+)"', pilot)
    assert allowed_host is not None
    for host in (
        "logs-prod3.grafana.net",
        "logs-prod-012-prod-us-east-4.aws-us-east-4-1.grafana.net",
    ):
        assert re.fullmatch(allowed_host[1], host)
    for host in (
        "logs-prod3.grafana.net.example.com",
        "logs-prod3.grafana.net@other.example.com",
        "logs-prod3.grafana.net:80",
        "logs-prod3.grafana.net/logs",
    ):
        assert not re.fullmatch(allowed_host[1], host)
    assert re.search(r"\bblock_on_overflow\s*=\s*false", pilot)
    assert re.search(r'\burl\s*=\s*"https://" \+ sys.env\("GRAFANA_CLOUD_LOGS_HOST"\)', pilot)
    assert re.search(r"\bfollow_redirects\s*=\s*false", pilot)
    assert "insecure_skip_verify" not in pilot
    assert re.search(r'\bpassword_file\s*=\s*"/run/secrets/grafana_cloud_logs_write_token"', pilot)
    assert re.search(r"\bmax_backoff_retries\s*=\s*[1-9]\d*", pilot)


def test_grafana_contact_point_transports_preserve_the_operations_route() -> None:
    grafana = ROOT / "observability/grafana"
    alerting = grafana / "provisioning/alerting"
    policy = yaml.safe_load((alerting / "alerts.yml").read_text())["policies"][0]
    smtp = yaml.safe_load((alerting / "contact-point.yml").read_text())["contactPoints"][0]
    usesend_config = yaml.safe_load((grafana / "contact-points/usesend.yml").read_text())
    usesend = usesend_config["contactPoints"][0]

    assert smtp["name"] == usesend["name"] == policy["receiver"]
    smtp_receiver, usesend_receiver = smtp["receivers"][0], usesend["receivers"][0]
    assert smtp_receiver["uid"] == usesend_receiver["uid"]
    assert smtp_receiver["type"] == "email"
    assert usesend_receiver["type"] == "webhook"
    assert usesend_receiver["disableResolveMessage"] is False
    assert usesend_receiver["settings"]["authorization_credentials"] == "$USESEND_API_KEY"
    production_grafana = _compose("docker-compose.prod.yml")["services"]["grafana"]
    assert (
        production_grafana["environment"]["GRAFANA_ALERT_EMAILS"]
        == "info@quadrate.lk"
    )
    assert (
        production_grafana["environment"]["GRAFANA_USESEND_RECIPIENTS_JSON"]
        == '["info@quadrate.lk"]'
    )

    for filename in ("docker-compose.prod.yml", "docker-compose.staging.yml"):
        volumes = _compose(filename)["services"]["grafana"]["volumes"]
        assert any(
            mount.startswith("${GRAFANA_CONTACT_POINT_FILE:-")
            and mount.endswith(":/etc/grafana/provisioning/alerting/contact-point.yml:ro")
            for mount in volumes
        )


def test_loki_retention_storage_and_alloy_labels_match_policy() -> None:
    loki = yaml.safe_load((ROOT / "observability/loki-config.yml").read_text())
    assert loki["auth_enabled"] is False
    assert loki["schema_config"]["configs"][0]["store"] == "tsdb"
    assert loki["common"]["storage"]["s3"]["bucketnames"] == "loki"
    assert loki["compactor"]["retention_enabled"] is True
    assert loki["limits_config"]["retention_period"] == "336h"
    assert loki["limits_config"]["max_query_lookback"] == "336h"

    alloy = (ROOT / "observability/alloy-config.alloy").read_text()
    local_pipeline = alloy.split('loki.process "container_logs" {', 1)[1]
    age_filter = local_pipeline.split("stage.drop {", 1)[1].split("}", 1)[0]
    assert loki["limits_config"]["reject_old_samples"] is True
    max_age = loki["limits_config"]["reject_old_samples_max_age"]
    assert re.search(rf'older_than\s*=\s*"{re.escape(max_age)}"', age_filter)
    assert 'drop_counter_reason = "loki_sample_too_old"' in age_filter
    for label in ("environment", "compose_project", "service", "container", "severity"):
        assert re.search(rf'target_label\s*=\s*"{label}"', alloy) or re.search(
            rf"^\s*{label}\s*=", alloy, re.MULTILINE
        )
    for forbidden_label in ("request_id", "session_id", "user_id", "endpoint", "task_id"):
        assert f'target_label  = "{forbidden_label}"' not in alloy
        assert f"{forbidden_label} = " not in alloy
    assert 'url = "http://loki:3100/loki/api/v1/push"' in alloy


def test_alloy_applies_second_stage_credential_redaction() -> None:
    alloy = (ROOT / "observability/alloy-config.alloy").read_text()

    assert alloy.count("stage.replace") == 3
    assert alloy.count('replace    = "<redacted>"') == 3
    for token in (
        "access[_-]?token",
        "api[_-]?key",
        "auth(?:orization)?",
        "cookie",
        "jwt",
        "otp",
        "pass(?:word)?",
        "secret",
        "session",
        "token",
        "x[_-]amz[_-](?:credential|signature|security[_-]token)",
    ):
        assert token in alloy
    assert "Bearer" in alloy

    for filename in ("nginx.conf", "nginx.prod.conf"):
        nginx = (ROOT / "nginx" / filename).read_text()
        access_format = next(
            line for line in nginx.splitlines() if line.startswith("log_format portal_access")
        )
        assert "$request_method $uri $server_protocol" in access_format
        assert "$request_uri" not in access_format and "$args" not in access_format
        assert nginx.count("server {\n    access_log /var/log/nginx/access.log portal_access;") == (
            nginx.count("server {")
        )


def test_dashboards_and_alerting_provisioning_are_parseable_and_complete() -> None:
    dashboard_dir = ROOT / "observability/grafana/dashboards"
    dashboards = [json.loads(path.read_text()) for path in sorted(dashboard_dir.glob("*.json"))]
    assert {dashboard["title"] for dashboard in dashboards} == {
        "Garrison Incident Explorer",
        "Garrison Production Logs",
    }
    assert all(dashboard["panels"] for dashboard in dashboards)
    dashboard_queries = json.dumps(dashboards)
    for field in ("request_id", "task_id", "duration_ms", "status_code"):
        assert field in dashboard_queries

    alerts = yaml.safe_load(
        (ROOT / "observability/grafana/provisioning/alerting/alerts.yml").read_text()
    )
    rules = alerts["groups"][0]["rules"]
    assert {rule["uid"] for rule in rules} == {
        "garrison-unhandled-errors",
        "garrison-http-5xx-burst",
        "garrison-celery-retries",
        "garrison-slow-http",
        "garrison-log-pipeline-errors",
    }
    assert all(rule["noDataState"] == "OK" for rule in rules)
    assert all(rule["execErrState"] == "Alerting" for rule in rules)
    support_rules = alerts["groups"][1]["rules"]
    assert {rule["uid"] for rule in support_rules} == {
        "garrison-support-auth-burst",
        "garrison-support-recovery-unknown",
    }
    assert all(rule["noDataState"] == "OK" for rule in support_rules)
    assert all(rule["execErrState"] == "Alerting" for rule in support_rules)
    assert alerts["policies"][0]["group_interval"] == "5m"


_EXPECTED_ALERT_PREDICATES = {
    "garrison-unhandled-errors": ['message=~"unhandled_request_exception|task_failed"'],
    "garrison-http-5xx-burst": ['message="http_request_completed"', "status_code >= 500"],
    "garrison-celery-retries": ['message="task_retried"', 'service=~"celery_worker|celery_beat"'],
    "garrison-slow-http": [
        'message="http_request_completed"',
        "unwrap duration_ms",
        '__error__=""',
        "by (environment)",
    ],
    "garrison-log-pipeline-errors": [
        'service="loki"',
        "| logfmt level",
        'service="alloy"',
        '| json level="level"',
        'level=~"(?i)error|fatal|panic"',
        '__error__=""',
    ],
}


def test_alert_rule_queries_match_documented_signals() -> None:
    alerts = yaml.safe_load(
        (ROOT / "observability/grafana/provisioning/alerting/alerts.yml").read_text()
    )
    rules = {rule["uid"]: rule for rule in alerts["groups"][0]["rules"]}
    assert set(rules) == set(_EXPECTED_ALERT_PREDICATES)

    for uid, predicates in _EXPECTED_ALERT_PREDICATES.items():
        expr = rules[uid]["data"][0]["model"]["expr"]
        for predicate in predicates:
            assert predicate in expr, f"{uid} lost predicate {predicate!r}"


def test_grafana_database_initializer_is_idempotent_and_fails_fast() -> None:
    initializer = (ROOT / "observability/postgres/init-grafana-db.sh").read_text()
    assert "--set=ON_ERROR_STOP=1" in initializer
    assert "WHERE NOT EXISTS" in initializer
    assert initializer.count("\\gexec") == 2
    assert "ALTER ROLE grafana" in initializer


def test_retired_staging_target_is_not_allowed_or_documented_as_active() -> None:
    vite_config = (ROOT / "frontend/vite.config.ts").read_text()
    retirement_notice = (ROOT / "docs/archive/STAGING_DEPLOYMENT.md").read_text()
    assert "erp.garrisons.lk" not in vite_config
    assert "garrisonstg.seasonenterprise.com" not in vite_config
    assert "not an active deployment or release-acceptance target" in retirement_notice
    assert "https://erp.garrisons.lk" not in retirement_notice
