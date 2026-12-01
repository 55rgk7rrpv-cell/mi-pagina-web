# agent/cotizador.py — Calculadora exacta de envios de Cargonam
# Generado por AgentKit para Cargonam

"""
Las cotizaciones las calcula este codigo, no el modelo: asi el numero que recibe el
cliente es exacto, con las formulas que dio Cargonam.

Reglas de Cargonam:
  - Colombia se cobra por KILO: aereo 13 USD/kg, terrestre 10 USD/kg. Minimo 1 kg.
  - Se cobra el mayor entre el peso real y el peso por volumen. El peso no se redondea.
  - Volumen aereo: largo x ancho x alto en PULGADAS / 166 = libras de volumen.
    (Para cobrar en kilos se pasan esas libras a kilos: 1 kg = 2.20462 lb.)
  - El precio incluye nacionalizacion, impuestos de aduana y entrega a domicilio.
  - Seguro opcional: 1% del valor de la mercancia.

Datos que Cargonam todavia no dio (la calculadora los rechaza en vez de inventarlos):
  - Formula de volumen para Colombia TERRESTRE.
  - Tarifas de Miami (por libra aereo, por pie cubico maritimo).
"""

LB_POR_KG = 2.20462
CM_POR_PULGADA = 2.54
TARIFA_COLOMBIA = {"aereo": 13.0, "terrestre": 10.0}  # USD por kilo
MINIMO_KG_COLOMBIA = 1.0
DIVISOR_AEREO_PULGADAS = 166  # pulgadas cubicas por libra de volumen
SEGURO = 0.01

HERRAMIENTA_COTIZAR = {
    "name": "cotizar_envio_colombia",
    "description": (
        "Calcula el precio EXACTO de un envio desde Colombia a Venezuela. Usala SIEMPRE que "
        "vayas a dar un precio: nunca hagas la cuenta tu misma. Necesita el peso real en "
        "kilos y las tres medidas de la caja. Si el cliente quiere seguro, pasa el valor de "
        "la mercancia en dolares."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "modalidad": {"type": "string", "enum": ["aereo", "terrestre"]},
            "peso_real_kg": {"type": "number", "description": "Peso real en kilos"},
            "largo": {"type": "number"},
            "ancho": {"type": "number"},
            "alto": {"type": "number"},
            "unidad_medidas": {"type": "string", "enum": ["cm", "pulgadas"]},
            "valor_mercancia_usd": {
                "type": "number",
                "description": "Solo si el cliente quiere seguro",
            },
        },
        "required": ["modalidad", "peso_real_kg", "largo", "ancho", "alto", "unidad_medidas"],
        "additionalProperties": False,
    },
}


def _dinero(valor: float) -> float:
    return round(valor + 1e-9, 2)


def cotizar_envio_colombia(
    modalidad: str,
    peso_real_kg: float,
    largo: float,
    ancho: float,
    alto: float,
    unidad_medidas: str,
    valor_mercancia_usd: float | None = None,
) -> dict:
    """Devuelve el desglose exacto, o {"error": ...} si falta un dato de Cargonam."""
    if modalidad not in TARIFA_COLOMBIA:
        return {"error": "Desde Colombia solo hay envio aereo o terrestre."}
    if min(peso_real_kg, largo, ancho, alto) <= 0:
        return {"error": "El peso y las medidas tienen que ser mayores que cero."}
    if modalidad == "terrestre":
        return {
            "error": (
                "Todavia no tengo la formula de volumen para el envio terrestre desde "
                "Colombia, asi que no puedo dar el precio exacto. Deriva a un asesor."
            )
        }

    factor = 1 / CM_POR_PULGADA if unidad_medidas == "cm" else 1.0
    pulgadas3 = (largo * factor) * (ancho * factor) * (alto * factor)
    volumen_kg = pulgadas3 / DIVISOR_AEREO_PULGADAS / LB_POR_KG

    kg_cobrados = max(peso_real_kg, volumen_kg, MINIMO_KG_COLOMBIA)
    if kg_cobrados == MINIMO_KG_COLOMBIA and max(peso_real_kg, volumen_kg) < MINIMO_KG_COLOMBIA:
        base = "minimo de 1 kg"
    elif volumen_kg > peso_real_kg:
        base = "peso por volumen"
    else:
        base = "peso real"

    tarifa = TARIFA_COLOMBIA[modalidad]
    flete = _dinero(kg_cobrados * tarifa)
    resultado = {
        "modalidad": modalidad,
        "tarifa_usd_por_kg": tarifa,
        "peso_real_kg": round(peso_real_kg, 2),
        "peso_volumen_kg": round(volumen_kg, 3),
        "kg_cobrados": round(kg_cobrados, 3),
        "se_cobra_por": base,
        "flete_usd": flete,
        "incluye": "nacionalizacion, impuestos de aduana y entrega a domicilio",
    }
    if valor_mercancia_usd:
        seguro = _dinero(valor_mercancia_usd * SEGURO)
        resultado["seguro_usd"] = seguro
        resultado["total_con_seguro_usd"] = _dinero(flete + seguro)
    return resultado


def ejecutar_herramienta(nombre: str, entrada: dict) -> dict:
    if nombre == "cotizar_envio_colombia":
        try:
            return cotizar_envio_colombia(**entrada)
        except TypeError as e:
            return {"error": f"Faltan datos para cotizar: {e}"}
    return {"error": f"Herramienta desconocida: {nombre}"}
