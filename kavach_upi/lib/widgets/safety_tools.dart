import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../api/kavach_api.dart';

const Color _ink = Color(0xFF1D1D1F);
const Color _secondary = Color(0xFF6E6E73);
const Color _surface = Color(0xFFF5F5F7);
const Color _hairline = Color(0xFFE5E5EA);
const Color _red = Color(0xFFD70015);
const Color _amber = Color(0xFFC93400);
const Color _green = Color(0xFF248A3D);
const Color _blue = Color(0xFF0071E3);

Color _familyColor(String family) {
  switch (family) {
    case 'urgency':
      return _amber;
    case 'fake_reward':
      return const Color(0xFF9B2D97);
    case 'payment_request':
    case 'fear_threat':
    case 'credential_phishing':
      return _red;
    case 'impersonation':
      return _blue;
    case 'secrecy':
      return const Color(0xFFB35300);
    default:
      return _secondary;
  }
}

Color _scoreColor(int? score) {
  final s = score ?? 0;
  if (s >= 80) return _red;
  if (s >= 60) return _amber;
  if (s >= 35) return const Color(0xFFB35300);
  return _green;
}

Widget _sectionTitle(String title, {IconData? icon}) {
  return Row(
    children: [
      if (icon != null) ...[
        Icon(icon, size: 16, color: _red),
        const SizedBox(width: 6),
      ],
      Text(title, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: _ink)),
    ],
  );
}

List<TextSpan> _highlightedMessage(String message, List<dynamic> highlights) {
  final spans = <TextSpan>[];
  final accepted = <Map<String, dynamic>>[];
  final sorted = [...highlights]..sort((a, b) =>
      ((a['start'] as int?) ?? 0).compareTo((b['start'] as int?) ?? 0));
  for (final h in sorted) {
    final start = (h['start'] as int?) ?? 0;
    final end = (h['end'] as int?) ?? start;
    if (start < 0 || end > message.length || end <= start) continue;
    if (accepted.any((a) => start < (a['end'] as int) && (a['start'] as int) < end)) continue;
    accepted.add(h as Map<String, dynamic>);
  }
  var cursor = 0;
  for (final h in accepted) {
    final start = h['start'] as int;
    final end = h['end'] as int;
    if (start > cursor) {
      spans.add(TextSpan(text: message.substring(cursor, start)));
    }
    final color = _familyColor('${h['family'] ?? ''}');
    spans.add(TextSpan(
      text: message.substring(start, end),
      style: TextStyle(
        color: color,
        backgroundColor: color.withValues(alpha: 0.14),
        fontWeight: FontWeight.w700,
      ),
    ));
    cursor = end;
  }
  if (cursor < message.length) {
    spans.add(TextSpan(text: message.substring(cursor)));
  }
  return spans;
}

class ConversationDetectorSheet extends StatefulWidget {
  const ConversationDetectorSheet({
    super.key,
    required this.api,
    this.initialMessage = '',
    this.onProtectionActivated,
  });

  final KavachApi api;
  final String initialMessage;
  final VoidCallback? onProtectionActivated;

  @override
  State<ConversationDetectorSheet> createState() => _ConversationDetectorSheetState();
}

