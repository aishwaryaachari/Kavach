import 'dart:convert';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'api/kavach_api.dart';
import 'widgets/safety_tools.dart';

void main() {
  runApp(const KavachUpiApp());
}

// Apple.com & Apple Pay aesthetic tokens
const Color _appleBlue = Color(0xFF0071E3);
const Color _appleInk = Color(0xFF1D1D1F);
const Color _appleSecondary = Color(0xFF6E6E73);
const Color _appleSurface = Color(0xFFF5F5F7);
const Color _appleHairline = Color(0xFFD2D2D7);
const Color _appleGreen = Color(0xFF248A3D);
const Color _appleRed = Color(0xFFD70015);
const Color _appleAmber = Color(0xFFC93400);

class KavachUpiApp extends StatelessWidget {
  const KavachUpiApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'KAVACH Pay',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        brightness: Brightness.light,
        scaffoldBackgroundColor: Colors.white,
        colorScheme: ColorScheme.fromSeed(
          seedColor: _appleBlue,
          primary: _appleBlue,
          surface: Colors.white,
        ),
        appBarTheme: const AppBarTheme(
          backgroundColor: Colors.white,
          foregroundColor: _appleInk,
          elevation: 0,
          surfaceTintColor: Colors.transparent,
        ),
      ),
      home: const PhoneLoginScreen(),
      builder: (context, child) {
        final content = child ?? const SizedBox.shrink();
        final size = MediaQuery.of(context).size;
        // On desktop/web, present the app inside a sleek iPhone-style frame.
        if (size.width <= 520) return content;
        return Container(
          decoration: const BoxDecoration(
            gradient: RadialGradient(
              center: Alignment(0, -0.3),
              radius: 1.2,
              colors: [Color(0xFF23252A), Color(0xFF0E0F12)],
            ),
          ),
          alignment: Alignment.center,
          padding: const EdgeInsets.symmetric(vertical: 20, horizontal: 16),
          child: Container(
            width: 394,
            height: size.height > 884 ? 844 : size.height - 40,
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: const Color(0xFF1C1C1E),
              borderRadius: BorderRadius.circular(50),
              border: Border.all(color: const Color(0xFF3A3A3C), width: 2),
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withValues(alpha: 0.55),
                  blurRadius: 48,
                  offset: const Offset(0, 24),
                ),
              ],
            ),
            child: ClipRRect(
              borderRadius: BorderRadius.circular(40),
              child: Stack(
                children: [
                  MediaQuery(
                    data: MediaQuery.of(context).copyWith(
                      size: const Size(374, 824),
                      padding: const EdgeInsets.only(top: 38, bottom: 18),
                    ),
                    child: content,
                  ),
                  // Dynamic Island notch
                  Positioned(
                    top: 10,
                    left: 0,
                    right: 0,
                    child: Center(
                      child: Container(
                        width: 104,
                        height: 24,
                        decoration: BoxDecoration(
                          color: Colors.black,
                          borderRadius: BorderRadius.circular(20),
                        ),
                      ),
                    ),
                  ),
                  // Home indicator bar
                  Positioned(
                    bottom: 6,
                    left: 0,
                    right: 0,
                    child: Center(
                      child: Container(
                        width: 120,
                        height: 4,
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.28),
                          borderRadius: BorderRadius.circular(4),
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}

/// Real-feeling Phone Number + OTP sign-in (simulated OTP: 123456).
class PhoneLoginScreen extends StatefulWidget {
  const PhoneLoginScreen({super.key});

  @override
  State<PhoneLoginScreen> createState() => _PhoneLoginScreenState();
}

class _PhoneLoginScreenState extends State<PhoneLoginScreen> {
  final _api = KavachApi(baseUrl: 'http://localhost:8001');
  final _phoneCtrl = TextEditingController(text: '9876543210');
  final _otpCtrl = TextEditingController();

  bool _otpStep = false;
  bool _loading = false;
  String? _error;

  static const Map<String, String> _demoAccounts = {
    '9876543210': 'rohan@kavach.sim',
    '9876500002': 'ananya@kavach.sim',
  };

  String get _cleanPhone => _phoneCtrl.text.replaceAll(RegExp(r'\D'), '');

  void _sendOtp() {
    if (_cleanPhone.length < 10) {
      setState(() => _error = 'Enter a valid 10-digit mobile number.');
      return;
    }
    setState(() {
      _error = null;
      _otpStep = true;
      _otpCtrl.text = '123456'; // Pre-filled simulated OTP for quick demo
    });
  }

  Future<void> _verifyAndSignIn() async {
    if (_otpCtrl.text.trim().length != 6) {
      setState(() => _error = 'Enter the 6-digit verification code.');
      return;
    }
    if (_otpCtrl.text.trim() != '123456') {
      setState(() => _error = 'Invalid code. Use simulated OTP 123456.');
      return;
    }

    setState(() {
      _loading = true;
      _error = null;
    });

    try {
      final phone = _cleanPhone;
      final mappedEmail = _demoAccounts[phone] ?? 'user.$phone@kavach.sim';
      Map<String, dynamic> data;
      try {
        data = await _api.login(mappedEmail, 'kavach123');
      } catch (_) {
        // Automatically onboard a brand-new synthetic user if phone is new
        data = await _api.register(
          name: 'User ${phone.substring(phone.length - 4)}',
          email: mappedEmail,
          password: 'kavach123',
          upiHandle: 'u${phone.substring(phone.length - 6)}@kavach',
        );
      }

      if (!mounted) return;
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(
          builder: (_) => HomeScreen(
            api: _api,
            user: data['user'] as Map<String, dynamic>,
            wallet: data['wallet'] as Map<String, dynamic>,
            phone: '+91 $phone',
          ),
        ),
      );
    } catch (e) {
      setState(() => _error = 'Unable to connect to KAVACH backend (localhost:8001).');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 28),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 400),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  // Minimal Apple-style hero icon
                  Align(
                    alignment: Alignment.centerLeft,
                    child: Container(
                      width: 56,
                      height: 56,
                      decoration: BoxDecoration(
                        color: _appleInk,
                        borderRadius: BorderRadius.circular(16),
                      ),
                      child: const Icon(Icons.shield_rounded, color: Colors.white, size: 30),
                    ),
                  ),
                  const SizedBox(height: 24),
                  Text(
                    _otpStep ? 'Enter code.' : 'Sign in to\nKAVACH Pay.',
                    style: const TextStyle(
                      fontSize: 36,
                      fontWeight: FontWeight.w700,
                      color: _appleInk,
                      height: 1.08,
                      letterSpacing: -1.1,
                    ),
                  ),
                  const SizedBox(height: 10),
                  Text(
                    _otpStep
                        ? 'We sent a simulated 6-digit verification code to +91 $_cleanPhone. Use 123456.'
                        : 'Use your mobile number to access your protected UPI wallet.',
                    style: const TextStyle(
                      fontSize: 15,
                      color: _appleSecondary,
                      height: 1.4,
                      letterSpacing: -0.2,
                    ),
                  ),
                  const SizedBox(height: 32),

                  if (!_otpStep) ...[
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
                      decoration: BoxDecoration(
                        color: _appleSurface,
                        borderRadius: BorderRadius.circular(16),
                        border: Border.all(color: _appleHairline.withValues(alpha: 0.7)),
                      ),
                      child: Row(
                        children: [
                          const Text(
                            '+91',
                            style: TextStyle(fontSize: 18, fontWeight: FontWeight.w600, color: _appleInk),
                          ),
                          Container(
                            margin: const EdgeInsets.symmetric(horizontal: 12),
                            width: 1,
                            height: 24,
                            color: _appleHairline,
                          ),
                          Expanded(
                            child: TextField(
                              controller: _phoneCtrl,
                              keyboardType: TextInputType.phone,
                              inputFormatters: [
                                FilteringTextInputFormatter.digitsOnly,
                                LengthLimitingTextInputFormatter(10),
                              ],
                              style: const TextStyle(
                                fontSize: 19,
                                fontWeight: FontWeight.w600,
                                letterSpacing: 0.8,
                                color: _appleInk,
                              ),
                              decoration: const InputDecoration(
                                hintText: 'Mobile number',
                                hintStyle: TextStyle(color: _appleSecondary, fontWeight: FontWeight.w400),
                                border: InputBorder.none,
                              ),
                              onSubmitted: (_) => _sendOtp(),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 14),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        _MinimalChip(
                          label: 'Rohan · 9876543210',
                          onTap: () => setState(() => _phoneCtrl.text = '9876543210'),
                        ),
                        _MinimalChip(
                          label: 'Ananya · 9876500002',
                          onTap: () => setState(() => _phoneCtrl.text = '9876500002'),
                        ),
                      ],
                    ),
                  ] else ...[
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
                      decoration: BoxDecoration(
                        color: _appleSurface,
                        borderRadius: BorderRadius.circular(16),
                        border: Border.all(color: _appleHairline.withValues(alpha: 0.7)),
                      ),
                      child: TextField(
                        controller: _otpCtrl,
                        keyboardType: TextInputType.number,
                        textAlign: TextAlign.center,
                        inputFormatters: [
                          FilteringTextInputFormatter.digitsOnly,
                          LengthLimitingTextInputFormatter(6),
                        ],
                        style: const TextStyle(
                          fontSize: 28,
                          fontWeight: FontWeight.w700,
                          letterSpacing: 12,
                          color: _appleInk,
                        ),
                        decoration: const InputDecoration(
                          hintText: '••••••',
                          hintStyle: TextStyle(color: _appleHairline, letterSpacing: 12),
                          border: InputBorder.none,
                        ),
                        onSubmitted: (_) => _verifyAndSignIn(),
                      ),
                    ),
                    const SizedBox(height: 12),
                    Align(
                      alignment: Alignment.centerLeft,
                      child: TextButton(
                        style: TextButton.styleFrom(padding: EdgeInsets.zero),
                        onPressed: () => setState(() {
                          _otpStep = false;
                          _error = null;
                        }),
                        child: const Text(
                          'Change mobile number',
                          style: TextStyle(color: _appleBlue, fontSize: 13.5, fontWeight: FontWeight.w500),
                        ),
                      ),
                    ),
                  ],

                  if (_error != null) ...[
                    const SizedBox(height: 12),
                    Text(
                      _error!,
                      style: const TextStyle(color: _appleRed, fontSize: 13, fontWeight: FontWeight.w500),
                    ),
                  ],

                  const SizedBox(height: 28),
                  SizedBox(
                    height: 54,
                    child: FilledButton(
                      style: FilledButton.styleFrom(
                        backgroundColor: _appleBlue,
                        foregroundColor: Colors.white,
                        elevation: 0,
                        shape: const StadiumBorder(),
                      ),
                      onPressed: _loading ? null : (_otpStep ? _verifyAndSignIn : _sendOtp),
                      child: _loading
                          ? const SizedBox(
                              width: 20,
                              height: 20,
                              child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                            )
                          : Text(
                              _otpStep ? 'Verify & Continue' : 'Continue',
                              style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600, letterSpacing: -0.2),
                            ),
                    ),
                  ),
                  const SizedBox(height: 28),
                  const Divider(color: Color(0xFFE5E5EA), height: 1),
                  const SizedBox(height: 16),
                  const Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Icon(Icons.lock_outline_rounded, size: 13, color: _appleSecondary),
                      SizedBox(width: 6),
                      Flexible(
                        child: Text(
                          'Simulated login · Demo OTP 123456 · No real SMS or bank link',
                          textAlign: TextAlign.center,
                          style: TextStyle(fontSize: 11.5, color: _appleSecondary),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _MinimalChip extends StatelessWidget {
  const _MinimalChip({required this.label, required this.onTap});
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(20),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: _appleHairline),
        ),
        child: Text(label, style: const TextStyle(fontSize: 12, color: _appleInk, fontWeight: FontWeight.w500)),
      ),
    );
  }
}

