import pytest

from app.core.security import create_csrf_token, verify_csrf_token


def test_csrf_token_is_valid():
    token = create_csrf_token()

    assert verify_csrf_token(token)


def test_csrf_token_is_unique():
    first_token = create_csrf_token()
    second_token = create_csrf_token()

    assert first_token != second_token


@pytest.mark.parametrize(
    "token",
    [
        "",
        "invalid-token",
        "nonce.invalid-signature",
        ".signature",
        "nonce.",
    ],
)
def test_invalid_csrf_tokens_are_rejected(token):
    assert not verify_csrf_token(token)


def test_modified_csrf_token_is_rejected():
    token = create_csrf_token()
    nonce, signature = token.rsplit(".", 1)

    modified_token = f"{nonce}.{'0' * len(signature)}"

    assert not verify_csrf_token(modified_token)
