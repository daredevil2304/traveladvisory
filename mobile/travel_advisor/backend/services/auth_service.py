from sqlalchemy.orm import Session
from pwdlib import PasswordHash

from models.user import User


password_hash = PasswordHash.recommended()


def normalize_mobile(mobile: str) -> str:
    """Normalizes Indian mobile numbers to canonical 10 digits where applicable."""
    digits = "".join(ch for ch in (mobile or "") if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        return digits[1:]
    if len(digits) > 10:
        return digits[-10:]
    return digits or mobile.strip()


# ============================================================
# PASSWORD HASHING
# ============================================================

def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    return password_hash.verify(
        plain_password,
        hashed_password,
    )


# ============================================================
# USER LOOKUP
# ============================================================

def get_user_by_email(
    db: Session,
    email: str,
) -> User | None:
    return (
        db.query(User)
        .filter(
            User.email == email.lower(),
        )
        .first()
    )


def get_user_by_mobile(
    db: Session,
    mobile: str,
) -> User | None:
    raw = mobile.strip()
    cleaned = normalize_mobile(raw)
    candidates = {raw, cleaned}
    if len(cleaned) == 10 and cleaned.isdigit():
        candidates.update({f"+91{cleaned}", f"91{cleaned}", f"0{cleaned}"})

    return (
        db.query(User)
        .filter(
            User.mobile.in_(list(candidates)),
        )
        .first()
    )


def get_user_by_identifier(
    db: Session,
    identifier: str,
) -> User | None:

    identifier = identifier.strip()

    if "@" in identifier:
        return get_user_by_email(
            db=db,
            email=identifier,
        )

    return get_user_by_mobile(
        db=db,
        mobile=identifier,
    )


# ============================================================
# CREATE USER
# ============================================================

def create_user(
    db: Session,
    full_name: str,
    email: str,
    mobile: str,
    password: str,
) -> User:
    normalized_mobile = normalize_mobile(mobile)
    if len(normalized_mobile) < 10:
        normalized_mobile = mobile.strip()

    user = User(
        full_name=full_name.strip(),
        email=email.lower(),
        mobile=normalized_mobile,
        password_hash=hash_password(password),
        is_verified=False,
        is_active=True,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


# ============================================================
# AUTHENTICATION
# ============================================================

def authenticate_user(
    db: Session,
    identifier: str,
    password: str,
) -> User | None:

    user = get_user_by_identifier(
        db=db,
        identifier=identifier,
    )

    if user is None:
        return None

    if not user.is_active:
        return None

    if not verify_password(
        plain_password=password,
        hashed_password=user.password_hash,
    ):
        return None

    return user


# ============================================================
# PASSWORD RESET
# ============================================================

def update_password(
    db: Session,
    user: User,
    new_password: str,
) -> User:

    user.password_hash = hash_password(new_password)

    db.commit()
    db.refresh(user)

    return user
