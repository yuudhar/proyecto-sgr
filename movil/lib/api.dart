// Cliente de la API del SGR (/api/v1/). Guarda el token y la dirección del servidor en el almacenamiento seguro
// del teléfono (Keystore de Android); cerrar sesión los borra.
import 'dart:convert';
import 'dart:io';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

const servidorPorDefecto = 'http://32.198.200.215';

class ApiError implements Exception {
  ApiError(this.mensaje, {this.estado = 0});
  final String mensaje;
  final int estado;
  bool get sesionVencida => estado == 401;
  @override
  String toString() => mensaje;
}

class Persona {
  Persona(Map<String, dynamic> j)
      : usuario = j['usuario'] ?? '',
        nombre = j['nombre'] ?? '',
        cargo = j['cargo'] ?? '',
        delegacion = j['delegacion'] ?? '';
  final String usuario, nombre, cargo, delegacion;
}

class Evidencia {
  Evidencia(Map<String, dynamic> j)
      : codigo = j['codigo'] ?? '',
        estado = j['estado'] ?? '',
        estadoTexto = j['estado_texto'] ?? '',
        subida = j['subida'] ?? '',
        observacion = j['observacion'] ?? '';
  final String codigo, estado, estadoTexto, subida, observacion;
}

class Compromiso {
  Compromiso(Map<String, dynamic> j)
      : id = j['id'],
        codigo = j['codigo'] ?? '',
        tipo = j['tipo'] ?? '',
        solicitante = j['solicitante'] ?? '',
        descripcion = j['descripcion'] ?? '',
        territorio = j['territorio'] ?? '',
        fechaComprometida = j['fecha_comprometida'] ?? '',
        estado = j['estado'] ?? '',
        estadoTexto = j['estado_texto'] ?? '',
        puedeSubir = j['puede_subir'] == true,
        pendientes = j['evidencias_pendientes'] ?? 0,
        total = j['evidencias_total'] ?? 0,
        atencion = j['atencion'] is Map ? Map<String, dynamic>.from(j['atencion']) : null,
        evidencias = (j['evidencias'] as List? ?? []).map((e) => Evidencia(Map<String, dynamic>.from(e))).toList();
  final int id;
  final String codigo, tipo, solicitante, descripcion, territorio, fechaComprometida, estado, estadoTexto;
  final bool puedeSubir;
  final int pendientes, total;
  final Map<String, dynamic>? atencion;
  final List<Evidencia> evidencias;
}

class Api {
  Api._();
  static final Api instancia = Api._();

  final _almacen = const FlutterSecureStorage();
  String servidor = servidorPorDefecto;
  String? _token;
  Persona? persona;

  bool get conSesion => _token != null;

  Future<void> cargar() async {
    servidor = await _almacen.read(key: 'servidor') ?? servidorPorDefecto;
    _token = await _almacen.read(key: 'token');
    final nombre = await _almacen.read(key: 'persona');
    if (nombre != null) persona = Persona(jsonDecode(nombre));
  }

  Uri _url(String ruta) => Uri.parse('${servidor.replaceAll(RegExp(r'/+$'), '')}/api/v1/$ruta');

  Map<String, String> get _cabeceras => {
        'Accept': 'application/json',
        if (_token != null) 'Authorization': 'Bearer $_token',
      };

  dynamic _leer(http.Response r) {
    dynamic cuerpo;
    try {
      cuerpo = jsonDecode(utf8.decode(r.bodyBytes));
    } catch (_) {
      cuerpo = null;
    }
    if (r.statusCode >= 200 && r.statusCode < 300) return cuerpo;
    final mensaje = cuerpo is Map && cuerpo['error'] is String
        ? cuerpo['error'] as String
        : 'El servidor respondió con un error (${r.statusCode}).';
    throw ApiError(mensaje, estado: r.statusCode);
  }

  Future<T> _conRed<T>(Future<T> Function() accion) async {
    try {
      return await accion().timeout(const Duration(seconds: 30));
    } on ApiError {
      rethrow;
    } on SocketException {
      throw ApiError('No hay conexión con el servidor. Revisa tu internet o la dirección del servidor.');
    } on HttpException {
      throw ApiError('No hay conexión con el servidor.');
    } on FormatException {
      throw ApiError('La dirección del servidor no es válida.');
    } catch (e) {
      if (e.toString().contains('TimeoutException')) {
        throw ApiError('El servidor tardó demasiado en responder. Inténtalo de nuevo.');
      }
      rethrow;
    }
  }

  Future<void> iniciarSesion(String direccion, String usuario, String clave) async {
    servidor = direccion.trim().isEmpty ? servidorPorDefecto : direccion.trim();
    final cuerpo = await _conRed(() async => _leer(await http.post(
          _url('sesion/'),
          headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
          body: jsonEncode({'usuario': usuario.trim(), 'clave': clave}),
        )));
    _token = cuerpo['token'];
    persona = Persona(Map<String, dynamic>.from(cuerpo['persona']));
    await _almacen.write(key: 'servidor', value: servidor);
    await _almacen.write(key: 'token', value: _token);
    await _almacen.write(key: 'persona', value: jsonEncode(cuerpo['persona']));
  }

  Future<void> cerrarSesion() async {
    _token = null;
    persona = null;
    await _almacen.delete(key: 'token');
    await _almacen.delete(key: 'persona');
  }

  Future<List<Compromiso>> compromisos() async {
    final cuerpo = await _conRed(() async => _leer(await http.get(_url('compromisos/'), headers: _cabeceras)));
    return (cuerpo['compromisos'] as List).map((c) => Compromiso(Map<String, dynamic>.from(c))).toList();
  }

  Future<Compromiso> compromiso(int id) async {
    final cuerpo = await _conRed(() async => _leer(await http.get(_url('compromisos/$id/'), headers: _cabeceras)));
    return Compromiso(Map<String, dynamic>.from(cuerpo['compromiso']));
  }

  Future<Evidencia> subirEvidencia(int id, String ruta) async {
    final cuerpo = await _conRed(() async {
      final pedido = http.MultipartRequest('POST', _url('compromisos/$id/evidencias/'))
        ..headers.addAll(_cabeceras)
        ..files.add(await http.MultipartFile.fromPath('archivo', ruta));
      return _leer(await http.Response.fromStream(await pedido.send()));
    });
    return Evidencia(Map<String, dynamic>.from(cuerpo['evidencia']));
  }
}
