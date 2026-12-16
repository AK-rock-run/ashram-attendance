"""The ONLY file that talks to the central HR system.

HR_MODE=fake  -> made-up test members, for development only (set it in backend/.env)
HR_MODE=real  -> the real HR API (not connected yet). This is the default, so a
                 forgotten setting fails safely instead of accepting test passwords.
"""
import hmac
import os
from dataclasses import dataclass


class HrError(Exception):
    pass


class HrInvalidCredentials(HrError):
    """Wrong mobile number or password."""


class HrNotAllotted(HrError):
    """HR knows the person, but has not allotted a place right now."""


class HrUnavailable(HrError):
    """HR could not be reached."""


@dataclass
class HrProfile:
    hr_id: str
    name: str
    mobile: str  # 10 digits
    building_name: str  # must match a name in our buildings table
    room_no: str


def login(mobile: str, password: str) -> HrProfile:
    if os.environ.get("HR_MODE", "real") == "fake":
        return _fake_login(mobile, password)
    return _real_login(mobile, password)


# ---------------------------------------------------------------- fake HR (testing)
FAKE_PASSWORD = "test1234"
FAKE_BUILDING = "Test Building"


def _fake_login(mobile: str, password: str) -> HrProfile:
    """Test members TEST0001..TEST2000: mobile 9000000001..9000002000, password test1234.
    Every 50th member (TEST0050, TEST0100, ...) has no place allotted."""
    if not (mobile.startswith("90000") and len(mobile) == 10 and mobile[5:].isdigit()):
        raise HrInvalidCredentials()
    n = int(mobile[5:])
    if not 1 <= n <= 2000 or not hmac.compare_digest(password.encode(), FAKE_PASSWORD.encode()):
        raise HrInvalidCredentials()
    if n % 50 == 0:
        raise HrNotAllotted()
    return HrProfile(
        hr_id=f"TEST{n:04d}",
        name=f"Test Member {n}",
        mobile=mobile,
        building_name=FAKE_BUILDING,
        room_no=str(100 + n % 200),
    )


# ---------------------------------------------------------------- real HR
def _real_login(mobile: str, password: str) -> HrProfile:
    # TODO when the HR team shares the API:
    #  1. send the mobile number and password to HR's login (over HTTPS, never log them)
    #  2. wrong password       -> raise HrInvalidCredentials()
    #     no place allotted    -> raise HrNotAllotted()
    #     HR down or timeout   -> raise HrUnavailable()
    #  3. return HrProfile(hr_id=..., name=..., mobile=mobile, building_name=..., room_no=...)
    raise HrUnavailable("The real HR API is not connected yet")
