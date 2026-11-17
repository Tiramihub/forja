# Empresas de fondeo (`PerfilEmpresa`)

Un fichero `.json` por empresa, validado por `core/propfirm/empresa.py` (`cargar_empresa`,
`validar_carpeta`). Aquí solo van empresas reales; el ejemplo de abajo no es un fichero.

1. Cada dato es `{estado, valor, url, fecha, extracto}`. `estado`: `verificado`, `sin_verificar` o `no_aplica`.
2. Verificado: valor, URL, fecha (`AAAA-MM-DD`) y un extracto de una frase (máximo 300 caracteres).
3. Sin verificar: `valor` es `null` (nunca un cero) y `url` es la página donde se buscó.
4. Cuando el dato viene de soporte, `url` es `correo de soporte, AAAA-MM-DD` (vale también en verificado).
5. Un dato verificado con URL web tiene que estar en `dominios_oficiales` o en un subdominio.
6. `noticias` y `fin_de_semana` son `true` si está prohibido, como en `PerfilProp`.
7. El permiso de EA y el precio son por programa y tamaño; cada tamaño lleva `capital`, `precio` y `perfil`.
8. Si hay `perfil` (un `PerfilProp`), su `capital` y su `tarifa` coinciden con los del tamaño; con el precio sin verificar la tarifa es 0.
9. Si las reglas no caben en `PerfilProp`, `perfil` va a `null` y el motivo en `aproximaciones` del programa.
10. `perfil_prop(empresa, programa, capital)` da el `PerfilProp` para `forja fondeo` y falla si falta o el precio no está verificado.

Ejemplo mínimo de un dato y de un tamaño (el fichero completo lleva todos los campos de `PerfilEmpresa`):

```json
{
  "tope_operador": {
    "estado": "verificado",
    "valor": 400000,
    "url": "https://empresa.example/ayuda/limites",
    "fecha": "2026-11-16",
    "extracto": "El capital máximo por trader es de 400.000 USD."
  },
  "max_cuentas_retos": {
    "estado": "sin_verificar",
    "valor": null,
    "url": "https://empresa.example/ayuda"
  },
  "tamanos": [
    {
      "capital": 5000,
      "precio": {"estado": "sin_verificar", "valor": null, "url": "https://empresa.example/retos"},
      "perfil": null
    }
  ]
}
```
