// SGR móvil: el funcionario en terreno revisa sus compromisos y sube fotos como evidencia.
// La aprobación la hace Jefatura o Coordinación en la plataforma web; aquí se ve el resultado.
import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:image_picker/image_picker.dart';

import 'api.dart';

const vino = Color(0xFF920000);
const vinoOscuro = Color(0xFF6D0000);
const tinta = Color(0xFF26221F);
const papel = Color(0xFFF3F2EF);

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Api.instancia.cargar();
  runApp(const SgrMovil());
}

class SgrMovil extends StatelessWidget {
  const SgrMovil({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Municipalidad de La Serena',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: vino, primary: vino, surface: Colors.white),
        scaffoldBackgroundColor: papel,
        appBarTheme: const AppBarTheme(backgroundColor: vino, foregroundColor: Colors.white),
        filledButtonTheme: FilledButtonThemeData(
          style: FilledButton.styleFrom(backgroundColor: vino, minimumSize: const Size.fromHeight(48)),
        ),
        inputDecorationTheme: const InputDecorationTheme(border: OutlineInputBorder(), filled: true, fillColor: Colors.white),
      ),
      home: Api.instancia.conSesion ? const PantallaCompromisos() : const PantallaIngreso(),
    );
  }
}

void avisar(BuildContext context, String texto, {bool error = false}) {
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(
    content: Text(texto),
    backgroundColor: error ? const Color(0xFF92191A) : const Color(0xFF175C2D),
  ));
}

Future<void> volverAlIngreso(BuildContext context, {String? mensaje}) async {
  await Api.instancia.cerrarSesion();
  if (!context.mounted) return;
  Navigator.of(context).pushAndRemoveUntil(
    MaterialPageRoute(builder: (_) => PantallaIngreso(mensaje: mensaje)),
    (_) => false,
  );
}

// ---------------------------------------------------------------------------------------------------------------
// Ingreso
// ---------------------------------------------------------------------------------------------------------------
class PantallaIngreso extends StatefulWidget {
  const PantallaIngreso({super.key, this.mensaje});
  final String? mensaje;

  @override
  State<PantallaIngreso> createState() => _PantallaIngresoState();
}

