"""Ejecutor de las pruebas automáticas (``TEST_RUNNER`` en settings).

Channels cierra la conexión a la base al terminar cada consulta que hace desde el WebSocket
(``channels.db.DatabaseSyncToAsync`` llama a ``close_old_connections``). En el servidor eso es lo correcto, pero en las
pruebas esa conexión es la que guarda la transacción temporal de cada prueba: con SQLite cerrarla no hace nada,
con MariaDB la cierra de verdad y las pruebas que vienen después encuentran la conexión caída («(2006)»,
«TransactionManagementError») y fallan en cadena. Mientras corren las pruebas, Channels no cierra la conexión; Django
la cierra igual al terminar. No cambia nada fuera de las pruebas.
"""
from django.test.runner import DiscoverRunner


def _sin_cerrar(**kwargs):
    return None


class SgrTestRunner(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        import channels.db

        self._cerrar_original = channels.db.close_old_connections
        channels.db.close_old_connections = _sin_cerrar

    def teardown_test_environment(self, **kwargs):
        import channels.db

        channels.db.close_old_connections = self._cerrar_original
        super().teardown_test_environment(**kwargs)