class HomeScreen extends StatefulWidget {
  const HomeScreen({
    super.key,
    required this.api,
    required this.user,
    required this.wallet,
    required this.phone,
  });

  final KavachApi api;
  final Map<String, dynamic> user;
  final Map<String, dynamic> wallet;
  final String phone;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  late Map<String, dynamic> _wallet;
  List<dynamic> _txns = [];
  bool _showBalance = false;
  Map<String, dynamic>? _emergencyActive;
  final _searchCtrl = TextEditingController();
  final Set<String> _seenTxnIds = {};

  static const _people = [
    {'name': 'Ananya', 'upi': 'ananya@kavach'},
    {'name': 'Vikram', 'upi': 'vikram@kavach'},
    {'name': 'Sneha', 'upi': 'sneha@kavach'},
    {'name': 'Kabir', 'upi': 'kabir@kavach'},
    {'name': 'Meera', 'upi': 'meera@kavach'},
  ];

  static const _businesses = [
    {'name': 'Sharma Mart', 'upi': 'sharma.mart@kavach', 'icon': Icons.storefront_outlined},
    {'name': 'GreenLeaf', 'upi': 'greenleaf@kavach', 'icon': Icons.local_pharmacy_outlined},
    {'name': 'Task Rewards', 'upi': 'task.rewards@kavach', 'icon': Icons.card_giftcard_outlined},
    {'name': 'TrustFin', 'upi': 'trustfin@kavach', 'icon': Icons.account_balance_outlined},
  ];