class _PantallaIngresoState extends State<PantallaIngreso> {
  final _form = GlobalKey<FormState>();
  final _usuario = TextEditingController();
  final _clave = TextEditingController();
  final _codigo = TextEditingController();
  final _servidor = TextEditingController(text: Api.instancia.servidor);
  bool _enviando = false, _verClave = false, _verServidor = false, _pideCodigo = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _error = widget.mensaje;
  }

  Future<void> _entrar() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _enviando = true;
      _error = null;
    });
    try {
      await Api.instancia.iniciarSesion(_servidor.text, _usuario.text, _clave.text, codigo: _codigo.text);
      if (!mounted) return;
      Navigator.of(context).pushReplacement(MaterialPageRoute(builder: (_) => const PantallaCompromisos()));
    } on ApiError catch (e) {
      setState(() {
        _error = e.mensaje;
        if (e.requiereCodigo) {
          _pideCodigo = true;
          _codigo.clear();
        }
      });
    } finally {
      if (mounted) setState(() => _enviando = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Form(
                key: _form,
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Container(
                    padding: const EdgeInsets.all(20),
                    decoration: BoxDecoration(color: vino, borderRadius: BorderRadius.circular(12)),
                    child: Column(children: [
                      Image.asset('assets/escudo-la-serena.png', height: 96, semanticLabel: 'Escudo de La Serena'),
                      const SizedBox(height: 8),
                      const Text('Ilustre Municipalidad de La Serena',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.bold)),
                      const SizedBox(height: 4),
                      const Text('Sistema de Gestión de Resultados (SGR)',
                          textAlign: TextAlign.center, style: TextStyle(color: Colors.white70)),
                    ]),
                  ),
                  const SizedBox(height: 24),
                  const Text('Ingresa con tu cuenta del SGR para ver tus compromisos y subir evidencias.',
                      style: TextStyle(color: tinta)),
                  const SizedBox(height: 16),
                  TextFormField(
                    controller: _usuario,
                    decoration: const InputDecoration(labelText: 'Usuario o correo', prefixIcon: Icon(Icons.person_outline)),
                    textInputAction: TextInputAction.next,
                    autofillHints: const [AutofillHints.username],
                    validator: (v) => (v ?? '').trim().isEmpty ? 'Escribe tu usuario.' : null,
                  ),
                  const SizedBox(height: 12),
                  TextFormField(
                    controller: _clave,
                    obscureText: !_verClave,
                    decoration: InputDecoration(
                      labelText: 'Clave',
                      prefixIcon: const Icon(Icons.lock_outline),
                      suffixIcon: IconButton(
                        tooltip: _verClave ? 'Ocultar clave' : 'Mostrar clave',
                        icon: Icon(_verClave ? Icons.visibility_off : Icons.visibility),
                        onPressed: () => setState(() => _verClave = !_verClave),
                      ),
                    ),
                    autofillHints: const [AutofillHints.password],
                    onFieldSubmitted: (_) => _entrar(),
                    validator: (v) => (v ?? '').isEmpty ? 'Escribe tu clave.' : null,
                  ),
                  if (_pideCodigo) ...[
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _codigo,
                      autofocus: true,
                      keyboardType: TextInputType.visiblePassword,
                      textCapitalization: TextCapitalization.characters,
                      maxLength: 12,
                      autofillHints: const [AutofillHints.oneTimeCode],
                      decoration: const InputDecoration(
                        labelText: 'Código de la app autenticadora',
                        helperText: 'Los 6 dígitos de tu app, o un código de respaldo si perdiste el celular.',
                        prefixIcon: Icon(Icons.shield_outlined),
                      ),
                      onFieldSubmitted: (_) => _entrar(),
                      validator: (v) {
                        final limpio = (v ?? '').replaceAll(RegExp(r'[\s-]'), '');
                        return RegExp(r'^(\d{6}|[A-Za-z0-9]{10})$').hasMatch(limpio)
                            ? null
                            : 'Escribe los 6 dígitos del código o un código de respaldo.';
                      },
                    ),
                  ],
                  if (_verServidor) ...[
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _servidor,
                      keyboardType: TextInputType.url,
                      decoration: const InputDecoration(labelText: 'Dirección del servidor', prefixIcon: Icon(Icons.dns_outlined)),
                      validator: (v) {
                        final t = (v ?? '').trim();
                        return t.isEmpty || t.startsWith('http://') || t.startsWith('https://')
                            ? null
                            : 'Empieza con http:// o https://';
                      },
                    ),
                  ],
                  if (_error != null) ...[
                    const SizedBox(height: 12),
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: const Color(0xFFFBE4E1),
                        border: Border.all(color: const Color(0xFFEEB7B2)),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Text(_error!, style: const TextStyle(color: Color(0xFF92191A))),
                    ),
                  ],
                  const SizedBox(height: 20),
                  FilledButton.icon(
                    onPressed: _enviando ? null : _entrar,
                    icon: _enviando
                        ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                        : const Icon(Icons.login),
                    label: Text(_enviando ? 'Ingresando…' : 'Ingresar'),
                  ),
                  TextButton(
                    onPressed: () => setState(() => _verServidor = !_verServidor),
                    child: Text(_verServidor ? 'Ocultar servidor' : 'Cambiar servidor'),
                  ),
                ]),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

// ---------------------------------------------------------------------------------------------------------------
// Mis compromisos
// ---------------------------------------------------------------------------------------------------------------
class Insignia extends StatelessWidget {
  const Insignia(this.texto, this.estado, {super.key});
  final String texto, estado;

  @override
  Widget build(BuildContext context) {
    final (fondo, letra) = switch (estado) {
      'fulfilled' || 'approved' => (const Color(0xFFE4F3E8), const Color(0xFF175C2D)),
      'rejected' => (const Color(0xFFFBE4E1), const Color(0xFF92191A)),
      'pending' || 'submitted' => (const Color(0xFFFCEFCF), const Color(0xFF6F4700)),
      _ => (const Color(0xFFF7ECEC), vinoOscuro),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(color: fondo, borderRadius: BorderRadius.circular(20)),
      child: Text(texto, style: TextStyle(color: letra, fontWeight: FontWeight.w600, fontSize: 12)),
    );
  }
}

class PantallaCompromisos extends StatefulWidget {
  const PantallaCompromisos({super.key});

  @override
  State<PantallaCompromisos> createState() => _PantallaCompromisosState();
}