class _ConversationDetectorSheetState extends State<ConversationDetectorSheet> {
  late final TextEditingController _messageCtrl;
  final _senderCtrl = TextEditingController();
  String _channel = 'whatsapp';
  List<dynamic> _samples = [];
  Map<String, dynamic>? _result;
  bool _busy = false;
  bool _activating = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _messageCtrl = TextEditingController(text: widget.initialMessage);
    _loadSamples();
  }

  Future<void> _loadSamples() async {
    try {
      final samples = await widget.api.conversationExamples();
      if (mounted) setState(() => _samples = samples);
    } catch (_) {}
  }

  Future<void> _analyze({String? text, String? channel}) async {
    final message = (text ?? _messageCtrl.text).trim();
    if (message.length < 8) {
      setState(() => _error = 'Paste at least 8 characters of the suspicious message.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
      _channel = channel ?? _channel;
      if (text != null) _messageCtrl.text = text;
    });
    try {
      final res = await widget.api.analyzeConversation(
        message: message,
        channel: channel ?? _channel,
        sender: _senderCtrl.text.trim(),
      );
      if (mounted) {
        setState(() => _result = res);
        final score = (res['risk_score'] as num?)?.toInt() ?? 0;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            backgroundColor: score >= 60 ? _red : _green,
            content: Text(score >= 60
                ? 'High scam risk ($score/100) — do not pay or share OTP/PIN.'
                : 'Analysis complete: $score/100 risk.'),
          ),
        );
      }
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _activateProtection() async {
    final res = _result;
    if (res == null) return;
    setState(() => _activating = true);
    try {
      final upis = (res['suspect_upi_ids'] as List<dynamic>?) ?? [];
      await widget.api.activateEmergency(
        reason: 'Scam conversation detected: ${res['verdict']}',
        conversationAnalysisId: res['analysis_id'] as String?,
        targetUpi: upis.isNotEmpty ? upis.first as String : null,
      );
      widget.onProtectionActivated?.call();
      if (mounted) {
        Navigator.of(context).pop();
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            backgroundColor: _red,
            duration: Duration(seconds: 5),
            content: Text('Emergency Protection activated. Simulated outgoing payments are paused.'),
          ),
        );
      }
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _activating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final result = _result;
    final highlights = (result?['highlights'] as List<dynamic>?) ?? [];
    final tactics = (result?['tactics'] as List<dynamic>?) ?? [];
    final guidance = (result?['safety_guidance'] as List<dynamic>?) ?? [];
    final score = (result?['risk_score'] as num?)?.toInt() ?? 0;

    return Container(
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
      ),
      child: DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.92,
        minChildSize: 0.6,
        maxChildSize: 0.96,
        builder: (_, scrollCtrl) => ListView(
          controller: scrollCtrl,
          padding: EdgeInsets.only(
            left: 20, right: 20, top: 14,
            bottom: MediaQuery.of(context).viewInsets.bottom + 28,
          ),
          children: [
            Center(
              child: Container(width: 38, height: 4,
                  decoration: BoxDecoration(color: _hairline, borderRadius: BorderRadius.circular(4))),
            ),
            const SizedBox(height: 16),
            _sectionTitle('AI Scam Conversation Detector', icon: Icons.message_outlined),
            const SizedBox(height: 4),
            const Text(
              'Paste a WhatsApp, SMS, or Telegram message. KAVACH explains exactly which words and sentences show manipulation.',
              style: TextStyle(fontSize: 12.5, color: _secondary, height: 1.4),
            ),
            const SizedBox(height: 14),

            // Channel selector
            Wrap(
              spacing: 8,
              children: ['whatsapp', 'sms', 'telegram', 'other'].map((c) {
                final selected = c == _channel;
                return ChoiceChip(
                  label: Text(c.toUpperCase(), style: TextStyle(
                      fontSize: 11, fontWeight: FontWeight.w700,
                      color: selected ? Colors.white : _secondary)),
                  selected: selected,
                  showCheckmark: false,
                  selectedColor: _red,
                  backgroundColor: _surface,
                  shape: const StadiumBorder(),
                  onSelected: (_) => setState(() => _channel = c),
                );
              }).toList(),
            ),
            const SizedBox(height: 10),

            TextField(
              controller: _messageCtrl,
              maxLines: 6,
              decoration: InputDecoration(
                hintText: 'Paste suspicious message here…',
                hintStyle: const TextStyle(color: _secondary, fontSize: 13.5),
                filled: true,
                fillColor: _surface,
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(16),
                  borderSide: BorderSide.none,
                ),
              ),
              style: const TextStyle(fontSize: 13.5, color: _ink),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _senderCtrl,
              decoration: InputDecoration(
                hintText: 'Sender name / number (optional)',
                hintStyle: const TextStyle(color: _secondary, fontSize: 12.5),
                filled: true,
                fillColor: _surface,
                contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(14),
                  borderSide: BorderSide.none,
                ),
              ),
              style: const TextStyle(fontSize: 13, color: _ink),
            ),

            if (_samples.isNotEmpty) ...[
              const SizedBox(height: 10),
              const Text('Quick demo samples', style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600, color: _secondary)),
              const SizedBox(height: 6),
              SizedBox(
                height: 34,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  itemCount: _samples.length,
                  separatorBuilder: (_, __) => const SizedBox(width: 8),
                  itemBuilder: (_, i) {
                    final s = _samples[i] as Map<String, dynamic>;
                    return ActionChip(
                      label: Text('${s['title']}', style: const TextStyle(fontSize: 11, color: _ink)),
                      backgroundColor: _surface,
                      shape: const StadiumBorder(),
                      onPressed: () => _analyze(
                        text: '${s['message']}',
                        channel: '${s['channel'] ?? 'whatsapp'}',
                      ),
                    );
                  },
                ),
              ),
            ],

            if (_error != null) ...[
              const SizedBox(height: 8),
              Text(_error!, style: const TextStyle(fontSize: 12, color: _red)),
            ],

            const SizedBox(height: 14),
            SizedBox(
              width: double.infinity,
              height: 46,
              child: FilledButton.icon(
                style: FilledButton.styleFrom(
                  backgroundColor: _red,
                  shape: const StadiumBorder(),
                  elevation: 0,
                ),
                onPressed: _busy ? null : () => _analyze(),
                icon: const Icon(Icons.auto_awesome_outlined, size: 18),
                label: Text(_busy ? 'Analysing…' : 'Analyse Conversation',
                    style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w600)),
              ),
            ),

            if (result != null) ...[
              const SizedBox(height: 20),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: score >= 60 ? const Color(0xFFFFE5E5) : _surface,
                  borderRadius: BorderRadius.circular(18),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.baseline,
                      textBaseline: TextBaseline.alphabetic,
                      children: [
                        Text('$score', style: TextStyle(fontSize: 36, fontWeight: FontWeight.w800, color: _scoreColor(score))),
                        const Text(' / 100', style: TextStyle(fontSize: 14, color: _secondary)),
                        const Spacer(),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                          decoration: BoxDecoration(
                            color: Colors.white,
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: Text('${result['risk_category']}',
                              style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: _scoreColor(score))),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text('${result['verdict']}',
                        style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700, color: _scoreColor(score))),
                    const SizedBox(height: 6),
                    Text('${result['summary']}', style: const TextStyle(fontSize: 12.5, color: _ink, height: 1.45)),
                  ],
                ),
              ),

              const SizedBox(height: 16),
              _sectionTitle('Highlighted Message', icon: Icons.highlight_outlined),
              const SizedBox(height: 8),
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(color: _surface, borderRadius: BorderRadius.circular(16)),
                child: Text.rich(
                  TextSpan(
                    style: const TextStyle(fontSize: 13, color: _ink, height: 1.5),
                    children: _highlightedMessage(_messageCtrl.text, highlights),
                  ),
                ),
              ),

              if (highlights.isNotEmpty) ...[
                const SizedBox(height: 12),
                _sectionTitle('Exact Phrases & Why They Are Suspicious', icon: Icons.fact_check_outlined),
                const SizedBox(height: 8),
                ...highlights.take(12).map((h) {
                  final map = h as Map<String, dynamic>;
                  final color = _familyColor('${map['family'] ?? ''}');
                  return Container(
                    margin: const EdgeInsets.only(bottom: 8),
                    padding: const EdgeInsets.all(11),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: _hairline),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(children: [
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                            decoration: BoxDecoration(
                              color: color.withValues(alpha: 0.14),
                              borderRadius: BorderRadius.circular(8),
                            ),
                            child: Text('“${map['phrase']}”',
                                style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: color)),
                          ),
                          const SizedBox(width: 8),
                          Expanded(child: Text('${map['tactic']}',
                              style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: _secondary))),
                        ]),
                        const SizedBox(height: 5),
                        Text('${map['explanation']}',
                            style: const TextStyle(fontSize: 11.5, color: _ink, height: 1.35)),
                      ],
                    ),
                  );
                }),
              ],

              if (tactics.isNotEmpty) ...[
                const SizedBox(height: 8),
                const Text('Detected Tactics', style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700, color: _ink)),
                const SizedBox(height: 6),
                Wrap(spacing: 6, runSpacing: 6, children: tactics.map((t) {
                  final map = t as Map<String, dynamic>;
                  return Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                    decoration: BoxDecoration(color: _surface, borderRadius: BorderRadius.circular(10)),
                    child: Text('${map['tactic']} (${map['match_count']})',
                        style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: _ink)),
                  );
                }).toList()),
              ],

              const SizedBox(height: 14),
              _sectionTitle('Safety Guidance', icon: Icons.shield_outlined),
              const SizedBox(height: 6),
              ...guidance.take(4).map((g) => Padding(
                    padding: const EdgeInsets.only(bottom: 5),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.check_circle_outline, size: 15, color: _green),
                        const SizedBox(width: 7),
                        Expanded(child: Text('$g', style: const TextStyle(fontSize: 12, color: _ink, height: 1.35))),
                      ],
                    ),
                  )),

              const SizedBox(height: 14),
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: const Color(0xFFFFE5E5),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: const Row(
                  children: [
                    Icon(Icons.call, size: 18, color: _red),
                    SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Official India Cybercrime Helpline: 1930  ·  cybercrime.gov.in',
                        style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: _red),
                      ),
                    ),
                  ],
                ),
              ),

              if (score >= 60) ...[
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  height: 46,
                  child: FilledButton.icon(
                    style: FilledButton.styleFrom(
                      backgroundColor: _ink,
                      shape: const StadiumBorder(),
                      elevation: 0,
                    ),
                    onPressed: _activating ? null : _activateProtection,
                    icon: const Icon(Icons.warning_amber_rounded, size: 18),
                    label: Text(_activating ? 'Activating…' : 'Activate Emergency Protection',
                        style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600)),
                  ),
                ),
              ],
            ],
          ],
        ),
      ),
    );
  }
}

