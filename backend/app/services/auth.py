from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import timedelta
from typing import Any

from fastapi import Cookie, HTTPException, Response, status

from app.services import usuaris

COOKIE = "sessio"
DURADA_SESSIO = timedelta(days=30)
COOKIE_SECURE = os.environ.get("AINAHACK_COOKIE_SECURE", "").strip().lower() in {"1", "true", "yes", "si", "sí"}

_SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 64}
_SAL_FALSA = secrets.token_bytes(16)


def nova_sal() -> str:
    return secrets.token_hex(16)


def hash_contrasenya(contrasenya: str, sal: str) -> str:
    return hashlib.scrypt(contrasenya.encode("utf-8"), salt=bytes.fromhex(sal), **_SCRYPT).hex()


def verifica(contrasenya: str, sal: str, hash_: str) -> bool:
    return hmac.compare_digest(hash_contrasenya(contrasenya, sal), hash_)


def simula_verificacio(contrasenya: str) -> None:
    hash_contrasenya(contrasenya, _SAL_FALSA.hex())


def obre_sessio(resposta: Response, usuari_id: int) -> None:
    token = secrets.token_urlsafe(32)
    usuaris.desa_sessio(token, usuari_id, usuaris.ara_utc() + DURADA_SESSIO)
    resposta.set_cookie(
        COOKIE,
        token,
        max_age=int(DURADA_SESSIO.total_seconds()),
        path="/",
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
    )


def tanca_sessio(resposta: Response, token: str | None) -> None:
    if token:
        usuaris.esborra_sessio(token)
    resposta.delete_cookie(COOKIE, path="/", httponly=True, samesite="lax", secure=COOKIE_SECURE)


def usuari_opcional(sessio: str | None = Cookie(default=None)) -> dict[str, Any] | None:
    return usuaris.usuari_de_sessio(sessio) if sessio else None


def usuari_actual(sessio: str | None = Cookie(default=None)) -> dict[str, Any]:
    usuari = usuari_opcional(sessio)
    if usuari is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"codi": "SENSE_SESSIO", "missatge": "Cal iniciar sessió per fer això."},
        )
    return usuari
