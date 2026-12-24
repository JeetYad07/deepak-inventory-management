from datetime import datetime, timedelta, timezone

import pytest

from app.core.security import create_access_token, decode_access_token

LOGIN = "/api/v1/auth/login"
CHANGE = "/api/v1/auth/change-password"
OLD = "SecretPassword123!"
NEW = "neela-chai-pankha"


def sign_in(client, user, password=OLD):
    return client.post(LOGIN, json={"email": user.email, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def works(client, headers):
    return client.get("/api/v1/auth/me", headers=headers).status_code == 200


def lifetime(token):
    payload = decode_access_token(token)
    return timedelta(seconds=payload["exp"] - payload["iat"])


def test_supervisors_stay_signed_in_for_30_days_and_owners_for_8_hours(client, test_owner, test_supervisor):
    assert lifetime(sign_in(client, test_supervisor).json()["access_token"]) == timedelta(days=30)
    assert lifetime(sign_in(client, test_owner).json()["access_token"]) == timedelta(hours=8)


def test_fifth_wrong_password_makes_the_email_wait(client, db, test_supervisor):
    assert [sign_in(client, test_supervisor, "wrong").status_code for _ in range(4)] == [401] * 4
    fifth = sign_in(client, test_supervisor, "wrong")
    assert fifth.status_code == 429
    assert fifth.json()["detail"] == "Too many wrong passwords. Try again in 15 minutes."
    assert int(fifth.headers["Retry-After"]) == 15 * 60
    assert sign_in(client, test_supervisor).status_code == 429

    test_supervisor.locked_until = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()
    assert sign_in(client, test_supervisor, "wrong").status_code == 401
    assert sign_in(client, test_supervisor).status_code == 200


def test_waiting_does_not_disturb_signed_in_phones_or_other_people(client, test_owner, test_supervisor, supervisor_headers):
    for _ in range(5):
        sign_in(client, test_supervisor, "wrong")
    assert works(client, supervisor_headers)
    assert sign_in(client, test_owner).status_code == 200


def test_a_correct_password_clears_earlier_mistakes(client, test_supervisor):
    for _ in range(2):
        for _ in range(4):
            assert sign_in(client, test_supervisor, "wrong").status_code == 401
        assert sign_in(client, test_supervisor).status_code == 200


def test_swagger_login_has_the_same_limit(client, test_supervisor):
    form = {"username": test_supervisor.email, "password": "wrong"}
    codes = [client.post("/api/v1/auth/login-form", data=form).status_code for _ in range(5)]
    assert codes == [401] * 4 + [429]


def test_changing_the_password_keeps_this_phone_and_signs_out_the_others(client, test_supervisor):
    this_phone = bearer(sign_in(client, test_supervisor).json()["access_token"])
    other_phone = bearer(sign_in(client, test_supervisor).json()["access_token"])
    changed = client.post(CHANGE, headers=this_phone, json={"current_password": OLD, "new_password": NEW})
    assert changed.status_code == 200
    assert works(client, bearer(changed.json()["access_token"]))
    assert not works(client, other_phone)
    assert sign_in(client, test_supervisor).status_code == 401
    assert sign_in(client, test_supervisor, NEW).status_code == 200


def test_tokens_from_before_this_feature_still_work(client, test_supervisor):
    import jwt
    from app.core.config import settings

    payload = decode_access_token(create_access_token(str(test_supervisor.id), "SUPERVISOR"))
    payload.pop("ver", None)
    old = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    assert works(client, bearer(old))


def test_guessing_the_current_password_is_limited_without_signing_out(client, supervisor_headers):
    body = {"current_password": "wrong", "new_password": NEW}
    codes = [client.post(CHANGE, headers=supervisor_headers, json=body).status_code for _ in range(5)]
    assert codes == [400] * 4 + [429]
    assert works(client, supervisor_headers)


@pytest.mark.parametrize(
    "new, code",
    [("short", 422), ("12345", 422), ("123456", 422), ("é" * 37, 422), (OLD, 400), ("SupervisorPassword123!", 422)],
)
def test_unsuitable_new_passwords_are_refused(client, supervisor_headers, new, code):
    response = client.post(CHANGE, headers=supervisor_headers, json={"current_password": OLD, "new_password": new})
    assert response.status_code == code


SUPERVISORS = "/api/v1/auth/supervisors"
RAM = {"full_name": "Ram Kumar", "username": "Ram", "password": "402917"}


def log_in(client, name, password):
    return client.post(LOGIN, json={"email": name, "password": password})


def test_owner_adds_a_supervisor_with_a_short_name_and_pin(client, owner_headers):
    added = client.post(SUPERVISORS, headers=owner_headers, json=RAM)
    assert added.status_code == 200
    assert (added.json()["username"], added.json()["email"], added.json()["role"]) == ("ram", None, "SUPERVISOR")
    signed_in = log_in(client, " RAM ", "402917")
    assert signed_in.status_code == 200
    assert signed_in.json()["user"]["full_name"] == "Ram Kumar"
    assert log_in(client, "ram", "402918").status_code == 401


def test_a_supervisor_without_an_email_can_change_their_pin(client, owner_headers):
    client.post(SUPERVISORS, headers=owner_headers, json=RAM)
    phone = bearer(log_in(client, "ram", "402917").json()["access_token"])
    changed = client.post(CHANGE, headers=phone, json={"current_password": "402917", "new_password": "730518"})
    assert changed.status_code == 200
    assert log_in(client, "ram", "730518").status_code == 200


@pytest.mark.parametrize("pin", ["111111", "123456", "987654", "890123", "121212", "123123", "112233", "1234567"])
def test_obvious_or_wrong_length_pins_are_refused(client, owner_headers, pin):
    assert client.post(SUPERVISORS, headers=owner_headers, json={**RAM, "password": pin}).status_code == 422


def test_owners_cannot_use_a_pin(client, owner_headers):
    for new in ("402917", "4029175836"):
        response = client.post(CHANGE, headers=owner_headers, json={"current_password": OLD, "new_password": new})
        assert response.status_code == 422
        assert response.json()["detail"] == "An owner's password needs at least 8 characters and cannot be only digits."
    assert client.post(CHANGE, headers=owner_headers, json={"current_password": OLD, "new_password": "neela pankha"}).status_code == 200


@pytest.mark.parametrize("name", ["", "r", "ram kumar", "ram@home", "x" * 31, "रामू"])
def test_unsuitable_login_names_are_refused(client, owner_headers, name):
    response = client.post(SUPERVISORS, headers=owner_headers, json={**RAM, "username": name})
    assert response.status_code == 422


def test_a_login_name_belongs_to_one_person(client, owner_headers, test_supervisor):
    client.post(SUPERVISORS, headers=owner_headers, json=RAM)
    again = client.post(SUPERVISORS, headers=owner_headers, json={**RAM, "username": "RAM"})
    assert (again.status_code, again.json()["detail"]) == (400, "This login name is already taken.")
    renamed = client.put(f"{SUPERVISORS}/{test_supervisor.id}", headers=owner_headers, json={"username": "ram"})
    assert renamed.status_code == 400


def test_owner_gives_an_existing_supervisor_a_name_without_signing_them_out(client, owner_headers, test_supervisor):
    phone = bearer(sign_in(client, test_supervisor).json()["access_token"])
    path = f"{SUPERVISORS}/{test_supervisor.id}"
    assert client.put(path, headers=owner_headers, json={"username": "shyam"}).status_code == 200
    assert works(client, phone)
    assert log_in(client, "shyam", OLD).status_code == 200
    assert sign_in(client, test_supervisor).status_code == 200
    assert client.put(path, headers=owner_headers, json={"username": "shyam"}).status_code == 200


def test_owner_sets_a_new_pin_for_a_supervisor(client, owner_headers, test_supervisor):
    phone = bearer(sign_in(client, test_supervisor).json()["access_token"])
    for _ in range(5):
        sign_in(client, test_supervisor, "wrong")
    path = f"{SUPERVISORS}/{test_supervisor.id}"
    assert client.put(path, headers=owner_headers, json={"username": "shyam", "password": "402917"}).status_code == 200
    assert not works(client, phone)
    assert log_in(client, "shyam", "402917").status_code == 200


def test_a_refused_pin_changes_nothing(client, owner_headers, test_supervisor):
    path = f"{SUPERVISORS}/{test_supervisor.id}"
    assert client.put(path, headers=owner_headers, json={"username": "shyam", "password": "111111"}).status_code == 422
    assert log_in(client, "shyam", OLD).status_code == 401


def test_owner_picks_their_own_login_name(client, owner_headers, supervisor_headers, test_owner):
    path = "/api/v1/auth/me/username"
    assert client.put(path, headers=owner_headers, json={"username": "Deepak"}).json()["username"] == "deepak"
    assert log_in(client, "deepak", OLD).status_code == 200
    assert client.put(path, headers=supervisor_headers, json={"username": "boss"}).status_code == 403


def test_only_owners_manage_logins_and_only_supervisors_are_managed(client, owner_headers, supervisor_headers, test_owner, test_supervisor):
    change = {"username": "shyam"}
    assert client.post(SUPERVISORS, headers=supervisor_headers, json=RAM).status_code == 403
    assert client.put(f"{SUPERVISORS}/{test_supervisor.id}", headers=supervisor_headers, json=change).status_code == 403
    assert client.put(f"{SUPERVISORS}/{test_owner.id}", headers=owner_headers, json=change).status_code == 404
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.put(f"{SUPERVISORS}/{missing}", headers=owner_headers, json=change).status_code == 404


def test_owner_lists_supervisors(client, owner_headers, supervisor_headers, test_supervisor):
    listed = client.get(SUPERVISORS, headers=owner_headers)
    assert test_supervisor.email in [u["email"] for u in listed.json()]
    assert {u["role"] for u in listed.json()} == {"SUPERVISOR"}
    assert "hashed_password" not in listed.text
    assert client.get(SUPERVISORS, headers=supervisor_headers).status_code == 403