class _PantallaCompromisosState extends State<PantallaCompromisos> with WidgetsBindingObserver {
  List<Compromiso>? _lista;
  String? _error;
  bool _cargando = true;
  final List<Novedad> _novedades = [];
  int _sinLeer = 0;
  int _vencidos = 0;
  int _porVencer = 0;
  Timer? _reloj;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _refrescar();
    _revisarNovedades();
    _reloj = Timer.periodic(const Duration(minutes: 1), (_) => _revisarNovedades());
  }

  @override
  void dispose() {
    _reloj?.cancel();
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState estado) {
    if (estado == AppLifecycleState.resumed) _revisarNovedades();
  }

  Future<void> _revisarNovedades() async {
    try {
      final n = await Api.instancia.novedades();
      if (!mounted) return;
      setState(() {
        _novedades.insertAll(0, n.lista);
        if (_novedades.length > 30) _novedades.removeRange(30, _novedades.length);
        _sinLeer += n.lista.length;
        _vencidos = n.vencidos;
        _porVencer = n.porVencer;
      });
      if (n.lista.isNotEmpty) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text(n.lista.length == 1 ? n.lista.first.texto : 'Tienes ${n.lista.length} novedades.'),
          action: SnackBarAction(label: 'Ver', onPressed: _verNovedades),
          duration: const Duration(seconds: 6),
        ));
        _refrescar();
      }
    } on ApiError catch (e) {
      if (e.sesionVencida && mounted) await volverAlIngreso(context, mensaje: e.mensaje);
    } catch (_) {
      // Sin conexión: se intenta de nuevo en el próximo minuto.
    }
  }

  void _verNovedades() {
    setState(() => _sinLeer = 0);
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (contexto) => SafeArea(
        child: _novedades.isEmpty
            ? const Padding(
                padding: EdgeInsets.all(24),
                child: Text('No hay novedades desde que abriste la app.', textAlign: TextAlign.center),
              )
            : ListView(shrinkWrap: true, children: [
                for (final n in _novedades)
                  ListTile(
                    leading: Icon(n.tipo == 'evidencia' ? Icons.fact_check_outlined : Icons.assignment_ind_outlined, color: vino),
                    title: Text(n.texto),
                    subtitle: Text([n.detalle, n.fecha].where((t) => t.isNotEmpty).join('\n')),
                    onTap: n.compromiso == null
                        ? null
                        : () async {
                            Navigator.of(contexto).pop();
                            await Navigator.of(context).push(
                                MaterialPageRoute(builder: (_) => PantallaCompromiso(id: n.compromiso!, titulo: 'Compromiso')));
                            _refrescar();
                          },
                  ),
              ]),
      ),
    );
  }

  Future<void> _refrescar() async {
    setState(() => _cargando = true);
    try {
      final lista = await Api.instancia.compromisos();
      if (!mounted) return;
      setState(() {
        _lista = lista;
        _error = null;
      });
    } on ApiError catch (e) {
      if (!mounted) return;
      if (e.sesionVencida) {
        await volverAlIngreso(context, mensaje: e.mensaje);
        return;
      }
      setState(() => _error = e.mensaje);
    } finally {
      if (mounted) setState(() => _cargando = false);
    }
  }

  Widget _tarjeta(Compromiso c) {
    return Card(
      child: InkWell(
        onTap: () async {
          await Navigator.of(context)
              .push(MaterialPageRoute(builder: (_) => PantallaCompromiso(id: c.id, titulo: c.solicitante)));
          _refrescar();
        },
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(child: Text('${c.tipo} · ${c.codigo}', style: const TextStyle(color: Colors.black54, fontSize: 12))),
              Insignia(c.estadoTexto, c.estado),
            ]),
            const SizedBox(height: 6),
            Text(c.solicitante, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
            if (c.descripcion.isNotEmpty) Text(c.descripcion, maxLines: 2, overflow: TextOverflow.ellipsis),
            const SizedBox(height: 6),
            Row(children: [
              const Icon(Icons.event, size: 16, color: Colors.black54),
              const SizedBox(width: 4),
              Text('Comprometido para el ${c.fechaComprometida}'),
            ]),
            const SizedBox(height: 4),
            Row(children: [
              const Icon(Icons.attach_file, size: 16, color: Colors.black54),
              const SizedBox(width: 4),
              Text(c.total == 0 ? 'Sin evidencias' : '${c.total} evidencia(s)${c.pendientes > 0 ? ' · ${c.pendientes} por revisar' : ''}'),
            ]),
          ]),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final persona = Api.instancia.persona;
    final lista = _lista;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Mis compromisos'),
        actions: [
          IconButton(
            tooltip: 'Novedades',
            onPressed: _verNovedades,
            icon: Badge(
              isLabelVisible: _sinLeer > 0,
              label: Text('$_sinLeer'),
              child: const Icon(Icons.notifications_outlined),
            ),
          ),
          IconButton(tooltip: 'Actualizar', icon: const Icon(Icons.refresh), onPressed: _cargando ? null : _refrescar),
          IconButton(
            tooltip: 'Cerrar sesión',
            icon: const Icon(Icons.logout),
            onPressed: () => volverAlIngreso(context, mensaje: 'Cerraste tu sesión.'),
          ),
        ],
        bottom: _cargando && lista != null
            ? const PreferredSize(preferredSize: Size.fromHeight(3), child: LinearProgressIndicator(minHeight: 3))
            : null,
      ),
      body: lista == null && _cargando
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: _refrescar,
              child: ListView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.all(12),
                children: [
                  if (persona != null)
                    Card(
                      child: ListTile(
                        leading: const CircleAvatar(backgroundColor: vino, child: Icon(Icons.person, color: Colors.white)),
                        title: Text(persona.nombre, style: const TextStyle(fontWeight: FontWeight.bold)),
                        subtitle: Text([persona.cargo, persona.delegacion].where((t) => t.isNotEmpty).join(' · ')),
                      ),
                    ),
                  if (_vencidos > 0 || _porVencer > 0)
                    Card(
                      color: _vencidos > 0 ? const Color(0xFFFBE9E7) : const Color(0xFFFFF8E1),
                      child: ListTile(
                        leading: Icon(_vencidos > 0 ? Icons.warning_amber_rounded : Icons.schedule, color: vino),
                        title: Text([
                          if (_vencidos > 0) '$_vencidos vencido(s)',
                          if (_porVencer > 0) '$_porVencer por vencer',
                        ].join(' · ')),
                        subtitle: const Text('Compromisos a tu cargo que necesitan atención.'),
                      ),
                    ),
                  if (_error != null)
                    Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(children: [
                        Text(_error!, textAlign: TextAlign.center),
                        const SizedBox(height: 8),
                        OutlinedButton(onPressed: _refrescar, child: const Text('Reintentar')),
                      ]),
                    ),
                  if (lista != null && lista.isEmpty)
                    const Padding(
                      padding: EdgeInsets.all(24),
                      child: Text('No tienes compromisos a tu cargo.', textAlign: TextAlign.center),
                    ),
                  for (final c in lista ?? <Compromiso>[]) _tarjeta(c),
                ],
              ),
            ),
    );
  }
}

