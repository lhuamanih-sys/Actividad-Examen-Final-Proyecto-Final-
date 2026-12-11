"""Busca y ordena productos de un catálogo CSV."""

import argparse
import csv
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import NamedTemporaryFile
from unicodedata import normalize


@dataclass(frozen=True)
class Producto:
    codigo: str
    nombre: str
    categoria: str
    precio: Decimal
    cantidad: int


def clave_texto(texto):
    """Ignora mayúsculas, tildes y espacios en los extremos."""
    return normalize('NFC', texto.strip().casefold()).translate(TILDES)


def clave_codigo(codigo):
    return codigo.strip().casefold()


def merge_sort(elementos, clave):
    """Devuelve una lista ordenada, estable y sin modificar la original."""
    if len(elementos) <= 1:
        return list(elementos)

    mitad = len(elementos) // 2
    izquierda = merge_sort(elementos[:mitad], clave)
    derecha = merge_sort(elementos[mitad:], clave)
    return mezclar(izquierda, derecha, clave)


def mezclar(izquierda, derecha, clave):
    resultado = []
    i = j = 0
    while i < len(izquierda) and j < len(derecha):
        if clave(izquierda[i]) <= clave(derecha[j]):
            resultado.append(izquierda[i])
            i += 1
        else:
            resultado.append(derecha[j])
            j += 1
    resultado.extend(izquierda[i:])
    resultado.extend(derecha[j:])
    return resultado


def busqueda_binaria(ordenados, objetivo, clave):
    """Encuentra todas las coincidencias de una clave en una lista ordenada."""
    inicio, fin = 0, len(ordenados)
    while inicio < fin:
        medio = (inicio + fin) // 2
        if clave(ordenados[medio]) < objetivo:
            inicio = medio + 1
        else:
            fin = medio

    primero = inicio
    while inicio < len(ordenados) and clave(ordenados[inicio]) == objetivo:
        inicio += 1
    return ordenados[primero:inicio]


def busqueda_lineal(elementos, objetivo, clave):
    """Recorre el catálogo y devuelve todas las coincidencias, en orden de entrada."""
    return [elemento for elemento in elementos if clave(elemento) == objetivo]


def orden_por_insercion(elementos, clave):
    """Inserta cada elemento en el prefijo ordenado, conservando los empates."""
    ordenados = list(elementos)
    for i in range(1, len(ordenados)):
        actual = ordenados[i]
        valor = clave(actual)
        j = i - 1
        while j >= 0 and clave(ordenados[j]) > valor:
            ordenados[j + 1] = ordenados[j]
            j -= 1
        ordenados[j + 1] = actual
    return ordenados


CLAVES = {
    'codigo': lambda producto: clave_codigo(producto.codigo),
    'nombre': lambda producto: clave_texto(producto.nombre),
    'precio': lambda producto: producto.precio,
}
NORMALIZAR_BUSQUEDA = {'codigo': clave_codigo, 'nombre': clave_texto}
TILDES = str.maketrans('áéíóú', 'aeiou')
COLUMNAS = ('codigo', 'nombre', 'categoria', 'precio', 'cantidad')
METODOS_ORDEN = {'merge': merge_sort, 'insercion': orden_por_insercion}
CATALOGO_PREDETERMINADO = Path(__file__).resolve().parent / 'datos' / 'productos.csv'


def precio_valido(texto):
    try:
        precio = Decimal(texto)
    except InvalidOperation as error:
        raise ValueError('Precio inválido.') from error
    if not precio.is_finite() or precio < 0:
        raise ValueError('El precio debe ser no negativo y finito.')
    return precio


def crear_producto(codigo, nombre, categoria, precio, cantidad):
    codigo, nombre, categoria = (campo.strip() for campo in (codigo, nombre, categoria))
    if not all((codigo, nombre, categoria)):
        raise ValueError('El código, el nombre y la categoría son obligatorios.')
    try:
        unidades = int(cantidad)
    except ValueError as error:
        raise ValueError('La cantidad debe ser un entero no negativo.') from error
    if unidades < 0:
        raise ValueError('La cantidad debe ser un entero no negativo.')
    return Producto(codigo, nombre, categoria, precio_valido(precio), unidades)


