# BuscaPro

BuscaPro es un catálogo local de productos para buscar coincidencias exactas, ordenar el inventario y actualizar registros desde la consola. El proyecto compara **búsqueda binaria con búsqueda lineal** y **Merge Sort con ordenación por inserción** sobre las mismas entradas.

## Archivos de entrega

- [Informe técnico en PDF](entrega/Informe-Final-BuscaPro.pdf)
- [Rúbrica de BuscaPro](entrega/Rubrica-BuscaPro.pdf)
- [Descargar video demostrativo en MP4](https://raw.githubusercontent.com/lhuamanih-sys/Actividad-Examen-Final-Proyecto-Final-/main/entrega/Video-BuscaPro.mp4)
- [Mediciones del experimento](resultados/tiempos.csv) y [efecto del orden de entrada](resultados/orden_de_entrada.csv)

## Cómo ejecutar el programa

Requiere Python 3.10 o posterior. No requiere compilación ni instalar paquetes. Desde la raíz del repositorio, ejecuta estos comandos. En Windows se puede usar `py` si `python` no está disponible.

```bash
python buscapro.py buscar codigo p-104
python buscapro.py buscar nombre "lapiz hb" "sin registro"
python buscapro.py buscar nombre "lapiz hb" --metodo lineal
python buscapro.py ordenar precio --metodo merge
python buscapro.py ordenar precio --metodo insercion
python buscapro.py filtrar --categoria Papeleria --min 3 --max 12.50
```

El catálogo predeterminado es `datos/productos.csv`. Cada registro contiene `codigo`, `nombre`, `categoria`, `precio` y `cantidad`. Los códigos son únicos y se comparan ignorando mayúsculas. Los nombres se comparan ignorando mayúsculas y tildes de las vocales. El rango de precios incluye ambos extremos. Los nombres repetidos y los empates de ordenación conservan su orden en el CSV.

Para probar escritura, copia `datos/productos.csv` a `catalogo_demo.csv` y ejecuta:

```bash
python buscapro.py --catalogo catalogo_demo.csv registrar P-109 --nombre Regla --categoria Papelería --precio 4.50 --cantidad 12
python buscapro.py --catalogo catalogo_demo.csv editar P-109 --cantidad 20
python buscapro.py --catalogo catalogo_demo.csv buscar codigo P-109
```

## Pruebas y mediciones

```bash
python -m unittest -v
python experimento.py --salida mediciones
```

El experimento genera catálogos de 100, 1 000 y 5 000 productos con la semilla 2026. Cada lote de búsqueda tiene 48 consultas con 24 nombres presentes y 24 ausentes. Se utilizan medianas de cinco repeticiones. El tiempo de construir el índice por nombre se informa por separado. Las ordenaciones devuelven una lista nueva en ambos casos y se comparan por precio. Los CSV en `resultados/` contienen las mediciones citadas en el informe. Los tiempos absolutos dependen del equipo y de la carga durante la ejecución.

## Archivos del programa

| Archivo | Contenido |
| --- | --- |
| `buscapro.py` | Algoritmos, carga, escritura y consola |
| `test_buscapro.py` | Pruebas unitarias y de integración por consola |
| `experimento.py` | Generación de entradas, validación y medición reproducible |
| `datos/productos.csv` | Catálogo de ejemplo de ocho productos |

Merge Sort y la búsqueda binaria siguen la estrategia Divide y Vencerás. Merge Sort ordena y combina dos mitades. La búsqueda binaria conserva solo la mitad del intervalo donde aún puede aparecer el inicio de un grupo. La búsqueda lineal resulta útil para consultas aisladas en un catálogo desordenado. Inserción aprovecha entradas pequeñas o casi ordenadas.
