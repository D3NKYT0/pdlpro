"""Fluxo HTTP da Conversions API com a Graph API simulada na fronteira (urlopen)."""

import hashlib
import json
from datetime import timedelta
from email.message import Message
from io import BytesIO
from urllib.error import HTTPError, URLError

import pytest
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.marketing.application.use_cases import MAX_ATTEMPTS, FlushConversionsUseCase
from apps.marketing.infrastructure import meta_gateway
from apps.marketing.models import ConversionEventOutbox, MarketingProfile
from common.di.bootstrap import DependencyInjection
from common.hooks import HookNames, IHookBus

User = get_user_model()
EVENTS = "/api/v1/public/tracking/meta/events/"
STATE = "/api/v1/customer/tracking/state/"
FBP = "fb.1.1700000000000.987654321"
UA = "Mozilla/5.0 (Test)"

META_ON = override_settings(
    VITE_META_PIXEL_ID="123456789012345",
    META_CAPI_ACCESS_TOKEN="EAAB-secret-token",
    META_CAPI_TEST_EVENT_CODE="TEST999",
    META_GRAPH_API_VERSION="v26.0",
    META_CAPI_DELIVERY="queue",
)


def _h(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


@pytest.fixture
def user(db):
    return User.objects.create_user(
        username="caio",
        email="Caio@Example.com",
        password="Senha-forte-123",
        first_name="Caio",
        last_name="Reboques",
        country="BR",
    )


@pytest.fixture
def client():
    return APIClient(HTTP_USER_AGENT=UA, REMOTE_ADDR="203.0.113.7")


def _event(**overrides):
    body = {
        "event_name": "PageView",
        "event_id": "pv.0b6c3b0e-1111",
        "marketing_consent": True,
        "event_source_url": "https://pdl.example/downloads?token=secret#x",
        "fbp": FBP,
    }
    body.update(overrides)
    return body


class GraphApi:
    """Graph API falsa: guarda URL e corpo enviados e responde o que o teste definir."""

    def __init__(self):
        self.calls = []
        self.status = 200
        self.body = {"events_received": 1}
        self.error = None

    def __call__(self, request, timeout=None):
        self.calls.append({"url": request.full_url, "body": json.loads(request.data), "timeout": timeout})
        if self.error:
            raise self.error
        payload = json.dumps(self.body).encode()
        if self.status >= 400:
            raise HTTPError(request.full_url, self.status, "error", Message(), BytesIO(payload))
        return _Response(payload)


class _Response:
    def __init__(self, payload):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, limit=-1):
        return self._payload


@pytest.fixture
def graph(monkeypatch):
    fake = GraphApi()
    monkeypatch.setattr(meta_gateway, "urlopen", fake)
    return fake


def _flush():
    return DependencyInjection.root().create_scope().resolve(FlushConversionsUseCase).execute()


# --- Eventos do navegador ------------------------------------------------------------------


@pytest.mark.django_db
def test_event_is_ignored_without_marketing_consent(client):
    with META_ON:
        response = client.post(EVENTS, _event(marketing_consent=False), format="json")

    assert response.status_code == 202
    assert response.json()["queued"] is False
    assert response.json()["reason"] == "no_consent"
    assert ConversionEventOutbox.objects.count() == 0


@pytest.mark.django_db
def test_event_is_ignored_when_integration_is_not_configured(client):
    with override_settings(VITE_META_PIXEL_ID="123", META_CAPI_ACCESS_TOKEN=""):
        response = client.post(EVENTS, _event(), format="json")

    assert response.json()["reason"] == "disabled"
    assert ConversionEventOutbox.objects.count() == 0


@pytest.mark.django_db
def test_anonymous_event_is_queued_with_browser_signals_and_clean_url(client):
    with META_ON:
        response = client.post(EVENTS, _event(), format="json")

    assert response.status_code == 202
    assert response.json() == {"queued": True, "reason": "", "event_id": "pv.0b6c3b0e-1111"}
    row = ConversionEventOutbox.objects.get()
    assert row.event_name == "PageView"
    assert row.status == "pending"
    payload = row.payload
    assert payload["event_id"] == "pv.0b6c3b0e-1111"
    assert payload["action_source"] == "website"
    assert payload["event_source_url"] == "https://pdl.example/downloads"
    assert payload["user_data"] == {
        "client_ip_address": "203.0.113.7",
        "client_user_agent": UA,
        "fbp": FBP,
    }


