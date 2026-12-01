"""
El enlace de instalación: una página web que reemplaza a instalar.py en la
terminal, con la guía de instalación adentro.

    python -m instalador.enlace.servicio --falso     # en el PC, con una nube inventada

- `servicio.py`: el servidor HTTP (biblioteca estándar, como motor/servidor.py)
  con la página, la guía y la API que usa la página.
- `trabajos.py`: las instalaciones en curso. Cada una corre instalador/remoto.py
  en un hilo, con el .env en memoria, y deja su avance en una lista que la
  página lee cada segundo.
- `google.py`: el permiso de una hora que la persona da con su cuenta de
  Google, comprobado en Google, y la carpeta de gcloud de cada instalación.
- `falso.py`: una nube inventada (gcloud, wrangler, Cloudflare, OpenAI, Gmail y
  Google) para recorrer todo el flujo sin tocar nada real.
- `guia.py`: docs/guia_instalacion convertida en HTML, entera y por paso.
- `estatico/`: la página.

Detalle técnico y despliegue: docs/instalador.md, sección «El enlace de instalación».
"""