// ---------------------------------------------------------------------------------------------------------------
// Un compromiso y sus evidencias
// ---------------------------------------------------------------------------------------------------------------
class PantallaCompromiso extends StatefulWidget {
  const PantallaCompromiso({super.key, required this.id, required this.titulo});
  final int id;
  final String titulo;

  @override
  State<PantallaCompromiso> createState() => _PantallaCompromisoState();
}

class _PantallaCompromisoState extends State<PantallaCompromiso> {
  Compromiso? _dato;
  String? _error;
  bool _cargando = true, _subiendo = false;

  @override
  void initState() {
    super.initState();
    _refrescar();
  }

  Future<void> _refrescar() async {
    setState(() => _cargando = true);
    try {
      final dato = await Api.instancia.compromiso(widget.id);
      if (!mounted) return;
      setState(() {
        _dato = dato;
        _error = null;
      });
    } on ApiError catch (e) {
      if (!mounted) return;
      if (e.sesionVencida) {
        await volverAlIngreso(context, mensaje: e.mensaje);
        return;
      }
      setState(() => _error = e.mensaje);
    } finally {
      if (mounted) setState(() => _cargando = false);
    }
  }

  Future<void> _subir(ImageSource origen) async {
    final foto = await ImagePicker().pickImage(source: origen, maxWidth: 1920, imageQuality: 80);
    if (foto == null) return;
    setState(() => _subiendo = true);
    try {
      final evidencia = await Api.instancia.subirEvidencia(widget.id, foto.path);
      if (!mounted) return;
      avisar(context, 'Evidencia ${evidencia.codigo} subida. Queda pendiente de revisión.');
      await _refrescar();
    } on ApiError catch (e) {
      if (!mounted) return;
      if (e.sesionVencida) {
        await volverAlIngreso(context, mensaje: e.mensaje);
        return;
      }
      avisar(context, e.mensaje, error: true);
    } finally {
      if (mounted) setState(() => _subiendo = false);
    }
  }

