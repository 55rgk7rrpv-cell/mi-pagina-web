# agent/cotizador.py — Calculadora exacta de envios de Cargonam
# Generado por AgentKit para Cargonam

"""
Las cotizaciones las calcula este codigo, no el modelo: asi el numero que recibe el
cliente es exacto, con las formulas que dio Cargonam.

Reglas de Cargonam:
  - Las medidas se toman en PULGADAS (largo x ancho x alto). Si vienen en cm se pasan a
    pulgadas (1 pulgada = 2.54 cm).
  - Volumen aereo: pulgadas cubicas / 166 = libras de volumen.
  - Volumen maritimo: pulgadas cubicas / 1728 = pies cubicos.
  - Colombia (aereo y terrestre) usa la misma formula del aereo y el resultado se divide
    entre 2.2 para pasarlo a kilos. Aereo 13 USD/kg, terrestre 10 USD/kg. Minimo 1 kg.
  - Miami aereo: 7 USD por libra. Miami maritimo: 34 USD por pie cubico. Minimo 20 USD.
  - Se cobra el mayor entre el peso real y el peso por volumen. El peso no se redondea.
  - El precio incluye nacionalizacion, impuestos de aduana y entrega a domicilio.
  - Seguro opcional: 3% del valor de la mercancia.
"""

CM_POR_PULGADA = 2.54
LB_POR_KG = 2.2  # el factor que usa Cargonam
DIVISOR_AEREO = 166  # pulgadas cubicas por libra de volumen
DIVISOR_MARITIMO = 1728  # pulgadas cubicas por pie cubico
SEGURO = 0.03

TARIFA_COLOMBIA_KG = {"aereo": 13.0, "terrestre": 10.0}
MINIMO_KG_COLOMBIA = 1.0
TARIFA_MIAMI_AEREO_LB = 7.0
TARIFA_MIAMI_MARITIMO_PIE3 = 34.0
MINIMO_USD_MIAMI = 20.0

HERRAMIENTA_COTIZAR = {
    "name": "cotizar_envio",
    "description": (
        "Calcula el precio EXACTO de un envio a Venezuela desde Colombia o Miami. Usala "
        "SIEMPRE que vayas a dar un precio: nunca hagas la cuenta tu misma. Necesita las "
        "tres medidas de la caja y, salvo en maritimo, el peso real. Si el cliente quiere "
        "seguro, pasa el valor de la mercancia en dolares."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "origen": {"type": "string", "enum": ["colombia", "miami"]},
            "modalidad": {
                "type": "string",
                "enum": ["aereo", "terrestre", "maritimo"],
                "description": "Colombia: aereo o terrestre. Miami: aereo o maritimo.",
            },
            "largo": {"type": "number"},
            "ancho": {"type": "number"},
            "alto": {"type": "number"},
            "unidad_medidas": {"type": "string", "enum": ["cm", "pulgadas"]},
            "peso_real": {
                "type": "number",
                "description": "Peso real del paquete. No hace falta en maritimo.",
            },
            "unidad_peso": {"type": "string", "enum": ["kg", "lb"]},
            "valor_mercancia_usd": {
                "type": "number",
                "description": "Solo si el cliente quiere seguro",
            },
        },
        "required": ["origen", "modalidad", "largo", "ancho", "alto", "unidad_medidas"],
        "additionalProperties": False,
    },
}

INCLUYE = "nacionalizacion, impuestos de aduana y entrega a domicilio"


def _dinero(valor: float) -> float:
    return round(valor + 1e-9, 2)


def _pulgadas_cubicas(largo, ancho, alto, unidad_medidas) -> float:
    f = 1 / CM_POR_PULGADA if unidad_medidas == "cm" else 1.0
    return (largo * f) * (ancho * f) * (alto * f)


