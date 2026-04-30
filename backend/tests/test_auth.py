"""Tests for auth endpoints: register, login, refresh, me."""

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


# ── POST /auth/register ────────────────────────────────────────────────────────


async def test_register_success(client: AsyncClient) -> None:
    resp = await client.post(
        "/auth/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "strongpass"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["email"] == "alice@example.com"
    assert data["user"]["role"] == "member"
    assert data["user"]["is_active"] is True


async def test_register_duplicate_email(client: AsyncClient) -> None:
    payload = {"name": "Bob", "email": "bob@example.com", "password": "strongpass"}
    await client.post("/auth/register", json=payload)
    resp = await client.post("/auth/register", json=payload)
    assert resp.status_code == 409
    assert "already registered" in resp.json()["error"].lower()


async def test_register_short_password(client: AsyncClient) -> None:
    resp = await client.post(
        "/auth/register",
        json={"name": "Eve", "email": "eve@example.com", "password": "short"},
    )
    assert resp.status_code == 422


async def test_register_invalid_email(client: AsyncClient) -> None:
    resp = await client.post(
        "/auth/register",
        json={"name": "Mal", "email": "not-an-email", "password": "strongpass"},
    )
    assert resp.status_code == 422


async def test_register_blank_name(client: AsyncClient) -> None:
    resp = await client.post(
        "/auth/register",
        json={"name": "   ", "email": "blank@example.com", "password": "strongpass"},
    )
    assert resp.status_code == 422


# ── POST /auth/login ───────────────────────────────────────────────────────────


async def test_login_success(client: AsyncClient) -> None:
    await client.post(
        "/auth/register",
        json={"name": "Carol", "email": "carol@example.com", "password": "mypassword"},
    )
    resp = await client.post(
        "/auth/login",
        json={"email": "carol@example.com", "password": "mypassword"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["user"]["email"] == "carol@example.com"


async def test_login_wrong_password(client: AsyncClient) -> None:
    await client.post(
        "/auth/register",
        json={"name": "Dave", "email": "dave@example.com", "password": "correctpass"},
    )
    resp = await client.post(
        "/auth/login",
        json={"email": "dave@example.com", "password": "wrongpass"},
    )
    assert resp.status_code == 401


async def test_login_unknown_email(client: AsyncClient) -> None:
    resp = await client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "pass1234"},
    )
    assert resp.status_code == 401


# ── POST /auth/refresh ─────────────────────────────────────────────────────────


async def test_refresh_success(client: AsyncClient) -> None:
    reg = await client.post(
        "/auth/register",
        json={"name": "Eve", "email": "eve2@example.com", "password": "pass1234x"},
    )
    refresh_token = reg.json()["refresh_token"]

    resp = await client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    # Rotated — new tokens should differ from originals
    assert data["refresh_token"] != refresh_token


async def test_refresh_rejects_access_token(client: AsyncClient) -> None:
    reg = await client.post(
        "/auth/register",
        json={"name": "Frank", "email": "frank@example.com", "password": "pass1234x"},
    )
    access_token = reg.json()["access_token"]

    resp = await client.post("/auth/refresh", json={"refresh_token": access_token})
    assert resp.status_code == 401


async def test_refresh_invalid_token(client: AsyncClient) -> None:
    resp = await client.post("/auth/refresh", json={"refresh_token": "not.a.token"})
    assert resp.status_code == 401


# ── GET /auth/me ──────────────────────────────────────────────────────────────


async def test_me_authenticated(client: AsyncClient, auth_headers: dict) -> None:
    resp = await client.get("/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "user_id" in data
    assert "email" in data
    assert "hashed_password" not in data  # never expose this


async def test_me_unauthenticated(client: AsyncClient) -> None:
    resp = await client.get("/auth/me")
    assert resp.status_code == 401


async def test_me_invalid_token(client: AsyncClient) -> None:
    resp = await client.get("/auth/me", headers={"Authorization": "Bearer garbage"})
    assert resp.status_code == 401


# ── Health sanity check ────────────────────────────────────────────────────────


async def test_health(client: AsyncClient) -> None:
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
