import 'dart:async';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/foundation.dart';

class PhoneAuthService {
  static final FirebaseAuth _auth = FirebaseAuth.instance;

  /// Formats an Indian (or E.164) mobile number into +91XXXXXXXXXX format.
  static String formatPhoneNumber(String phone) {
    final trimmed = phone.trim();
    final digitsOnly = trimmed.replaceAll(RegExp(r'[^0-9]'), '');

    if (trimmed.startsWith('+') && digitsOnly.length >= 10) {
      return '+$digitsOnly';
    }
    if (digitsOnly.length == 12 && digitsOnly.startsWith('91')) {
      return '+$digitsOnly';
    }
    if (digitsOnly.length == 11 && digitsOnly.startsWith('0')) {
      return '+91${digitsOnly.substring(1)}';
    }
    if (digitsOnly.length >= 10) {
      return '+91${digitsOnly.substring(digitsOnly.length - 10)}';
    }
    return '+91$digitsOnly';
  }

  static String _mapFirebaseError(FirebaseAuthException e) {
    final msgLower = (e.message ?? '').toLowerCase();
    switch (e.code) {
      case 'invalid-phone-number':
        return 'Please enter a valid 10-digit mobile number.';
      case 'too-many-requests':
        return 'Too many SMS attempts. Please wait a few minutes and try again.';
      case 'quota-exceeded':
        return 'Firebase SMS quota exceeded for this project. Please try again later.';
      case 'app-not-authorized':
      case 'missing-client-identifier':
        return 'App is not authorized for Firebase Phone Auth (${e.code}). Ensure SHA-1 & SHA-256 fingerprints are added in Firebase Console.';
      case 'captcha-check-failed':
      case 'web-context-cancelled':
        return 'Security verification (reCAPTCHA) was cancelled or failed. Please try again.';
      case 'network-request-failed':
        return 'Network error while contacting Firebase. Please check your internet connection.';
      case 'operation-not-allowed':
        if (msgLower.contains('region')) {
          return 'SMS delivery to India (+91) is not enabled in Firebase SMS Region Policy.';
        }
        return 'Phone sign-in is disabled or SMS region is blocked in Firebase Console.';
      default:
        if (msgLower.contains('billing_not_enabled') ||
            msgLower.contains('billing')) {
          return 'Firebase Phone Auth requires the Blaze billing plan to send SMS codes.';
        }
        return e.message != null && e.message!.isNotEmpty
            ? '${e.message} (${e.code})'
            : 'Failed to send SMS code (${e.code}).';
    }
  }

  /// Sends a real cellular SMS OTP via Firebase Phone Auth.
  static Future<void> sendOtp({
    required String phoneNumber,
    required void Function(String verificationId, int? resendToken) onCodeSent,
    required void Function(String smsCode) onAutoRetrieval,
    required void Function(String errorMessage) onError,
    int? resendToken,
  }) async {
    final formattedNumber = formatPhoneNumber(phoneNumber);
    debugPrint('Dispatching Firebase cellular SMS to $formattedNumber');

    try {
      await _auth.verifyPhoneNumber(
        phoneNumber: formattedNumber,
        timeout: const Duration(seconds: 60),
        forceResendingToken: resendToken,
        verificationCompleted: (PhoneAuthCredential credential) async {
          debugPrint('Automatic SMS verification triggered by Android');
          try {
            await _auth.signInWithCredential(credential);
            final smsCode = credential.smsCode ?? '';
            onAutoRetrieval(smsCode);
          } catch (e) {
            debugPrint('Error signing in with auto credential: $e');
          }
        },
        verificationFailed: (FirebaseAuthException e) {
          debugPrint(
            'Firebase phone verification failed: ${e.code} - ${e.message}',
          );
          onError(_mapFirebaseError(e));
        },
        codeSent: (String verificationId, int? newResendToken) {
          debugPrint(
            'Firebase SMS code dispatched successfully. Verification ID: $verificationId',
          );
          onCodeSent(verificationId, newResendToken);
        },
        codeAutoRetrievalTimeout: (String verificationId) {
          debugPrint('Firebase SMS auto-retrieval timeout');
        },
      );
    } catch (e) {
      debugPrint('Unexpected error in verifyPhoneNumber: $e');
      onError('Unable to initiate SMS delivery. Please try again.');
    }
  }

  /// Verifies the entered SMS OTP against Firebase and returns the Firebase ID token.
  static Future<String?> verifyOtp({
    required String verificationId,
    required String smsCode,
  }) async {
    try {
      final credential = PhoneAuthProvider.credential(
        verificationId: verificationId,
        smsCode: smsCode,
      );
      final userCredential = await _auth.signInWithCredential(credential);
      final user = userCredential.user;
      if (user == null) {
        throw 'Verification failed. Please try again.';
      }
      return await user.getIdToken(true);
    } on FirebaseAuthException catch (e) {
      debugPrint('Error verifying Firebase OTP: ${e.code} - ${e.message}');
      if (e.code == 'invalid-verification-code') {
        throw 'Incorrect 6-digit OTP code. Please check your SMS and try again.';
      } else if (e.code == 'session-expired') {
        throw 'OTP session expired. Please tap Resend OTP to receive a new code.';
      }
      throw e.message ?? 'Invalid verification code.';
    } catch (e) {
      if (e is String) rethrow;
      debugPrint('Unexpected error in verifyOtp: $e');
      throw 'Verification failed. Please check the code and try again.';
    }
  }

  /// Returns the current Firebase user's ID token if already signed in (e.g. auto-retrieval).
  static Future<String?> getCurrentIdToken() async {
    return await _auth.currentUser?.getIdToken(true);
  }
}
