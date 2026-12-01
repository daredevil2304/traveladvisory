import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

class ApiException implements Exception {
  final String message;
  final int? statusCode;

  ApiException(
    this.message, {
    this.statusCode,
  });

  @override
  String toString() => message;
}

class ApiService {
  static const FlutterSecureStorage _secureStorage =
      FlutterSecureStorage();

  static const String _userIdKey = 'user_id';

  static const String baseUrl =
      'https://traveladvisory-b15b.onrender.com';

  static const Duration requestTimeout =
      Duration(seconds: 60);

  // ============================================================
  // REGISTER
  // ============================================================

  static Future<Map<String, dynamic>> register({
    required String fullName,
    required String email,
    required String mobile,
    required String password,
  }) async {
    final uri =
        Uri.parse('$baseUrl/auth/register');

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'full_name': fullName.trim(),
              'email': email.trim(),
              'mobile': mobile.trim(),
              'password': password,
            }),
          )
          .timeout(requestTimeout);

      return _handleResponse(response);
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to connect to the server. Please make sure the backend is running.',
      );
    }
  }

  // ============================================================
  // VERIFY OTP
  // ============================================================

  static Future<Map<String, dynamic>> verifyOtp({
    required String identifier,
    required String otp,
  }) async {
    final uri =
        Uri.parse('$baseUrl/auth/verify-otp');

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'identifier': identifier.trim(),
              'otp': otp.trim(),
            }),
          )
          .timeout(requestTimeout);

      return _handleResponse(response);
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to connect to the server. Please make sure the backend is running.',
      );
    }
  }

  // ============================================================
  // RESEND VERIFICATION OTP
  // ============================================================

  static Future<Map<String, dynamic>>
      resendVerificationOtp({
    required String identifier,
  }) async {
    final uri =
        Uri.parse(
      '$baseUrl/auth/resend-verification-otp',
    );

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'identifier': identifier.trim(),
            }),
          )
          .timeout(requestTimeout);

      return _handleResponse(response);
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to connect to the server. Please make sure the backend is running.',
      );
    }
  }

  // ============================================================
  // LOGIN
  // ============================================================

  static Future<Map<String, dynamic>> login({
    required String identifier,
    required String password,
  }) async {
    final uri =
        Uri.parse('$baseUrl/auth/login');

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'identifier': identifier.trim(),
              'password': password,
            }),
          )
          .timeout(requestTimeout);

      final data =
          _handleResponse(response);

      final userId = data['user_id'];

      if (userId != null) {
        await _secureStorage.write(
          key: _userIdKey,
          value: userId.toString(),
        );
      }

      return data;
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to connect to the server. Please make sure the backend is running.',
      );
    }
  }

  // ============================================================
  // SEND LOGIN OTP
  // ============================================================

  static Future<Map<String, dynamic>> sendLoginOtp({
    required String mobile,
  }) async {
    final uri = Uri.parse('$baseUrl/auth/send-login-otp');

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'mobile': mobile.trim(),
            }),
          )
          .timeout(requestTimeout);

      return _handleResponse(response);
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to connect to the server. Please make sure the backend is running.',
      );
    }
  }

  // ============================================================
  // LOGIN WITH OTP
  // ============================================================

  static Future<Map<String, dynamic>> loginWithOtp({
    required String mobile,
    required String otp,
  }) async {
    final uri = Uri.parse('$baseUrl/auth/login-with-otp');

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'mobile': mobile.trim(),
              'otp': otp.trim(),
            }),
          )
          .timeout(requestTimeout);

      final data = _handleResponse(response);

      final userId = data['user_id'];

      if (userId != null) {
        await _secureStorage.write(
          key: _userIdKey,
          value: userId.toString(),
        );
      }

      return data;
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to connect to the server. Please make sure the backend is running.',
      );
    }
  }

  // ============================================================
  // VERIFY PHONE SESSION (FIREBASE PHONE AUTH)
  // ============================================================

  static Future<Map<String, dynamic>> verifyPhoneSession({
    required String mobile,
    bool isLogin = false,
    String? firebaseIdToken,
  }) async {
    final uri = Uri.parse('$baseUrl/auth/verify-phone-session');

    try {
      final body = <String, dynamic>{
        'mobile': mobile.trim(),
        'is_login': isLogin,
      };
      if (firebaseIdToken != null && firebaseIdToken.isNotEmpty) {
        body['firebase_id_token'] = firebaseIdToken;
      }

      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode(body),
          )
          .timeout(requestTimeout);

      final data = _handleResponse(response);

      final userId = data['user_id'];
      if (userId != null) {
        await _secureStorage.write(
          key: _userIdKey,
          value: userId.toString(),
        );
      }

      return data;
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to connect to the server. Please make sure the backend is running.',
      );
    }
  }

  // ============================================================
  // PERSISTENT LOGIN
  // ============================================================

  /// Returns the stored user ID if a previous login exists.
  static Future<int?> getStoredUserId() async {
    final value =
        await _secureStorage.read(
      key: _userIdKey,
    );

    if (value == null || value.trim().isEmpty) {
      return null;
    }

    return int.tryParse(value);
  }

  /// Returns true when a previous login has been stored.
  static Future<bool> hasStoredSession() async {
    final userId = await getStoredUserId();

    return userId != null;
  }

  /// Clears the locally stored login session.
  static Future<void> clearStoredSession() async {
    await _secureStorage.delete(
      key: _userIdKey,
    );
  }

  // ============================================================
  // FORGOT PASSWORD
  // ============================================================

  static Future<Map<String, dynamic>>
      forgotPassword({
    required String identifier,
  }) async {
    final uri =
        Uri.parse(
      '$baseUrl/auth/forgot-password',
    );

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'identifier': identifier.trim(),
            }),
          )
          .timeout(requestTimeout);

      return _handleResponse(response);
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to connect to the server. Please make sure the backend is running.',
      );
    }
  }

  // ============================================================
  // RESET PASSWORD
  // ============================================================

  static Future<Map<String, dynamic>>
      resetPassword({
    required String identifier,
    String? otp,
    required String newPassword,
    bool firebaseVerified = false,
    String? firebaseIdToken,
  }) async {
    final uri =
        Uri.parse(
      '$baseUrl/auth/reset-password',
    );

    try {
      final body = <String, dynamic>{
        'identifier': identifier.trim(),
        'new_password': newPassword,
        'firebase_verified': firebaseVerified,
      };
      if (otp != null && otp.trim().isNotEmpty) {
        body['otp'] = otp.trim();
      }
      if (firebaseIdToken != null && firebaseIdToken.isNotEmpty) {
        body['firebase_id_token'] = firebaseIdToken;
      }

      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode(body),
          )
          .timeout(requestTimeout);

      return _handleResponse(response);
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to connect to the server. Please make sure the backend is running.',
      );
    }
  }

  // ============================================================
  // TRIP REQUEST
  // ============================================================

  static Future<Map<String, dynamic>>
      createTripRequest({
    required String role,
    required String source,
    required double latitude,
    required double longitude,
    required String destination,
    String? travelDate,
    String? travelTime,
    Map<String, dynamic>? travelerReport,
  }) async {
    final uri =
        Uri.parse('$baseUrl/trip/request');

    final storedUserId = await getStoredUserId();
    final int resolvedUserId = storedUserId ?? 1;

    final Map<String, dynamic> requestBody = {
      'user_id': resolvedUserId,
      'role': role,
      'source': source.trim(),
      'latitude': latitude,
      'longitude': longitude,
      'destination': destination.trim(),
    };

    if (travelDate != null) {
      requestBody['travel_date'] = travelDate;
    }

    if (travelTime != null) {
      requestBody['travel_time'] = travelTime;
    }

    if (travelerReport != null) {
      requestBody['traveler_report'] = travelerReport;
    }

    try {
      var response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode(requestBody),
          )
          .timeout(requestTimeout);

      if (response.statusCode == 404 &&
          response.body.contains('User not found') &&
          resolvedUserId != 1) {
        requestBody['user_id'] = 1;
        response = await http
            .post(
              uri,
              headers: {
                'Content-Type': 'application/json',
                'Accept': 'application/json',
              },
              body: jsonEncode(requestBody),
            )
            .timeout(requestTimeout);
      }

      final data = _handleResponse(response);
      if (data['user_id'] != null) {
        final returnedUserId = data['user_id'] is int
            ? data['user_id'] as int
            : int.tryParse(data['user_id'].toString());
        if (returnedUserId != null) {
          await _secureStorage.write(
            key: _userIdKey,
            value: returnedUserId.toString(),
          );
        }
      }
      return data;
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to connect to the server. Please make sure the backend is running.',
      );
    }
  }

  // ============================================================
  // ANALYZE TRIP
  // ============================================================

  static Future<Map<String, dynamic>>
      analyzeTrip({
    required int tripId,
  }) async {
    final uri =
        Uri.parse(
      '$baseUrl/trip/$tripId/analyze',
    );

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Accept': 'application/json',
            },
          )
          .timeout(requestTimeout);

      final data =
          _handleResponse(response);

      // Cache for offline / tunnel resilience
      try {
        await setStoredItem('cached_trip_analysis_$tripId', jsonEncode(data));
        await setStoredItem('latest_trip_analysis', jsonEncode(data));
      } catch (_) {}

      return data;
    } catch (e) {
      // Check offline cache if network fails (e.g. driving through Bhor Ghat tunnels)
      try {
        final cached = await getStoredItem('cached_trip_analysis_$tripId') ??
            await getStoredItem('latest_trip_analysis');
        if (cached != null) {
          final decoded = jsonDecode(cached);
          if (decoded is Map<String, dynamic>) {
            decoded['is_offline_cached'] = true;
            return decoded;
          }
        }
      } catch (_) {}

      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to analyze the trip. Please make sure the backend is running.',
      );
    }
  }

  // ============================================================
  // CHATBOT MESSAGE
  // ============================================================

  static Future<Map<String, dynamic>>
      sendChatbotMessage({
    required int tripId,
    required String message,
  }) async {
    final uri = Uri.parse('$baseUrl/chatbot/message');

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'trip_id': tripId,
              'message': message.trim(),
            }),
          )
          .timeout(requestTimeout);

      return _handleResponse(response);
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }

      throw ApiException(
        'Unable to contact the chatbot service. Please try again.',
      );
    }
  }

  // ============================================================
  // SUBMIT OBSERVATION
  // ============================================================

  static Future<Map<String, dynamic>> submitObservation({
    required int tripId,
    String? routeRegion,
    double? latitude,
    double? longitude,
    String? rain,
    String? visibility,
    String? fog,
    String? unusualConditions,
    String? traffic,
    String? rawMessage,
  }) async {
    final uri = Uri.parse('$baseUrl/trip/$tripId/observation');
    final storedUserId = await getStoredUserId();
    final int resolvedUserId = storedUserId ?? 1;

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'user_id': resolvedUserId,
              'route_region': routeRegion,
              'latitude': latitude,
              'longitude': longitude,
              'rain': rain,
              'visibility': visibility,
              'fog': fog,
              'unusual_conditions': unusualConditions,
              'traffic': traffic,
              'raw_message': rawMessage ?? 'Live traveler observation',
            }),
          )
          .timeout(requestTimeout);

      return _handleResponse(response);
    } catch (e) {
      if (e is ApiException) {
        rethrow;
      }
      throw ApiException('Network error while saving live observation: $e');
    }
  }

  // ============================================================
  // RESPONSE HANDLER
  // ============================================================

  static Map<String, dynamic>
      _handleResponse(
    http.Response response,
  ) {
    dynamic decodedBody;

    try {
      decodedBody =
          jsonDecode(response.body);
    } catch (_) {
      decodedBody = null;
    }

    if (response.statusCode >= 200 &&
        response.statusCode < 300) {
      if (decodedBody
          is Map<String, dynamic>) {
        return decodedBody;
      }

      throw ApiException(
        'The server returned an unexpected response.',
      );
    }

    String message =
        'Something went wrong. Please try again.';

    if (decodedBody
        is Map<String, dynamic>) {
      final detail =
          decodedBody['detail'];

      if (detail is String) {
        message = detail;
      } else if (detail is List &&
          detail.isNotEmpty) {
        message = detail
            .map((item) {
          if (item
              is Map<String, dynamic>) {
            return item['msg']?.toString() ??
                'Invalid request.';
          }

          return item.toString();
        }).join('\n');
      } else if (detail
          is Map<String, dynamic>) {
        final detailMessage =
            detail['message'];

        if (detailMessage != null) {
          message =
              detailMessage.toString();
        }
      }
    }

    throw ApiException(
      message,
      statusCode:
          response.statusCode,
    );
  }
    // ============================================================
  // SAVED REPORTS
  // ============================================================

  static Future<Map<String, dynamic>> saveReport({
    required int userId,
    required int tripId,
    required String title,
    Map<String, dynamic>? analysisData,
  }) async {
    final Map<String, dynamic> payload = {
      'user_id': userId,
      'trip_id': tripId,
      'title': title,
    };
    if (analysisData != null) {
      payload['analysis_data'] = analysisData;
    }

    final response = await http.post(
      Uri.parse('$baseUrl/reports'),
      headers: {
        'Content-Type': 'application/json',
      },
      body: jsonEncode(payload),
    );

    final data = jsonDecode(response.body);

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return Map<String, dynamic>.from(data);
    }

    throw Exception(
      data['detail'] ?? 'Failed to save report.',
    );
  }

  static Future<List<Map<String, dynamic>>> getSavedReports({
    required int userId,
  }) async {
    final response = await http.get(
      Uri.parse('$baseUrl/reports?user_id=$userId'),
    );

    final data = jsonDecode(response.body);

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return List<Map<String, dynamic>>.from(
        (data as List).map(
          (item) => Map<String, dynamic>.from(item),
        ),
      );
    }

    throw Exception(
      data is Map
          ? data['detail'] ?? 'Failed to load saved reports.'
          : 'Failed to load saved reports.',
    );
  }

  static Future<Map<String, dynamic>> getSavedReport({
    required int userId,
    required int reportId,
  }) async {
    final response = await http.get(
      Uri.parse(
        '$baseUrl/reports/$reportId?user_id=$userId',
      ),
    );

    final data = jsonDecode(response.body);

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return Map<String, dynamic>.from(data);
    }

    throw Exception(
      data['detail'] ?? 'Failed to load report.',
    );
  }

  static Future<void> deleteSavedReport({
    required int userId,
    required int reportId,
  }) async {
    final response = await http.delete(
      Uri.parse(
        '$baseUrl/reports/$reportId?user_id=$userId',
      ),
    );

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return;
    }

    final data = jsonDecode(response.body);

    throw Exception(
      data['detail'] ?? 'Failed to delete report.',
    );
  }

  // ============================================================
  // LIVE COMMUNITY REPORTS / ROAD UPDATES
  // ============================================================

  static Future<Map<String, dynamic>> getLiveCommunityReports({
    int hours = 1,
  }) async {
    final uri = Uri.parse('$baseUrl/community/live-reports?hours=$hours');

    try {
      final response = await http
          .get(
            uri,
            headers: {
              'Accept': 'application/json',
            },
          )
          .timeout(requestTimeout);

      if (response.statusCode >= 200 && response.statusCode < 300) {
        final data = jsonDecode(response.body);
        return Map<String, dynamic>.from(data);
      }

      throw ApiException(
        'Failed to load live road updates (${response.statusCode})',
      );
    } catch (e) {
      if (e is ApiException) rethrow;
      throw ApiException(
        'Network error while connecting to live road updates.',
      );
    }
  }

  static Future<Map<String, dynamic>> submitCommunityReport({
    required String routeRegion,
    String? visibility,
    String? rain,
    String? roadCondition,
    String? traffic,
    String? rawMessage,
    double? latitude,
    double? longitude,
  }) async {
    final uri = Uri.parse('$baseUrl/community/report');
    final storedUserId = await getStoredUserId();
    final int resolvedUserId = storedUserId ?? 1;

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'user_id': resolvedUserId,
              'route_region': routeRegion,
              'visibility': visibility,
              'rain': rain,
              'road_condition': roadCondition,
              'traffic': traffic,
              'raw_message': rawMessage,
              'latitude': latitude,
              'longitude': longitude,
            }),
          )
          .timeout(requestTimeout);

      if (response.statusCode >= 200 && response.statusCode < 300) {
        final data = jsonDecode(response.body);
        return Map<String, dynamic>.from(data);
      }

      throw ApiException(
        'Failed to submit road report (${response.statusCode})',
      );
    } catch (e) {
      if (e is ApiException) rethrow;
      throw ApiException(
        'Network error while posting road report.',
      );
    }
  }

  // ============================================================
  // COMMUTE HABITS & SMART NOTIFICATIONS
  // ============================================================

  static Future<Map<String, dynamic>> getCommuteHabit({
    int? userId,
    String scheduleType = 'outbound',
  }) async {
    final storedUserId = await getStoredUserId();
    final int resolvedUserId = userId ?? storedUserId ?? 1;
    final uri = Uri.parse(
      '$baseUrl/notifications/commute-habit?user_id=$resolvedUserId&schedule_type=$scheduleType',
    );

    try {
      final response = await http
          .get(
            uri,
            headers: {'Accept': 'application/json'},
          )
          .timeout(requestTimeout);

      if (response.statusCode >= 200 && response.statusCode < 300) {
        final data = jsonDecode(response.body);
        return Map<String, dynamic>.from(data);
      }

      throw ApiException(
        'Failed to fetch commute habit (${response.statusCode})',
      );
    } catch (e) {
      if (e is ApiException) rethrow;
      throw ApiException(
        'Network error while connecting to commute habit service.',
      );
    }
  }

  static Future<Map<String, dynamic>> saveCommuteHabit({
    int? userId,
    String scheduleType = 'outbound',
    required String source,
    required String destination,
    required String departureTime,
    required String alertTime,
    String? travelDays,
    bool isEnabled = true,
  }) async {
    final storedUserId = await getStoredUserId();
    final int resolvedUserId = userId ?? storedUserId ?? 1;
    final uri = Uri.parse('$baseUrl/notifications/commute-habit');

    try {
      final response = await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'user_id': resolvedUserId,
              'schedule_type': scheduleType,
              'source': source,
              'destination': destination,
              'departure_time': departureTime,
              'alert_time': alertTime,
              'travel_days': travelDays ?? 'Daily',
              'is_enabled': isEnabled,
            }),
          )
          .timeout(requestTimeout);

      if (response.statusCode >= 200 && response.statusCode < 300) {
        final data = jsonDecode(response.body);
        return Map<String, dynamic>.from(data);
      }

      throw ApiException(
        'Failed to save commute habit (${response.statusCode})',
      );
    } catch (e) {
      if (e is ApiException) rethrow;
      throw ApiException('Network error while saving commute habit.');
    }
  }

  static Future<Map<String, dynamic>> getCommuteAlert({
    int? userId,
    String source = 'Panvel',
    String destination = 'Pune',
  }) async {
    final storedUserId = await getStoredUserId();
    final int resolvedUserId = userId ?? storedUserId ?? 1;
    final uri = Uri.parse(
      '$baseUrl/notifications/commute-alert?user_id=$resolvedUserId&source=${Uri.encodeComponent(source)}&destination=${Uri.encodeComponent(destination)}',
    );

    try {
      final response = await http
          .get(
            uri,
            headers: {'Accept': 'application/json'},
          )
          .timeout(requestTimeout);

      if (response.statusCode >= 200 && response.statusCode < 300) {
        final data = jsonDecode(response.body);
        return Map<String, dynamic>.from(data);
      }

      throw ApiException(
        'Failed to load commute alert (${response.statusCode})',
      );
    } catch (e) {
      if (e is ApiException) rethrow;
      throw ApiException(
        'Network error while connecting to commute alert service.',
      );
    }
  }

  static Future<void> logCommuteCheck({
    int? userId,
    required String source,
    required String destination,
    String? departureTime,
    String? checkTime,
  }) async {
    final storedUserId = await getStoredUserId();
    final int resolvedUserId = userId ?? storedUserId ?? 1;
    final uri = Uri.parse('$baseUrl/notifications/log-commute-check');

    try {
      await http
          .post(
            uri,
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
            },
            body: jsonEncode({
              'user_id': resolvedUserId,
              'source': source,
              'destination': destination,
              'departure_time': departureTime,
              'check_time': checkTime,
            }),
          )
          .timeout(const Duration(seconds: 10));
    } catch (_) {
      // Fire-and-forget background logging
    }
  }

  // ============================================================
  // SECURE STORAGE HELPERS FOR MULTI-SCHEDULE PERSISTENCE
  // ============================================================

  static Future<String?> getStoredItem(String key) async {
    try {
      return await _secureStorage.read(key: key);
    } catch (_) {
      return null;
    }
  }

  static Future<void> setStoredItem(String key, String value) async {
    try {
      await _secureStorage.write(key: key, value: value);
    } catch (_) {}
  }

  // ============================================================
  // LIVE CORRIDOR TELEMETRY (OPENWEATHER + GOOGLE MAPS TRAFFIC)
  // ============================================================

  static Future<Map<String, dynamic>?> getCorridorTelemetry({bool forceRefresh = false}) async {
    final urlStr = forceRefresh ? '$baseUrl/trip/corridor-telemetry?refresh=true' : '$baseUrl/trip/corridor-telemetry';
    final uri = Uri.parse(urlStr);
    try {
      final response = await http
          .get(
            uri,
            headers: {'Accept': 'application/json'},
          )
          .timeout(const Duration(seconds: 12));

      if (response.statusCode == 200) {
        final decoded = jsonDecode(response.body);
        if (decoded is Map<String, dynamic>) {
          return decoded;
        }
      }
      return null;
    } catch (_) {
      return null;
    }
  }
}