@pytest.mark.django_db
@pytest.mark.parametrize(
    "name", ["Engaged30s", "Engaged60s", "Engaged120s", "Engaged180s", "QualifiedVisitor", "ReturningVisitor"]
)
def test_engagement_events_go_to_every_pixel_with_their_counters(client, name):
    body = _event(
        event_name=name,
        event_id="eng.0b6c3b0e-2222",
        custom_data={"engaged_seconds": 62, "page_count": 2, "secret": "x"},
    )
    with META_ON, override_settings(VITE_META_PIXEL_ID="111111111111111,222222222222222"):
        response = client.post(EVENTS, body, format="json")

    assert response.json()["queued"] is True
    rows = ConversionEventOutbox.objects.order_by("pixel_id")
    assert [row.pixel_id for row in rows] == ["111111111111111", "222222222222222"]
    for row in rows:
        assert (row.event_name, row.event_id) == (name, "eng.0b6c3b0e-2222")
        assert row.payload["custom_data"] == {"engaged_seconds": 62, "page_count": 2}


@pytest.mark.django_db
def test_fbp_cookie_and_fbclid_are_used_when_body_has_no_signals(client):
    client.cookies["_fbp"] = FBP
    with META_ON:
        client.post(EVENTS, _event(fbp="", fbclid="IwAR_click-1"), format="json")

    user_data = ConversionEventOutbox.objects.get().payload["user_data"]
    assert user_data["fbp"] == FBP
    assert user_data["fbc"].startswith("fb.1.") and user_data["fbc"].endswith(".IwAR_click-1")


@pytest.mark.django_db
def test_logged_in_event_adds_hashed_identity_and_saves_profile(client, user):
    client.force_authenticate(user)
    with META_ON:
        response = client.post(
            EVENTS,
            _event(event_name="DownloadClient", event_id="dl.abcdef12", custom_data={"content_name": "full"}),
            format="json",
        )

    assert response.json()["queued"] is True
    payload = ConversionEventOutbox.objects.get().payload
    assert payload["user_data"]["em"] == [_h("caio@example.com")]
    assert payload["user_data"]["fn"] == [_h("caio")]
    assert payload["user_data"]["external_id"] == [_h(str(user.id))]
    assert payload["custom_data"] == {"content_name": "full"}
    assert "Caio@Example.com" not in json.dumps(payload)
    profile = MarketingProfile.objects.get(user=user)
    assert profile.marketing_consent is True
    assert profile.fbp == FBP
    assert profile.client_ip == "203.0.113.7"


@pytest.mark.django_db
def test_same_event_id_is_queued_only_once(client):
    with META_ON:
        first = client.post(EVENTS, _event(), format="json")
        second = client.post(EVENTS, _event(), format="json")

    assert first.json()["queued"] is True
    assert second.json() == {"queued": False, "reason": "duplicate", "event_id": "pv.0b6c3b0e-1111"}
    assert ConversionEventOutbox.objects.count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize(
    "overrides",
    [
        {"event_name": "Purchase"},  # só o servidor envia compra, com valor real
        {"event_name": "Anything"},
        {"event_id": "curto"},
        {"event_id": "com espaço inválido"},
        {"marketing_consent": None},
        {"custom_data": {f"k{i}": i for i in range(21)}},
    ],
)
def test_invalid_events_are_rejected(client, overrides):
    with META_ON:
        response = client.post(EVENTS, _event(**overrides), format="json")

    assert response.status_code == 400
    assert ConversionEventOutbox.objects.count() == 0


@pytest.mark.django_db
def test_unknown_custom_data_keys_never_reach_meta(client):
    with META_ON:
        client.post(
            EVENTS,
            _event(event_name="InitiateCheckout", custom_data={"value": 25, "currency": "brl", "email": "x@y.z"}),
            format="json",
        )

    assert ConversionEventOutbox.objects.get().payload["custom_data"] == {"value": 25.0, "currency": "BRL"}


# --- Estado do jogador (consentimento + UTMs) ---------------------------------------------


@pytest.mark.django_db
def test_state_requires_authentication(client):
    response = client.post(STATE, {"marketing_consent": True}, format="json")

    assert response.status_code in {401, 403}