  Widget _dato2(IconData icono, String titulo, String valor) {
    if (valor.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(icono, size: 18, color: Colors.black54),
        const SizedBox(width: 8),
        Expanded(
          child: Text.rich(TextSpan(children: [
            TextSpan(text: '$titulo: ', style: const TextStyle(fontWeight: FontWeight.w600)),
            TextSpan(text: valor),
          ])),
        ),
      ]),
    );
  }

  List<Widget> _contenido(Compromiso c) {
    return [
      Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(child: Text('${c.tipo} · ${c.codigo}', style: const TextStyle(color: Colors.black54))),
              Insignia(c.estadoTexto, c.estado),
            ]),
            const SizedBox(height: 10),
            _dato2(Icons.person_outline, 'Solicitante', c.solicitante),
            _dato2(Icons.notes, 'Qué se comprometió', c.descripcion),
            _dato2(Icons.place_outlined, 'Territorio', c.territorio),
            _dato2(Icons.event, 'Fecha comprometida', c.fechaComprometida),
            if (c.atencion != null)
              _dato2(Icons.support_agent, 'Atención', '${c.atencion!['codigo']} del ${c.atencion!['fecha']}'),
          ]),
        ),
      ),
      const SizedBox(height: 8),
      if (c.puedeSubir) ...[
        FilledButton.icon(
          onPressed: _subiendo ? null : () => _subir(ImageSource.camera),
          icon: _subiendo
              ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
              : const Icon(Icons.photo_camera),
          label: Text(_subiendo ? 'Subiendo…' : 'Tomar foto de evidencia'),
        ),
        const SizedBox(height: 8),
        OutlinedButton.icon(
          onPressed: _subiendo ? null : () => _subir(ImageSource.gallery),
          icon: const Icon(Icons.photo_library_outlined),
          label: const Text('Elegir de la galería'),
          style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(48), foregroundColor: vino),
        ),
      ] else
        const Card(
          child: Padding(
            padding: EdgeInsets.all(14),
            child: Text('Este compromiso no tiene una atención asociada, así que no recibe evidencias desde la app.'),
          ),
        ),
      const SizedBox(height: 16),
      Text('Evidencias (${c.evidencias.length})', style: Theme.of(context).textTheme.titleMedium),
      const SizedBox(height: 6),
      if (c.evidencias.isEmpty) const Padding(padding: EdgeInsets.all(8), child: Text('Todavía no hay evidencias.')),
      for (final e in c.evidencias)
        Card(
          child: ListTile(
            leading: Icon(
              e.estado == 'approved' ? Icons.check_circle : (e.estado == 'rejected' ? Icons.cancel : Icons.hourglass_top),
              color: e.estado == 'approved'
                  ? const Color(0xFF175C2D)
                  : (e.estado == 'rejected' ? const Color(0xFF92191A) : const Color(0xFF6F4700)),
            ),
            title: Text(e.codigo),
            subtitle: Text(['Subida el ${e.subida}', if (e.observacion.isNotEmpty) 'Revisión: ${e.observacion}'].join('\n')),
            trailing: Insignia(e.estadoTexto, e.estado),
            isThreeLine: e.observacion.isNotEmpty,
          ),
        ),
    ];
  }

  @override
  Widget build(BuildContext context) {
    final c = _dato;
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.titulo),
        actions: [
          IconButton(tooltip: 'Actualizar', icon: const Icon(Icons.refresh), onPressed: _cargando ? null : _refrescar),
        ],
        bottom: _cargando && c != null
            ? const PreferredSize(preferredSize: Size.fromHeight(3), child: LinearProgressIndicator(minHeight: 3))
            : null,
      ),
      body: c == null && _cargando
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: _refrescar,
              child: ListView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.all(12),
                children: [
                  if (_error != null) Padding(padding: const EdgeInsets.all(12), child: Text(_error!, textAlign: TextAlign.center)),
                  if (c != null) ..._contenido(c),
                ],
              ),
            ),
    );
  }
}