  @override
  void initState() {
    super.initState();
    _wallet = widget.wallet;
    _refresh();
  }

  Future<void> _refresh() async {
    try {
      final w = await widget.api.myWallet();
      final myUpi = w['upi_id'] as String;
      final t = await widget.api.myTransactions(myUpi);
      if (mounted) {
        final hadHistory = _seenTxnIds.isNotEmpty;
        for (final raw in t) {
          final map = raw as Map<String, dynamic>;
          final id = map['txn_id'] as String? ?? '';
          if (id.isNotEmpty && !_seenTxnIds.contains(id)) {
            _seenTxnIds.add(id);
            if (hadHistory && map['receiver_upi'] == myUpi) {
              final amt = (map['amount'] as num?)?.toDouble() ?? 0.0;
              final sender = map['sender_upi'] as String? ?? 'Unknown';
              final risky = ((map['risk_score'] as num?)?.toInt() ?? 0) >= 50;
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(
                  backgroundColor: risky ? _appleRed : _appleGreen,
                  duration: const Duration(seconds: 5),
                  content: Text(
                    risky
                        ? 'Alert: Received ₹${amt.toStringAsFixed(0)} from $sender. This sender may be linked with suspicious activity — be cautious.'
                        : 'Received ₹${amt.toStringAsFixed(0)} from $sender.',
                  ),
                ),
              );
            }
          }
        }
        final em = await widget.api.emergencyStatus();
        if (mounted) {
          setState(() {
            _wallet = w;
            _txns = t;
            _emergencyActive = em['active'] == true ? em['session'] as Map<String, dynamic>? : null;
          });
        }
      }
    } catch (_) {}
  }

  void _openRequestSheet() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
      ),
      builder: (_) => _RequestSheet(
        myUpi: _wallet['upi_id'] as String? ?? 'rohan@kavach',
        onComplete: _refresh,
      ),
    );
  }

  void _openPaySheet({String? presetUpi, String? presetName, String? presetAmount}) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
      ),
      builder: (_) => _PaySheet(
        api: widget.api,
        presetUpi: presetUpi ?? _searchCtrl.text.trim(),
        presetName: presetName,
        presetAmount: presetAmount ?? '',
        emergencyActive: _emergencyActive,
        onComplete: _refresh,
      ),
    );
  }

  void _openConversationSheet() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => ConversationDetectorSheet(
        api: widget.api,
        onProtectionActivated: _refresh,
      ),
    );
  }

  void _openVoiceSheet() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => VoiceDetectorSheet(
        api: widget.api,
        onProtectionActivated: _refresh,
      ),
    );
  }

  void _openAgreementSheet() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => AgreementAnalyzerSheet(api: widget.api),
    );
  }

  void _openEmergencySheet() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => EmergencyProtectionSheet(api: widget.api, onChanged: _refresh),
    );
  }

  void _showQrModal() {
    final upi = _wallet['upi_id'] as String? ?? '';
    final name = widget.user['name'] as String? ?? 'KAVACH User';
    showDialog<void>(
      context: context,
      builder: (ctx) => Dialog(
        backgroundColor: Colors.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(28)),
        child: Padding(
          padding: const EdgeInsets.all(28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(name, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: _appleInk, letterSpacing: -0.4)),
              const SizedBox(height: 4),
              Text(upi, style: const TextStyle(fontSize: 13.5, color: _appleSecondary)),
              const SizedBox(height: 22),
              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  color: _appleSurface,
                  borderRadius: BorderRadius.circular(22),
                ),
                child: const Icon(Icons.qr_code_2_rounded, size: 156, color: _appleInk),
              ),
              const SizedBox(height: 16),
              Text(widget.phone, style: const TextStyle(fontSize: 12.5, color: _appleSecondary)),
              const SizedBox(height: 18),
              SizedBox(
                width: double.infinity,
                height: 46,
                child: FilledButton(
                  style: FilledButton.styleFrom(
                    backgroundColor: _appleInk,
                    shape: const StadiumBorder(),
                    elevation: 0,
                  ),
                  onPressed: () => Navigator.of(ctx).pop(),
                  child: const Text('Done', style: TextStyle(fontWeight: FontWeight.w600)),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  void _signOut() {
    Navigator.of(context).pushReplacement(
      MaterialPageRoute(builder: (_) => const PhoneLoginScreen()),
    );
  }

  @override
  Widget build(BuildContext context) {
    final upi = _wallet['upi_id'] as String? ?? '';
    final name = widget.user['name'] as String? ?? 'User';
    final bal = (_wallet['balance'] as num?)?.toDouble() ?? 0.0;

    return Scaffold(
      backgroundColor: _appleSurface,
      body: SafeArea(
        child: RefreshIndicator(
          color: _appleInk,
          onRefresh: _refresh,
          child: CustomScrollView(
            slivers: [
              // Clean Apple-style Top Bar
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 14, 20, 12),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Wallet',
                            style: TextStyle(
                              fontSize: 32,
                              fontWeight: FontWeight.w700,
                              color: _appleInk,
                              letterSpacing: -1.0,
                            ),
                          ),
                        ],
                      ),
                      Row(
                        children: [
                          IconButton(
                            onPressed: _showQrModal,
                            style: IconButton.styleFrom(
                              backgroundColor: Colors.white,
                              foregroundColor: _appleInk,
                            ),
                            icon: const Icon(Icons.qr_code_rounded, size: 20),
                          ),
                          const SizedBox(width: 8),
                          IconButton(
                            onPressed: _openEmergencySheet,
                            tooltip: 'Emergency Protection Mode',
                            style: IconButton.styleFrom(
                              backgroundColor: _emergencyActive != null ? _appleRed : const Color(0xFFFFE5E5),
                              foregroundColor: _emergencyActive != null ? Colors.white : _appleRed,
                            ),
                            icon: const Icon(Icons.warning_amber_rounded, size: 20),
                          ),
                          const SizedBox(width: 8),
                          PopupMenuButton<String>(
                            onSelected: (v) {
                              if (v == 'logout') _signOut();
                            },
                            itemBuilder: (_) => [
                              PopupMenuItem(
                                enabled: false,
                                child: Text('${widget.phone}\n$upi', style: const TextStyle(fontSize: 12)),
                              ),
                              const PopupMenuDivider(),
                              const PopupMenuItem(value: 'logout', child: Text('Sign out')),
                            ],
                            child: CircleAvatar(
                              radius: 19,
                              backgroundColor: _appleInk,
                              child: Text(
                                name.isNotEmpty ? name[0].toUpperCase() : 'K',
                                style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w600, fontSize: 15),
                              ),
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),

              // Active Emergency Protection Banner
              if (_emergencyActive != null)
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(20, 2, 20, 10),
                    child: InkWell(
                      onTap: _openEmergencySheet,
                      borderRadius: BorderRadius.circular(16),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                        decoration: BoxDecoration(
                          color: const Color(0xFFFFE5E5),
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(color: _appleRed.withValues(alpha: 0.35)),
                        ),
                        child: Row(
                          children: [
                            const Icon(Icons.pause_circle_filled, color: _appleRed, size: 20),
                            const SizedBox(width: 10),
                            const Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    'Emergency Protection ON',
                                    style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: _appleRed),
                                  ),
                                  SizedBox(height: 2),
                                  Text(
                                    'Outgoing payments paused · Tap for help & report',
                                    style: TextStyle(fontSize: 11.5, color: _appleInk),
                                  ),
                                ],
                              ),
                            ),
                            const Icon(Icons.chevron_right_rounded, color: _appleRed, size: 18),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),

              // Apple Card–inspired Titanium Wallet Card
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 20),
                  child: Container(
                    padding: const EdgeInsets.all(24),
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(26),
                      gradient: const LinearGradient(
                        colors: [Color(0xFF1D1D1F), Color(0xFF2C2C2E), Color(0xFF111113)],
                        begin: Alignment.topLeft,
                        end: Alignment.bottomRight,
                      ),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withValues(alpha: 0.16),
                          blurRadius: 24,
                          offset: const Offset(0, 12),
                        ),
                      ],
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            const Row(
                              children: [
                                Icon(Icons.shield_rounded, color: Colors.white, size: 18),
                                SizedBox(width: 6),
                                Text(
                                  'KAVACH Pay',
                                  style: TextStyle(
                                    color: Colors.white,
                                    fontSize: 15,
                                    fontWeight: FontWeight.w600,
                                    letterSpacing: -0.3,
                                  ),
                                ),
                              ],
                            ),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                              decoration: BoxDecoration(
                                color: Colors.white.withValues(alpha: 0.12),
                                borderRadius: BorderRadius.circular(20),
                              ),
                              child: const Text(
                                'Shield On',
                                style: TextStyle(color: Color(0xFF34C759), fontSize: 11, fontWeight: FontWeight.w600),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 28),
                        const Text(
                          'Available Balance',
                          style: TextStyle(color: Color(0xFFAEAEB2), fontSize: 12.5, fontWeight: FontWeight.w500),
                        ),
                        const SizedBox(height: 4),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          crossAxisAlignment: CrossAxisAlignment.end,
                          children: [
                            Text(
                              _showBalance ? '₹${bal.toStringAsFixed(2)}' : '₹ ••••••',
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 30,
                                fontWeight: FontWeight.w700,
                                letterSpacing: -0.8,
                              ),
                            ),
                            InkWell(
                              onTap: () => setState(() => _showBalance = !_showBalance),
                              borderRadius: BorderRadius.circular(20),
                              child: Container(
                                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                                decoration: BoxDecoration(
                                  color: Colors.white.withValues(alpha: 0.14),
                                  borderRadius: BorderRadius.circular(20),
                                ),
                                child: Text(
                                  _showBalance ? 'Hide' : 'Show',
                                  style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w600),
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 18),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text(upi, style: const TextStyle(color: Color(0xFFD1D1D6), fontSize: 12.5)),
                            const Text('SIMULATION', style: TextStyle(color: Color(0xFF8E8E93), fontSize: 10, fontWeight: FontWeight.w700, letterSpacing: 1.0)),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
              ),

              // Minimal Search Pill
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 18, 20, 6),
                  child: Container(
                    height: 48,
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(color: _appleHairline.withValues(alpha: 0.5)),
                    ),
                    child: TextField(
                      controller: _searchCtrl,
                      onSubmitted: (v) {
                        if (v.trim().isNotEmpty) _openPaySheet(presetUpi: v.trim());
                      },
                      decoration: const InputDecoration(
                        hintText: 'Search UPI ID or mobile number',
                        hintStyle: TextStyle(color: _appleSecondary, fontSize: 14.5),
                        prefixIcon: Icon(Icons.search_rounded, color: _appleSecondary, size: 20),
                        border: InputBorder.none,
                        contentPadding: EdgeInsets.symmetric(vertical: 13),
                      ),
                    ),
                  ),
                ),
              ),

              // 4-up Apple-style Action Row
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 14, 20, 8),
                  child: Row(
                    children: [
                      Expanded(
                        child: _ActionTile(
                          icon: Icons.qr_code_scanner_rounded,
                          label: 'Scan',
                          onTap: () => _openPaySheet(presetUpi: '', presetAmount: ''),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: _ActionTile(
                          icon: Icons.north_east_rounded,
                          label: 'Send',
                          onTap: () => _openPaySheet(presetUpi: '', presetAmount: ''),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: _ActionTile(
                          icon: Icons.qr_code_rounded,
                          label: 'My QR',
                          onTap: _showQrModal,
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: _ActionTile(
                          icon: Icons.south_west_rounded,
                          label: 'Request',
                          onTap: _openRequestSheet,
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              // Safety Tools: AI Conversation Detector + Emergency Protection
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 14, 20, 4),
                  child: Row(
                    children: [
                      Expanded(
                        child: _SafetyToolCard(
                          icon: Icons.message_outlined,
                          tint: _appleBlue,
                          title: 'Scam Detector',
                          subtitle: 'Check suspicious messages',
                          onTap: _openConversationSheet,
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: _SafetyToolCard(
                          icon: Icons.warning_amber_rounded,
                          tint: _appleRed,
                          title: 'Emergency Mode',
                          subtitle: 'Pause payments & get help',
                          onTap: _openEmergencySheet,
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 10, 20, 4),
                  child: Row(
                    children: [
                      Expanded(
                        child: _SafetyToolCard(
                          icon: Icons.mic_none_rounded,
                          tint: _appleRed,
                          title: 'Voice Scam Detector',
                          subtitle: 'Spot fake bank calls',
                          onTap: _openVoiceSheet,
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: _SafetyToolCard(
                          icon: Icons.description_outlined,
                          tint: _appleBlue,
                          title: 'Agreement Analyzer',
                          subtitle: 'Read loan fine print',
                          onTap: _openAgreementSheet,
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              // People
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 20, 20, 6),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'People',
                        style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: _appleInk, letterSpacing: -0.4),
                      ),
                      const SizedBox(height: 12),
                      SizedBox(
                        height: 82,
                        child: ListView.separated(
                          scrollDirection: Axis.horizontal,
                          itemCount: _people.length,
                          separatorBuilder: (_, __) => const SizedBox(width: 16),
                          itemBuilder: (_, i) {
                            final p = _people[i];
                            final pName = p['name']!;
                            return InkWell(
                              onTap: () => _openPaySheet(presetUpi: p['upi'], presetName: pName, presetAmount: '500'),
                              borderRadius: BorderRadius.circular(14),
                              child: Column(
                                children: [
                                  CircleAvatar(
                                    radius: 26,
                                    backgroundColor: Colors.white,
                                    child: Text(
                                      pName[0],
                                      style: const TextStyle(color: _appleInk, fontSize: 18, fontWeight: FontWeight.w600),
                                    ),
                                  ),
                                  const SizedBox(height: 6),
                                  Text(pName, style: const TextStyle(fontSize: 12, color: _appleInk, fontWeight: FontWeight.w500)),
                                ],
                              ),
                            );
                          },
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              // Businesses
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 12, 20, 8),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Businesses',
                        style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: _appleInk, letterSpacing: -0.4),
                      ),
                      const SizedBox(height: 12),
                      Container(
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: Column(
                          children: _businesses.asMap().entries.map((entry) {
                            final idx = entry.key;
                            final b = entry.value;
                            final bName = b['name'] as String;
                            final bUpi = b['upi'] as String;
                            return Column(
                              children: [
                                ListTile(
                                  onTap: () => _openPaySheet(
                                    presetUpi: bUpi,
                                    presetName: bName,
                                    presetAmount: bUpi == 'sharma.mart@kavach' ? '15000' : '650',
                                  ),
                                  leading: CircleAvatar(
                                    radius: 20,
                                    backgroundColor: _appleSurface,
                                    child: Icon(b['icon'] as IconData, color: _appleInk, size: 20),
                                  ),
                                  title: Text(bName, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: _appleInk)),
                                  subtitle: Text(bUpi, style: const TextStyle(fontSize: 12, color: _appleSecondary)),
                                  trailing: const Icon(Icons.chevron_right_rounded, color: _appleHairline),
                                ),
                                if (idx < _businesses.length - 1)
                                  const Divider(height: 1, indent: 72, color: Color(0xFFE5E5EA)),
                              ],
                            );
                          }).toList(),
                        ),
                      ),
                    ],
                  ),
                ),
              ),

              // Recent Activity
              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(20, 20, 20, 10),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text(
                        'Recent Activity',
                        style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: _appleInk, letterSpacing: -0.4),
                      ),
                      Text('${_txns.length} total', style: const TextStyle(fontSize: 12.5, color: _appleSecondary)),
                    ],
                  ),
                ),
              ),

              SliverToBoxAdapter(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 20),
                  child: Container(
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(20),
                    ),
                    child: _txns.isEmpty
                        ? const Padding(
                            padding: EdgeInsets.all(24),
                            child: Text(
                              'No activity yet. Tap any person or business to pay.',
                              textAlign: TextAlign.center,
                              style: TextStyle(fontSize: 13, color: _appleSecondary),
                            ),
                          )
                        : Column(
                            children: _txns.take(12).toList().asMap().entries.map((entry) {
                              final idx = entry.key;
                              final map = entry.value as Map<String, dynamic>;
                              final isDebit = map['sender_upi'] == upi;
                              final cp = (isDebit ? map['receiver_upi'] : map['sender_upi']) as String? ?? '';
                              final amt = (map['amount'] as num?)?.toDouble() ?? 0.0;
                              final risk = (map['risk_score'] as num?)?.toInt() ?? 0;
                              return Column(
                                children: [
                                  ListTile(
                                    title: Text(
                                      cp,
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                      style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w600, color: _appleInk),
                                    ),
                                    subtitle: Row(
                                      children: [
                                        Expanded(
                                          child: Text(
                                            (map['note'] as String?) ?? 'UPI transfer',
                                            maxLines: 1,
                                            overflow: TextOverflow.ellipsis,
                                            style: const TextStyle(fontSize: 12, color: _appleSecondary),
                                          ),
                                        ),
                                        if (risk >= 45)
                                          Container(
                                            margin: const EdgeInsets.only(left: 6),
                                            padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                                            decoration: BoxDecoration(
                                              color: risk >= 75 ? const Color(0xFFFFE5E5) : const Color(0xFFFFF3E0),
                                              borderRadius: BorderRadius.circular(10),
                                            ),
                                            child: Text(
                                              'Risk $risk',
                                              style: TextStyle(
                                                fontSize: 10,
                                                fontWeight: FontWeight.w700,
                                                color: risk >= 75 ? _appleRed : _appleAmber,
                                              ),
                                            ),
                                          ),
                                      ],
                                    ),
                                    trailing: Text(
                                      '${isDebit ? '-' : '+'}₹${amt.toStringAsFixed(0)}',
                                      style: TextStyle(
                                        fontSize: 15,
                                        fontWeight: FontWeight.w600,
                                        color: isDebit ? _appleInk : _appleGreen,
                                      ),
                                    ),
                                  ),
                                  if (idx < (_txns.length > 12 ? 11 : _txns.length - 1))
                                    const Divider(height: 1, indent: 16, endIndent: 16, color: Color(0xFFE5E5EA)),
                                ],
                              );
                            }).toList(),
                          ),
                  ),
                ),
              ),

              const SliverToBoxAdapter(child: SizedBox(height: 92)),
            ],
          ),
        ),
      ),
      floatingActionButton: FloatingActionButton.extended(
        backgroundColor: _appleBlue,
        foregroundColor: Colors.white,
        elevation: 2,
        onPressed: () => _openPaySheet(presetUpi: '', presetAmount: ''),
        icon: const Icon(Icons.arrow_upward_rounded, size: 20),
        label: const Text('Pay', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600)),
      ),
    );
  }
}

