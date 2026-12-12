import 'package:flutter_test/flutter_test.dart';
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
}