def cotizar_envio(
    origen: str,
    modalidad: str,
    largo: float,
    ancho: float,
    alto: float,
    unidad_medidas: str,
    peso_real: float | None = None,
    unidad_peso: str = "kg",
    valor_mercancia_usd: float | None = None,
) -> dict:
    """Devuelve el desglose exacto, o {"error": ...} si faltan datos."""
    if min(largo, ancho, alto) <= 0:
        return {"error": "Las medidas tienen que ser mayores que cero."}
    pulg3 = _pulgadas_cubicas(largo, ancho, alto, unidad_medidas)

    if origen == "colombia":
        if modalidad not in TARIFA_COLOMBIA_KG:
            return {"error": "Desde Colombia solo hay envio aereo o terrestre."}
        if not peso_real or peso_real <= 0:
            return {"error": "Falta el peso real del paquete para cotizar."}
        real_kg = peso_real if unidad_peso == "kg" else peso_real / LB_POR_KG
        volumen_kg = pulg3 / DIVISOR_AEREO / LB_POR_KG
        cobrado = max(real_kg, volumen_kg, MINIMO_KG_COLOMBIA)
        if max(real_kg, volumen_kg) < MINIMO_KG_COLOMBIA:
            base = "minimo de 1 kg"
        elif volumen_kg > real_kg:
            base = "peso por volumen"
        else:
            base = "peso real"
        tarifa = TARIFA_COLOMBIA_KG[modalidad]
        flete = _dinero(cobrado * tarifa)
        resultado = {
            "origen": "Colombia", "modalidad": modalidad,
            "tarifa": f"{tarifa} USD por kg",
            "peso_real_kg": round(real_kg, 3), "peso_volumen_kg": round(volumen_kg, 3),
            "kg_cobrados": round(cobrado, 3), "se_cobra_por": base,
        }

    elif origen == "miami":
        if modalidad == "aereo":
            if not peso_real or peso_real <= 0:
                return {"error": "Falta el peso real del paquete para cotizar."}
            real_lb = peso_real if unidad_peso == "lb" else peso_real * LB_POR_KG
            volumen_lb = pulg3 / DIVISOR_AEREO
            cobrado = max(real_lb, volumen_lb)
            calculado = cobrado * TARIFA_MIAMI_AEREO_LB
            base = "peso por volumen" if volumen_lb > real_lb else "peso real"
            resultado = {
                "origen": "Miami", "modalidad": "aereo",
                "tarifa": f"{TARIFA_MIAMI_AEREO_LB} USD por libra",
                "peso_real_lb": round(real_lb, 3), "peso_volumen_lb": round(volumen_lb, 3),
                "libras_cobradas": round(cobrado, 3), "se_cobra_por": base,
            }
        elif modalidad == "maritimo":
            pies3 = pulg3 / DIVISOR_MARITIMO
            calculado = pies3 * TARIFA_MIAMI_MARITIMO_PIE3
            resultado = {
                "origen": "Miami", "modalidad": "maritimo",
                "tarifa": f"{TARIFA_MIAMI_MARITIMO_PIE3} USD por pie cubico",
                "pies_cubicos": round(pies3, 3), "se_cobra_por": "pies cubicos",
            }
        else:
            return {"error": "Desde Miami solo hay envio aereo o maritimo."}
        if calculado < MINIMO_USD_MIAMI:
            resultado["se_cobra_por"] = "minimo de 20 USD"
            calculado = MINIMO_USD_MIAMI
        flete = _dinero(calculado)
    else:
        return {"error": "Por este canal solo se cotizan envios desde Colombia o Miami."}

    resultado["flete_usd"] = flete
    resultado["incluye"] = INCLUYE
    if valor_mercancia_usd:
        seguro = _dinero(valor_mercancia_usd * SEGURO)
        resultado["seguro_3_por_ciento_usd"] = seguro
        resultado["total_con_seguro_usd"] = _dinero(flete + seguro)
    return resultado


def ejecutar_herramienta(nombre: str, entrada: dict) -> dict:
    if nombre == "cotizar_envio":
        try:
            return cotizar_envio(**entrada)
        except TypeError as e:
            return {"error": f"Faltan datos para cotizar: {e}"}
    return {"error": f"Herramienta desconocida: {nombre}"}
