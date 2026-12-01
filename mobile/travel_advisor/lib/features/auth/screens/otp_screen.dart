import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../app/routes.dart';
import '../../../app/theme.dart';
import '../../../../core/services/api_service.dart';
import '../../../../core/services/phone_auth_service.dart';

class OtpScreen extends StatefulWidget {
  const OtpScreen({super.key});

  @override
  State<OtpScreen> createState() => _OtpScreenState();
}

class _OtpScreenState extends State<OtpScreen> {
  static const int _otpLength = 6;

  final _formKey = GlobalKey<FormState>();

  final List<TextEditingController> _controllers = List.generate(
    _otpLength,
    (_) => TextEditingController(),
  );

  final List<FocusNode> _focusNodes = List.generate(
    _otpLength,
    (_) => FocusNode(),
  );

  Timer? _timer;

  int _secondsRemaining = 30;
  bool _isVerifying = false;
  bool _isSendingOtp = false;
  bool _isAutoVerified = false;

  String? _identifier;
  String? _mobile;
  bool _isLogin = false;
  bool _isPasswordReset = false;
  String? _verificationId;
  int? _resendToken;
  String? _firebaseError;
  bool _hasInitiatedFirebase = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final args = ModalRoute.of(context)?.settings.arguments;
    if (args is Map<String, dynamic>) {
      _identifier = args['identifier']?.toString() ?? args['email']?.toString();
      _mobile = args['mobile']?.toString();
      _isLogin = args['isLogin'] == true;
      _isPasswordReset = args['isPasswordReset'] == true;

      if (!_hasInitiatedFirebase) {
        _hasInitiatedFirebase = true;
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted) {
            _sendFirebaseOtp();
          }
        });
      }
    }
  }

  void _sendFirebaseOtp({bool isResend = false}) {
    final rawPhone = (_mobile != null && _mobile!.trim().isNotEmpty)
        ? _mobile!
        : (_identifier ?? '');
    if (rawPhone.trim().isEmpty) {
      setState(() {
        _isSendingOtp = false;
        _firebaseError = 'No valid mobile number was provided for SMS OTP.';
      });
      return;
    }

    final formattedPhone = PhoneAuthService.formatPhoneNumber(rawPhone);

    setState(() {
      _isSendingOtp = true;
      _firebaseError = null;
    });

    PhoneAuthService.sendOtp(
      phoneNumber: rawPhone,
      resendToken: isResend ? _resendToken : null,
      onCodeSent: (verificationId, newResendToken) {
        if (!mounted) return;
        setState(() {
          _verificationId = verificationId;
          _resendToken = newResendToken;
          _isSendingOtp = false;
          _firebaseError = null;
        });
        _startTimer();
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              'SMS verification code sent to $formattedPhone.',
            ),
            backgroundColor: AppTheme.forestGreen,
          ),
        );
      },
      onAutoRetrieval: (smsCode) async {
        if (!mounted) return;
        if (smsCode.isNotEmpty && smsCode.length == _otpLength) {
          for (int i = 0; i < _otpLength; i++) {
            _controllers[i].text = smsCode[i];
          }
        }
        _isAutoVerified = true;
        await _completeVerificationWithFirebaseToken();
      },
      onError: (errorMessage) {
        if (!mounted) return;
        setState(() {
          _isSendingOtp = false;
          _firebaseError = errorMessage;
        });
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(errorMessage),
            backgroundColor: AppTheme.danger,
          ),
        );
      },
    );
  }

  @override
  void initState() {
    super.initState();
    _startTimer();
  }

  @override
  void dispose() {
    _timer?.cancel();

    for (final controller in _controllers) {
      controller.dispose();
    }

    for (final node in _focusNodes) {
      node.dispose();
    }

    super.dispose();
  }

  void _startTimer() {
    _timer?.cancel();

    setState(() {
      _secondsRemaining = 30;
    });

    _timer = Timer.periodic(
      const Duration(seconds: 1),
      (timer) {
        if (_secondsRemaining <= 1) {
          timer.cancel();

          if (mounted) {
            setState(() {
              _secondsRemaining = 0;
            });
          }
        } else {
          if (mounted) {
            setState(() {
              _secondsRemaining--;
            });
          }
        }
      },
    );
  }

  void _handleOtpChange(
    int index,
    String value,
  ) {
    if (value.length == 1) {
      if (index < _otpLength - 1) {
        _focusNodes[index + 1].requestFocus();
      } else {
        _focusNodes[index].unfocus();
      }

      setState(() {});
      return;
    }

    if (value.length > 1) {
      final digits = value.replaceAll(
        RegExp(r'[^0-9]'),
        '',
      );

      for (int i = 0; i < digits.length; i++) {
        final targetIndex = index + i;

        if (targetIndex >= _otpLength) {
          break;
        }

        _controllers[targetIndex].text = digits[i];
      }

      final nextIndex = (index + digits.length).clamp(
        0,
        _otpLength - 1,
      );

      if (_isOtpComplete()) {
        _focusNodes[_otpLength - 1].unfocus();
      } else {
        _focusNodes[nextIndex].requestFocus();
      }

      setState(() {});
    }
  }

  KeyEventResult _handleKeyEvent(
    int index,
    KeyEvent event,
  ) {
    if (event is KeyDownEvent &&
        event.logicalKey == LogicalKeyboardKey.backspace) {
      if (_controllers[index].text.isEmpty && index > 0) {
        _controllers[index - 1].clear();
        _focusNodes[index - 1].requestFocus();

        setState(() {});

        return KeyEventResult.handled;
      }
    }

    return KeyEventResult.ignored;
  }

  bool _isOtpComplete() {
    return _controllers.every(
      (controller) => controller.text.length == 1,
    );
  }

  String _getOtp() {
    return _controllers.map((controller) => controller.text).join();
  }

  Future<void> _resendOtp({bool ignoreTimer = false}) async {
    if ((!ignoreTimer && _secondsRemaining != 0) || _isSendingOtp) {
      return;
    }

    for (final controller in _controllers) {
      controller.clear();
    }

    _focusNodes.first.requestFocus();
    _startTimer();
    _sendFirebaseOtp(isResend: true);
  }

  Future<void> _completeVerificationWithFirebaseToken([String? token]) async {
    setState(() {
      _isVerifying = true;
    });

    try {
      final idToken = token ?? await PhoneAuthService.getCurrentIdToken();
      if (_isPasswordReset) {
        if (!mounted) return;
        setState(() {
          _isVerifying = false;
        });
        Navigator.pushReplacementNamed(
          context,
          AppRoutes.resetPassword,
          arguments: {
            'identifier': _identifier ?? _mobile,
            'firebaseVerified': true,
            'firebaseIdToken': idToken,
          },
        );
        return;
      }

      final phone = (_mobile != null && _mobile!.trim().isNotEmpty)
          ? _mobile!
          : (_identifier ?? '');
      await ApiService.verifyPhoneSession(
        mobile: phone,
        isLogin: _isLogin,
        firebaseIdToken: idToken,
      );

      if (!mounted) return;

      setState(() {
        _isVerifying = false;
      });

      await _showSuccessSheet();
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _isVerifying = false;
      });
      final msg = e is ApiException ? e.message : e.toString();
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(msg),
          backgroundColor: AppTheme.danger,
        ),
      );
    }
  }

  Future<void> _verifyOtp() async {
    FocusScope.of(context).unfocus();

    if (_isAutoVerified) {
      await _completeVerificationWithFirebaseToken();
      return;
    }

    if (!_isOtpComplete()) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Please enter all 6 digits of the OTP.',
          ),
        ),
      );
      return;
    }

    if (_verificationId == null || _verificationId!.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            _firebaseError ??
                'SMS session has not started yet. Tap Retry SMS above.',
          ),
          backgroundColor: AppTheme.danger,
        ),
      );
      return;
    }

    final otp = _getOtp();

    setState(() {
      _isVerifying = true;
    });

    try {
      final idToken = await PhoneAuthService.verifyOtp(
        verificationId: _verificationId!,
        smsCode: otp,
      );
      await _completeVerificationWithFirebaseToken(idToken);
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _isVerifying = false;
      });
      final msg = e is ApiException ? e.message : e.toString();
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(msg),
          backgroundColor: AppTheme.danger,
        ),
      );
    }
  }

  Future<void> _showSuccessSheet() async {
    await showModalBottomSheet<void>(
      context: context,
      isDismissible: false,
      enableDrag: false,
      backgroundColor: Colors.transparent,
      builder: (context) {
        return Container(
          padding: const EdgeInsets.fromLTRB(
            24,
            28,
            24,
            28,
          ),
          decoration: const BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.vertical(
              top: Radius.circular(28),
            ),
          ),
          child: SafeArea(
            top: false,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: 68,
                  height: 68,
                  decoration: BoxDecoration(
                    color: AppTheme.primary.withValues(
                      alpha: 0.10,
                    ),
                    shape: BoxShape.circle,
                  ),
                  child: const Icon(
                    Icons.check_rounded,
                    color: AppTheme.primary,
                    size: 38,
                  ),
                ),
                const SizedBox(height: 18),
                Text(
                  _isLogin ? 'Login verified!' : 'Account verified!',
                  style: const TextStyle(
                    fontSize: 23,
                    fontWeight: FontWeight.w800,
                    color: AppTheme.textPrimary,
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  _isLogin
                      ? 'You have successfully signed in. Let’s plan your journey.'
                      : 'Your account has been successfully verified. Let’s personalise your travel experience.',
                  textAlign: TextAlign.center,
                  style: const TextStyle(
                    fontSize: 14,
                    height: 1.5,
                    color: AppTheme.textSecondary,
                  ),
                ),
                const SizedBox(height: 24),
                SizedBox(
                  width: double.infinity,
                  height: 54,
                  child: ElevatedButton(
                    onPressed: () {
                      Navigator.pop(context);
                      Navigator.pushNamedAndRemoveUntil(
                        context,
                        AppRoutes.dashboard,
                        (route) => false,
                      );
                    },
                    child: const Text(
                      'CONTINUE',
                      style: TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w700,
                        letterSpacing: 0.5,
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildSmsStatusBanner() {
    final targetPhone = (_mobile != null && _mobile!.trim().isNotEmpty)
        ? PhoneAuthService.formatPhoneNumber(_mobile!)
        : (_identifier ?? '');

    if (_isSendingOtp) {
      return Container(
        width: double.infinity,
        margin: const EdgeInsets.only(bottom: 20),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        decoration: BoxDecoration(
          color: AppTheme.primary.withValues(alpha: 0.08),
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: AppTheme.primary.withValues(alpha: 0.3)),
        ),
        child: Row(
          children: [
            const SizedBox(
              width: 18,
              height: 18,
              child: CircularProgressIndicator(strokeWidth: 2),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                'Requesting cellular SMS code for $targetPhone...',
                style: const TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: AppTheme.textPrimary,
                ),
              ),
            ),
          ],
        ),
      );
    }

    if (_firebaseError != null) {
      return Container(
        width: double.infinity,
        margin: const EdgeInsets.only(bottom: 20),
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: AppTheme.danger.withValues(alpha: 0.08),
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: AppTheme.danger.withValues(alpha: 0.4)),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Icon(
                  Icons.error_outline_rounded,
                  color: AppTheme.danger,
                  size: 20,
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    _firebaseError!,
                    style: const TextStyle(
                      fontSize: 13,
                      height: 1.4,
                      color: AppTheme.danger,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Align(
              alignment: Alignment.centerRight,
              child: TextButton.icon(
                onPressed: () => _resendOtp(ignoreTimer: true),
                icon: const Icon(Icons.refresh_rounded, size: 18),
                label: const Text('RETRY SMS'),
              ),
            ),
          ],
        ),
      );
    }

    if (_verificationId != null && _verificationId!.isNotEmpty) {
      return Container(
        width: double.infinity,
        margin: const EdgeInsets.only(bottom: 20),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        decoration: BoxDecoration(
          color: AppTheme.mint,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(
            color: AppTheme.forestGreen.withValues(alpha: 0.35),
          ),
        ),
        child: Row(
          children: [
            const Icon(
              Icons.mark_chat_read_outlined,
              color: AppTheme.forestGreen,
              size: 20,
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                'SMS code dispatched to $targetPhone',
                style: const TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: AppTheme.forestGreen,
                ),
              ),
            ),
          ],
        ),
      );
    }

    return const SizedBox.shrink();
  }

  Widget _buildOtpBox(int index) {
    return SizedBox(
      width: 48,
      height: 58,
      child: Focus(
        onKeyEvent: (
          node,
          event,
        ) {
          return _handleKeyEvent(
            index,
            event,
          );
        },
        child: TextFormField(
          controller: _controllers[index],
          focusNode: _focusNodes[index],
          keyboardType: TextInputType.number,
          textInputAction: index == _otpLength - 1
              ? TextInputAction.done
              : TextInputAction.next,
          textAlign: TextAlign.center,
          maxLength: 1,
          inputFormatters: [
            FilteringTextInputFormatter.digitsOnly,
            LengthLimitingTextInputFormatter(1),
          ],
          style: const TextStyle(
            fontSize: 20,
            fontWeight: FontWeight.w700,
            color: AppTheme.textPrimary,
          ),
          decoration: InputDecoration(
            counterText: '',
            contentPadding: EdgeInsets.zero,
            filled: true,
            fillColor: Colors.white,
            border: OutlineInputBorder(
              borderRadius: BorderRadius.circular(16),
              borderSide: const BorderSide(
                color: AppTheme.border,
              ),
            ),
            enabledBorder: OutlineInputBorder(
              borderRadius: BorderRadius.circular(16),
              borderSide: const BorderSide(
                color: AppTheme.border,
              ),
            ),
            focusedBorder: OutlineInputBorder(
              borderRadius: BorderRadius.circular(16),
              borderSide: const BorderSide(
                color: AppTheme.primary,
                width: 2,
              ),
            ),
          ),
          autofillHints: const [
            AutofillHints.oneTimeCode,
          ],
          onChanged: (value) {
            _handleOtpChange(
              index,
              value,
            );
          },
          onFieldSubmitted: (_) {
            if (index == _otpLength - 1) {
              _verifyOtp();
            }
          },
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final displayPhone = (_mobile != null && _mobile!.trim().isNotEmpty)
        ? PhoneAuthService.formatPhoneNumber(_mobile!)
        : 'your registered mobile number';

    String title = 'Verify your account';
    String subtitle =
        'Enter the 6-digit verification code sent via SMS to $displayPhone.';
    if (_isPasswordReset) {
      title = 'Verify mobile to reset password';
      subtitle =
          'Enter the 6-digit verification code sent via SMS to $displayPhone.';
    } else if (_isLogin) {
      title = 'Sign in with OTP';
      subtitle =
          'Enter the 6-digit verification code sent via SMS to $displayPhone.';
    }

    return Scaffold(
      backgroundColor: AppTheme.lightMint,
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(
            24,
            12,
            24,
            32,
          ),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                IconButton(
                  onPressed: () {
                    Navigator.pop(context);
                  },
                  icon: const Icon(
                    Icons.arrow_back_ios_new_rounded,
                  ),
                  padding: EdgeInsets.zero,
                  alignment: Alignment.centerLeft,
                ),

                const SizedBox(height: 24),

                Center(
                  child: Container(
                    width: 76,
                    height: 76,
                    decoration: BoxDecoration(
                      color: AppTheme.primary.withValues(
                        alpha: 0.10,
                      ),
                      shape: BoxShape.circle,
                    ),
                    child: const Icon(
                      Icons.lock_outline_rounded,
                      color: AppTheme.primary,
                      size: 36,
                    ),
                  ),
                ),

                const SizedBox(height: 26),

                Center(
                  child: Text(
                    title,
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      fontSize: 28,
                      fontWeight: FontWeight.w800,
                      color: AppTheme.textPrimary,
                    ),
                  ),
                ),

                const SizedBox(height: 10),

                Center(
                  child: Text(
                    subtitle,
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      fontSize: 14,
                      height: 1.5,
                      color: AppTheme.textSecondary,
                    ),
                  ),
                ),

                const SizedBox(height: 24),

                _buildSmsStatusBanner(),

                const Text(
                  'Verification code',
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    color: AppTheme.textPrimary,
                  ),
                ),

                const SizedBox(height: 12),

                AutofillGroup(
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: List.generate(
                      _otpLength,
                      (index) {
                        return _buildOtpBox(index);
                      },
                    ),
                  ),
                ),

                const SizedBox(height: 18),

                Center(
                  child: TextButton(
                    onPressed: (_secondsRemaining == 0 && !_isSendingOtp)
                        ? () => _resendOtp()
                        : null,
                    child: Text(
                      _isSendingOtp
                          ? 'Sending SMS...'
                          : (_secondsRemaining == 0
                              ? 'RESEND OTP'
                              : 'Resend OTP in ${_secondsRemaining}s'),
                    ),
                  ),
                ),

                const SizedBox(height: 20),

                SizedBox(
                  width: double.infinity,
                  height: 56,
                  child: ElevatedButton(
                    onPressed: _isVerifying ? null : _verifyOtp,
                    child: _isVerifying
                        ? const SizedBox(
                            width: 22,
                            height: 22,
                            child: CircularProgressIndicator(
                              strokeWidth: 2.5,
                              color: Colors.white,
                            ),
                          )
                        : Text(
                            _isPasswordReset
                                ? 'VERIFY & RESET PASSWORD'
                                : 'VERIFY & CONTINUE',
                            style: const TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.w700,
                              letterSpacing: 0.4,
                            ),
                          ),
                  ),
                ),

                const SizedBox(height: 24),

                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(
                      color: AppTheme.border,
                    ),
                  ),
                  child: const Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(
                        Icons.security_rounded,
                        size: 22,
                        color: AppTheme.primary,
                      ),
                      SizedBox(width: 12),
                      Expanded(
                        child: Text(
                          'Your verification code is sent via Firebase SMS and is used only to verify your identity.',
                          style: TextStyle(
                            fontSize: 13,
                            height: 1.45,
                            color: AppTheme.textSecondary,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
