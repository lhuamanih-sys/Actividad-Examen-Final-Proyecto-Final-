"""Experimento reproducible de búsqueda exacta y ordenación estable."""

import argparse
import csv
from decimal import Decimal
from math import ceil
from pathlib import Path
import platform
from random import Random
from statistics import median
from time import perf_counter_ns

from buscapro import (
    CLAVES, Producto, busqueda_binaria, busqueda_lineal, merge_sort, orden_por_insercion,
)

SEMILLA = 2026
CONSULTAS = 48
TAMANOS = (100, 1000, 5000)


def generar_productos(n, semilla):
    rng = Random(semilla)
    productos = [Producto(f'P-{i:06d}', f'Producto {i // 2:06d}', 'Pruebas',
                          Decimal(rng.randrange(100, 10100)).scaleb(-2), i % 31)
                 for i in range(n)]
    rng.shuffle(productos)
    return productos


def generar_consultas(n, semilla):
    rng = Random(semilla)
    nombres = [f'producto {rng.randrange((n + 1) // 2):06d}' for _ in range(CONSULTAS // 2)]
    nombres.extend(f'ausente {i:02d}' for i in range(CONSULTAS // 2))
    rng.shuffle(nombres)
    return nombres


def medir_pareja(primera, segunda, repeticiones):
    """Devuelve medianas en nanosegundos y alterna el orden de ejecución."""
    funciones = (primera, segunda)
    muestras = ([], [])
    for repeticion in range(repeticiones):
        for indice in (repeticion % 2, 1 - repeticion % 2):
            inicio = perf_counter_ns()
            funciones[indice]()
            muestras[indice].append(perf_counter_ns() - inicio)
    return tuple(median(tiempos) for tiempos in muestras)


def consultar_lote(algoritmo, productos, consultas):
    return [algoritmo(productos, objetivo, CLAVES['nombre']) for objetivo in consultas]


def llamadas_clave(algoritmo, productos, consultas):
    cuenta = 0

    def contar(producto):
        nonlocal cuenta
        cuenta += 1
        return CLAVES['nombre'](producto)

    for objetivo in consultas:
        algoritmo(productos, objetivo, contar)
    return cuenta / len(consultas)


def experimentar(n, semilla, repeticiones):
    productos = generar_productos(n, semilla)
    consultas = generar_consultas(n, semilla)
    por_nombre = merge_sort(productos, CLAVES['nombre'])
    por_precio = CLAVES['precio']

    def binaria():
        return consultar_lote(busqueda_binaria, por_nombre, consultas)

    def lineal():
        return consultar_lote(busqueda_lineal, productos, consultas)

    def indice():
        return merge_sort(productos, CLAVES['nombre'])

    def mezcla():
        return merge_sort(productos, por_precio)

    def insercion():
        return orden_por_insercion(productos, por_precio)

    # Se valida el resultado completo antes de medir. sorted sirve como oráculo experimental.
    if binaria() != lineal():
        raise RuntimeError(f'Las búsquedas difieren con n={n}.')
    mezcla_esperada = sorted(productos, key=por_precio)
    if mezcla() != mezcla_esperada or insercion() != mezcla_esperada:
        raise RuntimeError(f'Las ordenaciones difieren con n={n}.')

    t_bin, t_lin = medir_pareja(binaria, lineal, repeticiones)
    t_merge, t_ins = medir_pareja(mezcla, insercion, repeticiones)
    muestras_indice = []
    for _ in range(repeticiones):
        inicio = perf_counter_ns()
        indice()
        muestras_indice.append(perf_counter_ns() - inicio)
    t_indice = median(muestras_indice)
    bin_us = t_bin / (1000 * len(consultas))
    lin_us = t_lin / (1000 * len(consultas))
    diferencia_ns = (t_lin - t_bin) / len(consultas)
    return {
        'n': n, 'consultas_por_lote': len(consultas), 'repeticiones': repeticiones,
        'semilla': semilla, 'binaria_us': round(bin_us, 4), 'lineal_us': round(lin_us, 4),
        'claves_binaria': round(llamadas_clave(busqueda_binaria, por_nombre, consultas), 2),
        'claves_lineal': round(llamadas_clave(busqueda_lineal, productos, consultas), 2),
        'indice_nombre_ms': round(t_indice / 1_000_000, 4),
        'consultas_amortizacion': ceil(t_indice / diferencia_ns) if diferencia_ns > 0 else '',
        'merge_precio_ms': round(t_merge / 1_000_000, 4),
        'insercion_precio_ms': round(t_ins / 1_000_000, 4),
    }


def escenarios(n, semilla, repeticiones):
    datos = generar_productos(n, semilla)
    # Prepara precios distintos para que el orden inverso sea estrictamente decreciente.
    ordenados = [Producto(p.codigo, p.nombre, p.categoria, Decimal(i), p.cantidad)
                 for i, p in enumerate(datos)]
    invertidos = list(reversed(ordenados))
    for nombre, productos in (('ascendente', ordenados), ('descendente', invertidos)):
        merge, insercion = medir_pareja(
            lambda: merge_sort(productos, CLAVES['precio']),
            lambda: orden_por_insercion(productos, CLAVES['precio']), repeticiones,
        )
        yield {'n': n, 'entrada': nombre, 'merge_ms': round(merge / 1_000_000, 4),
               'insercion_ms': round(insercion / 1_000_000, 4)}


def escribir_csv(ruta, filas):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open('w', encoding='utf-8', newline='') as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=tuple(filas[0]), lineterminator='\n')
        escritor.writeheader()
        escritor.writerows(filas)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tamanos', nargs='+', type=int, default=TAMANOS)
    parser.add_argument('--semilla', type=int, default=SEMILLA)
    parser.add_argument('--repeticiones', type=int, default=5)
    parser.add_argument('--salida', type=Path, default=Path('resultados'))
    args = parser.parse_args()
    if min(args.tamanos) < 2 or args.repeticiones < 1:
        parser.error('Usa tamaños de al menos 2 y un número positivo de repeticiones.')

    print(f'Python {platform.python_version()} | {platform.system()} {platform.machine()}')
    print(f'Semilla {args.semilla} | {CONSULTAS} consultas por lote | {args.repeticiones} repeticiones')
    print('n | Binaria (µs) | Lineal (µs) | Merge Sort (ms) | Inserción (ms)', flush=True)
    resultados = []
    for n in args.tamanos:
        fila = experimentar(n, args.semilla, args.repeticiones)
        resultados.append(fila)
        print(f"{n} | {fila['binaria_us']:.2f} | {fila['lineal_us']:.2f} | "
              f"{fila['merge_precio_ms']:.3f} | {fila['insercion_precio_ms']:.3f}", flush=True)
    sensibilidad = list(escenarios(1000, args.semilla, args.repeticiones))
    escribir_csv(args.salida / 'tiempos.csv', resultados)
    escribir_csv(args.salida / 'orden_de_entrada.csv', sensibilidad)
    print('Verificación: búsquedas y ordenaciones equivalentes en todos los tamaños.')


if __name__ == '__main__':
    main()
