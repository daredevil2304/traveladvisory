from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db

from schemas.auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    RegisterResponse,
    ResetPasswordRequest,
    ResetPasswordResponse,
    ResendVerificationOTPRequest,
    ResendVerificationOTPResponse,
    SendLoginOTPRequest,
    SendLoginOTPResponse,
    LoginWithOTPRequest,
    VerifyPhoneSessionRequest,
    VerifyOTPRequest,
    VerifyOTPResponse,
)

from services.auth_service import (
    authenticate_user,
    create_user,
    get_user_by_email,
    get_user_by_identifier,
    get_user_by_mobile,
    normalize_mobile,
    update_password,
)

from services.firebase_auth_service import verify_firebase_id_token

from services.otp_service import (
    LOGIN_PURPOSE,
    PASSWORD_RESET_PURPOSE,
    REGISTRATION_PURPOSE,
    create_otp,
    verify_otp,
)

from services.sms_service import sms_service


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


def _validate_firebase_phone_claim(firebase_id_token: str, expected_mobile: str) -> None:
    """Validates a Firebase ID token and ensures its phone_number matches expected_mobile."""
    try:
        claims = verify_firebase_id_token(firebase_id_token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Firebase phone verification could not be validated: {exc}",
        ) from exc

    token_phone = claims.get("phone_number")
    if not token_phone:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase token does not contain a verified phone number.",
        )

    if normalize_mobile(str(token_phone)) != normalize_mobile(expected_mobile):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verified phone number does not match the account mobile number.",
        )


# ============================================================
# REGISTER
# ============================================================

@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db),
):
    existing_email = get_user_by_email(
        db=db,
        email=request.email,
    )

    if existing_email is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    existing_mobile = get_user_by_mobile(
        db=db,
        mobile=request.mobile,
    )

    if existing_mobile is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this mobile number already exists.",
        )

    user = create_user(
        db=db,
        full_name=request.full_name,
        email=request.email,
        mobile=request.mobile,
        password=request.password,
    )

    otp = create_otp(
        db=db,
        user=user,
        purpose=REGISTRATION_PURPOSE,
    )

    # Best-effort server SMS; primary OTP delivery is via Firebase Phone Auth on mobile client
    sms_service.send_otp(
        mobile=user.mobile,
        otp=otp,
    )

    return RegisterResponse(
        message=(
            "Account created successfully. "
            "OTP verification is required."
        ),
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_verified=user.is_verified,
        development_otp=None,
    )


# ============================================================
# VERIFY REGISTRATION OTP
# ============================================================

@router.post(
    "/verify-otp",
    response_model=VerifyOTPResponse,
)
def verify_registration_otp(
    request: VerifyOTPRequest,
    db: Session = Depends(get_db),
):
    user = get_user_by_identifier(
        db=db,
        identifier=request.identifier,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User account not found.",
        )

    if user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is already verified.",
        )

    verified, message = verify_otp(
        db=db,
        user=user,
        otp=request.otp,
        purpose=REGISTRATION_PURPOSE,
    )

    if not verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        )

    user.is_verified = True
    db.commit()
    db.refresh(user)

    return VerifyOTPResponse(
        message="Account verified successfully.",
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_verified=user.is_verified,
    )


# ============================================================
# RESEND VERIFICATION OTP
# ============================================================

@router.post(
    "/resend-verification-otp",
    response_model=ResendVerificationOTPResponse,
)
def resend_verification_otp(
    request: ResendVerificationOTPRequest,
    db: Session = Depends(get_db),
):
    user = get_user_by_identifier(
        db=db,
        identifier=request.identifier,
    )

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User account not found.",
        )

    if user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is already verified.",
        )

    otp = create_otp(
        db=db,
        user=user,
        purpose=REGISTRATION_PURPOSE,
    )

    sms_service.send_otp(
        mobile=user.mobile,
        otp=otp,
    )

    return ResendVerificationOTPResponse(
        message="Ready to verify your mobile number via SMS.",
        mobile=user.mobile,
        development_otp=None,
    )


# ============================================================
# LOGIN
# ============================================================

