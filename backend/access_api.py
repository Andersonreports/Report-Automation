
import builtins

from fastapi import APIRouter, HTTPException

import cmc_otp
import genetics_auth_client as genetics
import mysql_client as db

router = APIRouter(prefix="/access", tags=["access"])


def _truncated_print(*args, **kwargs):
    msg = " ".join(str(a) for a in args)
    if len(msg) > 1500:
        msg = msg[:1500] + f"... [truncated, {len(msg)} chars total]"
    builtins.print(msg, **kwargs)


genetics.print = _truncated_print

REPORT_KEYS = db.USER_REPORT_KEYS
CMC_REPORT_KEYS = db.CMC_REPORT_KEYS
ROLE_REPORT_KEYS = {"user": REPORT_KEYS, "cmc": CMC_REPORT_KEYS}

_NOT_CONFIGURED_MSG = (
    "MySQL is not configured yet. Set MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD, "
    "and MYSQL_DATABASE in the backend .env file, then restart the server."
)

def _require_mysql():
    if not db.mysql_enabled:
        raise HTTPException(503, _NOT_CONFIGURED_MSG)

def _logged_in_user(mobile: str) -> dict:
    if not db.mysql_enabled:
        return {"mobile_number": mobile, "role": "user", "report": None, "access_control": False}

    try:
        user = db.get_user_by_mobile_number(mobile)
    except Exception as e:
        print(f"[access] user lookup failed: {e}")
        raise HTTPException(503, "Could not reach the user database. Check that MySQL is running.")
    if not user:
        raise HTTPException(
            403, "Your account isn't set up for any report yet. Contact an administrator."
        )
    return user


def _check_local_password(mobile: str, password: str) -> bool:
    """True when this mobile has a local password set and it matched - the external
    genetics service is still called right after this, to actually send the SMS OTP
    to that mobile number, same as for every AND-id account. False when this mobile
    has no local password at all (an ordinary AND-id account; nothing changes for
    it). Raises 401 when a local password is set and did not match - the external
    service is never even called in that case."""
    if not db.mysql_enabled:
        return False
    user = db.get_user_by_mobile_number(mobile)
    if not user or not user.get("has_local_password"):
        return False
    if not db.verify_local_password(mobile, password):
        raise HTTPException(401, "Invalid mobile number or password.")
    return True


@router.post("/login")
async def login(body: dict):
    mobile = (body.get("mobile") or "").strip()
    password = body.get("password") or ""
    if not mobile or not password:
        raise HTTPException(400, "Mobile number and password are required.")

    is_local = _check_local_password(mobile, password)

    # CMC users are validated against IT's CMC table, not the genetics login, so call
    # IT's CMC API (which sends the OTP SMS) instead.
    if db.mysql_enabled:
        try:
            mapped_pre = db.get_user_by_mobile_flexible(mobile)
        except Exception:
            mapped_pre = None
        is_cmc_mapped = bool(mapped_pre and mapped_pre.get("role") == "cmc")
        try:
            cmc_ok = db.check_cmc_credentials(mobile, password)
        except Exception as e:
            # Don't block everyone else's login if IT's table is unreachable (missing
            # table / no read permission); non-CMC users go through the normal flow.
            print(f"[access] cmc_users_list lookup failed: {e}")
            if is_cmc_mapped:
                raise HTTPException(
                    503, "Could not check this CMC account right now. Please contact IT.")
            cmc_ok = None
        if cmc_ok is None and is_cmc_mapped:
            # Registered here as a CMC user but not an active row in IT's table: say so
            # instead of falling through to the genetics login's misleading "Invalid password".
            raise HTTPException(
                401, "CMC account not found or inactive. Please contact IT to enable this mobile number.")
        if cmc_ok is not None:
            if not cmc_ok:
                raise HTTPException(401, "Invalid mobile number or password.")
            mapped = mapped_pre
            if not mapped or mapped.get("role") != "cmc":
                raise HTTPException(
                    403, "Your account isn't set up for any report yet. Contact an administrator.")
            try:
                otp = genetics.send_otp_sms(mobile)
            except genetics.GeneticsApiError as e:
                raise HTTPException(502, f"Could not send the OTP to this CMC account: {e}")
            # the code stays on the server; the browser only gets an opaque token
            return {"otp_required": True, "mobile": mobile, "hash": cmc_otp.register(mobile, otp)}

    try:
        result = genetics.genetics_login(mobile, password)
        print(result)
    except genetics.GeneticsApiError as e:
        if is_local:
            # The local password was correct, but sending the OTP through the
            # genetics service itself failed (e.g. this mobile has no account
            # there). Say so plainly instead of reporting it as a wrong password.
            raise HTTPException(
                502, f"Your password was correct, but the OTP service could not send a "
                     f"code to this mobile number: {e}"
            )
        raise HTTPException(401, str(e))

    otp_hash = result.get("hash")
    if not otp_hash:
        if result.get("success") is True and result.get("message") == "Login successful":
            return {**_logged_in_user(mobile), "otp_required": False}
        raise HTTPException(502, "Login succeeded but the auth service returned no OTP hash.")

    return {"otp_required": True, "mobile": mobile, "hash": otp_hash}

