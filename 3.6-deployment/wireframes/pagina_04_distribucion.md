# Página 4 — Distribución de retrasos

```
┌──────────────────────────────────────────────────────────┬─────────────────────────────┐
│ Histograma de llegadas de R por grupo de 15 min          │ Anillo: categoria_retraso   │
│ (dim_grupo_retraso −2 … 12)                              │ anticipado / puntual /      │
│  █                                                       │ retrasado (R)               │
│  █ █                                                     ├─────────────────────────────┤
│  █ █ ▆ ▃ ▂ ▁ ▁ ▁ ▁ ▁ ▁ ▁ ▁ ▂                             │ Barras apiladas: severidad  │
│ <-15 -15 0 15 30 … 165 ≥180 min                          │ leve / moderado / severo    │
│ color: anticipado · puntual · leve · moderado · severo   │ por año (% de N_T)          │
├──────────────────────────────────────────────────────────┴─────────────────────────────┤
│ Barras: K04 por franja horaria de salida programada (madrugada → noche)                │
│ Barras: K04 por día de la semana · Indicador: K04 en días festivos vs no festivos      │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Nota:** los vuelos fuera de R (`no_evaluable`) no se dibujan. Su conteo aparece en el subtítulo.
