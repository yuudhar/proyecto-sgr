import 'package:flutter_test/flutter_test.dart';
import 'package:sgr_movil/api.dart';
import 'package:sgr_movil/main.dart';

void main() {
  testWidgets('La pantalla de ingreso pide usuario y clave', (tester) async {
    await tester.pumpWidget(const SgrMovil());
    expect(find.text('Ilustre Municipalidad de La Serena'), findsOneWidget);
    expect(find.text('Usuario o correo'), findsOneWidget);
    expect(find.text('Clave'), findsOneWidget);
    await tester.tap(find.text('Ingresar'));
    await tester.pump();
    expect(find.text('Escribe tu usuario.'), findsOneWidget);
    expect(find.text('Escribe tu clave.'), findsOneWidget);
  });

  test('La dirección antigua por HTTP del servidor oficial pasa a HTTPS', () {
    expect(servidorPorDefecto, 'https://32.198.200.215');
    expect(direccionServidor(null), servidorPorDefecto);
    expect(direccionServidor('  '), servidorPorDefecto);
    expect(direccionServidor('http://32.198.200.215'), servidorPorDefecto);
    expect(direccionServidor('http://32.198.200.215/'), servidorPorDefecto);
    expect(direccionServidor('https://18.209.183.50'), 'https://18.209.183.50');
    expect(direccionServidor('http://192.168.1.20:8000/'), 'http://192.168.1.20:8000');
  });
}
