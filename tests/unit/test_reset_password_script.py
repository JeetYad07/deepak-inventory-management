import pytest

from app.services.auth_service import AuthService
from scripts.reset_password import reset_password


def test_owner_can_sign_in_again_after_a_reset(db, test_owner):
    reset_password(db, " Test_Owner@example.com ", "neela-chai-pankha")
    assert AuthService(db).login(test_owner.email, "neela-chai-pankha").user.id == test_owner.id


@pytest.mark.parametrize("email, password", [("nobody@example.com", "neela-chai-pankha"), ("test_owner@example.com", "short")])
def test_bad_input_is_explained(db, test_owner, email, password):
    with pytest.raises(SystemExit) as stopped:
        reset_password(db, email, password)
    assert isinstance(stopped.value.code, str)
    assert password not in stopped.value.code
