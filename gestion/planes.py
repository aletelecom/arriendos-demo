"""Planes de la página de inicio. Valores en UF + IVA; edítalos aquí."""

PLANES = [
    {
        "nombre": "Inicial", "tope": 15, "mensual": "1", "anual": "0,8", "total_anual": "9,6",
        "resumen": "Para ordenar tu cartera y dejar las planillas.",
        "incluye": [
            "Cartera de propiedades organizada", "Reajustes por UF, IPC o porcentaje, y multas",
            "Envío automático de cobros", "Panel con el estado de tus pagos",
            "Consulta de servicios básicos", "Implementación autoguiada",
        ],
    },
    {
        "nombre": "Estándar", "tope": 50, "mensual": "2", "anual": "1,7", "total_anual": "20,4",
        "resumen": "Para rendir cuentas a tus propietarios sin esfuerzo.",
        "incluye": [
            "Todo lo del plan Inicial", "Informes automáticos a propietarios",
            "Correos con tu marca", "Gastos comunes en línea", "2 etiquetas de propiedades",
            "Asistencia de implementación por 2 meses",
        ],
    },
    {
        "nombre": "Pro", "tope": 100, "mensual": "3", "anual": "2,5", "total_anual": "30", "destacado": True,
        "resumen": "Para corredoras que crecen y quieren sumar portales.",
        "incluye": [
            "Todo lo del plan Estándar", "Portal para propietarios", "Saldos pendientes por propietario",
            "Etiquetas ilimitadas", "Atención prioritaria", "Asistencia de implementación por 3 meses",
        ],
    },
    {
        "nombre": "A medida", "tope": 200, "mensual": "4", "anual": "3,5", "total_anual": "42",
        "resumen": "Para operar con tu propia marca de punta a punta.",
        "incluye": [
            "Todo lo del plan Pro", "Ingreso de usuarios desde tu sitio web",
            "Pasarela de pagos personalizada", "Ejecutivo asignado",
            "Asistencia continua en la operación", "Carga inicial de hasta 200 propiedades",
        ],
    },
]
