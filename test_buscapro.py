from decimal import Decimal
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from buscapro import (
    CATALOGO_PREDETERMINADO, Catalogo, bloquear_edicion, cargar_productos,
    merge_sort, modificar_catalogo, orden_por_insercion,
)


class MergeSortTests(unittest.TestCase):
    def test_lista_vacia_y_lista_unitaria(self):
        clave = lambda elemento: elemento
        self.assertEqual(merge_sort([], clave), [])
        self.assertEqual(merge_sort([7], clave), [7])

    def test_estabilidad_y_lista_original(self):
        entrada = [(3, 'A'), (2, 'B'), (3, 'C'), (1, 'D')]
        copia = entrada.copy()
        esperado = [(1, 'D'), (2, 'B'), (3, 'A'), (3, 'C')]
        self.assertEqual(merge_sort(entrada, lambda par: par[0]), esperado)
        self.assertEqual(entrada, copia)


class CatalogoTests(unittest.TestCase):
    def setUp(self):
        self.catalogo = Catalogo(cargar_productos(CATALOGO_PREDETERMINADO))

    def test_busqueda_por_codigo(self):
        for codigo in ('p-101', ' p-104 ', 'p-108'):
            with self.subTest(codigo=codigo):
                resultado = self.catalogo.buscar('codigo', codigo)
                self.assertEqual([producto.codigo for producto in resultado], [codigo.strip().upper()])

    def test_busqueda_por_nombre_repetido(self):
        resultado = self.catalogo.buscar('nombre', '  LAPIZ Hb  ')
        self.assertEqual([producto.codigo for producto in resultado], ['P-106', 'P-107'])

    def test_busqueda_exacta_y_sin_resultados(self):
        for codigo in ('P-000', 'P-104a', 'P-999'):
            with self.subTest(codigo=codigo):
                self.assertEqual(self.catalogo.buscar('codigo', codigo), [])
        self.assertEqual(self.catalogo.buscar('nombre', 'lapiz'), [])
        self.assertEqual(Catalogo([]).buscar('codigo', 'P-104'), [])

    def test_orden_numerico_y_empates_estables(self):
        resultado = self.catalogo.listar('precio')
        self.assertEqual([producto.codigo for producto in resultado], [
            'P-103', 'P-106', 'P-107', 'P-108', 'P-105', 'P-102', 'P-104', 'P-101',
        ])
        self.assertEqual(resultado[0].precio, Decimal('2.50'))

    def test_resultado_de_listar_no_modifica_el_indice(self):
        ordenados = self.catalogo.listar('codigo')
        ordenados.clear()
        self.assertEqual(self.catalogo.buscar('codigo', 'P-104')[0].codigo, 'P-104')

    def test_consulta_vacia(self):
        with self.assertRaisesRegex(ValueError, 'La consulta debe contener'):
            self.catalogo.buscar('nombre', ' ')


class CsvTests(unittest.TestCase):
    def test_rechaza_codigo_duplicado_y_precio_invalido(self):
        with TemporaryDirectory() as temporal:
            ruta = Path(temporal) / 'catalogo.csv'
            cabecera = 'codigo,nombre,categoria,precio,cantidad\n'
            ruta.write_text(cabecera + 'P-001,Cuaderno,A,4.00,2\np-001,Lápiz,A,2.00,2\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Código duplicado'):
                cargar_productos(ruta)
            ruta.write_text(cabecera + 'P-001,Cuaderno,A,NaN,2\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'no negativo y finito'):
                cargar_productos(ruta)


class ProyectoFinalTests(unittest.TestCase):
    def setUp(self):
        self.catalogo = Catalogo(cargar_productos(CATALOGO_PREDETERMINADO))

    def test_busquedas_equivalentes_para_coincidencias_y_ausencia(self):
        for criterio, texto in (('nombre', 'LAPIZ HB'), ('nombre', 'libro'), ('codigo', 'p-104')):
            with self.subTest(criterio=criterio, texto=texto):
                self.assertEqual(self.catalogo.buscar(criterio, texto, 'lineal'),
                                 self.catalogo.buscar(criterio, texto, 'binaria'))

    def test_ordenaciones_estables_y_equivalentes(self):
        for criterio in ('nombre', 'codigo', 'precio'):
            with self.subTest(criterio=criterio):
                self.assertEqual(self.catalogo.listar(criterio, 'insercion'),
                                 self.catalogo.listar(criterio, 'merge'))
        self.assertEqual(orden_por_insercion([], lambda x: x), [])

    def test_filtro_inclusivo_y_categoria_normalizada(self):
        resultado = self.catalogo.filtrar(' PAPELERIA ', Decimal('3'), Decimal('3.00'))
        self.assertEqual([producto.codigo for producto in resultado], ['P-106', 'P-107'])
        with self.assertRaisesRegex(ValueError, 'menor o igual'):
            self.catalogo.filtrar(minimo=Decimal('4'), maximo=Decimal('1'))

    def test_escritura_rechazada_con_bloqueo_o_codigo_duplicado(self):
        with TemporaryDirectory() as directorio:
            ruta = Path(directorio) / 'productos.csv'
            shutil.copyfile(CATALOGO_PREDETERMINADO, ruta)
            original = ruta.read_bytes()
            with bloquear_edicion(ruta):
                with self.assertRaisesRegex(ValueError, 'bloqueado'):
                    modificar_catalogo(ruta, 'editar', 'P-104', {'cantidad': '2'})
            with self.assertRaisesRegex(ValueError, 'Código duplicado'):
                modificar_catalogo(ruta, 'registrar', 'p-104', {})
            self.assertEqual(ruta.read_bytes(), original)

    def test_registro_edicion_y_busqueda_en_procesos_distintos(self):
        script = CATALOGO_PREDETERMINADO.parent.parent / 'buscapro.py'
        with TemporaryDirectory() as directorio:
            ruta = Path(directorio) / 'productos.csv'
            shutil.copyfile(CATALOGO_PREDETERMINADO, ruta)
            comando = [sys.executable, str(script), '--catalogo', str(ruta)]
            pasos = (
                ('registrar', 'P-109', '--nombre', 'Regla', '--categoria', 'Papelería',
                 '--precio', '4.50', '--cantidad', '12'),
                ('editar', 'p-109', '--cantidad', '20'),
                ('buscar', 'codigo', 'P-109'),
            )
            for paso in pasos:
                resultado = subprocess.run([*comando, *paso], check=True, capture_output=True,
                                           encoding='utf-8')
            self.assertIn('P-109 | Regla | Papelería | 4.50 | 20', resultado.stdout)
            self.assertEqual(len(cargar_productos(ruta)), 9)


if __name__ == '__main__':
    unittest.main()