class _ActionTile extends StatelessWidget {
  const _ActionTile({required this.icon, required this.label, required this.onTap});
  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(18),
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 14),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(18),
        ),
        child: Column(
          children: [
            Icon(icon, color: _appleBlue, size: 22),
            const SizedBox(height: 6),
            Text(label, style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600, color: _appleInk)),
          ],
        ),
      ),
    );
  }
}

class _SafetyToolCard extends StatelessWidget {
  const _SafetyToolCard({
    required this.icon,
    required this.tint,
    required this.title,
    required this.subtitle,
    required this.onTap,
  });

  final IconData icon;
  final Color tint;
  final String title;
  final String subtitle;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(18),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 13),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(18),
          border: Border.all(color: tint.withValues(alpha: 0.18)),
        ),
        child: Row(
          children: [
            Container(
              width: 34,
              height: 34,
              decoration: BoxDecoration(
                color: tint.withValues(alpha: 0.12),
                borderRadius: BorderRadius.circular(11),
              ),
              child: Icon(icon, color: tint, size: 19),
            ),
            const SizedBox(width: 9),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(title, style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, color: _appleInk)),
                  const SizedBox(height: 2),
                  Text(subtitle, maxLines: 2,
                      style: const TextStyle(fontSize: 10, color: _appleSecondary, height: 1.2)),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _PaySheet extends StatefulWidget {
  const _PaySheet({
    required this.api,
    required this.presetUpi,
    this.presetName,
    required this.presetAmount,
    this.emergencyActive,
    required this.onComplete,
  });

  final KavachApi api;
  final String presetUpi;
  final String? presetName;
  final String presetAmount;
  final Map<String, dynamic>? emergencyActive;
  final Future<void> Function() onComplete;

  @override
  State<_PaySheet> createState() => _PaySheetState();
}

class _PaySheetState extends State<_PaySheet> {
  late final TextEditingController _upiCtrl;
  late final TextEditingController _amtCtrl;
  final _noteCtrl = TextEditingController();
  bool _checking = false;
  String? _resolvedName;

  @override
  void initState() {
    super.initState();
    _upiCtrl = TextEditingController(text: widget.presetUpi);
    _amtCtrl = TextEditingController(text: widget.presetAmount);
    _resolvedName = widget.presetName;
    if (_upiCtrl.text.trim().isNotEmpty && _resolvedName == null) {
      _lookupName(_upiCtrl.text.trim());
    }
  }

  Future<void> _lookupName(String upiId, {String? fallback}) async {
    if (!upiId.contains('@')) return;
    try {
      final info = await widget.api.lookupRecipient(upiId);
      if (mounted) {
        setState(() {
          _resolvedName = (info['name'] as String?) ?? fallback;
        });
      }
    } catch (_) {
      if (mounted && fallback != null && fallback.isNotEmpty) {
        setState(() => _resolvedName = fallback);
      }
    }
  }

  Future<void> _showEmergencyPausedDialog() async {
    if (!mounted) return;
    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: Colors.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
        title: const Row(
          children: [
            Icon(Icons.pause_circle_filled, color: _appleRed, size: 24),
            SizedBox(width: 8),
            Expanded(child: Text('Emergency Protection Active',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: _appleInk))),
          ],
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Outgoing payments are temporarily paused to protect you. Do not send money until you have verified the recipient and deactivated protection.',
              style: TextStyle(fontSize: 13, color: _appleInk, height: 1.4),
            ),
            const SizedBox(height: 10),
            const Text('• Call your bank fraud desk immediately if you already paid.',
                style: TextStyle(fontSize: 12, color: _appleSecondary)),
            const Text('• Preserve messages, UPI IDs, and transaction references.',
                style: TextStyle(fontSize: 12, color: _appleSecondary)),
            const Text('• Official helpline: 1930 · cybercrime.gov.in',
                style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: _appleRed)),
          ],
        ),
        actions: [
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: _appleRed, shape: const StadiumBorder()),
            onPressed: () => Navigator.of(ctx).pop(),
            child: const Text('I Understand'),
          ),
        ],
      ),
    );
  }

  Future<void> _pay() async {
    final receiver = _upiCtrl.text.trim();
    final amount = double.tryParse(_amtCtrl.text.trim()) ?? 0;
    if (receiver.isEmpty || amount <= 0) return;

    if (widget.emergencyActive != null) {
      await _showEmergencyPausedDialog();
      return;
    }

    setState(() => _checking = true);
    try {
      final check = await widget.api.precheckPayment(receiver, amount);
      if (!mounted) return;
      final score = (check['risk_score'] as num).toInt();
      final isBlocked = check['blocked_by_policy'] == true;
      final userMessage = (check['user_message'] as String?) ??
          'This account may be linked with fraudulent activity. Please do not send money and contact Cyber Cell (1930 or cybercrime.gov.in).';
      final evidence = (check['evidence'] as List<dynamic>).cast<String>();

      if (isBlocked || score >= 45) {
        final proceed = await showDialog<bool>(
          context: context,
          builder: (ctx) => AlertDialog(
            backgroundColor: Colors.white,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
            title: Row(
              children: [
                Icon(Icons.shield_outlined, color: isBlocked || score >= 75 ? _appleRed : _appleAmber, size: 24),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    isBlocked ? 'Payment Blocked' : 'Safety Alert',
                    style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: _appleInk),
                  ),
                ),
              ],
            ),
            content: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: isBlocked || score >= 75 ? const Color(0xFFFFE5E5) : const Color(0xFFFFF3E0),
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Text(
                      userMessage,
                      style: TextStyle(
                        fontSize: 13.5,
                        height: 1.4,
                        fontWeight: FontWeight.w600,
                        color: isBlocked || score >= 75 ? _appleRed : _appleAmber,
                      ),
                    ),
                  ),
                  const SizedBox(height: 12),
                  ...evidence.take(3).map((e) => Padding(
                        padding: const EdgeInsets.only(bottom: 5),
                        child: Text('• $e', style: const TextStyle(fontSize: 12.5, color: _appleInk)),
                      )),
                  const SizedBox(height: 8),
                  const Text(
                    'Cyber Cell Helpline: 1930  ·  cybercrime.gov.in',
                    style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600, color: _appleSecondary),
                  ),
                ],
              ),
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.of(ctx).pop(false),
                child: Text(isBlocked ? 'Close' : 'Do Not Pay', style: const TextStyle(color: _appleBlue, fontWeight: FontWeight.w600)),
              ),
              if (!isBlocked)
                FilledButton(
                  style: FilledButton.styleFrom(backgroundColor: _appleRed, elevation: 0, shape: const StadiumBorder()),
                  onPressed: () => Navigator.of(ctx).pop(true),
                  child: const Text('Pay anyway (sim)'),
                ),
            ],
          ),
        );
        if (proceed != true || isBlocked) return;
      }

      // Step 2: Realistic 4-digit UPI PIN prompt (simulated PIN: 1234)
      if (!mounted) return;
      final pinOk = await _askUpiPin(receiver, amount);
      if (pinOk != true) return;

      await widget.api.sendPayment(
        receiverUpi: receiver,
        amount: amount,
        note: _noteCtrl.text.trim(),
        confirmHighRisk: score >= 45,
      );
      await widget.onComplete();
      if (mounted) {
        Navigator.of(context).pop();
        await showDialog<void>(
          context: context,
          builder: (ctx) => AlertDialog(
            backgroundColor: Colors.white,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(26)),
            content: Padding(
              padding: const EdgeInsets.symmetric(vertical: 10),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Container(
                    width: 68,
                    height: 68,
                    decoration: const BoxDecoration(color: Color(0xFFE6F4EA), shape: BoxShape.circle),
                    child: const Icon(Icons.check_circle_rounded, color: _appleGreen, size: 46),
                  ),
                  const SizedBox(height: 14),
                  const Text('Payment Sent', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: _appleInk)),
                  const SizedBox(height: 4),
                  Text('₹${amount.toStringAsFixed(0)}', style: const TextStyle(fontSize: 30, fontWeight: FontWeight.w800, color: _appleGreen)),
                  const SizedBox(height: 4),
                  Text('To $receiver', style: const TextStyle(fontSize: 13, color: _appleSecondary)),
                  const SizedBox(height: 18),
                  SizedBox(
                    width: double.infinity,
                    height: 46,
                    child: FilledButton(
                      style: FilledButton.styleFrom(backgroundColor: _appleBlue, shape: const StadiumBorder(), elevation: 0),
                      onPressed: () => Navigator.of(ctx).pop(),
                      child: const Text('Done', style: TextStyle(fontWeight: FontWeight.w600)),
                    ),
                  ),
                ],
              ),
            ),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        if (e.toString().contains('423')) {
          await _showEmergencyPausedDialog();
        } else {
          ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
        }
      }
    } finally {
      if (mounted) setState(() => _checking = false);
    }
  }

  Future<bool?> _askUpiPin(String receiver, double amount) async {
    final pinCtrl = TextEditingController();
    String? pinErr;
    return showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setLocal) => AlertDialog(
          backgroundColor: Colors.white,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(26)),
          title: const Column(
            children: [
              Icon(Icons.lock_rounded, color: _appleInk, size: 28),
              SizedBox(height: 8),
              Text('Enter UPI PIN', style: TextStyle(fontSize: 19, fontWeight: FontWeight.w700, color: _appleInk)),
            ],
          ),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                'Paying ₹${amount.toStringAsFixed(0)} to $receiver',
                textAlign: TextAlign.center,
                style: const TextStyle(fontSize: 13, color: _appleSecondary),
              ),
              const SizedBox(height: 14),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
                decoration: BoxDecoration(color: _appleSurface, borderRadius: BorderRadius.circular(14)),
                child: TextField(
                  controller: pinCtrl,
                  obscureText: true,
                  autofocus: true,
                  keyboardType: TextInputType.number,
                  textAlign: TextAlign.center,
                  inputFormatters: [
                    FilteringTextInputFormatter.digitsOnly,
                    LengthLimitingTextInputFormatter(4),
                  ],
                  style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w700, letterSpacing: 14, color: _appleInk),
                  decoration: const InputDecoration(hintText: '••••', border: InputBorder.none),
                ),
              ),
              const SizedBox(height: 8),
              const Text('Simulated demo PIN: 1234', style: TextStyle(fontSize: 11, color: _appleSecondary)),
              if (pinErr != null) ...[
                const SizedBox(height: 6),
                Text(pinErr!, style: const TextStyle(fontSize: 12, color: _appleRed, fontWeight: FontWeight.w600)),
              ],
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(false),
              child: const Text('Cancel', style: TextStyle(color: _appleSecondary)),
            ),
            FilledButton(
              style: FilledButton.styleFrom(backgroundColor: _appleBlue, shape: const StadiumBorder(), elevation: 0),
              onPressed: () {
                if (pinCtrl.text.trim() != '1234') {
                  setLocal(() => pinErr = 'Wrong PIN. Use 1234.');
                  return;
                }
                Navigator.of(ctx).pop(true);
              },
              child: const Text('Confirm & Pay'),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _uploadQrFromFile() async {
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['jpg', 'jpeg', 'png', 'svg', 'webp'],
        withData: true,
      );
      if (result == null || result.files.isEmpty) return;

      final file = result.files.first;
      String? detectedUpi;
      String? detectedAmount;
      String? detectedName;

      // Try to extract embedded upi://pay?pa=...&pn=...&am=... or @kavach handle from bytes or filename.
      final candidates = <String>[file.name];
      if (file.bytes != null) {
        candidates.add(latin1.decode(file.bytes!, allowInvalid: true));
      }
      final upiUriRegex = RegExp(r'upi://pay\?[^ \r\n"<>]+');
      final handleRegex = RegExp(r'([a-zA-Z0-9._-]+@kavach)');

      for (final source in candidates) {
        final uriMatch = upiUriRegex.firstMatch(source);
        if (uriMatch != null) {
          final parsed = Uri.tryParse(uriMatch.group(0)!);
          if (parsed != null) {
            detectedUpi = parsed.queryParameters['pa'];
            detectedAmount = parsed.queryParameters['am'];
            detectedName = parsed.queryParameters['pn'];
            if (detectedUpi != null) break;
          }
        }
        final handleMatch = handleRegex.firstMatch(source);
        if (handleMatch != null && detectedUpi == null) {
          detectedUpi = handleMatch.group(1);
        }
      }

      if (!mounted) return;
      final resolvedUpi = detectedUpi ?? 'sharma.mart@kavach';
      setState(() {
        _upiCtrl.text = resolvedUpi;
        if (detectedAmount != null && detectedAmount.isNotEmpty) {
          _amtCtrl.text = detectedAmount;
        }
        if (detectedName != null && detectedName.isNotEmpty) {
          _resolvedName = Uri.decodeComponent(detectedName);
        }
      });
      await _lookupName(resolvedUpi, fallback: detectedName);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          backgroundColor: _appleInk,
          content: Text(
            'QR detected: ${_resolvedName ?? resolvedUpi}${detectedAmount != null ? " · ₹$detectedAmount" : ""}',
          ),
        ),
      );
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not open file picker: $e')),
        );
      }
    }
  }

  Future<void> _report() async {
    final target = _upiCtrl.text.trim();
    if (target.isEmpty) return;
    try {
      await widget.api.reportRecipient(target, 'Reported as suspicious via KAVACH Pay.');
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Reported $target to investigators.')),
        );
      }
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    return Padding(
      padding: EdgeInsets.fromLTRB(24, 14, 24, 24 + bottomInset),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Center(
            child: Container(
              width: 38,
              height: 4,
              decoration: BoxDecoration(color: _appleHairline, borderRadius: BorderRadius.circular(2)),
            ),
          ),
          const SizedBox(height: 18),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      _resolvedName != null && _resolvedName!.isNotEmpty
                          ? _resolvedName!
                          : 'New Payment',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontSize: 21, fontWeight: FontWeight.w700, color: _appleInk, letterSpacing: -0.5),
                    ),
                    if (_resolvedName != null && _upiCtrl.text.trim().isNotEmpty)
                      Text(
                        _upiCtrl.text.trim(),
                        style: const TextStyle(fontSize: 12, color: _appleSecondary),
                      ),
                  ],
                ),
              ),
              TextButton.icon(
                onPressed: _uploadQrFromFile,
                style: TextButton.styleFrom(
                  backgroundColor: _appleSurface,
                  foregroundColor: _appleBlue,
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  shape: const StadiumBorder(),
                ),
                icon: const Icon(Icons.upload_file_rounded, size: 16),
                label: const Text('Upload QR', style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600)),
              ),
            ],
          ),
          const SizedBox(height: 14),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 2),
            decoration: BoxDecoration(color: _appleSurface, borderRadius: BorderRadius.circular(14)),
            child: TextField(
              controller: _upiCtrl,
              onChanged: (val) {
                if (val.trim().startsWith('upi://pay?')) {
                  final parsed = Uri.tryParse(val.trim());
                  final pa = parsed?.queryParameters['pa'];
                  final am = parsed?.queryParameters['am'];
                  final pn = parsed?.queryParameters['pn'];
                  if (pa != null) {
                    setState(() {
                      _upiCtrl.text = pa;
                      if (am != null && am.isNotEmpty) _amtCtrl.text = am;
                      if (pn != null && pn.isNotEmpty) _resolvedName = Uri.decodeComponent(pn);
                    });
                    _lookupName(pa, fallback: pn);
                  }
                } else if (val.trim().contains('@kavach')) {
                  _lookupName(val.trim());
                }
              },
              decoration: const InputDecoration(
                labelText: 'UPI ID',
                border: InputBorder.none,
              ),
            ),
          ),
          const SizedBox(height: 10),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
            decoration: BoxDecoration(color: _appleSurface, borderRadius: BorderRadius.circular(14)),
            child: TextField(
              controller: _amtCtrl,
              keyboardType: TextInputType.number,
              style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w700, color: _appleInk, letterSpacing: -0.6),
              decoration: const InputDecoration(
                prefixText: '₹ ',
                border: InputBorder.none,
              ),
            ),
          ),
          const SizedBox(height: 10),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 2),
            decoration: BoxDecoration(color: _appleSurface, borderRadius: BorderRadius.circular(14)),
            child: TextField(
              controller: _noteCtrl,
              decoration: const InputDecoration(
                labelText: 'Note',
                border: InputBorder.none,
              ),
            ),
          ),
          const SizedBox(height: 18),
          SizedBox(
            height: 52,
            child: FilledButton(
              style: FilledButton.styleFrom(
                backgroundColor: _appleBlue,
                elevation: 0,
                shape: const StadiumBorder(),
              ),
              onPressed: _checking ? null : _pay,
              child: _checking
                  ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                  : const Text('Pay with KAVACH Shield', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
            ),
          ),
          TextButton(
            onPressed: _report,
            child: const Text('Report recipient', style: TextStyle(color: _appleRed, fontSize: 13)),
          ),
        ],
      ),
    );
  }
}

