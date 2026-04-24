import os, json, time, math, random, threading, platform
import tkinter as tk
from collections import deque
from PIL import Image, ImageTk, ImageDraw
import sys
from pathlib import Path


def get_base_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent


BASE_DIR   = get_base_dir()
CONFIG_DIR = BASE_DIR / "config"
API_FILE   = CONFIG_DIR / "api_keys.json"

# Colores Neon Cyan (estilo JARVIS Avengers)
C_BG     = "#000000"
C_PRI    = "#00d4ff"
C_MID    = "#007a99"
C_DIM    = "#003344"
C_DIMMER = "#001520"
C_ACC    = "#ff6600"
C_ACC2   = "#ffcc00"
C_TEXT   = "#8ffcff"
C_PANEL  = "#010c10"
C_GREEN  = "#00ff88"
C_RED    = "#ff3333"
C_MUTED  = "#ff3366"


class AnimatedCoreOrb:
    """Esfera central animada que cambia tamaño según estado de JARVIS."""
    
    def __init__(self, center_x, center_y, base_radius, state_callback):
        self.cx = center_x
        self.cy = center_y
        self.base_radius = base_radius
        self.state_callback = state_callback
        
        # Animación
        self.current_radius = base_radius
        self.target_radius = base_radius
        self.pulse = 0.0
        self.rotation = 0.0
        self.state = "INITIALISING"
    
    def update(self, dt):
        """Actualiza el tamaño y animaciones según estado."""
        current_state = self.state_callback()
        self.state = current_state
        
        # Cambiar radio objetivo según estado
        if current_state == "LISTENING":
            self.target_radius = self.base_radius * 1.25
        elif current_state == "THINKING":
            self.target_radius = self.base_radius * 1.0
        elif current_state == "SPEAKING":
            # Pulsar al hablar
            pulse_factor = 1.0 + 0.2 * math.sin(time.time() * 5)
            self.target_radius = self.base_radius * pulse_factor
        else:
            self.target_radius = self.base_radius
        
        # Suavizar cambio de tamaño
        self.current_radius += (self.target_radius - self.current_radius) * 0.12
        
        # Pulso continuo
        self.pulse = (self.pulse + dt * 3) % (2 * math.pi)
        
        # Rotación
        self.rotation += dt * 45
    
    def draw(self, canvas):
        """Dibuja la esfera central animada."""
        r = self.current_radius
        
        # Gradación de círculos concéntricos
        num_rings = 4
        for i in range(num_rings, 0, -1):
            ring_r = r * (i / num_rings)
            ring_alpha = int(200 * (1 - i / num_rings * 0.5))
            
            # Variar color ligeramente
            if i % 2 == 0:
                color = C_PRI
            else:
                color = C_MID
            
            canvas.create_oval(
                self.cx - ring_r, self.cy - ring_r,
                self.cx + ring_r, self.cy + ring_r,
                outline=color, width=3
            )
        
        # Líneas cruzadas que rotan
        num_lines = 6
        for i in range(num_lines):
            angle = (self.rotation + i * 60) * math.pi / 180
            x1 = self.cx + r * 0.8 * math.cos(angle)
            y1 = self.cy + r * 0.8 * math.sin(angle)
            x2 = self.cx - r * 0.8 * math.cos(angle)
            y2 = self.cy - r * 0.8 * math.sin(angle)
            
            canvas.create_line(
                x1, y1, x2, y2,
                fill=C_ACC, width=2
            )
        
        # Aura pulsante exterior
        aura_r = r * (1.1 + 0.15 * math.sin(self.pulse))
        canvas.create_oval(
            self.cx - aura_r, self.cy - aura_r,
            self.cx + aura_r, self.cy + aura_r,
            outline=C_TEXT, width=1
        )
        
        # Puntos de energía alrededor
        num_points = 8
        for i in range(num_points):
            angle = (self.rotation * 2 + i * 45) * math.pi / 180
            px = self.cx + r * 1.3 * math.cos(angle)
            py = self.cy + r * 1.3 * math.sin(angle)
            
            brightness = 0.5 + 0.5 * math.sin(self.pulse + i)
            size = max(3, int(5 * brightness))
            
            canvas.create_oval(
                px - size, py - size,
                px + size, py + size,
                fill=C_PRI, outline=C_ACC
            )