class EmergencyProtectionSheet extends StatefulWidget {
  const EmergencyProtectionSheet({
    super.key,
    required this.api,
    this.onChanged,
  });

  final KavachApi api;
  final VoidCallback? onChanged;

  @override
  State<EmergencyProtectionSheet> createState() => _EmergencyProtectionSheetState();
}

class _EmergencyProtectionSheetState extends State<EmergencyProtectionSheet> {
  Map<String, dynamic>? _status;
  Map<String, dynamic>? _report;
  final _reasonCtrl = TextEditingController(
      text: 'Suspected fraud or coercion — temporary safety freeze');
  int _duration = 30;
  bool _busy = false;
  String? _error;

  bool get _active => _status?['active'] == true;

  @override
  void initState() {
    super.initState();
    _loadStatus();
  }

  Future<void> _loadStatus() async {
    try {
      final st = await widget.api.emergencyStatus();
      if (mounted) {
        setState(() {
          _status = st;
          final sess = st['session'] as Map<String, dynamic>?;
          if (sess?['report'] != null) _report = sess!['report'] as Map<String, dynamic>;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    }
  }

  Future<void> _activate() async {
    setState(() { _busy = true; _error = null; });
    try {
      final res = await widget.api.activateEmergency(
        reason: _reasonCtrl.text.trim().isEmpty
            ? 'Suspected fraud — temporary safety freeze'
            : _reasonCtrl.text.trim(),
        durationMinutes: _duration,
      );
      if (mounted) {
        setState(() {
          _report = res['report'] as Map<String, dynamic>?;
          _status = {'active': true, 'session': res['session']};
        });
        widget.onChanged?.call();
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            backgroundColor: _red,
            duration: Duration(seconds: 5),
            content: Text('Emergency Protection ON — simulated outgoing payments are paused.'),
          ),
        );
        await _loadStatus();
      }
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _deactivate() async {
    setState(() { _busy = true; _error = null; });
    try {
      final sess = _status?['session'] as Map<String, dynamic>?;
      await widget.api.deactivateEmergency(sessionId: sess?['session_id'] as String?);
      if (mounted) {
        setState(() => _status = {'active': false});
        widget.onChanged?.call();
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            backgroundColor: _green,
            content: Text('Emergency Protection OFF — simulated outgoing payments resumed.'),
          ),
        );
      }
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _generateReport() async {
    setState(() { _busy = true; _error = null; });
    try {
      final res = await widget.api.generateEmergencyReport(reason: _reasonCtrl.text.trim());
      if (mounted) setState(() => _report = res['report'] as Map<String, dynamic>?);
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _copyReport() async {
    final text = _report?['complaint_text'] as String?;
    if (text == null) return;
    await Clipboard.setData(ClipboardData(text: text));
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Complaint draft copied to clipboard.')),
      );
    }
  }

  Widget _bulletList(List<dynamic> items, {Color dot = _red}) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: items.map((item) => Padding(
        padding: const EdgeInsets.only(bottom: 7),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: const EdgeInsets.only(top: 5),
              child: Container(width: 5, height: 5, decoration: BoxDecoration(color: dot, shape: BoxShape.circle)),
            ),
            const SizedBox(width: 9),
            Expanded(child: Text('$item', style: const TextStyle(fontSize: 12.5, color: _ink, height: 1.4))),
          ],
        ),
      )).toList(),
    );
  }

  @override
  Widget build(BuildContext context) {
    final sess = _status?['session'] as Map<String, dynamic>?;
    final resources = _status?['official_resources'] as Map<String, dynamic>? ?? {};
    final instructions = (_status?['instructions'] as List<dynamic>?) ?? [];
    final bankSteps = (resources['bank_steps'] as List<dynamic>?) ?? [];
    final report = _report;

    return Container(
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
      ),
      child: DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.92,
        minChildSize: 0.6,
        maxChildSize: 0.96,
        builder: (_, scrollCtrl) => ListView(
          controller: scrollCtrl,
          padding: EdgeInsets.only(left: 20, right: 20, top: 14,
              bottom: MediaQuery.of(context).viewInsets.bottom + 28),
          children: [
            Center(child: Container(width: 38, height: 4,
                decoration: BoxDecoration(color: _hairline, borderRadius: BorderRadius.circular(4)))),
            const SizedBox(height: 16),
            Row(children: [
              Container(
                width: 36, height: 36,
                decoration: const BoxDecoration(color: _red, shape: BoxShape.circle),
                child: const Icon(Icons.warning_amber_rounded, color: Colors.white, size: 20),
              ),
              const SizedBox(width: 10),
              const Expanded(child: Text('Emergency Protection Mode',
                  style: TextStyle(fontSize: 19, fontWeight: FontWeight.w700, color: _ink, letterSpacing: -0.4))),
            ]),
            const SizedBox(height: 4),
            const Text(
              'Pause simulated outgoing payments, get instant fraud-prevention steps, and prepare a cybercrime complaint.',
              style: TextStyle(fontSize: 12.5, color: _secondary, height: 1.4),
            ),
            const SizedBox(height: 14),

            if (_active)
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(color: _red, borderRadius: BorderRadius.circular(18)),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Row(children: [
                      Icon(Icons.pause_circle_filled, color: Colors.white, size: 20),
                      SizedBox(width: 8),
                      Text('PROTECTION ACTIVE — Payments Paused',
                          style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Colors.white)),
                    ]),
                    const SizedBox(height: 6),
                    Text('Session ${sess?['session_id'] ?? ''} · ${sess?['scope'] ?? 'user'} scope · expires ${('${sess?['expires_at'] ?? ''}').split('T').last.substring(0, 8)} UTC',
                        style: const TextStyle(fontSize: 11.5, color: Colors.white70)),
                    const SizedBox(height: 12),
                    SizedBox(
                      width: double.infinity,
                      height: 40,
                      child: FilledButton(
                        style: FilledButton.styleFrom(
                          backgroundColor: Colors.white,
                          foregroundColor: _red,
                          shape: const StadiumBorder(),
                          elevation: 0,
                        ),
                        onPressed: _busy ? null : _deactivate,
                        child: const Text('Deactivate Protection', style: TextStyle(fontWeight: FontWeight.w700)),
                      ),
                    ),
                  ],
                ),
              )
            else ...[
              TextField(
                controller: _reasonCtrl,
                decoration: InputDecoration(
                  labelText: 'Reason for emergency freeze',
                  labelStyle: const TextStyle(color: _secondary, fontSize: 12.5),
                  filled: true,
                  fillColor: _surface,
                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: BorderSide.none),
                ),
                style: const TextStyle(fontSize: 13, color: _ink),
              ),
              const SizedBox(height: 10),
              Row(children: [
                const Text('Pause for', style: TextStyle(fontSize: 13, color: _ink)),
                const SizedBox(width: 10),
                DropdownButton<int>(
                  value: _duration,
                  underline: const SizedBox.shrink(),
                  items: [5, 15, 30, 60, 120].map((d) =>
                      DropdownMenuItem<int>(value: d, child: Text('$d minutes'))).toList(),
                  onChanged: (v) => setState(() => _duration = v ?? 30),
                ),
              ]),
              const SizedBox(height: 10),
              SizedBox(
                width: double.infinity,
                height: 48,
                child: FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: _red, shape: const StadiumBorder(), elevation: 0),
                  onPressed: _busy ? null : _activate,
                  icon: const Icon(Icons.shield_outlined, size: 18),
                  label: Text(_busy ? 'Activating…' : 'Activate Emergency Protection',
                      style: const TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700)),
                ),
              ),
            ],

            if (_error != null) Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(_error!, style: const TextStyle(fontSize: 12, color: _red)),
            ),

            const SizedBox(height: 18),
            const Text('Immediate Instructions', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: _ink)),
            const SizedBox(height: 8),
            _bulletList(instructions.isEmpty
                ? const ['Stop all outgoing payments.', 'Do not share OTP, PIN, or CVV.', 'Dial 1930 or visit cybercrime.gov.in.']
                : instructions),

            const SizedBox(height: 10),
            const Text('Steps to Contact Your Bank', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: _ink)),
            const SizedBox(height: 8),
            _bulletList(bankSteps, dot: _green),

            const SizedBox(height: 10),
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: const Color(0xFFFFE5E5),
                borderRadius: BorderRadius.circular(16),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Official Indian Cybercrime Reporting',
                      style: TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700, color: _red)),
                  const SizedBox(height: 6),
                  const Text('24×7 Helpline: 1930',
                      style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: _ink)),
                  const Text('Portal: https://cybercrime.gov.in',
                      style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: _ink)),
                  const SizedBox(height: 6),
                  Text('${resources['disclaimer'] ?? ''}',
                      style: const TextStyle(fontSize: 10.5, color: _secondary, height: 1.35)),
                ],
              ),
            ),

            const SizedBox(height: 18),
            Row(
              children: [
                const Text('Suspicious Transaction Report',
                    style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: _ink)),
                const Spacer(),
                TextButton.icon(
                  onPressed: _busy ? null : _generateReport,
                  icon: const Icon(Icons.refresh, size: 15),
                  label: const Text('Generate'),
                ),
              ],
            ),
            if (report != null) ...[
              const SizedBox(height: 6),
              Row(children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                  decoration: BoxDecoration(color: _surface, borderRadius: BorderRadius.circular(8)),
                  child: Text('${report['report_id']}', style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: _ink)),
                ),
                const SizedBox(width: 8),
                Text('${report['transaction_count']} flagged · ₹${report['total_suspicious_amount']}',
                    style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600, color: _red)),
                const Spacer(),
                TextButton.icon(
                  onPressed: _copyReport,
                  icon: const Icon(Icons.copy, size: 14),
                  label: const Text('Copy'),
                ),
              ]),
              const SizedBox(height: 6),
              Container(
                constraints: const BoxConstraints(maxHeight: 230),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: _surface,
                  borderRadius: BorderRadius.circular(14),
                ),
                child: SingleChildScrollView(
                  child: Text('${report['complaint_text'] ?? ''}',
                      style: const TextStyle(fontSize: 10.5, fontFamily: 'monospace', color: _ink, height: 1.45)),
                ),
              ),
            ] else
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 8),
                child: Text('Activate protection or tap Generate to create a complaint draft.',
                    style: TextStyle(fontSize: 12, color: _secondary)),
              ),
          ],
        ),
      ),
    );
  }
}

