# RobixWeb

Web corporativa de **Robix Technologies** y su producto **SIMDRIVE**: un simulador de conducción en
realidad mixta que combina una cabina física real (medio vehículo) con gafas Meta Quest.

Landing comercial de una sola página, bilingüe (ES / EN), pensada para vender la solución:
hero con ilustración de la cabina, cómo funciona, la diferencia frente a simuladores de pantallas,
beneficios por tipo de cliente (pestañas), funcionalidades, suscripción, preguntas frecuentes y contacto.

## Tecnología

- HTML5 + CSS3 + JavaScript sin frameworks ni dependencias ni paso de compilación.
- Se puede alojar en cualquier hosting estático (GitHub Pages, Netlify, Vercel, Apache/Nginx…).

## Estructura

```
RobixWeb/
├── index.html              Página principal
├── css/styles.css          Estilos (secciones oscuras y claras, acento lavanda del logo)
├── js/i18n.js              Textos en español e inglés
├── js/main.js              Navegación, idioma, pestañas, preguntas, animaciones, formulario
├── assets/logo/            Logo vectorial (SVG) generado a partir del logo original
├── assets/img/             Imágenes (logo original de referencia)
└── tools/build_logo.py     Script que genera los SVG del logo
```

## Ver en local

Abre `index.html` en el navegador, o lanza un servidor:

```bash
python -m http.server 8000
```

## Logo SVG

Los SVG de `assets/logo/` se generan a partir del logo original (`assets/img/logo-reference.jpg`):

```bash
pip install -r tools/requirements.txt   # Pillow, numpy, fonttools
python tools/build_logo.py              # genera los SVG e incrusta el símbolo animado en index.html
python tools/check_logo.py              # comprueba simetría, cobertura y fidelidad
```

- **Gato:** geometría low-poly simétrica definida como datos en `build_logo.py` (`CAT_VERTICES`, `CAT_FACES`).
  Los vértices de la mitad izquierda se midieron sobre el original y la derecha es su reflejo exacto;
  las facetas comparten vértices, así que no hay huecos ni solapes. Los colores son los del original.
- **ROBIX:** reconstruido geométricamente con las medidas del original (trazo y radios constantes).
- **TECHNOLOGIES:** tipografía Roboto Regular (`tools/fonts/`, licencia SIL OFL) con el tamaño y el
  espaciado del original.
- Todo el logo está centrado en el mismo eje vertical.

Archivos:

- `robix-logo.svg`: logo completo (gato, triángulo, ROBIX y TECHNOLOGIES).
- `robix-mark.svg`: solo el símbolo (gato y triángulo), para el favicon y la cabecera.
- `robix-mark-animated.svg`: símbolo animado (se dibuja el triángulo, aparece el gato y los ojos se
  encienden con un destello; después destellan cada pocos segundos, sin cerrarse). También se incrusta en `index.html` (bloque de contacto), entre los
  marcadores `LOGO:START` y `LOGO:END`.
- `robix-mark-roar.svg`: animación aparte (no se usa en la web): rugido majestuoso. El gato alza la
  cabeza, echa las orejas atrás y abre la boca despacio enseñando los colmillos; le brillan los ojos y el
  triángulo emite una onda. Después cierra con calma y vuelve a la pose del logo (ciclo de 6 s, en bucle).
  Funciona también cargado como `<img>`.

## Siguientes pasos

- [ ] Elementos visuales: sustituir la ilustración del hero por renders o fotos de la cabina, vídeo de
      demostración y capturas de la simulación.
- [ ] Datos de contacto reales y conectar el formulario (Formspree, Netlify Forms o backend propio).
- [ ] Páginas legales (aviso legal, privacidad, cookies) antes de publicar.
- [ ] Dominio, hosting y analítica.
- [ ] Sección de equipo cuando proceda.
