import re

import pytest

from apps.assets.models import InstanceCredential
from apps.assets.services.credential import (
    current_batch,
    generate_password,
    rotate_all_credentials,
    rotate_instance_credential,
)
from apps.common.crypto import DecryptionError, decrypt, encrypt

pytestmark = pytest.mark.django_db

FERNET_TOKEN = re.compile(r"^[A-Za-z0-9_\-=]+$")


def test_encrypt_decrypt_roundtrip():
    plaintext = "S3cr3t!pass-中文"
    cipher = encrypt(plaintext)

    assert cipher != plaintext
    assert plaintext not in cipher
    assert decrypt(cipher) == plaintext


def test_ciphertext_is_fernet_shaped():
    cipher = encrypt("hello")
    assert FERNET_TOKEN.match(cipher)
    # Fernet token 至少比明文长得多，这也是字段不能用 CharField(64) 的原因
    assert len(cipher) > 64


def test_tampered_cipher_raises():
    cipher = encrypt("hello")
    tampered = cipher[:-4] + "AAAA"
    with pytest.raises(DecryptionError):
        decrypt(tampered)


def test_generate_password_length_and_charset():
    password = generate_password(24)
    assert len(password) == 24
    assert any(c.isupper() for c in password)
    assert any(c.islower() for c in password)
    assert any(c.isdigit() for c in password)


def test_generate_password_rejects_short_length():
    with pytest.raises(ValueError):
        generate_password(8)


def test_rotate_creates_v1_and_encrypts(instance):
    credential = rotate_instance_credential(instance, force=True)

    assert credential.version == 1
    assert credential.is_active is True
    assert credential.password_cipher != ""
    # 明文能解出来，但库里存的是密文
    assert isinstance(credential.reveal_password(), str)
    assert len(credential.reveal_password()) == 32


def test_rotate_increments_version_and_deactivates_old(instance):
    first = rotate_instance_credential(instance, force=True)
    second = rotate_instance_credential(instance, force=True)

    first.refresh_from_db()
    assert (first.version, second.version) == (1, 2)
    assert first.is_active is False
    assert second.is_active is True
    assert InstanceCredential.objects.filter(instance=instance, is_active=True).count() == 1


def test_rotate_same_batch_is_idempotent(instance):
    batch = current_batch()

    first = rotate_instance_credential(instance, batch=batch)
    second = rotate_instance_credential(instance, batch=batch)

    assert first is not None
    assert second is None
    assert InstanceCredential.objects.filter(instance=instance).count() == 1


def test_current_batch_stable_within_window():
    from datetime import timedelta

    from django.utils import timezone

    now = timezone.now()
    assert current_batch(now) == current_batch(now + timedelta(minutes=5))


def test_rotate_all_skips_already_rotated(instance, other_cluster):
    from apps.assets.models import DBInstance

    second = DBInstance.objects.create(
        name="cache-01", cluster=other_cluster, host="10.0.0.21", port=6379
    )
    batch = current_batch()

    stats = rotate_all_credentials(batch=batch)
    assert stats["rotated"] == 2
    assert stats["failed"] == 0

    stats_again = rotate_all_credentials(batch=batch)
    assert stats_again["rotated"] == 0
    assert stats_again["skipped"] == 2

    assert InstanceCredential.objects.filter(instance=instance).count() == 1
    assert InstanceCredential.objects.filter(instance=second).count() == 1


def test_rotate_all_continues_after_single_failure(instance, other_cluster, monkeypatch):
    from apps.assets.models import DBInstance
    from apps.assets.services import credential as credential_module

    DBInstance.objects.create(
        name="cache-01", cluster=other_cluster, host="10.0.0.21", port=6379
    )

    calls = {"n": 0}
    original = credential_module.rotate_instance_credential

    def flaky(target, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("模拟单条失败")
        return original(target, **kwargs)

    monkeypatch.setattr(credential_module, "rotate_instance_credential", flaky)

    stats = credential_module.rotate_all_credentials()
    assert stats["failed"] == 1
    assert stats["rotated"] == 1


def test_manual_rotate_api_returns_masked_password(api_client, instance):
    body = api_client.post(f"/api/v1/instances/{instance.pk}/rotate/", {"force": True}, format="json").json()

    assert body["code"] == 0
    assert body["data"]["rotated"] is True
    assert body["data"]["credential"]["password"] == "********"


def test_credentials_api_reveals_only_on_flag(api_client, instance):
    rotate_instance_credential(instance, force=True)

    masked = api_client.get(f"/api/v1/instances/{instance.pk}/credentials/").json()
    assert masked["data"][0]["password"] == "********"

    revealed = api_client.get(f"/api/v1/instances/{instance.pk}/credentials/?reveal=1").json()
    assert len(revealed["data"][0]["password"]) == 32