def cargar_productos(ruta):
    productos = []
    codigos = set()
    with ruta.open(encoding='utf-8-sig', newline='') as archivo:
        filas = csv.DictReader(archivo, strict=True)
        cabecera = filas.fieldnames or []
        if set(cabecera) != set(COLUMNAS) or len(cabecera) != len(COLUMNAS):
            columnas = 'codigo, nombre, categoria, precio y cantidad'
            raise ValueError(f'El CSV debe contener las columnas {columnas}.')
        for fila in filas:
            try:
                if None in fila or any(not valor or not valor.strip() for valor in fila.values()):
                    raise ValueError('Hay campos vacíos o columnas adicionales.')
                producto = crear_producto(**fila)
                normalizado = clave_codigo(producto.codigo)
                if normalizado in codigos:
                    raise ValueError(f'Código duplicado: {producto.codigo}.')
                productos.append(producto)
                codigos.add(normalizado)
            except ValueError as error:
                raise ValueError(f'Línea {filas.line_num}: {error}') from error
    return productos


@contextmanager
def bloquear_edicion(ruta):
    bloqueo = ruta.with_name(ruta.name + '.bloqueo')
    try:
        archivo = bloqueo.open('x', encoding='utf-8')
    except FileExistsError as error:
        raise ValueError('El catálogo está bloqueado. Comprueba si hay otra edición en curso.') from error
    try:
        with archivo:
            yield
    finally:
        bloqueo.unlink()


def guardar_productos(ruta, productos):
    """Completa la escritura en un temporal antes de reemplazar el catálogo."""
    temporal = None
    try:
        with NamedTemporaryFile(mode='w', dir=ruta.parent, delete=False,
                                encoding='utf-8', newline='') as archivo:
            temporal = Path(archivo.name)
            escritor = csv.writer(archivo)
            escritor.writerow(COLUMNAS)
            for producto in productos:
                escritor.writerow(getattr(producto, campo) for campo in COLUMNAS)
        temporal.replace(ruta)
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)


def modificar_catalogo(ruta, accion, codigo, cambios):
    ruta = ruta.resolve()
    with bloquear_edicion(ruta):
        productos = cargar_productos(ruta)
        objetivo = clave_codigo(codigo)
        posicion = next((i for i, p in enumerate(productos) if clave_codigo(p.codigo) == objetivo), None)
        if accion == 'registrar':
            if posicion is not None:
                raise ValueError(f'Código duplicado: {codigo}.')
            nuevo = crear_producto(codigo, **cambios)
            productos.append(nuevo)
        else:
            if posicion is None:
                raise ValueError(f'No existe un producto con código {codigo}.')
            if not cambios:
                raise ValueError('Indica al menos un campo para editar.')
            anterior = productos[posicion]
            campos = {campo: getattr(anterior, campo) for campo in COLUMNAS[1:]}
            campos.update(cambios)
            nuevo = crear_producto(anterior.codigo, **campos)
            productos[posicion] = nuevo
        guardar_productos(ruta, productos)
    return nuevo


