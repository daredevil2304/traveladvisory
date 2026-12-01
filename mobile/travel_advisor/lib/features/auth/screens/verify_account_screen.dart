import 'package:flutter/material.dart';

import '../../../app/routes.dart';
import '../../../core/services/api_service.dart';

class VerifyAccountScreen extends StatefulWidget {
  const VerifyAccountScreen({
    super.key,
    this.identifier,
  });

  final String? identifier;

  @override
  State<VerifyAccountScreen> createState() =>
      _VerifyAccountScreenState();
}

class _VerifyAccountScreenState
    extends State<VerifyAccountScreen> {
  final _formKey = GlobalKey<FormState>();

  late final TextEditingController _identifierController;

  bool _isSendingOtp = false;

  @override
  void initState() {
    super.initState();
    _identifierController = TextEditingController();
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();

    if (_identifierController.text.isNotEmpty) {
      return;
    }

    final arguments = ModalRoute.of(context)?.settings.arguments;

    if (arguments is Map<String, dynamic>) {
      final identifier = arguments['identifier']?.toString();
      if (identifier != null && identifier.isNotEmpty) {
        _identifierController.text = identifier;
      }
    }
  }

  @override
  void dispose() {
    _identifierController.dispose();
    super.dispose();
  }

  // ============================================================
  // SEND VERIFICATION SMS OTP VIA FIREBASE
  // ============================================================

  Future<void> _sendOtp() async {
    if (!_formKey.currentState!.validate()) {
      return;
    }

    FocusScope.of(context).unfocus();

    setState(() {
      _isSendingOtp = true;
    });

    final identifier = _identifierController.text.trim();

    try {
      final response = await ApiService.resendVerificationOtp(
        identifier: identifier,
      );

      if (!mounted) {
        return;
      }

      String? mobile = response['mobile']?.toString();
      if ((mobile == null || mobile.trim().isEmpty) &&
          !identifier.contains('@')) {
        mobile = identifier;
      }

      if (mobile == null || mobile.trim().isEmpty) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text(
              'No mobile number found for this account.',
            ),
          ),
        );
        return;
      }

      Navigator.pushNamed(
        context,
        AppRoutes.otp,
        arguments: {
          'identifier': identifier,
          'mobile': mobile.trim(),
          'isLogin': false,
        },
      );
    } on ApiException catch (e) {
      if (!mounted) {
        return;
      }

      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(e.message),
        ),
      );
    } catch (_) {
      if (!mounted) {
        return;
      }

      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Unable to send OTP. Please try again.',
          ),
        ),
      );
    } finally {
      if (mounted) {
        setState(() {
          _isSendingOtp = false;
        });
      }
    }
  }

  // ============================================================
  // BUILD
  // ============================================================

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text(
          'Verify Account',
        ),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const SizedBox(height: 24),

                Icon(
                  Icons.verified_user_outlined,
                  size: 72,
                  color: theme.colorScheme.primary,
                ),

                const SizedBox(height: 24),

                Text(
                  'Verify your account',
                  textAlign: TextAlign.center,
                  style: theme.textTheme.headlineSmall?.copyWith(
                    fontWeight: FontWeight.bold,
                  ),
                ),

                const SizedBox(height: 12),

                Text(
                  'Your account has not been verified yet. '
                  'Enter your registered email or mobile number '
                  'to receive a verification SMS code on your phone.',
                  textAlign: TextAlign.center,
                  style: theme.textTheme.bodyMedium,
                ),

                const SizedBox(height: 32),

                TextFormField(
                  controller: _identifierController,
                  keyboardType: TextInputType.emailAddress,
                  enabled: !_isSendingOtp,
                  decoration: const InputDecoration(
                    labelText: 'Email or Mobile Number',
                    hintText: 'Enter your registered email or mobile',
                    prefixIcon: Icon(
                      Icons.person_outline,
                    ),
                    border: OutlineInputBorder(),
                  ),
                  validator: (value) {
                    if (value == null || value.trim().isEmpty) {
                      return 'Please enter your email or mobile number.';
                    }

                    return null;
                  },
                ),

                const SizedBox(height: 16),

                SizedBox(
                  height: 52,
                  child: ElevatedButton(
                    onPressed: _isSendingOtp ? null : _sendOtp,
                    child: _isSendingOtp
                        ? const SizedBox(
                            width: 22,
                            height: 22,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                            ),
                          )
                        : const Text('SEND SMS OTP'),
                  ),
                ),

                const SizedBox(height: 24),

                TextButton(
                  onPressed: _isSendingOtp
                      ? null
                      : () {
                          Navigator.pushNamedAndRemoveUntil(
                            context,
                            AppRoutes.login,
                            (route) => false,
                          );
                        },
                  child: const Text(
                    'BACK TO LOGIN',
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
