from datetime import UTC, datetime

import pyotp
import pytest

from app.core.security import (
    Argon2PasswordHasher,
    FernetCipher,
    PyOtpTotp,
    hash_token,
    new_token,
    tokens_match,
)
from tests.test_config import PROD_KEY


def test_tokens_are_random_and_hash_comparison_works() -> None:
    token = new_token()

    assert token != new_token()
    assert tokens_match(token, hash_token(token))
    assert not tokens_match("other", hash_token(token))


def test_argon2_round_trip_and_garbage_hash() -> None:
    hasher = Argon2PasswordHasher()
    hashed = hasher.hash("s3cret password")

    assert hashed.startswith("$argon2")
    assert hasher.verify(hashed, "s3cret password")
    assert not hasher.verify(hashed, "wrong")
    assert not hasher.verify("not-a-hash", "s3cret password")


def test_fernet_round_trip_and_wrong_key() -> None:
    cipher = FernetCipher(PROD_KEY)
    ciphertext = cipher.encrypt("JBSWY3DPEHPK3PXP")

    assert "JBSWY3DPEHPK3PXP" not in ciphertext
    assert cipher.decrypt(ciphertext) == "JBSWY3DPEHPK3PXP"
    with pytest.raises(ValueError, match="could not be decrypted"):
        FernetCipher("ZGV2LW9ubHktaW5zZWN1cmUta2V5LWRvLW5vdC11c2U=").decrypt(ciphertext)


def test_totp_matches_current_and_adjacent_steps_only() -> None:
    totp = PyOtpTotp()
    secret = totp.new_secret()
    now = datetime(2026, 1, 1, 12, tzinfo=UTC)
    step = int(now.timestamp()) // 30
    generator = pyotp.TOTP(secret)

    assert totp.matching_step(secret, generator.generate_otp(step), now) == step
    assert totp.matching_step(secret, generator.generate_otp(step - 1), now) == step - 1
    assert totp.matching_step(secret, generator.generate_otp(step + 5), now) is None
    assert "secret=" in totp.provisioning_uri(secret, "a@b.c", "issuer")
