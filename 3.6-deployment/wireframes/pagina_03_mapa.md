# Página 3 — Mapa de aeropuertos

```
Rol del aeropuerto: (•) Origen  ( ) Destino      Color: [K04 ▾ | K03 | K08 | K05]
┌──────────────────────────────────────────────────────────────┬──────────────────────────┐
│                                                              │ Aeropuerto seleccionado  │
│      Mapa de burbujas (Google Maps)                          │ ATL – Atlanta, GA        │
│      ubicación = lat_long                                    │ N_B …  N_R …             │
│      tamaño = N_B · color = indicador elegido                │ K03 …  K04 …  K08 …      │
│        ○   ●        ◉                                        │ Umbral ranking: cumple ✓ │
│     ●        ◉  ○                                            ├──────────────────────────┤
│   (incluye AK, HI, PR, VI y Pacífico con zoom)               │ Top 10 por K04 (≥1.000   │
│                                                              │ N_R/mes)                 │
├──────────────────────────────────────────────────────────────┤                          │
│ Mapa coroplético por estado (estado_iso), color = K04        │                          │
└──────────────────────────────────────────────────────────────┴──────────────────────────┘
```

**Interacción:** clic en una burbuja → filtra el panel derecho y las demás páginas.

**Regla:** un aeropuerto = una burbuja (`airport_id`). Un vuelo nunca suma en los dos roles a la vez.
