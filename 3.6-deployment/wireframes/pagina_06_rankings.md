# Página 6 — Rankings

```
Entidad: [Aerolíneas | Aeropuertos origen | Aeropuertos destino | Rutas]   Ordenar por: [K04 % | N_T | K22 min]
Umbral vigente: ≥ 1.000 llegadas evaluables promedio por mes (aeropuertos)
┌───────────────────────────────────────────┬───────────────────────────────────────────┐
│ Mejores 10 (menor K04)                    │ Peores 10 (mayor K04)                     │
│ # | entidad | K04 | N_R | K08 | Δ año ant.│ # | entidad | K04 | N_R | K08 | Δ año ant.│
│ 1 | …                                     │ 1 | EWR …                                 │
│ …                                         │ …                                         │
├───────────────────────────────────────────┴───────────────────────────────────────────┤
│ Volumen insuficiente (no ordenados): entidad | N_R promedio/mes | K04 (informativo)    │
└───────────────────────────────────────────────────────────────────────────────────────┘
```

**Reglas:**

- Umbrales por entidad: aerolínea ≥ 3.000, aeropuerto ≥ 1.000, ruta ≥ 150.
- Se aplican con un filtro de métrica: `SUM(n_r) / COUNT_DISTINCT(anio_mes) >= umbral`.