@router.post(
    "/login",
    response_model=LoginResponse,
)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    user = authenticate_user(
        db=db,
        identifier=request.identifier,
        password=request.password,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/mobile or password.",
        )

    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not verified.",
        )

    return LoginResponse(
        message="Login successful.",
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_verified=user.is_verified,
    )


# ============================================================
# SEND LOGIN OTP
# ============================================================

@router.post(
    "/send-login-otp",
    response_model=SendLoginOTPResponse,
)
def send_login_otp(
    request: SendLoginOTPRequest,
    db: Session = Depends(get_db),
):
    user = get_user_by_mobile(
        db=db,
        mobile=request.mobile,
    )

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found with this mobile number.",
        )

    otp = create_otp(
        db=db,
        user=user,
        purpose=LOGIN_PURPOSE,
    )

    sms_service.send_otp(
        mobile=user.mobile,
        otp=otp,
    )

    return SendLoginOTPResponse(
        message="Ready to dispatch SMS verification code.",
        mobile=user.mobile,
        development_otp=None,
    )


# ============================================================
# LOGIN WITH OTP
# ============================================================

@router.post(
    "/login-with-otp",
    response_model=LoginResponse,
)
def login_with_otp(
    request: LoginWithOTPRequest,
    db: Session = Depends(get_db),
):
    user = get_user_by_mobile(
        db=db,
        mobile=request.mobile,
    )

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found with this mobile number.",
        )

    verified, message = verify_otp(
        db=db,
        user=user,
        otp=request.otp,
        purpose=LOGIN_PURPOSE,
    )

    if not verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message,
        )

    if not user.is_verified:
        user.is_verified = True
        db.commit()
        db.refresh(user)

    return LoginResponse(
        message="Login successful.",
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_verified=user.is_verified,
    )


# ============================================================
# VERIFY PHONE SESSION (FIREBASE PHONE AUTH)
# ============================================================

@router.post(
    "/verify-phone-session",
    response_model=LoginResponse,
)
def verify_phone_session(
    request: VerifyPhoneSessionRequest,
    db: Session = Depends(get_db),
):
    user = get_user_by_mobile(
        db=db,
        mobile=request.mobile,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No account found with this mobile number.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account is inactive.",
        )

    if request.firebase_id_token:
        _validate_firebase_phone_claim(request.firebase_id_token, user.mobile)

    if not user.is_verified:
        user.is_verified = True
        db.commit()
        db.refresh(user)

    return LoginResponse(
        message="Verification successful.",
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_verified=user.is_verified,
    )


# ============================================================
# FORGOT PASSWORD
# ============================================================

@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
)
def forgot_password(
    request: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    user = get_user_by_identifier(
        db=db,
        identifier=request.identifier,
    )

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active account found with that email or mobile number.",
        )

    otp = create_otp(
        db=db,
        user=user,
        purpose=PASSWORD_RESET_PURPOSE,
    )

    sms_service.send_otp(
        mobile=user.mobile,
        otp=otp,
    )

    return ForgotPasswordResponse(
        message="Account located. Proceed with SMS OTP verification.",
        mobile=user.mobile,
        development_otp=None,
    )


# ============================================================
# RESET PASSWORD
# ============================================================

@router.post(
    "/reset-password",
    response_model=ResetPasswordResponse,
)
def reset_password(
    request: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    user = get_user_by_identifier(
        db=db,
        identifier=request.identifier,
    )

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid password reset request.",
        )

    if request.firebase_verified:
        if not request.firebase_id_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Firebase verification token is required.",
            )
        _validate_firebase_phone_claim(request.firebase_id_token, user.mobile)
    else:
        if not request.otp:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification OTP is required.",
            )
        verified, message = verify_otp(
            db=db,
            user=user,
            otp=request.otp,
            purpose=PASSWORD_RESET_PURPOSE,
        )
        if not verified:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=message,
            )

    if not user.is_verified:
        user.is_verified = True

    update_password(
        db=db,
        user=user,
        new_password=request.new_password,
    )

    return ResetPasswordResponse(
        message="Password reset successfully.",
    )