@router.post("/verify-otp")
async def verify_otp(body: dict):
    otp = (body.get("otp") or "").strip()
    otp_hash = body.get("hash") or ""
    mobile = (body.get("mobile") or "").strip()
    if not otp or not otp_hash or not mobile:
        raise HTTPException(400, "otp, hash, and mobile are required.")

    try:
        if cmc_otp.is_cmc_token(otp_hash):
            cmc_otp.verify(otp, otp_hash, mobile)
        else:
            genetics.verify_otp(otp, otp_hash, mobile)
    except (genetics.GeneticsApiError, cmc_otp.CmcOtpError) as e:
        raise HTTPException(401, str(e))

    return _logged_in_user(mobile)


@router.post("/patients")
async def get_patients(body: dict):
    from_date = (body.get("from_date") or "").strip()
    to_date = (body.get("to_date") or "").strip()
    reporting_type = (body.get("reporting_type") or "").strip()
    if not from_date or not to_date or not reporting_type:
        raise HTTPException(400, "from_date, to_date, and reporting_type are required.")

    try:
        patients = genetics.get_patient_details(
            f"{from_date} 00:00:00", f"{to_date} 23:59:59", reporting_type
        )
    except genetics.GeneticsApiError as e:
        raise HTTPException(502, str(e))
    return {"patients": patients}


@router.get("/users")
async def list_users():
    _require_mysql()
    return {"users": db.list_users(), "report_keys": REPORT_KEYS, "cmc_report_keys": CMC_REPORT_KEYS}


@router.post("/users")
async def create_user(body: dict):
    _require_mysql()
    mobile_number = (body.get("mobile") or "").strip()
    name = (body.get("name") or "").strip() or None
    role = body.get("role") or "user"
    report = body.get("report") or None
    password = (body.get("password") or "").strip() or None

    if not mobile_number:
        raise HTTPException(400, "Mobile number is required.")
    if role not in ("admin", "user", "cmc"):
        raise HTTPException(400, "Role must be 'admin', 'user' or 'cmc'.")
    if role in ROLE_REPORT_KEYS and report not in ROLE_REPORT_KEYS[role]:
        raise HTTPException(400, f"report must be one of {ROLE_REPORT_KEYS[role]} for role '{role}'.")

    try:
        return db.create_user(mobile_number, role, report, password=password, name=name)
    except ValueError as e:
        raise HTTPException(409, str(e))


@router.put("/users/{user_id}")
async def update_user(user_id: str, body: dict):
    _require_mysql()
    fields = {}
    if "mobile" in body and body["mobile"].strip():
        fields["mobile_number"] = body["mobile"].strip()
    if "name" in body:
        fields["name"] = (body["name"] or "").strip() or None
    if "password" in body:
        # An explicit empty string clears the local password (falls back to the
        # external genetics sign-in service); a non-empty one sets/replaces it.
        fields["password"] = (body["password"] or "").strip() or None
    if "role" in body:
        if body["role"] not in ("admin", "user", "cmc"):
            raise HTTPException(400, "Role must be 'admin', 'user' or 'cmc'.")
        fields["role"] = body["role"]
    if "report" in body:
        fields["report"] = body["report"] or None

    effective_role = fields.get("role")
    effective_report = fields.get("report")
    if (effective_role in ROLE_REPORT_KEYS and "report" in fields
            and effective_report not in ROLE_REPORT_KEYS[effective_role]):
        raise HTTPException(400, f"report must be one of {ROLE_REPORT_KEYS[effective_role]} "
                                 f"for role '{effective_role}'.")

    try:
        return db.update_user(user_id, **fields)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))


@router.delete("/users/{user_id}")
async def delete_user(user_id: str):
    _require_mysql()
    try:
        db.delete_user(user_id)
    except LookupError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}
