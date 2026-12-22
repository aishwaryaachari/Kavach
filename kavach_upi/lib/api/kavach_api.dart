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
}
