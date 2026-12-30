"""OAuth usa perfis simulados; estado, identidade e vínculo são persistidos de verdade."""
from urllib.parse import parse_qs, urlparse

import pytest
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.application.oauth import (
    BeginOAuthInput,
    BeginOAuthUseCase,
    CompleteOAuthInput,
    CompleteOAuthUseCase,
)
from apps.accounts.domain.exceptions import OAuthError
from common.di.bootstrap import DependencyInjection


def begin_oauth(provider, mode, user):
    return (
        DependencyInjection.root()
        .create_scope()
        .resolve(BeginOAuthUseCase)
        .execute(
            BeginOAuthInput(
                provider=provider,
                mode=mode,
                user=user,
                browser_key="test-browser",
            )
        )
    )


def complete_oauth(provider, code, state, user=None):
    return (
        DependencyInjection.root()
        .create_scope()
        .resolve(CompleteOAuthUseCase)
        .execute(
            CompleteOAuthInput(
                provider=provider,
                code=code,
                state=state,
                browser_key="test-browser",
                user=user,
            )
        )
    )


pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture(autouse=True)
def oauth_settings(settings):
    settings.GOOGLE_CLIENT_ID = "client"
    settings.GOOGLE_CLIENT_SECRET = "secret"
    settings.DISCORD_CLIENT_ID = "client"
    settings.DISCORD_CLIENT_SECRET = "secret"
    cache.clear()
    yield
    cache.clear()


def begin(provider="google", mode="login", user=None):
    url = begin_oauth(provider, mode, user or AnonymousUser())
    return parse_qs(urlparse(url).query)["state"][0]


@pytest.mark.parametrize("provider", ["google", "discord"])
def test_verified_profile_creates_user_and_consumes_state(provider, mocker):
    profile = {"sub": "uid", "id": "uid", "email": "HERO@Test.dev", "email_verified": True, "verified": True, "name": "Hero"}
    fetch = mocker.patch("apps.accounts.application.oauth._profile", return_value=profile)
    state = begin(provider)
    user, linked, created = complete_oauth(provider, "code", state)
    assert not linked
    assert created
    assert user.email == "hero@test.dev"
    assert user.is_email_verified
    assert not user.has_usable_password()
    assert user.terms_accepted_at is None
    assert SocialAccount.objects.get(provider=provider, uid="uid").user == user
    with pytest.raises(OAuthError):
        complete_oauth(provider, "code", state)
    fetch.assert_called_once()


def test_http_response_flags_only_the_first_login_as_new_user(api, mocker):
    profile = {"sub": "uid", "email": "novo@test.dev", "email_verified": True, "name": "Novo"}
    mocker.patch("apps.accounts.application.oauth._profile", return_value=profile)

    def login():
        url = api.post("/api/v1/auth/oauth/begin/", {"provider": "google", "mode": "login"}, format="json").data[
            "authorization_url"
        ]
        state = parse_qs(urlparse(url).query)["state"][0]
        return api.post(
            "/api/v1/auth/oauth/complete/", {"provider": "google", "code": "code", "state": state}, format="json"
        )

    first, second = login(), login()
    assert first.status_code == 200, first.data
    assert first.data["email"] == "novo@test.dev"
    assert first.data["is_new_user"] is True
    assert second.data["is_new_user"] is False


def test_oauth_user_must_complete_local_credentials(api, mocker):
    profile = {"sub": "uid", "id": "uid", "email": "oauth@test.dev", "email_verified": True, "verified": True, "name": "OAuth"}
    mocker.patch("apps.accounts.application.oauth._profile", return_value=profile)
    state = begin("google")
    user, _, _ = complete_oauth("google", "code", state)
    api.force_authenticate(user=user)

    denied = api.post(
        "/api/v1/auth/complete-credentials/",
        {"username": "jogador", "password": "Secret123!", "accept_terms": False},
        format="json",
    )
    assert denied.status_code == 400

    taken = get_user_model().objects.create_user(username="taken", email="taken@test.dev", password="Secret123!")
    conflict = api.post(
        "/api/v1/auth/complete-credentials/",
        {"username": taken.username, "password": "Secret123!", "accept_terms": True},
        format="json",
    )
    assert conflict.status_code == 409

    response = api.post(
        "/api/v1/auth/complete-credentials/",
        {"username": "mestreoauth", "password": "Secret123!", "accept_terms": True},
        format="json",
    )
    assert response.status_code == 200, response.data
    assert response.data["username"] == "mestreoauth"
    assert response.data["has_usable_password"] is True
    user.refresh_from_db()
    assert user.has_usable_password()
    assert user.check_password("Secret123!")
    assert user.terms_and_privacy_version

    again = api.post(
        "/api/v1/auth/complete-credentials/",
        {"username": "mestreoauth", "password": "OutraSenha1!", "accept_terms": True},
        format="json",
    )
    assert again.status_code == 400