class VoiceDetectorSheet extends StatefulWidget {
  const VoiceDetectorSheet({super.key, required this.api, this.onProtectionActivated});

  final KavachApi api;
  final VoidCallback? onProtectionActivated;

  @override
  State<VoiceDetectorSheet> createState() => _VoiceDetectorSheetState();
}

class _VoiceDetectorSheetState extends State<VoiceDetectorSheet> {
  final _transcriptCtrl = TextEditingController();
  final _callerCtrl = TextEditingController();
  List<dynamic> _samples = [];
  Map<String, dynamic>? _result;
  PlatformFile? _picked;
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadSamples();
  }

  Future<void> _loadSamples() async {
    try {
      final samples = await widget.api.voiceExamples();
      if (mounted) setState(() => _samples = samples);
    } catch (_) {}
  }

  Future<void> _pickFile() async {
    final res = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['wav', 'mp3', 'm4a', 'ogg', 'webm', 'txt', 'srt', 'vtt'],
      withData: true,
    );
    if (res != null && res.files.isNotEmpty) {
      setState(() {
        _picked = res.files.first;
        _error = null;
      });
    }
  }

  Future<void> _analyze({Map<String, dynamic>? sample}) async {
    if (sample == null && _picked == null && _transcriptCtrl.text.trim().length < 8) {
      setState(() => _error = 'Attach a recording/transcript file or paste the call transcript.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final Map<String, dynamic> res;
      if (sample != null) {
        res = await widget.api.analyzeVoiceTranscript(
          transcript: '${sample['transcript'] ?? ''}',
          caller: sample['caller'] as String?,
          durationSeconds: (sample['duration_seconds'] as num?)?.toDouble(),
        );
        setState(() {
          _transcriptCtrl.text = '${sample['transcript'] ?? ''}';
          _callerCtrl.text = '${sample['caller'] ?? ''}';
          _picked = null;
        });
      } else if (_picked != null) {
        res = await widget.api.analyzeVoiceFile(
          bytes: _picked!.bytes ?? [],
          filename: _picked!.name,
          transcript: _transcriptCtrl.text.trim(),
          caller: _callerCtrl.text.trim(),
        );
      } else {
        res = await widget.api.analyzeVoiceTranscript(
          transcript: _transcriptCtrl.text.trim(),
          caller: _callerCtrl.text.trim(),
        );
      }
      if (mounted) setState(() => _result = res);
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _activateProtection() async {
    final res = _result;
    if (res == null) return;
    setState(() => _busy = true);
    try {
      await widget.api.activateEmergency(
        reason: 'Suspicious voice call: ${res['verdict']}',
        voiceAnalysisId: res['analysis_id'] as String?,
      );
      widget.onProtectionActivated?.call();
      if (mounted) {
        Navigator.of(context).pop();
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            backgroundColor: _red,
            content: Text('Emergency Protection activated from voice call evidence.'),
          ),
        );
      }
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final result = _result;
    final highlights = (result?['highlights'] as List<dynamic>?) ?? [];
    final guidance = (result?['safety_guidance'] as List<dynamic>?) ?? [];
    final score = (result?['risk_score'] as num?)?.toInt() ?? 0;

    return Container(
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
      ),
      child: DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.92,
        minChildSize: 0.6,
        maxChildSize: 0.96,
        builder: (_, scrollCtrl) => ListView(
          controller: scrollCtrl,
          padding: EdgeInsets.only(
            left: 20, right: 20, top: 14,
            bottom: MediaQuery.of(context).viewInsets.bottom + 28,
          ),
          children: [
            Center(
              child: Container(width: 38, height: 4,
                  decoration: BoxDecoration(color: _hairline, borderRadius: BorderRadius.circular(4))),
            ),
            const SizedBox(height: 16),
            _sectionTitle('AI Voice Scam Detector', icon: Icons.mic_none_rounded),
            const SizedBox(height: 4),
            const Text(
              'Upload a call recording (plus transcript) or paste what the caller said. '
              'Every suspicious statement is highlighted with its timestamp.',
              style: TextStyle(fontSize: 12.5, color: _secondary, height: 1.4),
            ),
            const SizedBox(height: 16),
            OutlinedButton.icon(
              onPressed: _pickFile,
              icon: const Icon(Icons.attach_file, size: 16),
              label: Text(_picked == null
                  ? 'Attach audio / transcript file'
                  : 'Attached: ${_picked!.name}'),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: _callerCtrl,
              decoration: const InputDecoration(
                labelText: 'Caller ID / claimed identity (optional)',
                border: OutlineInputBorder(),
                isDense: true,
              ),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: _transcriptCtrl,
              maxLines: 5,
              decoration: const InputDecoration(
                labelText: 'Call transcript',
                hintText: 'Paste the phone conversation here…',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                onPressed: _busy ? null : () => _analyze(),
                icon: const Icon(Icons.shield_outlined, size: 17),
                label: Text(_busy ? 'Analysing…' : 'Analyse Voice Sample'),
                style: FilledButton.styleFrom(backgroundColor: _red),
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: 8),
              Text('$_error', style: const TextStyle(fontSize: 12, color: _red)),
            ],
            if (_samples.isNotEmpty) ...[
              const SizedBox(height: 16),
              const Text('Demo calls', style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, color: _secondary)),
              const SizedBox(height: 6),
              SizedBox(
                height: 38,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  itemCount: _samples.length,
                  separatorBuilder: (_, __) => const SizedBox(width: 8),
                  itemBuilder: (_, i) => ActionChip(
                    label: Text('${_samples[i]['title'] ?? 'Sample'}', style: const TextStyle(fontSize: 11.5)),
                    onPressed: _busy ? null : () => _analyze(sample: _samples[i] as Map<String, dynamic>),
                  ),
                ),
              ),
            ],
            if (result != null) ...[
              const SizedBox(height: 18),
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(color: _surface, borderRadius: BorderRadius.circular(16)),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Text('$score', style: TextStyle(fontSize: 34, fontWeight: FontWeight.w700, color: _scoreColor(score))),
                        const Text(' / 100', style: TextStyle(fontSize: 13, color: _secondary)),
                        const Spacer(),
                        if (score >= 60)
                          TextButton.icon(
                            onPressed: _busy ? null : _activateProtection,
                            icon: const Icon(Icons.warning_amber_rounded, size: 16),
                            label: const Text('Emergency Protection'),
                            style: TextButton.styleFrom(foregroundColor: _red),
                          ),
                      ],
                    ),
                    Text('${result['verdict'] ?? ''}', style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700)),
                    const SizedBox(height: 6),
                    Text('${result['summary'] ?? ''}', style: const TextStyle(fontSize: 12.5, color: _ink, height: 1.4)),
                  ],
                ),
              ),
              const SizedBox(height: 12),
              _sectionTitle('Highlighted Statements', icon: Icons.highlight_outlined),
              const SizedBox(height: 8),
              ...((result['sentences'] as List<dynamic>?) ?? []).map((s) {
                final map = s as Map<String, dynamic>;
                final text = '${map['text'] ?? ''}';
                final sScore = (map['risk_score'] as num?)?.toInt() ?? 0;
                return Container(
                  margin: const EdgeInsets.only(bottom: 8),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: _surface,
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Text(
                            map['timestamp_label'] != null ? 'At ${map['timestamp_label']}' : 'Statement',
                            style: const TextStyle(fontSize: 11, color: _secondary),
                          ),
                          const Spacer(),
                          Text('$sScore/100', style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700, color: _scoreColor(sScore))),
                        ],
                      ),
                      const SizedBox(height: 4),
                      RichText(
                        text: TextSpan(
                          style: const TextStyle(fontSize: 12.5, color: _ink, height: 1.45),
                          children: _highlightedMessage(text, highlights),
                        ),
                      ),
                    ],
                  ),
                );
              }),
              const SizedBox(height: 8),
              _sectionTitle('What To Do', icon: Icons.check_circle_outline),
              const SizedBox(height: 6),
              ...guidance.map((g) => Padding(
                padding: const EdgeInsets.only(bottom: 5),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Icon(Icons.check_circle_outline, size: 15, color: _green),
                    const SizedBox(width: 7),
                    Expanded(child: Text('$g', style: const TextStyle(fontSize: 12, color: _secondary))),
                  ],
                ),
              )),
              const Text('Official helpline: 1930 · cybercrime.gov.in',
                  style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w600, color: _red)),
            ],
          ],
        ),
      ),
    );
  }
}

