import 'dart:convert';
import 'package:http/http.dart' as http;

class KavachApi {
  KavachApi({this.baseUrl = 'http://10.0.2.2:8000'});

  // For web/desktop testing, change to http://localhost:8000
  final String baseUrl;
  String? token;

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        if (token != null) 'Authorization': 'Bearer $token',
      };

  Future<Map<String, dynamic>> login(String email, String password) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/auth/login'),
      headers: _headers,
      body: jsonEncode({'email': email, 'password': password}),
    );
    if (res.statusCode >= 400) {
      throw Exception('Login failed (${res.statusCode})');
    }
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    token = data['access_token'] as String?;
    return data;
  }

  Future<Map<String, dynamic>> register({
    required String name,
    required String email,
    required String password,
    String? upiHandle,
  }) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/auth/register'),
      headers: _headers,
      body: jsonEncode({
        'name': name,
        'email': email,
        'password': password,
        'role': 'user',
        if (upiHandle != null && upiHandle.isNotEmpty) 'upi_handle': upiHandle,
      }),
    );
    if (res.statusCode >= 400) {
      throw Exception('Register failed (${res.statusCode}): ${res.body}');
    }
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    token = data['access_token'] as String?;
    return data;
  }

  Future<Map<String, dynamic>> myWallet() async {
    final res = await http.get(Uri.parse('$baseUrl/api/wallets/me'), headers: _headers);
    if (res.statusCode >= 400) throw Exception('Failed to load wallet');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<List<dynamic>> myTransactions(String upiId) async {
    final res = await http.get(
      Uri.parse('$baseUrl/api/transactions?upi_id=${Uri.encodeComponent(upiId)}&limit=30'),
      headers: _headers,
    );
    if (res.statusCode >= 400) throw Exception('Failed to load transactions');
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    return (data['transactions'] as List<dynamic>?) ?? [];
  }

  Future<Map<String, dynamic>> lookupRecipient(String upiId) async {
    final res = await http.get(
      Uri.parse('$baseUrl/api/wallets/lookup/${Uri.encodeComponent(upiId)}'),
      headers: _headers,
    );
    if (res.statusCode >= 400) throw Exception('Recipient not found');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> precheckPayment(String receiverUpi, double amount) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/transactions/precheck'),
      headers: _headers,
      body: jsonEncode({'receiver_upi': receiverUpi, 'amount': amount}),
    );
    if (res.statusCode >= 400) {
      throw Exception('Pre-check failed: ${res.body}');
    }
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> sendPayment({
    required String receiverUpi,
    required double amount,
    required String note,
    bool confirmHighRisk = false,
  }) async {
    final key = 'FL-${DateTime.now().millisecondsSinceEpoch}';
    final res = await http.post(
      Uri.parse('$baseUrl/api/transactions/send'),
      headers: _headers,
      body: jsonEncode({
        'receiver_upi': receiverUpi,
        'amount': amount,
        'note': note,
        'idempotency_key': key,
        'confirm_high_risk': confirmHighRisk,
      }),
    );
    if (res.statusCode >= 400) {
      throw Exception('Payment failed: ${res.body}');
    }
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> reportRecipient(String targetUpi, String reason) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/transactions/report'),
      headers: _headers,
      body: jsonEncode({'target_upi': targetUpi, 'reason': reason}),
    );
    if (res.statusCode >= 400) throw Exception('Report failed');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> analyzeConversation({
    required String message,
    String channel = 'whatsapp',
    String? sender,
  }) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/conversation/analyze'),
      headers: _headers,
      body: jsonEncode({
        'message': message,
        'channel': channel,
        if (sender != null && sender.isNotEmpty) 'sender': sender,
      }),
    );
    if (res.statusCode >= 400) {
      throw Exception('Conversation analysis failed: ${res.body}');
    }
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<List<dynamic>> conversationExamples() async {
    final res = await http.get(Uri.parse('$baseUrl/api/conversation/examples'), headers: _headers);
    if (res.statusCode >= 400) throw Exception('Failed to load examples');
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    return (data['samples'] as List<dynamic>?) ?? [];
  }

  Future<Map<String, dynamic>> emergencyStatus() async {
    final res = await http.get(Uri.parse('$baseUrl/api/emergency/status'), headers: _headers);
    if (res.statusCode >= 400) throw Exception('Failed to load protection status');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> activateEmergency({
    String reason = 'Suspected fraud — temporary safety freeze',
    int durationMinutes = 30,
    String? conversationAnalysisId,
    String? voiceAnalysisId,
    String? targetUpi,
  }) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/emergency/activate'),
      headers: _headers,
      body: jsonEncode({
        'reason': reason,
        'duration_minutes': durationMinutes,
        'scope': 'user',
        if (conversationAnalysisId != null) 'conversation_analysis_id': conversationAnalysisId,
        if (voiceAnalysisId != null) 'voice_analysis_id': voiceAnalysisId,
        if (targetUpi != null) 'target_upi': targetUpi,
      }),
    );
    if (res.statusCode >= 400) {
      throw Exception('Could not activate protection: ${res.body}');
    }
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> deactivateEmergency({String? sessionId}) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/emergency/deactivate'),
      headers: _headers,
      body: jsonEncode({if (sessionId != null) 'session_id': sessionId}),
    );
    if (res.statusCode >= 400) throw Exception('Could not deactivate protection');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> generateEmergencyReport({
    String? targetUpi,
    String? conversationAnalysisId,
    String? voiceAnalysisId,
    String? reason,
    String? note,
  }) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/emergency/report'),
      headers: _headers,
      body: jsonEncode({
        if (targetUpi != null) 'target_upi': targetUpi,
        if (conversationAnalysisId != null) 'conversation_analysis_id': conversationAnalysisId,
        if (voiceAnalysisId != null) 'voice_analysis_id': voiceAnalysisId,
        if (reason != null) 'reason': reason,
        if (note != null) 'note': note,
      }),
    );
    if (res.statusCode >= 400) throw Exception('Could not generate report');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> _upload({
    required String path,
    required List<int> bytes,
    required String filename,
    Map<String, String> fields = const {},
  }) async {
    final req = http.MultipartRequest('POST', Uri.parse('$baseUrl$path'));
    if (token != null) req.headers['Authorization'] = 'Bearer $token';
    req.fields.addAll(fields);
    req.files.add(http.MultipartFile.fromBytes('file', bytes, filename: filename));
    final streamed = await req.send();
    final res = await http.Response.fromStream(streamed);
    if (res.statusCode >= 400) throw Exception('Upload failed (${res.statusCode}): ${res.body}');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<List<dynamic>> voiceExamples() async {
    final res = await http.get(Uri.parse('$baseUrl/api/voice/examples'), headers: _headers);
    if (res.statusCode >= 400) throw Exception('Failed to load voice examples');
    return ((jsonDecode(res.body) as Map<String, dynamic>)['samples'] as List<dynamic>?) ?? [];
  }

  Future<Map<String, dynamic>> analyzeVoiceTranscript({
    required String transcript,
    String? caller,
    double? durationSeconds,
  }) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/voice/analyze-transcript'),
      headers: _headers,
      body: jsonEncode({
        'transcript': transcript,
        if (caller != null && caller.isNotEmpty) 'caller': caller,
        if (durationSeconds != null) 'duration_seconds': durationSeconds,
      }),
    );
    if (res.statusCode >= 400) throw Exception('Voice analysis failed: ${res.body}');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> analyzeVoiceFile({
    required List<int> bytes,
    required String filename,
    String? transcript,
    String? caller,
  }) => _upload(
        path: '/api/voice/analyze',
        bytes: bytes,
        filename: filename,
        fields: {
          if (transcript != null && transcript.isNotEmpty) 'transcript': transcript,
          if (caller != null && caller.isNotEmpty) 'caller': caller,
        },
      );

  Future<List<dynamic>> agreementExamples() async {
    final res = await http.get(Uri.parse('$baseUrl/api/lending/agreement/examples'), headers: _headers);
    if (res.statusCode >= 400) throw Exception('Failed to load agreement examples');
    return ((jsonDecode(res.body) as Map<String, dynamic>)['samples'] as List<dynamic>?) ?? [];
  }

  Future<Map<String, dynamic>> analyzeAgreementText({
    required String text,
    String? filename,
    String? appName,
  }) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/lending/agreement/analyze-text'),
      headers: _headers,
      body: jsonEncode({
        'text': text,
        if (filename != null) 'filename': filename,
        if (appName != null && appName.isNotEmpty) 'app_name': appName,
      }),
    );
    if (res.statusCode >= 400) throw Exception('Agreement analysis failed: ${res.body}');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> analyzeAgreementFile({
    required List<int> bytes,
    required String filename,
    String? appName,
  }) => _upload(
        path: '/api/lending/agreement/analyze',
        bytes: bytes,
        filename: filename,
        fields: {
          if (appName != null && appName.isNotEmpty) 'app_name': appName,
        },
      );
}
