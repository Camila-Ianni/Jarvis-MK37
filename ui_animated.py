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

SYSTEM_NAME = "J.A.R.V.I.S"
MODEL_BADGE = "MARK XXXVII"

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


class AnimatedSphere:
    """Esfera holográfica animada tipo JARVIS."""
    
    def __init__(self, center_x, center_y, radius, state_callback):
        self.cx = center_x
        self.cy = center_y
        self.radius = radius
        self.state_callback = state_callback
        
        # Estado
        self.state = "INITIALISING"  # INITIALISING, LISTENING, THINKING, SPEAKING
        self.scale = 1.0
        self.target_scale = 1.0
        self.pulse = 0.0
        self.rotation = 0.0
        self.halo_brightness = 0.5
        
        # Partículas
        self.particles = []
        self._init_particles()
    
    def _init_particles(self):
        """Genera partículas iniciales."""
        self.particles = []
        for _ in range(30):
            angle = random.uniform(0, 2 * math.pi)
            distance = random.uniform(0, self.radius * 0.9)
            x = self.cx + distance * math.cos(angle)
            y = self.cy + distance * math.sin(angle)
            vx = random.uniform(-0.5, 0.5)
            vy = random.uniform(-0.5, 0.5)
            brightness = random.uniform(0.3, 1.0)
            self.particles.append({
                'x': x, 'y': y, 'vx': vx, 'vy': vy, 
                'brightness': brightness, 'age': 0, 'lifetime': random.uniform(1, 3)
            })
    
    def update(self, dt):
        """Actualiza estado de la esfera."""
        current_state = self.state_callback()
        
        # Cambiar escala según estado
        if current_state == "LISTENING":
            self.target_scale = 1.15
            self.halo_brightness = 0.8
        elif current_state == "THINKING":
            self.target_scale = 1.0
            self.halo_brightness = 0.6
        elif current_state == "SPEAKING":
            self.target_scale = 1.1 + 0.1 * math.sin(time.time() * 4)
            self.halo_brightness = 0.9
        else:
            self.target_scale = 1.0
            self.halo_brightness = 0.5
        
        self.state = current_state
        
        # Suavizar escala
        self.scale += (self.target_scale - self.scale) * 0.1
        
        # Pulso
        self.pulse = (self.pulse + dt * 3) % (2 * math.pi)
        
        # Rotación
        self.rotation += dt * 30
        
        # Actualizar partículas
        for p in self.particles:
            p['x'] += p['vx'] * dt
            p['y'] += p['vy'] * dt
            p['age'] += dt
            if p['age'] > p['lifetime']:
                angle = random.uniform(0, 2 * math.pi)
                distance = self.radius * 0.9
                p['x'] = self.cx + distance * math.cos(angle)
                p['y'] = self.cy + distance * math.sin(angle)
                p['age'] = 0
                p['lifetime'] = random.uniform(1, 3)
    
    def draw(self, canvas):
        """Dibuja la esfera en el canvas."""
        # Círculos concéntricos (anillos)
        for i in range(3):
            r = self.radius * (0.3 + i * 0.25) * self.scale
            alpha = int(100 * (1 - i * 0.3) * self.halo_brightness)
            
            # Color con variación según rotación
            hue_offset = (self.rotation + i * 120) % 360
            
            canvas.create_oval(
                self.cx - r, self.cy - r,
                self.cx + r, self.cy + r,
                outline=C_PRI, width=2
            )
        
        # Hexágonos/patrón interior
        for angle_step in range(0, 360, 45):
            angle = math.radians(angle_step + self.rotation * 0.5)
            r = self.radius * 0.4 * self.scale
            x = self.cx + r * math.cos(angle)
            y = self.cy + r * math.sin(angle)
            
            # Pequeños círculos
            size = 3
            canvas.create_oval(
                x - size, y - size,
                x + size, y + size,
                fill=C_PRI, outline=C_ACC
            )
        
        # Aura pulsante
        aura_r = self.radius * (0.5 + 0.15 * math.sin(self.pulse)) * self.scale
        canvas.create_oval(
            self.cx - aura_r, self.cy - aura_r,
            self.cx + aura_r, self.cy + aura_r,
            outline=C_MID, width=1
        )
        
        # Partículas
        for p in self.particles:
            alpha = (1 - p['age'] / p['lifetime']) * p['brightness']
            if alpha > 0.2:
                size = max(1, int(alpha * 3))
                canvas.create_oval(
                    p['x'] - size, p['y'] - size,
                    p['x'] + size, p['y'] + size,
                    fill=C_PRI, outline=C_TEXT
                )


class JarvisUI:
    def __init__(self, face_path, size=None):
        self.root = tk.Tk()
        self.root.title("J.A.R.V.I.S — MARK XXXVII")
        self.root.resizable(False, False)

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        W  = min(sw, 1200)
        H  = min(sh, 800)
        self.root.geometry(f"{W}x{H}+{(sw-W)//2}+{(sh-H)//2}")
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
        
        # Esfera animada
        sphere_y = int(H * 0.35)
        sphere_radius = 120
        self.sphere = AnimatedSphere(W // 2, sphere_y, sphere_radius, 
                                     lambda: self._jarvis_state)
        
        self.last_frame_time = time.time()
        
        # Log text area
        LW = int(W * 0.8)
        LH = 120
        LOG_Y = H - LH - 40
        self.log_frame = tk.Frame(self.root, bg=C_PANEL,
                                  highlightbackground=C_MID,
                                  highlightthickness=1)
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

    def _draw_background(self):
        """Dibuja el fondo con el diseño JARVIS."""
        W, H = self.W, self.H
        
        # Fondo negro base
        self.bg.create_rectangle(0, 0, W, H, fill=C_BG, outline="")
        
        # Efecto de binario/código en background
        for _ in range(20):
            x = random.randint(0, W)
            y = random.randint(0, H)
            self.bg.create_text(x, y, text="01", fill=C_DIM, font=("Courier", 8))
        
        # Título principal
        title_y = 30
        self.bg.create_text(W // 2, title_y, text="J.A.R.V.I.S",
                           fill=C_PRI, font=("Arial", 48, "bold"))
        self.bg.create_text(W // 2, title_y + 30, 
                           text="JUST A RATHER VERY INTELLIGENT SYSTEM",
                           fill=C_MID, font=("Courier", 11))
        
        # Líneas decorativas
        padding = 50
        self.bg.create_line(padding, title_y + 45, W - padding, title_y + 45,
                           fill=C_MID, width=1)
        
        # Estado inferior
        status_text = f"[{self._jarvis_state}]"
        self.bg.create_text(W // 2, H - 20, text=status_text,
                           fill=C_GREEN if not self.muted else C_RED,
                           font=("Courier", 10, "bold"))

    def _animate(self):
        """Loop de animación."""
        current_time = time.time()
        dt = min(current_time - self.last_frame_time, 0.05)
        self.last_frame_time = current_time
        
        # Limpiar canvas
        self.bg.delete("all")
        
        # Dibujar fondo
        self._draw_background()
        
        # Actualizar y dibujar esfera
        self.sphere.update(dt)
        self.sphere.draw(self.bg)
        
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