class AgreementAnalyzerSheet extends StatefulWidget {
  const AgreementAnalyzerSheet({super.key, required this.api});

  final KavachApi api;

  @override
  State<AgreementAnalyzerSheet> createState() => _AgreementAnalyzerSheetState();
}

class _AgreementAnalyzerSheetState extends State<AgreementAnalyzerSheet> {
  final _textCtrl = TextEditingController();
  final _appCtrl = TextEditingController();
  List<dynamic> _samples = [];
  Map<String, dynamic>? _result;
  PlatformFile? _picked;
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadSamples();
  }

  Future<void> _loadSamples() async {
    try {
      final samples = await widget.api.agreementExamples();
      if (mounted) setState(() => _samples = samples);
    } catch (_) {}
  }

  Future<void> _pickFile() async {
    final res = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['pdf', 'docx', 'txt', 'md'],
      withData: true,
    );
    if (res != null && res.files.isNotEmpty) {
      setState(() {
        _picked = res.files.first;
        _error = null;
      });
    }
  }

  Future<void> _analyze({Map<String, dynamic>? sample}) async {
    if (sample == null && _picked == null && _textCtrl.text.trim().length < 20) {
      setState(() => _error = 'Upload a loan agreement or paste at least 20 characters.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final Map<String, dynamic> res;
      if (sample != null) {
        res = await widget.api.analyzeAgreementText(
          text: '${sample['text'] ?? ''}',
          filename: sample['filename'] as String?,
          appName: sample['app_name'] as String?,
        );
        setState(() {
          _textCtrl.text = '${sample['text'] ?? ''}';
          _appCtrl.text = '${sample['app_name'] ?? ''}';
          _picked = null;
        });
      } else if (_picked != null) {
        res = await widget.api.analyzeAgreementFile(
          bytes: _picked!.bytes ?? [],
          filename: _picked!.name,
          appName: _appCtrl.text.trim(),
        );
      } else {
        res = await widget.api.analyzeAgreementText(
          text: _textCtrl.text.trim(),
          appName: _appCtrl.text.trim(),
        );
      }
      if (mounted) setState(() => _result = res);
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final result = _result;
    final fields = (result?['fields'] as Map<String, dynamic>?) ?? {};
    final highlights = (result?['highlights'] as List<dynamic>?) ?? [];
    final score = (result?['risk_score'] as num?)?.toInt() ?? 0;
    final comp = fields['amount_comparison'] as Map<String, dynamic>?;

    return Container(
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
      ),
      child: DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.92,
        minChildSize: 0.6,
        maxChildSize: 0.96,
        builder: (_, scrollCtrl) => ListView(
          controller: scrollCtrl,
          padding: EdgeInsets.only(
            left: 20, right: 20, top: 14,
            bottom: MediaQuery.of(context).viewInsets.bottom + 28,
          ),
          children: [
            Center(
              child: Container(width: 38, height: 4,
                  decoration: BoxDecoration(color: _hairline, borderRadius: BorderRadius.circular(4))),
            ),
            const SizedBox(height: 16),
            _sectionTitle('Smart Loan Agreement Analyzer', icon: Icons.description_outlined),
            const SizedBox(height: 4),
            const Text(
              'Upload a PDF/DOCX/TXT loan agreement. Extracts actual interest rate, processing fee, '
              'hidden charges, repayment amount, late penalties, tenure and permissions.',
              style: TextStyle(fontSize: 12.5, color: _secondary, height: 1.4),
            ),
            const SizedBox(height: 16),
            OutlinedButton.icon(
              onPressed: _pickFile,
              icon: const Icon(Icons.attach_file, size: 16),
              label: Text(_picked == null ? 'Attach agreement (.pdf / .docx / .txt)' : 'Attached: ${_picked!.name}'),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: _appCtrl,
              decoration: const InputDecoration(
                labelText: 'Lender / app name (optional)',
                border: OutlineInputBorder(),
                isDense: true,
              ),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: _textCtrl,
              maxLines: 5,
              decoration: const InputDecoration(
                labelText: 'Or paste agreement clauses',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                onPressed: _busy ? null : () => _analyze(),
                icon: const Icon(Icons.search_rounded, size: 17),
                label: Text(_busy ? 'Extracting clauses…' : 'Analyse Agreement'),
                style: FilledButton.styleFrom(backgroundColor: _blue),
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: 8),
              Text('$_error', style: const TextStyle(fontSize: 12, color: _red)),
            ],
            if (_samples.isNotEmpty) ...[
              const SizedBox(height: 16),
              const Text('Sample agreements', style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, color: _secondary)),
              const SizedBox(height: 6),
              SizedBox(
                height: 38,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  itemCount: _samples.length,
                  separatorBuilder: (_, __) => const SizedBox(width: 8),
                  itemBuilder: (_, i) => ActionChip(
                    label: Text('${_samples[i]['title'] ?? 'Sample'}', style: const TextStyle(fontSize: 11.5)),
                    onPressed: _busy ? null : () => _analyze(sample: _samples[i] as Map<String, dynamic>),
                  ),
                ),
              ),
            ],
            if (result != null) ...[
              const SizedBox(height: 18),
              Container(
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(color: _surface, borderRadius: BorderRadius.circular(16)),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('$score', style: TextStyle(fontSize: 34, fontWeight: FontWeight.w700, color: _scoreColor(score))),
                    Text('${result['risk_category'] ?? ''} · ${result['app_name'] ?? ''}',
                        style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w700)),
                    const SizedBox(height: 6),
                    Text('${result['summary'] ?? ''}', style: const TextStyle(fontSize: 12.5, height: 1.4)),
                  ],
                ),
              ),
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  _fieldChip('Interest', fields['annual_interest_rate_pct'] != null ? '${fields['annual_interest_rate_pct']}% p.a.' : '—'),
                  _fieldChip('Processing fee', fields['processing_fee_amount'] != null ? '₹${fields['processing_fee_amount']}' : '—'),
                  _fieldChip('Repayment', fields['repayment_amount_value'] != null ? '₹${fields['repayment_amount_value']}' : '—'),
                  _fieldChip('Duration', fields['tenure_days'] != null ? '${fields['tenure_days']} days' : '—'),
                  if (comp != null) _fieldChip('Disbursed / Advertised', '₹${comp['disbursed']} / ₹${comp['advertised']}'),
                  _fieldChip('Hidden charges', '${((fields['hidden_charges'] as List<dynamic>?) ?? []).length}'),
                  _fieldChip('Late penalties', '${((fields['late_payment_penalties'] as List<dynamic>?) ?? []).length}'),
                  _fieldChip('Permissions', '${((fields['sensitive_permissions'] as List<dynamic>?) ?? []).length}'),
                ],
              ),
              const SizedBox(height: 14),
              _sectionTitle('Extracted Clauses', icon: Icons.highlight_outlined),
              const SizedBox(height: 8),
              ...highlights.map((h) {
                final map = h as Map<String, dynamic>;
                final level = '${map['risk_level'] ?? 'low'}';
                final color = level == 'high' ? _red : level == 'medium' ? _amber : _secondary;
                return Container(
                  margin: const EdgeInsets.only(bottom: 8),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(color: _surface, borderRadius: BorderRadius.circular(14)),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(child: Text('${map['label'] ?? ''}',
                              style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700))),
                          Text('${level.toUpperCase()} · p.${map['page'] ?? 1}',
                              style: TextStyle(fontSize: 10.5, fontWeight: FontWeight.w700, color: color)),
                        ],
                      ),
                      const SizedBox(height: 5),
                      RichText(
                        text: TextSpan(
                          style: const TextStyle(fontSize: 12, color: _ink, height: 1.4),
                          children: [TextSpan(
                            text: '${map['excerpt'] ?? ''}',
                            style: TextStyle(backgroundColor: color.withValues(alpha: 0.14)),
                          )],
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text('${map['explanation'] ?? ''}',
                          style: const TextStyle(fontSize: 11, color: _secondary)),
                    ],
                  ),
                );
              }),
              const SizedBox(height: 6),
              Text('${result['recommendation'] ?? ''}',
                  style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600, color: _ink)),
            ],
          ],
        ),
      ),
    );
  }

  Widget _fieldChip(String label, String value) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 7),
      decoration: BoxDecoration(color: _surface, borderRadius: BorderRadius.circular(12)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: const TextStyle(fontSize: 10.5, color: _secondary)),
          Text(value, style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700)),
        ],
      ),
    );
  }
}
