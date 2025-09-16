import math, time, os, shutil, pyautogui

TARGET_FPS = 20                  # Частота кадров (чем больше, тем плавнее, но выше нагрузка на CPU)
FOV_DEG = 60.0                   # Угол обзора камеры (Field Of View) в градусах
CAM_RADIUS = 3.0                 # Радиус окружности, по которой «летает» камера вокруг сферы
CAM_HEIGHT = 0.5                 # Высота камеры относительно центра сферы (ось Y)
ANG_SPEED = 1                    # Скорость вращения камеры вокруг сферы (радианы/сек)

SPHERE_CENTER = (0.0, 0.0, 0.0)  # Координаты центра сферы (глаз)
SPHERE_RADIUS = 1.0              # Радиус сферы (размер глаза)

LIGHT_BASE_INTENSITY = 60.0      # Базовая яркость источника света
LIGHT_MIN_SCALE = 0.0            # Минимальное значение яркости (0 = можно полностью затемнить)

KD = 1.0                         # Коэффициент диффузного освещения (матовое отражение)
KS = 0.45                        # Коэффициент зеркального освещения (блики)
SHININESS = 48                   # Жёсткость блика (чем выше, тем меньше и резче блик)
ATTEN_SCALE = 1.0                # Масштаб ослабления света (имитация рассеивания)

PUPIL_RADIUS = 0.05              # Радиус тёмного зрачка (большой внешний)
INNER_PUPIL_RADIUS = 0.02        # Радиус внутреннего светлого зрачка (маленький внутри)
INNER_PUPIL_MIN_BRIGHT = 0.2     # Минимальная яркость внутреннего зрачка (он никогда не будет полностью чёрным)
PUPIL_DIR = (0.0, 0.2, 1.0)      # Направление, куда "смотрит" зрачок (ось ориентации)

ARROW_DIR = (0.0, -0.2, -1.0)    # Направление стрелки (если используется для указания)
ARROW_SPOT = 0.35                # Размер/зона стрелки
ARROW_DARKNESS = 0.0             # Тёмность стрелки (0 = отключена, 1 = полностью чёрная)

ASCII = " .:;oO0Q@"              # Набор символов для отображения яркости (от тёмного к светлому)
PIXEL_ASPECT = None              # Соотношение сторон символа (если None → автоопределение)

FIXED_WIDTH, FIXED_HEIGHT = None, None 