class _RequestSheet extends StatefulWidget {
  const _RequestSheet({required this.myUpi, required this.onComplete});
  final String myUpi;
  final Future<void> Function() onComplete;

  @override
  State<_RequestSheet> createState() => _RequestSheetState();
}

class _RequestSheetState extends State<_RequestSheet> {
  final _fromCtrl = TextEditingController(text: 'ananya@kavach');
  final _amtCtrl = TextEditingController(text: '500');
  final _noteCtrl = TextEditingController(text: 'Payment request');

  void _sendRequest() {
    final fromUpi = _fromCtrl.text.trim();
    final amt = double.tryParse(_amtCtrl.text.trim()) ?? 0;
    if (fromUpi.isEmpty || amt <= 0) return;
    Navigator.of(context).pop();
    widget.onComplete();
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        backgroundColor: _appleInk,
        content: Text('Requested ₹${amt.toStringAsFixed(0)} from $fromUpi → ${widget.myUpi} (simulated)'),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    return Padding(
      padding: EdgeInsets.fromLTRB(24, 14, 24, 24 + bottomInset),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Center(
            child: Container(
              width: 38,
              height: 4,
              decoration: BoxDecoration(color: _appleHairline, borderRadius: BorderRadius.circular(2)),
            ),
          ),
          const SizedBox(height: 18),
          const Text(
            'Request Money',
            style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700, color: _appleInk, letterSpacing: -0.5),
          ),
          const SizedBox(height: 14),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 2),
            decoration: BoxDecoration(color: _appleSurface, borderRadius: BorderRadius.circular(14)),
            child: TextField(
              controller: _fromCtrl,
              decoration: const InputDecoration(labelText: 'Request from UPI ID', border: InputBorder.none),
            ),
          ),
          const SizedBox(height: 10),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
            decoration: BoxDecoration(color: _appleSurface, borderRadius: BorderRadius.circular(14)),
            child: TextField(
              controller: _amtCtrl,
              keyboardType: TextInputType.number,
              style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w700, color: _appleInk, letterSpacing: -0.6),
              decoration: const InputDecoration(prefixText: '₹ ', border: InputBorder.none),
            ),
          ),
          const SizedBox(height: 10),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 2),
            decoration: BoxDecoration(color: _appleSurface, borderRadius: BorderRadius.circular(14)),
            child: TextField(
              controller: _noteCtrl,
              decoration: const InputDecoration(labelText: 'Note', border: InputBorder.none),
            ),
          ),
          const SizedBox(height: 18),
          SizedBox(
            height: 52,
            child: FilledButton(
              style: FilledButton.styleFrom(backgroundColor: _appleBlue, elevation: 0, shape: const StadiumBorder()),
              onPressed: _sendRequest,
              child: const Text('Send Request', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
            ),
          ),
        ],
      ),
    );
  }
}