class JarvisUI:
    def __init__(self, face_path="JarvisDesign.png", size=None):
        self.root = tk.Tk()
        self.root.title("J.A.R.V.I.S — MARK XXXVII")
        self.root.resizable(False, False)

        # Cargar imagen de fondo
        design_path = BASE_DIR / face_path
        self._load_background_image(str(design_path))
        
        # Window geometry basado en imagen
        if self._bg_image:
            W, H = self._bg_image.size
            W = min(W, 1200)
            H = min(H, 800)
        else:
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            W  = min(sw, 1200)
            H  = min(sh, 800)
        
        self.root.geometry(f"{W}x{H}+{(self.root.winfo_screenwidth()-W)//2}+{(self.root.winfo_screenheight()-H)//2}")
        self.root.configure(bg=C_BG)

        self.W = W
        self.H = H
        self.speaking = False
        self.muted = False
        self._jarvis_state = "INITIALISING"
        
        # Canvas principal
        self.bg = tk.Canvas(self.root, width=W, height=H,
                            bg=C_BG, highlightthickness=0)
        self.bg.place(x=0, y=0)
        
        # Referencia a PhotoImage del fondo escalada
        self.bg_photo = None
        if self._bg_image:
            resized = self._bg_image.resize((W, H), Image.Resampling.LANCZOS)
            self.bg_photo = ImageTk.PhotoImage(resized)
        
        # Esfera animada central
        sphere_x = W // 2
        sphere_y = int(H * 0.40)
        sphere_radius = min(W, H) * 0.12
        
        self.sphere = AnimatedCoreOrb(sphere_x, sphere_y, sphere_radius,
                                      lambda: self._jarvis_state)
        
        self.last_frame_time = time.time()
        
        # Log text area (inferior)
        LW = int(W * 0.85)
        LH = 100
        LOG_Y = H - LH - 30
        self.log_frame = tk.Frame(self.root, bg=C_PANEL,
                                  highlightbackground=C_MID,
                                  highlightthickness=2)
        self.log_frame.place(x=(W - LW) // 2, y=LOG_Y, width=LW, height=LH)
        self.log_text = tk.Text(self.log_frame, fg=C_TEXT, bg=C_PANEL,
                                insertbackground=C_TEXT, borderwidth=0,
                                wrap="word", font=("Courier", 9), padx=10, pady=6)
        self.log_text.pack(fill="both", expand=True)
        self.log_text.configure(state="disabled")
        
        # Typing queue
        self.typing_queue = deque()
        self.is_typing = False
        
        # Start animation loop
        self._animate()

    def _load_background_image(self, path):
        """Carga la imagen de fondo del diseño."""
        try:
            self._bg_image = Image.open(path).convert('RGBA')
        except:
            self._bg_image = None

    def _draw_background(self):
        """Dibuja el fondo con la imagen del diseño."""
        if self.bg_photo:
            self.bg.create_image(0, 0, image=self.bg_photo, anchor="nw")

    def _animate(self):
        """Loop de animación."""
        current_time = time.time()
        dt = min(current_time - self.last_frame_time, 0.05)
        self.last_frame_time = current_time
        
        # Dibujar fondo
        self._draw_background()
        
        # Actualizar y dibujar esfera
        self.sphere.update(dt)
        self.sphere.draw(self.bg)
        
        # Estado
        status_text = f"[{self._jarvis_state}]"
        status_color = C_GREEN if not self.muted else C_RED
        self.bg.create_text(self.W // 2, self.H - 15, 
                           text=status_text,
                           fill=status_color,
                           font=("Courier", 11, "bold"))
        
        # Procesar typing queue
        self._process_typing()
        
        # Siguiente frame
        self.root.after(30, self._animate)

    def _process_typing(self):
        """Procesa caracteres de typing."""
        if self.typing_queue and not self.is_typing:
            char = self.typing_queue.popleft()
            if char == '\n':
                self.log_text.configure(state="normal")
                self.log_text.insert("end", char)
                self.log_text.configure(state="disabled")
                self.is_typing = False
            else:
                self.log_text.configure(state="normal")
                self.log_text.insert("end", char)
                self.log_text.see("end")
                self.log_text.configure(state="disabled")
                self.is_typing = True
                self.root.after(50, self._process_typing)

    def set_state(self, state):
        """Cambia el estado de JARVIS."""
        self._jarvis_state = state

    def set_speaking(self, speaking):
        """Marca que JARVIS está hablando."""
        self.speaking = speaking
        if speaking:
            self.set_state("SPEAKING")
        else:
            self.set_state("LISTENING")

    def write_log(self, text, tag="ai"):
        """Escribe en el log."""
        for char in text + "\n":
            self.typing_queue.append(char)

    def mainloop(self):
        """Inicia el loop principal."""
        self.root.mainloop()
