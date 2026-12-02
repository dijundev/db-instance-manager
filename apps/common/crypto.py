"""凭据加解密。

密钥只从环境变量读，代码与仓库里不出现真实密钥；密钥缺失或格式错误直接报错，
不允许"先跑起来再说"。
"""

from __future__ import annotations

import base64
import binascii
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

KEY_HINT = (
    "请在 .env 中配置 CREDENTIAL_ENCRYPTION_KEY（32 字节 urlsafe-base64）。"
    '生成方式：python -c "from cryptography.fernet import Fernet; '
    'print(Fernet.generate_key().decode())"'
)


class DecryptionError(Exception):
    """密文损坏或密钥不匹配。"""


def _raw_key() -> bytes:
    key = (getattr(settings, "CREDENTIAL_ENCRYPTION_KEY", "") or "").strip()
    if not key:
        raise ImproperlyConfigured(f"CREDENTIAL_ENCRYPTION_KEY 未配置。{KEY_HINT}")

    raw = key.encode("ascii", errors="strict")
    try:
        decoded = base64.b64decode(raw, altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ImproperlyConfigured(f"CREDENTIAL_ENCRYPTION_KEY 不是合法的 base64 字符串。{KEY_HINT}") from exc

    if len(decoded) != 32:
        raise ImproperlyConfigured(f"CREDENTIAL_ENCRYPTION_KEY 解码后应为 32 字节，实际 {len(decoded)}。{KEY_HINT}")
    return raw


@lru_cache(maxsize=1)
def _cipher() -> Fernet:
    return Fernet(_raw_key())


def reset_cache() -> None:
    """配置变更后清缓存（测试用）。"""
    _cipher.cache_clear()


def validate_key() -> None:
    """启动自检：密钥缺失或非法时立刻失败，而不是等到第一次轮换才暴露。"""
    _cipher()


def encrypt(plaintext: str) -> str:
    if not isinstance(plaintext, str) or plaintext == "":
        raise ValueError("待加密内容必须是非空字符串")
    return _cipher().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt(ciphertext: str) -> str:
    if not ciphertext:
        raise DecryptionError("密文为空")
    try:
        return _cipher().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise DecryptionError("密文无法解密：密钥不匹配或内容已被篡改") from exc