@pytest.mark.parametrize("profile", [
    {"sub": "uid", "email": "a@test.dev", "email_verified": False},
    {"sub": "uid", "email_verified": True},
    {"email": "a@test.dev", "email_verified": True},
    {"sub": None, "email": "a@test.dev", "email_verified": True},
])
def test_incomplete_identity_never_creates_account(profile, mocker):
    mocker.patch("apps.accounts.application.oauth._profile", return_value=profile)
    with pytest.raises(OAuthError):
        complete_oauth("google", "code", begin())
    assert not SocialAccount.objects.exists()
    assert not get_user_model().objects.exists()


def test_provider_mismatch_does_not_contact_provider(mocker):
    fetch = mocker.patch("apps.accounts.application.oauth._profile")
    with pytest.raises(OAuthError):
        complete_oauth("discord", "code", begin())
    fetch.assert_not_called()


@pytest.mark.parametrize("provider,mode", [("unknown", "login"), ("google", "invalid"), ("google", "link")])
def test_invalid_begin_is_rejected(provider, mode):
    with pytest.raises(OAuthError):
        begin(provider, mode)


def test_unconfigured_provider_rejected(settings):
    settings.GOOGLE_CLIENT_SECRET = ""
    with pytest.raises(OAuthError):
        begin()


def test_existing_verified_email_reuses_user(mocker):
    user = get_user_model().objects.create_user(username="existing", email="hero@test.dev", is_email_verified=True)
    mocker.patch("apps.accounts.application.oauth._profile", return_value={"sub": "uid", "email": "HERO@test.dev", "email_verified": True})
    result, linked, _created = complete_oauth("google", "code", begin())
    assert result.pk == user.pk
    assert not linked
    assert get_user_model().objects.count() == 1


def test_link_cannot_take_external_identity_from_another_user(mocker):
    users = [get_user_model().objects.create_user(username=name, email=f"{name}@test.dev") for name in ("owner", "other")]
    SocialAccount.objects.create(user=users[0], provider="google", uid="uid")
    mocker.patch("apps.accounts.application.oauth._profile", return_value={"sub": "uid", "email": "owner@test.dev", "email_verified": True})
    with pytest.raises(OAuthError):
        complete_oauth("google", "code", begin(mode="link", user=users[1]), user=users[1])
    assert SocialAccount.objects.get(uid="uid").user == users[0]


def test_disabled_account_cannot_login_via_social(mocker):
    user = get_user_model().objects.create_user(username="disabled", email="hero@test.dev", is_active=False)
    SocialAccount.objects.create(user=user, provider="google", uid="uid")
    mocker.patch("apps.accounts.application.oauth._profile", return_value={"sub": "uid", "email": user.email, "email_verified": True})
    with pytest.raises(OAuthError):
        complete_oauth("google", "code", begin())


def test_gmail_variant_reuses_existing_account(mocker):
    user = get_user_model().objects.create_user(
        username="dots",
        email="hero.user+tag@googlemail.com",
        password="Secret123!",
        is_email_verified=False,
    )
    mocker.patch(
        "apps.accounts.application.oauth._profile",
        return_value={"sub": "gid", "email": "herouser@gmail.com", "email_verified": True},
    )
    result, linked, _created = complete_oauth("google", "code", begin())
    assert not linked
    assert result.pk == user.pk
    assert get_user_model().objects.count() == 1
    user.refresh_from_db()
    assert user.is_email_verified
    assert user.check_password("Secret123!")
    assert SocialAccount.objects.get(provider="google", uid="gid").user == user


def test_inactive_email_match_does_not_create_another_account(mocker):
    get_user_model().objects.create_user(
        username="disabled",
        email="hero@test.dev",
        is_active=False,
        is_email_verified=True,
    )
    mocker.patch(
        "apps.accounts.application.oauth._profile",
        return_value={"sub": "other", "email": "hero@test.dev", "email_verified": True},
    )
    with pytest.raises(OAuthError) as caught:
        complete_oauth("google", "code", begin())
    assert caught.value.error_code == "ACCOUNT_DISABLED"
    assert get_user_model().objects.count() == 1
    assert not SocialAccount.objects.exists()


def test_closed_registration_still_blocks_new_oauth_account(mocker):
    from apps.accounts.domain.exceptions import ComingSoonRegistrationRestrictedError
    from apps.server.infrastructure.models import IndexConfig

    IndexConfig.objects.create(name="Imperium", coming_soon=True, allow_registration=False, is_active=True)
    mocker.patch(
        "apps.accounts.application.oauth._profile",
        return_value={"sub": "new", "email": "new@test.dev", "email_verified": True},
    )
    with pytest.raises(ComingSoonRegistrationRestrictedError):
        complete_oauth("google", "code", begin())
    assert not get_user_model().objects.exists()


def test_closed_registration_allows_existing_oauth_login(mocker):
    from apps.server.infrastructure.models import IndexConfig

    IndexConfig.objects.create(name="Imperium", coming_soon=True, allow_registration=False, is_active=True)
    user = get_user_model().objects.create_user(username="existing", email="hero@test.dev", is_email_verified=True)
    mocker.patch(
        "apps.accounts.application.oauth._profile",
        return_value={"sub": "uid", "email": "HERO@test.dev", "email_verified": True},
    )
    result, _linked, _created = complete_oauth("google", "code", begin())
    assert result.pk == user.pk
    assert get_user_model().objects.count() == 1
