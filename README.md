# Kobe Web – Automatización E2E

## 📚 Índice

- [💬 Descripción](#-descripción)
- [📦 Requisitos previos](#-requisitos-previos)
- [📥 Clonar el proyecto](#-clonar-el-proyecto)
- [🔐 Variables de entorno](#-variables-de-entorno)
- [🧪 Flujos automatizados](#-flujos-automatizados)
- [🚀 Ejecutar la suite completa](#-ejecutar-la-suite-completa)
- [🎯 Ejecutar un flujo](#-ejecutar-un-flujo)
- [🛒 Producto de las compras](#-producto-de-las-compras)
- [🎟️ Cupones](#️-cupones)
- [📸 Evidencias y reportes](#-evidencias-y-reportes)
- [📁 Estructura del proyecto](#-estructura-del-proyecto)
- [👥 Nuevo integrante](#-nuevo-integrante)
- [📏 Reglas del proyecto](#-reglas-del-proyecto)
- [❓ FAQ](#-faq)

## 💬 Descripción

Pruebas end-to-end del e-commerce de **Kobe Sushi & Rolls (Ecuador)**: pedidos a domicilio y para recoger en el local
(«Pide y Retira»), como usuario registrado y como usuario anónimo, con pago en efectivo (valor exacto o con cambio) y
con tarjeta (Nuvei/Paymentez, en sandbox). También cubre el login con OTP, la gestión de datos de facturación y
direcciones en el perfil y la aplicación de cupones (descuento, envío gratis y producto gratis).

Hecho con **Python + Playwright + pytest**. Cada flujo es un script autónomo que se puede correr solo o como parte de
la suite, y deja evidencias (capturas, video, trace y reporte HTML) de cada ejecución.

## 📦 Requisitos previos

Instala **Python 3.10 o superior** desde [python.org](https://www.python.org/downloads/) y **Git**.

Verifica las versiones:

```powershell
python --version
git --version
```

Versiones con las que se ejecutó la suite: Python 3.15, pytest 9.2.0 y Playwright 1.65.

## 📥 Clonar el proyecto

```powershell
git clone https://github.com/danieldeyan05/qa_automation_kobe_web.git
```

Ve al directorio del proyecto:

```powershell
cd .\qa_automation_kobe_web
```

Crea y activa el entorno virtual:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Instala las dependencias y el navegador de Playwright:

```powershell
pip install -r requirements.txt
python -m playwright install chromium
```

## 🔐 Variables de entorno

El repositorio trae el archivo **`.env.example`**: es una plantilla con todas las variables. Para usarla:

1. **Copia `.env.example` y ponle de nombre `.env`** (en la misma carpeta, la raíz del proyecto):

   ```powershell
   copy .env.example .env
   ```

2. **Abre el `.env` y completa los valores** después de cada `=`, según las tablas de abajo.

3. Guarda el archivo. El `.env.example` no se toca: queda como plantilla para el siguiente integrante.

> ⚠️ El `.env` **nunca** se sube al repositorio (está en `.gitignore`): ahí van tus credenciales. Por eso el
> repositorio solo trae la plantilla `.env.example` y cada persona crea su propio `.env`.

Una variable presente pero **vacía** en el `.env` cuenta como no definida: se usa el valor por defecto del script.

### Obligatorias: datos de las cuentas y servicios de prueba

Sin estas, los flujos no pueden iniciar sesión ni pagar.

| Variable | Qué va |
|---|---|
| `KW_USUARIO_CORREO` | Correo de la cuenta **registrada** de pruebas en Kobe. Debe tener guardadas la dirección (`KW_DIRECCION_LISTA_REGISTRADO`, por defecto «TEST B») y los datos de facturación que usan los flujos registrados |
| `KW_GMAIL_CUENTA` | Buzón de Gmail donde llegan los códigos OTP de esa cuenta |
| `KW_GMAIL_APP_PASSWORD` | **Contraseña de aplicación** de Google de ese buzón (no la contraseña normal) |
| `KW_DOC_TIPO` · `KW_DOC_NUMERO` | Tipo y número de documento del comprador (checkout y facturación) |
| `KW_TARJETA_TITULAR` · `KW_TARJETA_NUMERO` · `KW_TARJETA_VENCE` · `KW_TARJETA_CVV` | Tarjeta de **pruebas** del sandbox de Nuvei/Paymentez (06R, 08R, 10R, 12R, 14R, 15R, 17R, 21A, 22A, 24A, 25A). Nunca una tarjeta real |

> Con `KW_MODO_OTP=manual` no hacen falta `KW_GMAIL_CUENTA` ni `KW_GMAIL_APP_PASSWORD`: el código se escribe por
> consola en cada login, así que necesitas acceso al buzón donde llega.

### Datos ficticios: los completas tú

| Variable | Qué va |
|---|---|
| `KW_REG_NOMBRE` · `KW_REG_APELLIDO` · `KW_REG_TELEFONO` · `KW_REG_FECHA_NACIMIENTO` | Datos para el registro (01R) y el comprador |
| `KW_INVITADO_*` | Comprador anónimo (20A–25A). Si se dejan vacías, se usan las `KW_REG_*` y `KW_USUARIO_CORREO` |
| `KW_DIRECCION_BUSQUEDA` · `KW_DIRECCION_REFERENCIA` · `KW_NOTA_ENTREGA` | Dirección y nota de entrega que usan los flujos a domicilio (la nota admite máximo 20 caracteres) |
| `KW_CUPON_DESCUENTO` · `KW_CUPON_FREE_DELIVERY` · `KW_CUPON_PRODUCTO` | Códigos de cupón de los flujos 07R–17R (ver [🎟️ Cupones](#️-cupones)) |

### Con valor por defecto: se pueden dejar como vienen

| Variable | Valor por defecto |
|---|---|
| `KW_MODO_OTP` | `gmail` si hay credenciales de Gmail; si no, `manual`. También existe `fijo` (`KW_OTP_FIJO`) |
| `KW_TIENDA_PICKUP`, `KW_BUSQUEDA_TIENDA_PICKUP` | Tienda `KOBE_LAB` |
| `KW_PUNTO_ENTREGA_CHECKOUT` | `KOBE LAB`: punto de entrega que se elige en el checkout |
| `KW_DIRECCION_LISTA_REGISTRADO` | `TEST B` (08R–12R usan «Predeterminado»): dirección guardada de la cuenta |
| `KW_PRODUCTO`, `KW_BEBIDA_PROMO` | `30 BOCADOS PROMO` y su bebida (ver [🛒 Producto de las compras](#-producto-de-las-compras)) |
| `KW_MONTO_EFECTIVO` | `25`: monto con el que se paga en los flujos de efectivo con cambio |
| `KW_OTP_TIMEOUT_S`, `KW_OTP_REMITENTE`, `KW_OTP_ASUNTO`, `KW_OTP_REGEX` | Cómo se busca el OTP en el buzón |
| `HEADLESS`, `KW_SLOWMO_MS` | `0`: navegador visible y sin pausas |

Al ejecutar un script o la suite se pregunta la URL. Enter usa la de desarrollo (`URL_DESARROLLO` en `config.py`).
En la suite se pregunta una sola vez.

## 🧪 Flujos automatizados

`R` = usuario registrado · `A` = usuario anónimo

| # | Script | Descripción |
|---|--------|-------------|
| | **👤 Registrado: Cuenta** | |
| 1 | `01R_login_no_registrado_web` | 🆕 Registro de una cuenta nueva con OTP |
| 2 | `02R_login_auth_flow_web` | 🔑 Inicio de sesión con OTP, validación del perfil y cierre de sesión |
| 3 | `03R_registrado_gestion_datos_facturacion_crear_editar_eliminar_web` | 🧾 Perfil › Datos de facturación: crear, editar y eliminar |
| 4 | `04R_registrado_gestionar_direcciones_crear_editar_eliminar_web` | 📍 Perfil › Dirección de entrega: crear, editar y eliminar |
| | **🛵 Registrado: Compra a domicilio** | |
| 5 | `05R_compra_registrado_delivery_pago_efectivo_cc_web` | Dirección guardada · 💵 efectivo con cambio |
| 6 | `06R_compra_registrado_delivery_pago_tarjeta_web` | Dirección guardada · consumidor final · 💳 tarjeta Nuvei |
| 7 | `07R_compra_registrado_delivery_pago_efectivo_monto_exacto_cupon_free_delivery_web` | 🎟️ Cupón de envío gratis · 💵 efectivo con el valor exacto |
| 8 | `08R_compra_registrado_delivery_pago_tarjeta_cupon_descuento_porcentual_web` | 🎟️ Cupón de descuento · factura predeterminada · 💳 tarjeta |
| 9 | `10R_compra_registrado_delivery_pago_tarjeta_cupon_descuento_monto_fijo_mas_free_delivery_web` | 🎟️ Descuento fijo + envío gratis · 💳 tarjeta |
| 10 | `12R_compra_registrado_delivery_pago_tarjeta_cupon_producto_gratis_mas_free_delivery_web` | 🎟️ Producto gratis + envío gratis · 💳 tarjeta |
| | **🏪 Registrado: Compra para recoger en el local** | |
| 11 | `13R_compra_registrado_pickup_pago_efectivo_me_web` | Facturación guardada · 💵 efectivo con el valor exacto |
| 12 | `14R_compra_registrado_pickup_pago_tarjeta_web` | Consumidor final · 💳 tarjeta Nuvei |
| 13 | `15R_compra_registrado_pickup_pago_tarjeta_cupon_descuento_monto_fijo_web` | 🎟️ Descuento fijo · 💳 tarjeta |
| 14 | `17R_compra_registrado_pickup_pago_tarjeta_cupon_producto_gratis_web` | 🎟️ Producto gratis · 💳 tarjeta |
| | **🕶️ Anónimo: Compra a domicilio** | |
| 15 | `20A_compra_anonimo_delivery_pago_efectivo_me_web` | 💵 efectivo con el valor exacto |
| 16 | `21A_compra_anonimo_delivery_pago_tarjeta_web` | 💳 tarjeta Nuvei |
| | **🕶️ Anónimo: Compra para recoger en el local** | |
| 17 | `23A_compra_anonimo_pickup_pago_efectivo_cc_web` | 💵 efectivo con cambio |
| 18 | `24A_compra_anonimo_pickup_pago_tarjeta_web` | Consumidor final · 💳 tarjeta Nuvei |
| | **🔀 Anónimo: Cambio de modo con productos en el carrito** | |
| 19 | `22A_compra_anonimo_pickup_a_delivery_pago_tarjeta_web` | Empieza en pickup, cambia a domicilio (vaciando el carrito) · 💳 tarjeta |
| 20 | `25A_compra_anonimo_delivery_a_pickup_pago_tarjeta_web` | Empieza a domicilio, cambia a pickup (vaciando el carrito) · 💳 tarjeta |

## 🚀 Ejecutar la suite completa

Corre los 20 flujos con pytest, en segundo plano. La URL se pregunta **una sola vez** al inicio:

```powershell
python 00_correr_todos_web.py
```

Opciones:

```powershell
python 00_correr_todos_web.py 07 08 20   # solo esos scripts (por número)
python 00_correr_todos_web.py --visible  # con ventana del navegador
python 00_correr_todos_web.py -x         # se detiene en el primer test que falle
```

Al terminar deja el informe `reporte.html` en la raíz y una carpeta de evidencias por cada flujo.

## 🎯 Ejecutar un flujo

Con ventana del navegador:

```powershell
python 20A_compra_anonimo_delivery_pago_efectivo_me_web.py
```

Con pytest:

```powershell
python -m pytest 20A_compra_anonimo_delivery_pago_efectivo_me_web.py
```

Al correr un script suelto se pregunta la URL y, en los registrados, cómo obtener el OTP (`[1]` manual, `[2]` Gmail).
Para no responder a mano:

```powershell
$env:HEADLESS = "1"; "1`n2`n" | python 07R_compra_registrado_delivery_pago_efectivo_monto_exacto_cupon_free_delivery_web.py
```

## 🛒 Producto de las compras

Todos los flujos compran por defecto **30 BOCADOS PROMO**, con las opciones obligatorias del combo («Elige 1»):
ROLLO KIOTO, ROLLO ACEVICHADO BY KOBE, ROLLO CALIFORNIA, una bebida, salsa, wasabi y palillos.

- `KW_PRODUCTO`: nombre del producto a comprar.
- `KW_BEBIDA_PROMO`: bebida del combo (`COCA COLA ORIGINAL 500 ML` por defecto; 10R usa `SPRITE 500 ML`).

Si el producto no está disponible, la tienda aparece cerrada («Tienda cerrada. Abre a las 07:00») o el sitio lo
bloquea, el flujo falla en el paso de abrir el producto.

## 🎟️ Cupones

Los flujos 07R–17R aplican cupones en el carrito. Los códigos salen del `.env`:

| Variable | Código por defecto | Efecto | Flujos |
|---|---|---|---|
| `KW_CUPON_FREE_DELIVERY` | `KOBEDLVSPARK` | Envío gratis | 07R, 10R, 12R |
| `KW_CUPON_DESCUENTO` | `DESC$5` | Descuento fijo de $5 | 08R, 10R, 15R |
| `KW_CUPON_PRODUCTO` | `SPARKCOCA100` | Producto gratis | 12R, 17R |

El flujo prueba primero el código escrito en el campo del carrito y, si falla, lo busca en «Mi billetera». Si el sitio
responde que el producto asociado al cupón ya no está disponible, el flujo se detiene con un mensaje claro: es un
problema de datos del ambiente, no del script.

## 📸 Evidencias y reportes

Cada ejecución crea la carpeta `evidencias/<script>_<fecha>/` con:

- Una captura por paso y `pasos.json` con el resultado de cada uno
- El video de la ejecución
- `trace.zip` si el flujo falla
- `reporte.html` autocontenido (capturas y video embebidos)

Cada corrida de pytest deja además UN solo informe en la raíz del proyecto: `reporte.html`, en HTML estático (dashboard
TRD Global). Trae la metadata de la ejecución, la tabla de pruebas y, por cada test, las capturas, el video y el trace
(si falló). Lo arma `conftest.py` y, al terminar, `generar_informe_estatico.py` lo convierte con el estilo de
`style.css`.

Para abrir el trace de un fallo:

```powershell
python -m playwright show-trace evidencias\<script>_<fecha>\trace.zip
```

## 📁 Estructura del proyecto

```
├── 00_correr_todos_web.py      Runner de la suite (una sola pregunta de URL, resumen por script)
├── 01R_… a 25A_…               Un flujo por archivo (título, datos y qué flujo llama)
├── r_flujos/                   Núcleo compartido de los flujos
│   ├── compra_delivery_efectivo.py  Pasos de compra: carrito, cupones, checkout, efectivo/tarjeta Nuvei y pedido
│   ├── login_auth_flow.py      Login con OTP
│   ├── login_no_registrado.py  Registro de cuenta nueva (01R)
│   ├── gestion_*.py            Facturación (03R) y direcciones (04R) del perfil
│   ├── ejecutor.py             Navegador, video, trace y reporte
│   ├── reporte.py              Rastreo de pasos y reporte HTML
│   ├── otp.py                  Lectura del OTP (manual / Gmail / fijo)
│   ├── entorno.py              Preguntas y variables de entorno
│   ├── pw_ui.py                Helpers de Playwright (clics verificados, reintentos)
│   └── ctx.py                  Constantes del script en curso
├── conftest.py                 Hooks del reporte, evidencias por test y aislamiento entre tests
├── generar_informe_estatico.py Convierte reporte.html a HTML estático (lo llama conftest.py)
├── reporte_dashboard.js        JS del reporte de pytest-html
├── style.css                   Estilos del reporte (TRD Global)
├── config.py · utils/          Soporte del conftest (URLs, rutas, OTP, sesión, helpers)
├── pytest.ini                  Configuración de pytest
├── requirements.txt
└── .env.example                Plantilla de variables de entorno
```

## 👥 Nuevo integrante

Después de clonar el repositorio y seguir [📥 Clonar el proyecto](#-clonar-el-proyecto), ten en cuenta lo que
**no** viene en el repositorio:

| No viene | Por qué | Qué hacer |
|---|---|---|
| `.env` | Tiene credenciales | Créalo copiando `.env.example` y complétalo según [🔐 Variables de entorno](#-variables-de-entorno) |
| Contraseña de aplicación de Gmail | Es personal de quien la generó | Usa la del buzón de pruebas o `KW_MODO_OTP=manual` y escribe el código por consola |
| `grabaciones/` | Traen datos reales de la cuenta de pruebas | Solo hacen falta para crear o corregir selectores: graba el flujo con `python -m playwright codegen <URL>` |
| `.auth/`, `.cache/`, `evidencias/` | Se generan al ejecutar | Nada |

Antes de la primera ejecución, verifica:

- **Que nadie más esté usando la misma cuenta de pruebas al mismo tiempo.** Los dos logins reciben OTP en el mismo
  buzón, 03R y 04R crean y eliminan datos del perfil, y los flujos registrados vacían el carrito de la cuenta.
- **Que la cuenta tenga guardada la dirección** de `KW_DIRECCION_LISTA_REGISTRADO` y datos de facturación a nombre del
  documento de `KW_DOC_NUMERO`.
- **Que el `.env` tenga la tarjeta de sandbox** (`KW_TARJETA_*`) si vas a correr los flujos con tarjeta.
- **Que la tienda esté abierta.** Fuera de horario las tarjetas del menú salen deshabilitadas y el flujo falla.

Primera prueba recomendada: un solo flujo con ventana, para ver que todo está bien configurado.

```powershell
python 20A_compra_anonimo_delivery_pago_efectivo_me_web.py
```

## 📏 Reglas del proyecto

- Localizadores en este orden: `get_by_role`, `get_by_label`, `get_by_text`, `get_by_test_id`. CSS solo si no hay
  alternativa y filtrado por ancestro. Nunca XPath frágil.
- Después de cada acción se verifica que la pantalla cambió (`expect()` y auto-waiting de Playwright).
- Si un paso falla, el flujo se detiene con la excepción original; el flujo completo no se reintenta.
- Modo de entrega, dirección y tienda se seleccionan siempre por la interfaz.
- Nunca se finalizan pagos reales: solo sandbox. Los flujos que crean pedidos no corren contra producción.
- Las grabaciones de codegen y el HTML del sitio son la fuente de verdad de los selectores.

## ❓ FAQ

### 1.- `pytest` dice `collected 0 items`

Los scripts empiezan por número (`05R_…`), no por `test_`. El patrón está en `pytest.ini`
(`python_files = [0-9][0-9][RA]_*.py …`). Ejecuta siempre desde la raíz del proyecto y con:

```powershell
python -m pytest
```

### 2.- PowerShell no deja activar el entorno virtual

Si `Activate.ps1` da error de "ejecución de scripts deshabilitada", habilítalo solo para tu usuario:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### 3.- El OTP no llega o el sitio dice «Código incorrecto»

`KW_GMAIL_APP_PASSWORD` debe ser una **contraseña de aplicación** de Google, no la contraseña normal. Confirma también
que el remitente y el asunto configurados (`KW_OTP_REMITENTE`, `KW_OTP_ASUNTO`) coinciden con el correo que envía el
ambiente, o usa `KW_MODO_OTP=manual`.

### 4.- El flujo falla al abrir el producto o dice «Tienda cerrada»

La tienda del ambiente de desarrollo tiene horario. Fuera de él, el sitio deshabilita el menú y los flujos de compra
no pueden avanzar. Vuelve a correrlos con la tienda abierta.

### 5.- Un cupón falla con «el producto asociado ya no se encuentra disponible»

Es un problema de datos del ambiente: el producto regalo del cupón (p. ej. `SPARKCOCA100`) se desactivó o no tiene
stock. Pide que lo reactiven o usa otro cupón válido en `KW_CUPON_PRODUCTO`.

### 6.- ¿Cómo hago un commit correctamente?

Antes de confirmar, revisa que no se cuelen credenciales ni artefactos:

```powershell
git add .
git status   # NO deben aparecer .env, .auth/ ni evidencias/
git commit -m "fix(05r): descripción corta del cambio"
git push
```
