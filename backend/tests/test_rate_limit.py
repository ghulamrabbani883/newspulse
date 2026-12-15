from app.core.rate_limit_middleware import get_rate_limit_policy


def test_login_rate_limit_policy():
    policy, limit, window = get_rate_limit_policy(
        "/auth/login",
        "POST",
    )

    assert policy == "auth-login"
    assert limit == 10
    assert window == 60


def test_registration_rate_limit_policy():
    policy, limit, window = get_rate_limit_policy(
        "/auth/register",
        "POST",
    )

    assert policy == "auth-register"
    assert limit == 5
    assert window == 3600


def test_refresh_rate_limit_policy():
    policy, limit, window = get_rate_limit_policy(
        "/auth/refresh",
        "POST",
    )

    assert policy == "auth-refresh"
    assert limit == 30
    assert window == 60


def test_general_api_rate_limit_policy():
    policy, limit, window = get_rate_limit_policy(
        "/articles",
        "GET",
    )

    assert policy == "general"
    assert limit == 120
    assert window == 60
