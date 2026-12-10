# SGR móvil

App Android del Sistema de Gestión de Resultados para el Funcionario en terreno. Usa la API `/api/v1/` del SGR
(ver la sección «App móvil y API» del README principal).

## Qué hace

1. Ingreso con el usuario y la clave del sistema. El token se guarda en el almacenamiento cifrado del teléfono.
2. «Mis compromisos»: los compromisos de los que la persona es responsable, los abiertos primero.
3. Detalle del compromiso: solicitante, qué se comprometió, territorio, fecha y atención de origen.
4. «Tomar foto de evidencia» o «Elegir de la galería»: la evidencia queda pendiente de revisión.
5. La Jefatura la aprueba o rechaza en la web; con Actualizar (o deslizando hacia abajo) la app muestra el resultado
   y la observación.

## Compilar

```bash
flutter pub get
flutter analyze
flutter test
flutter build apk --release   # build/app/outputs/flutter-apk/app-release.apk
```

La dirección del servidor por omisión está en `lib/api.dart` (`servidorPorDefecto`). En la pantalla de ingreso,
«Cambiar servidor» permite usar otra. Para probar con el teléfono conectado por USB al equipo de desarrollo:
`adb reverse tcp:8000 tcp:8000` y servidor `http://localhost:8000`.

## Archivos

| Archivo | Qué contiene |
|---|---|
| `lib/api.dart` | Cliente de la API: sesión, compromisos, subida de evidencias y mensajes de error |
| `lib/main.dart` | Pantallas de ingreso, lista de compromisos y detalle |
| `test/widget_test.dart` | Prueba de la pantalla de ingreso |
| `android/app/src/main/res/xml/network_security_config.xml` | HTTP sin cifrar solo hacia el servidor de la revisión y el equipo de desarrollo |