@pytest.mark.django_db
def test_state_keeps_first_touch_and_updates_last_touch(client, user):
    client.force_authenticate(user)
    first = {"utm_source": "instagram", "utm_campaign": "lancamento", "landing_path": "/?utm_source=instagram"}
    response = client.post(
        STATE,
        {"marketing_consent": True, "fbp": FBP, "first_touch": first, "last_touch": first},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["first_touch"]["utm_source"] == "instagram"
    assert response.json()["first_touch"]["landing_path"] == "/"

    later = {"utm_source": "youtube", "utm_content": "streamer-x"}
    response = client.post(
        STATE,
        {"marketing_consent": True, "first_touch": later, "last_touch": later},
        format="json",
    )

    data = response.json()
    assert data["first_touch"]["utm_source"] == "instagram"
    assert data["last_touch"]["utm_source"] == "youtube"
    assert data["last_touch"]["utm_content"] == "streamer-x"
    assert data["last_touch"]["captured_at"]


@pytest.mark.django_db
def test_revoking_consent_erases_stored_browser_signals(client, user):
    client.force_authenticate(user)
    client.post(STATE, {"marketing_consent": True, "fbp": FBP}, format="json")
    assert MarketingProfile.objects.get(user=user).fbp == FBP

    response = client.post(STATE, {"marketing_consent": False, "fbp": FBP}, format="json")

    assert response.json()["marketing_consent"] is False
    profile = MarketingProfile.objects.get(user=user)
    assert profile.fbp == "" and profile.client_ip is None and profile.user_agent == ""


# --- Eventos do servidor (ganchos do core) ------------------------------------------------


def _publish(name, payload):
    DependencyInjection.root().resolve(IHookBus).publish(name, payload)


def _settled(user, order_id="9a7c1a52-0000-4000-8000-000000000001"):
    return {
        "order_id": order_id,
        "user_id": str(user.id),
        "method": "mercadopago",
        "coins": "100",
        "amount": "49.90",
        "currency": "BRL",
        "package_code": "pack-100",
    }


@pytest.mark.django_db
def test_payment_settled_sends_purchase_with_value_when_player_consented(client, user):
    client.force_authenticate(user)
    with META_ON:
        client.post(STATE, {"marketing_consent": True, "fbp": FBP}, format="json")
        _publish(HookNames.PAYMENT_SETTLED, _settled(user))
        _publish(HookNames.PAYMENT_SETTLED, _settled(user))  # webhook repetido

    row = ConversionEventOutbox.objects.get(event_name="Purchase")
    assert row.event_id == "purchase.9a7c1a52-0000-4000-8000-000000000001"
    assert row.payload["custom_data"]["value"] == 49.9
    assert row.payload["custom_data"]["currency"] == "BRL"
    assert row.payload["custom_data"]["content_ids"] == ["pack-100"]
    assert row.payload["user_data"]["em"] == [_h("caio@example.com")]
    assert row.payload["user_data"]["fbp"] == FBP


@pytest.mark.django_db
def test_payment_settled_is_not_sent_without_consent(user):
    with META_ON:
        _publish(HookNames.PAYMENT_SETTLED, _settled(user))
        MarketingProfile.objects.create(user=user, marketing_consent=False)
        _publish(HookNames.PAYMENT_SETTLED, _settled(user))

    assert ConversionEventOutbox.objects.count() == 0


@pytest.mark.django_db
def test_hook_with_invalid_payload_is_ignored(user):
    MarketingProfile.objects.create(user=user, marketing_consent=True, client_ip="203.0.113.7", user_agent=UA)
    with META_ON:
        _publish(HookNames.PAYMENT_SETTLED, {"user_id": "nope", "amount": "10", "order_id": "x"})
        _publish(HookNames.PAYMENT_SETTLED, {**_settled(user), "amount": "0"})
        _publish(HookNames.ACCOUNT_LINKED, {"user_id": str(user.id), "login": ""})

    assert ConversionEventOutbox.objects.count() == 0


@pytest.mark.django_db
def test_game_account_link_sends_custom_event_once(user):
    MarketingProfile.objects.create(user=user, marketing_consent=True, client_ip="203.0.113.7", user_agent=UA)
    with META_ON:
        _publish(HookNames.ACCOUNT_LINKED, {"user_id": str(user.id), "login": "Caio01"})
        _publish(HookNames.ACCOUNT_LINKED, {"user_id": str(user.id), "login": "caio01"})

    row = ConversionEventOutbox.objects.get()
    assert row.event_name == "GameAccountCreated"
    assert row.event_id == f"game_account.{user.id}.caio01"


# --- Envio à Graph API --------------------------------------------------------------------


@pytest.mark.django_db
def test_flush_sends_batch_with_token_in_body_and_marks_sent(client, graph):
    with META_ON:
        client.post(EVENTS, _event(), format="json")
        client.post(EVENTS, _event(event_id="pv.0b6c3b0e-2222"), format="json")
        graph.body = {"events_received": 2}
        result = _flush()

    assert result.sent == 2
    call = graph.calls[0]
    assert call["url"] == "https://graph.facebook.com/v26.0/123456789012345/events"
    assert "secret-token" not in call["url"]
    assert call["body"]["access_token"] == "EAAB-secret-token"
    assert call["body"]["test_event_code"] == "TEST999"
    assert [item["event_id"] for item in call["body"]["data"]] == ["pv.0b6c3b0e-1111", "pv.0b6c3b0e-2222"]
    assert set(ConversionEventOutbox.objects.values_list("status", flat=True)) == {"sent"}
    with META_ON:
        assert _flush().sent == 0
    assert len(graph.calls) == 1


@pytest.mark.django_db
def test_flush_records_meta_response_per_pixel_and_logs_without_token(client, graph, caplog):
    graph.body = {"events_received": 1, "messages": [], "fbtrace_id": "AbCtrace123"}
    with META_ON, override_settings(VITE_META_PIXEL_ID="111111111111111,222222222222222"):
        client.post(EVENTS, _event(event_name="CompleteRegistration", event_id="reg.428117d1-aaaa"), format="json")
        with caplog.at_level("INFO", logger="apps.marketing.infrastructure.meta_gateway"):
            result = _flush()

    assert result.sent == 2
    rows = ConversionEventOutbox.objects.order_by("pixel_id")
    assert [(r.pixel_id, r.status, r.meta_events_received, r.meta_trace_id) for r in rows] == [
        ("111111111111111", "sent", 1, "AbCtrace123"),
        ("222222222222222", "sent", 1, "AbCtrace123"),
    ]
    log = caplog.text
    assert "reg.428117d1-aaaa" in log and "AbCtrace123" in log
    assert "EAAB-secret-token" not in log and "client_ip" not in log


@pytest.mark.django_db
def test_flush_keeps_meta_trace_id_on_rejection(client, graph):
    graph.status = 400
    graph.body = {"error": {"code": 100, "message": "Invalid parameter", "fbtrace_id": "XyZtrace"}}
    with META_ON:
        client.post(EVENTS, _event(), format="json")
        _flush()

    row = ConversionEventOutbox.objects.get()
    assert row.status == "failed"
    assert "fbtrace_id XyZtrace" in row.last_error


@pytest.mark.django_db
def test_flush_keeps_events_for_retry_on_transient_failure(client, graph):
    graph.status = 503
    graph.body = {"error": {"code": 2, "message": "Service temporarily unavailable"}}
    with META_ON:
        client.post(EVENTS, _event(), format="json")
        result = _flush()

    assert result.failed == 1
    row = ConversionEventOutbox.objects.get()
    assert row.status == "pending"
    assert row.attempts == 1
    assert "503" in row.last_error


@pytest.mark.django_db
def test_concurrent_flush_does_not_resend_events_already_in_flight(client, graph):
    """Vários workers do gunicorn: um envio em andamento não pode ser pego de novo por outro."""

    from apps.marketing.infrastructure.repositories import DjangoConversionOutbox

    with META_ON:
        client.post(EVENTS, _event(), format="json")
        outbox = DjangoConversionOutbox()
        in_flight = outbox.claim_pending(10, MAX_ATTEMPTS)  # worker A esperando a Meta
        assert len(in_flight) == 1
        assert outbox.claim_pending(10, MAX_ATTEMPTS) == []  # worker B não pega o mesmo
        result = _flush()  # worker C também não reenvia

    assert result.sent == 0
    assert graph.calls == []
    row = ConversionEventOutbox.objects.get()
    assert row.status == "pending"
    assert row.attempts == 1


@pytest.mark.django_db
def test_stale_claim_returns_event_to_the_queue(client, graph):
    """Se o processo morrer no meio do envio, a reserva vence e o evento é enviado depois."""

    from apps.marketing.infrastructure.repositories import DjangoConversionOutbox

    with META_ON:
        client.post(EVENTS, _event(), format="json")
        DjangoConversionOutbox().claim_pending(10, MAX_ATTEMPTS)
        ConversionEventOutbox.objects.update(locked_until=timezone.now() - timedelta(seconds=1))
        result = _flush()

    assert result.sent == 1
    assert len(graph.calls) == 1
    row = ConversionEventOutbox.objects.get()
    assert (row.status, row.attempts, row.locked_until, row.claim_token) == ("sent", 2, None, None)


@pytest.mark.django_db
def test_flush_gives_up_after_max_attempts(client, graph):
    graph.error = URLError("down")
    with META_ON:
        client.post(EVENTS, _event(), format="json")
        for _ in range(MAX_ATTEMPTS + 2):
            _flush()

    row = ConversionEventOutbox.objects.get()
    assert row.status == "failed"
    assert row.attempts == MAX_ATTEMPTS
    assert len(graph.calls) == MAX_ATTEMPTS


@pytest.mark.django_db
def test_flush_marks_final_failure_on_invalid_token(client, graph):
    graph.status = 400
    graph.body = {"error": {"code": 190, "message": "Invalid OAuth access token"}}
    with META_ON:
        client.post(EVENTS, _event(), format="json")
        _flush()

    row = ConversionEventOutbox.objects.get()
    assert row.status == "failed"
    assert "190" in row.last_error
    assert "EAAB-secret-token" not in row.last_error


@pytest.mark.django_db
def test_flush_retries_when_meta_reports_no_events(client, graph):
    graph.body = {"events_received": 0}
    with META_ON:
        client.post(EVENTS, _event(), format="json")
        _flush()

    assert ConversionEventOutbox.objects.get().status == "pending"


@pytest.mark.django_db
def test_flush_does_nothing_when_disabled(graph):
    with override_settings(META_CAPI_ACCESS_TOKEN=""):
        assert _flush().skipped == "disabled"
    assert graph.calls == []


@pytest.mark.django_db
def test_inline_delivery_sends_after_commit(client, graph, django_capture_on_commit_callbacks):
    with (
        META_ON,
        override_settings(META_CAPI_DELIVERY="inline"),
        django_capture_on_commit_callbacks(execute=True),
    ):
        client.post(EVENTS, _event(), format="json")

    assert len(graph.calls) == 1
    assert ConversionEventOutbox.objects.get().status == "sent"


@pytest.mark.django_db
def test_flush_management_command(client, graph, capsys):
    from django.core.management import call_command

    with META_ON:
        client.post(EVENTS, _event(), format="json")
        call_command("flush_meta_events")

    assert "sent=1" in capsys.readouterr().out


@pytest.mark.django_db
def test_thread_delivery_coalesces_bursts_after_commit(client, graph, monkeypatch, django_capture_on_commit_callbacks):
    from apps.marketing.infrastructure import dispatcher

    submitted = []

    class _Executor:
        def submit(self, fn):
            submitted.append(fn)

    monkeypatch.setattr(dispatcher, "_get_executor", lambda: _Executor())
    dispatcher._pending_flag.clear()
    with META_ON, override_settings(META_CAPI_DELIVERY="thread"):
        with django_capture_on_commit_callbacks(execute=True):
            client.post(EVENTS, _event(), format="json")
            client.post(EVENTS, _event(event_id="pv.0b6c3b0e-2222"), format="json")
        assert len(submitted) == 1
        graph.body = {"events_received": 2}
        monkeypatch.setattr(dispatcher, "close_old_connections", lambda: None)
        submitted[0]()

    assert not dispatcher._pending_flag.is_set()
    assert len(graph.calls) == 1
    assert set(ConversionEventOutbox.objects.values_list("status", flat=True)) == {"sent"}


@pytest.mark.django_db
def test_celery_task_flushes_and_purges(client, graph):
    from apps.marketing.tasks import flush_meta_events

    with META_ON:
        client.post(EVENTS, _event(), format="json")
        old = ConversionEventOutbox.objects.create(event_name="PageView", event_id="pv.old-000001", status="sent")
        ConversionEventOutbox.objects.filter(pk=old.pk).update(sent_at=timezone.now() - timedelta(days=30))
        result = flush_meta_events()

    assert result == {"sent": 1, "failed": 0, "skipped": "", "purged": 1}
    assert not ConversionEventOutbox.objects.filter(event_id="pv.old-000001").exists()


# --- Vários pixels (pixel treinado alimentando um pixel novo) -----------------------------

TWO_PIXELS = override_settings(
    VITE_META_PIXEL_ID="111111111111111, 222222222222222",
    META_CAPI_ACCESS_TOKEN="EAAB-shared-token",
    META_CAPI_TEST_EVENT_CODE="",
    META_CAPI_DELIVERY="queue",
)


@pytest.mark.django_db
def test_each_event_is_queued_once_per_pixel(client):
    with TWO_PIXELS:
        response = client.post(EVENTS, _event(), format="json")
        again = client.post(EVENTS, _event(), format="json")

    assert response.json()["queued"] is True
    assert again.json()["reason"] == "duplicate"
    rows = ConversionEventOutbox.objects.order_by("pixel_id")
    assert [row.pixel_id for row in rows] == ["111111111111111", "222222222222222"]
    assert {row.event_id for row in rows} == {"pv.0b6c3b0e-1111"}


@pytest.mark.django_db
def test_flush_sends_one_request_per_pixel_with_same_event_id(client, graph):
    with TWO_PIXELS:
        client.post(EVENTS, _event(), format="json")
        result = _flush()

    assert result.sent == 2
    urls = sorted(call["url"] for call in graph.calls)
    assert urls == [
        "https://graph.facebook.com/v26.0/111111111111111/events",
        "https://graph.facebook.com/v26.0/222222222222222/events",
    ]
    assert {call["body"]["access_token"] for call in graph.calls} == {"EAAB-shared-token"}
    assert {call["body"]["data"][0]["event_id"] for call in graph.calls} == {"pv.0b6c3b0e-1111"}
    assert all("test_event_code" not in call["body"] for call in graph.calls)


@pytest.mark.django_db
def test_tokens_are_paired_by_position(client, graph):
    with override_settings(
        VITE_META_PIXEL_ID="111111111111111,222222222222222",
        META_CAPI_ACCESS_TOKEN="EAAB-token-a,EAAB-token-b",
        META_CAPI_DELIVERY="queue",
    ):
        client.post(EVENTS, _event(), format="json")
        _flush()

    tokens = {call["url"].split("/")[-2]: call["body"]["access_token"] for call in graph.calls}
    assert tokens == {"111111111111111": "EAAB-token-a", "222222222222222": "EAAB-token-b"}


@pytest.mark.django_db
def test_mismatched_token_count_disables_the_api(client):
    with override_settings(
        VITE_META_PIXEL_ID="111111111111111,222222222222222,333333333333333",
        META_CAPI_ACCESS_TOKEN="EAAB-token-a,EAAB-token-b",
        META_CAPI_DELIVERY="queue",
    ):
        response = client.post(EVENTS, _event(), format="json")

    assert response.json()["reason"] == "disabled"
    assert ConversionEventOutbox.objects.count() == 0


@pytest.mark.django_db
def test_failure_on_one_pixel_does_not_block_the_other(client, monkeypatch):
    calls = []

    def fake_urlopen(request, timeout=None):
        calls.append(request.full_url)
        if "222222222222222" in request.full_url:
            payload = json.dumps({"error": {"code": 190, "message": "Invalid OAuth access token"}}).encode()
            raise HTTPError(request.full_url, 400, "error", Message(), BytesIO(payload))
        return _Response(json.dumps({"events_received": 1}).encode())

    monkeypatch.setattr(meta_gateway, "urlopen", fake_urlopen)
    with TWO_PIXELS:
        client.post(EVENTS, _event(), format="json")
        result = _flush()

    assert (result.sent, result.failed) == (1, 1)
    status = dict(ConversionEventOutbox.objects.values_list("pixel_id", "status"))
    assert status == {"111111111111111": "sent", "222222222222222": "failed"}


@pytest.mark.django_db
def test_events_for_a_removed_pixel_stop_retrying(client, graph):
    with TWO_PIXELS:
        client.post(EVENTS, _event(), format="json")
    with META_ON:  # configuração passou a ter só o pixel 123456789012345
        result = _flush()

    assert result.failed == 2
    assert graph.calls == []
    assert set(ConversionEventOutbox.objects.values_list("status", flat=True)) == {"failed"}
    assert set(ConversionEventOutbox.objects.values_list("last_error", flat=True)) == {"pixel_not_configured"}


@pytest.mark.django_db
def test_server_purchase_goes_to_every_pixel(client, user):
    client.force_authenticate(user)
    with TWO_PIXELS:
        client.post(STATE, {"marketing_consent": True, "fbp": FBP}, format="json")
        _publish(HookNames.PAYMENT_SETTLED, _settled(user))

    rows = ConversionEventOutbox.objects.filter(event_name="Purchase")
    assert sorted(rows.values_list("pixel_id", flat=True)) == ["111111111111111", "222222222222222"]