def dot(a,b): return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
def sub(a,b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def add(a,b): return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
def mul(a,s): return (a[0]*s, a[1]*s, a[2]*s)
def length(v): return math.sqrt(dot(v,v))
def normalize(v): L = length(v); return (0.0,0.0,0.0) if L==0 else (v[0]/L, v[1]/L, v[2]/L)
def camera_basis(eye, target, up=(0.0,1.0,0.0)):
    f = normalize(sub(target, eye))
    r = normalize((f[1]*up[2]-f[2]*up[1], f[2]*up[0]-f[0]*up[2], f[0]*up[1]-f[1]*up[0]))
    u = (r[1]*f[2]-r[2]*f[1], r[2]*f[0]-r[0]*f[2], r[0]*f[1]-r[1]*f[0])
    return f, r, u

def intersect_sphere(ro, rd, center, radius):
    oc = sub(ro, center)
    b = 2.0 * dot(rd, oc)
    c = dot(oc, oc) - radius*radius
    disc = b*b - 4.0*c
    if disc < 1e-9: return None
    s = math.sqrt(disc)
    t1 = (-b - s) * 0.5
    t2 = (-b + s) * 0.5
    eps = 1e-4
    if t1 > eps: return t1
    if t2 > eps: return t2
    return None

def get_light_pos_and_scale(cam_pos, f, r, u):
    mx, my = pyautogui.position()
    sw, sh = pyautogui.size()
    nx = (mx / sw - 0.5) * 2
    ny = (0.5 - my / sh) * 2
    dist2d = math.sqrt(nx*nx + ny*ny)
    brightness_scale = max(LIGHT_MIN_SCALE, 1.0 - dist2d)
    light_cam = add(add(mul(r, nx * 2.0), mul(u, ny * 2.0)), f)
    return add(cam_pos, light_cam), brightness_scale

def shade_point(p, n, view_dir, light_pos, brightness_scale):
    ndotpupil = dot(n, normalize(PUPIL_DIR))
    if ndotpupil > (1.0 - PUPIL_RADIUS * 2):
        if ndotpupil > (1.0 - INNER_PUPIL_RADIUS * 2):
            Lvec = sub(light_pos, p)
            dist2 = max(1e-6, dot(Lvec, Lvec))
            Ldir = normalize(Lvec)
            brightness = 0.0
            ndotl = dot(n, Ldir)
            if ndotl > 0:
                diff = KD * ndotl
                h = normalize(add(Ldir, view_dir))
                ndoth = max(0.0, dot(n, h))
                spec = KS * (ndoth ** SHININESS)
                atten = (LIGHT_BASE_INTENSITY * brightness_scale) * ATTEN_SCALE / (4.0 * math.pi * dist2)
                brightness = atten * (diff + spec)
                brightness = max(0.0, min(1.0, brightness)) ** 0.6
            return max(INNER_PUPIL_MIN_BRIGHT, brightness)
        else:
            return 0.0
    brightness = 0.0
    Lvec = sub(light_pos, p)
    dist2 = max(1e-6, dot(Lvec, Lvec))
    Ldir = normalize(Lvec)
    ndotl = dot(n, Ldir)
    if ndotl > 0:
        diff = KD * ndotl
        h = normalize(add(Ldir, view_dir))
        ndoth = max(0.0, dot(n, h))
        spec = KS * (ndoth ** SHININESS)
        atten = (LIGHT_BASE_INTENSITY * brightness_scale) * ATTEN_SCALE / (4.0 * math.pi * dist2)
        brightness = atten * (diff + spec)
    return max(0.0, min(1.0, brightness)) ** 0.6

def brightness_to_char(b):
    idx = int(b * (len(ASCII)-1) + 1e-6)
    return ASCII[idx]

def get_terminal_size():
    try:
        size = shutil.get_terminal_size(fallback=(100, 35))
        return size.columns, max(10, size.lines-1)
    except:
        return 100, 35

def enable_ansi_on_windows():
    if os.name != 'nt': return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        h = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(h, ctypes.byref(mode)):
            kernel32.SetConsoleMode(h, mode.value | 0x0004)
    except: pass

def measure_cell_aspect():
    if PIXEL_ASPECT is not None: return float(PIXEL_ASPECT)
    return 2.0

def main():
    enable_ansi_on_windows()
    print("\x1b[?25l\x1b[2J", end="")
    fov_y_scale = math.tan(math.radians(FOV_DEG) * 0.5)
    last = time.time()
    angle = 0.0
    try:
        while True:
            now = time.time()
            dt = now - last
            last = now
            angle += ANG_SPEED * dt
            W, H = get_terminal_size()
            eff_aspect = (W / float(H)) / float(measure_cell_aspect())
            cam_pos = (math.cos(angle)*CAM_RADIUS, CAM_HEIGHT, math.sin(angle)*CAM_RADIUS)
            f, r, u = camera_basis(cam_pos, SPHERE_CENTER)
            light_pos, brightness_scale = get_light_pos_and_scale(cam_pos, f, r, u)
            rows = []
            for y in range(H):
                v_ndc = 1.0 - ((y + 0.5) / H) * 2.0
                row = []
                for x in range(W):
                    u_ndc = ((x + 0.5) / W) * 2.0 - 1.0
                    rd = normalize(add(add(f, mul(r, u_ndc * eff_aspect * fov_y_scale)), mul(u, v_ndc * fov_y_scale)))
                    t_sph = intersect_sphere(cam_pos, rd, SPHERE_CENTER, SPHERE_RADIUS)
                    if t_sph is None:
                        row.append(" ")
                    else:
                        p = add(cam_pos, mul(rd, t_sph))
                        n = normalize(sub(p, SPHERE_CENTER))
                        view_dir = normalize(mul(rd, -1.0))
                        b = shade_point(p, n, view_dir, light_pos, brightness_scale)
                        row.append(brightness_to_char(b))
                rows.append("".join(row))
            print("\x1b[H" + "\n".join(rows), end="")
            if TARGET_FPS > 0:
                time.sleep(max(0.0, (1.0/TARGET_FPS) - (time.time() - now)))
    except KeyboardInterrupt:
        pass
    finally:
        print("\x1b[?25h", end="")

if __name__ == "__main__":
    main()