class Catalogo:
    def __init__(self, productos):
        self._productos = list(productos)
        self._ordenados = {}

    def _ordenar(self, criterio):
        if criterio not in self._ordenados:
            self._ordenados[criterio] = merge_sort(self._productos, CLAVES[criterio])
        return self._ordenados[criterio]

    def listar(self, criterio, metodo='merge'):
        if metodo == 'merge':
            return self._ordenar(criterio).copy()
        return METODOS_ORDEN[metodo](self._productos, CLAVES[criterio])

    def buscar(self, criterio, consulta, metodo='binaria'):
        objetivo = NORMALIZAR_BUSQUEDA[criterio](consulta)
        if not objetivo:
            raise ValueError('La consulta debe contener un nombre o un código.')
        if metodo == 'lineal':
            return busqueda_lineal(self._productos, objetivo, CLAVES[criterio])
        return busqueda_binaria(self._ordenar(criterio), objetivo, CLAVES[criterio])

    def filtrar(self, categoria=None, minimo=None, maximo=None):
        if minimo is not None and maximo is not None and minimo > maximo:
            raise ValueError('El precio mínimo debe ser menor o igual al máximo.')
        objetivo = None if categoria is None else clave_texto(categoria)
        if objetivo == '':
            raise ValueError('La categoría debe contener texto.')
        return [p for p in self._productos
                if (objetivo is None or clave_texto(p.categoria) == objetivo)
                and (minimo is None or p.precio >= minimo)
                and (maximo is None or p.precio <= maximo)]


def mostrar_productos(productos):
    if productos:
        print('Código | Nombre | Categoría | Precio | Cantidad')
    for producto in productos:
        print(f'{producto.codigo} | {producto.nombre} | {producto.categoria} | '
              f'{producto.precio:f} | {producto.cantidad}')


def main():
    parser = argparse.ArgumentParser(description='BuscaPro: búsqueda y ordenamiento de productos.')
    parser.add_argument('--catalogo', type=Path, default=CATALOGO_PREDETERMINADO,
                        help='ruta a un catálogo CSV, si se quiere usar uno diferente')
    acciones = parser.add_subparsers(dest='accion', required=True)
    buscar = acciones.add_parser('buscar', help='busca coincidencias exactas')
    buscar.add_argument('criterio', choices=NORMALIZAR_BUSQUEDA)
    buscar.add_argument('consultas', metavar='consulta', nargs='+')
    buscar.add_argument('--metodo', choices=('binaria', 'lineal'), default='binaria')
    ordenar = acciones.add_parser('ordenar', help='muestra el catálogo en orden ascendente')
    ordenar.add_argument('criterio', choices=CLAVES)
    ordenar.add_argument('--metodo', choices=METODOS_ORDEN, default='merge')
    filtrar = acciones.add_parser('filtrar', help='selecciona productos por categoría y precio')
    filtrar.add_argument('--categoria')
    filtrar.add_argument('--min', type=precio_valido, metavar='PRECIO')
    filtrar.add_argument('--max', type=precio_valido, metavar='PRECIO')
    for accion in ('registrar', 'editar'):
        modificar = acciones.add_parser(accion, help=f'{accion} un producto en el CSV')
        modificar.add_argument('codigo')
        for campo in COLUMNAS[1:]:
            modificar.add_argument(f'--{campo}', required=accion == 'registrar')
    args = parser.parse_args()

    try:
        ejecutar(args)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f'Error: {error}\n')


def ejecutar(args):
    if args.accion in ('registrar', 'editar'):
        cambios = {campo: getattr(args, campo) for campo in COLUMNAS[1:]
                   if getattr(args, campo) is not None}
        producto = modificar_catalogo(args.catalogo, args.accion, args.codigo, cambios)
        print(f'Catálogo actualizado: {producto.codigo}')
        mostrar_productos([producto])
        return

    catalogo = Catalogo(cargar_productos(args.catalogo))
    if args.accion == 'buscar':
        for consulta in args.consultas:
            productos = catalogo.buscar(args.criterio, consulta, args.metodo)
            print(f'Búsqueda por {args.criterio}: {consulta}')
            print(f'Coincidencias: {len(productos)}')
            if not productos:
                print('No se encontraron productos.')
            mostrar_productos(productos)
    elif args.accion == 'ordenar':
        productos = catalogo.listar(args.criterio, args.metodo)
        print(f'Orden ascendente por {args.criterio} | Productos: {len(productos)}')
        mostrar_productos(productos)
    else:
        productos = catalogo.filtrar(args.categoria, args.min, args.max)
        print(f'Productos filtrados: {len(productos)}')
        mostrar_productos(productos)


if __name__ == '__main__':
    main()
