# ==============================================================================
# expositor.py — Reproductor en pantalla completa con Pausa y Siguiente
# ==============================================================================
from pathlib import Path
import tkinter as tk
import cv2
from PIL import Image, ImageTk

CARPETA_VIDEOS = Path(__file__).resolve().parent / "videos_salida"
videos = sorted(CARPETA_VIDEOS.glob("*.mp4"))
assert videos, f"No se encontraron videos .mp4 en '{CARPETA_VIDEOS}'."

indice = 0
pausado = False
cap = None
espera_ms = 40
img_actual = None  # Mantiene la referencia de la imagen para Tkinter


def abrir_video(nuevo_indice: int) -> None:
    """Abre el video indicado y ajusta la velocidad a sus FPS."""
    global indice, cap, espera_ms, pausado
    if cap is not None:
        cap.release()
    indice = nuevo_indice % len(videos)
    cap = cv2.VideoCapture(str(videos[indice]))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    espera_ms = max(1, int(1000 / fps))
    pausado = False
    btn_pausa.config(text="Pausar")


def alternar_pausa() -> None:
    """Pausa o reanuda la reproducción actual."""
    global pausado
    pausado = not pausado
    btn_pausa.config(text="Reanudar" if pausado else "Pausar")


def siguiente_video() -> None:
    """Salta al siguiente video."""
    abrir_video(indice + 1)


def actualizar_frame() -> None:
    """Lee, escala proporcionalmente a la pantalla y muestra el frame."""
    global img_actual
    if not pausado and cap is not None:
        ok, frame = cap.read()
        if not ok:
            abrir_video(indice + 1)
            ok, frame = cap.read()
        if ok:
            h, w = frame.shape[:2]
            escala = min(ancho_max / w, alto_max / h)
            frame = cv2.resize(frame, (int(w * escala), int(h * escala)), interpolation=cv2.INTER_LINEAR)
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img_actual = ImageTk.PhotoImage(Image.fromarray(frame_rgb))
            lbl_video.config(image=img_actual)
    ventana.after(espera_ms, actualizar_frame)


def cerrar(_event=None) -> None:
    """Libera el video y cierra la ventana limpiamente."""
    if cap is not None:
        cap.release()
    ventana.destroy()


# Ventana en pantalla completa con fondo negro
ventana = tk.Tk()
ventana.configure(bg="black")
ventana.attributes("-fullscreen", True)
ventana.protocol("WM_DELETE_WINDOW", cerrar)
ventana.bind("<Escape>", cerrar)

# Área disponible para el video (dejando espacio para la barra inferior)
ancho_max = ventana.winfo_screenwidth()
alto_max = ventana.winfo_screenheight() - 60

lbl_video = tk.Label(ventana, bg="black")
lbl_video.pack(expand=True)

# Barra inferior con botones
barra = tk.Frame(ventana, bg="black", pady=10)
barra.pack(side="bottom")

btn_pausa = tk.Button(barra, text="Pausar", width=12, command=alternar_pausa)
btn_pausa.pack(side="left", padx=6)

btn_siguiente = tk.Button(barra, text="Siguiente", width=12, command=siguiente_video)
btn_siguiente.pack(side="left", padx=6)

btn_salir = tk.Button(barra, text="Salir", width=12, command=cerrar)
btn_salir.pack(side="left", padx=6)

abrir_video(0)
actualizar_frame()
ventana.mainloop()