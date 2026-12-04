import io
import re
import random
from PIL import Image, ImageDraw

ROWS = 25
COLS = 25
CELL = 30

WALL_COLOR     = (30,  30,  30)
CORRIDOR_COLOR = (245, 245, 240)
ENTRY_COLOR    = (74,  222, 128)
EXIT_COLOR     = (248, 113, 113)

INNER_ROWS = list(range(1, ROWS - 1, 2))
INNER_COLS = list(range(1, COLS - 1, 2))


def pick_entry_exit():
    pair = random.choice(["lr", "tb"])
    if pair == "lr":
        entry_r = random.choice(INNER_ROWS)
        exit_r  = random.choice(INNER_ROWS)
        if random.random() < 0.5:
            return (entry_r, 0), (exit_r, COLS - 1)
        else:
            return (entry_r, COLS - 1), (exit_r, 0)
    else:
        entry_c = random.choice(INNER_COLS)
        exit_c  = random.choice(INNER_COLS)
        if random.random() < 0.5:
            return (0, entry_c), (ROWS - 1, exit_c)
        else:
            return (ROWS - 1, entry_c), (0, exit_c)


def generate_maze():
    grid    = [[1] * COLS for _ in range(ROWS)]
    visited = [[False] * COLS for _ in range(ROWS)]

    def in_bounds(r, c):
        return 1 <= r <= ROWS - 2 and 1 <= c <= COLS - 2

    def carve(r, c):
        visited[r][c] = True
        grid[r][c] = 0
        dirs = [(0, 2), (0, -2), (2, 0), (-2, 0)]
        random.shuffle(dirs)
        for dr, dc in dirs:
            nr, nc = r + dr, c + dc
            if in_bounds(nr, nc) and not visited[nr][nc]:
                grid[r + dr // 2][c + dc // 2] = 0
                carve(nr, nc)

    carve(1, 1)

    for c in range(COLS):
        grid[0][c] = 1
        grid[ROWS - 1][c] = 1
    for r in range(ROWS):
        grid[r][0] = 1
        grid[r][COLS - 1] = 1

    (entry_r, entry_c), (exit_r, exit_c) = pick_entry_exit()
    grid[entry_r][entry_c] = 2
    grid[exit_r][exit_c]   = 3

    return grid, (entry_r, entry_c), (exit_r, exit_c)


def draw_maze(grid) -> io.BytesIO:
    """PNG du labyrinthe, en mémoire : plusieurs parties tournent en même temps, un fichier
    partagé sur disque pourrait servir le labyrinthe d'un joueur à un autre."""
    width  = COLS * CELL
    height = ROWS * CELL
    img  = Image.new("RGB", (width, height), WALL_COLOR)
    draw = ImageDraw.Draw(img)
    for r in range(ROWS):
        for c in range(COLS):
            x = c * CELL
            y = r * CELL
            v = grid[r][c]
            if   v == 2: color = ENTRY_COLOR
            elif v == 3: color = EXIT_COLOR
            elif v == 0: color = CORRIDOR_COLOR
            else:        color = WALL_COLOR
            draw.rectangle([x, y, x + CELL - 1, y + CELL - 1], fill=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def solve_maze(grid, entry, exit_pos):
    """BFS pour trouver le chemin solution. Retourne la liste de moves (h/b/d/g) ou None."""
    from collections import deque
    sr, sc = entry
    er, ec = exit_pos

    DIR_MAP = {(-1, 0): "h", (1, 0): "b", (0, 1): "d", (0, -1): "g"}

    queue = deque()
    queue.append((sr, sc, []))
    visited = [[False] * COLS for _ in range(ROWS)]
    visited[sr][sc] = True

    while queue:
        r, c, path = queue.popleft()
        if (r, c) == (er, ec):
            return path
        for (dr, dc), move in DIR_MAP.items():
            nr, nc = r + dr, c + dc
            if 0 <= nr < ROWS and 0 <= nc < COLS and not visited[nr][nc] and grid[nr][nc] != 1:
                visited[nr][nc] = True
                queue.append((nr, nc, path + [move]))
    return None


def verify_solution(grid, entry, exit_pos, moves_str):
    """Vérifie si le chemin soumis par le joueur est valide."""
    # Tolère "d-b-g", "d b g", "d,b,g" ou "dbg" : seules les lettres h/b/d/g comptent, tout
    # autre caractère que ces séparateurs fait échouer le chemin.
    if re.search(r"[^hbdg\s,\-]", moves_str.lower()):
        return False
    moves = re.findall(r"[hbdg]", moves_str.lower())
    if not moves:
        return False
    MOVE_MAP = {"h": (-1, 0), "b": (1, 0), "d": (0, 1), "g": (0, -1)}
    r, c = entry
    for move in moves:
        if move not in MOVE_MAP:
            return False
        dr, dc = MOVE_MAP[move]
        nr, nc = r + dr, c + dc
        if not (0 <= nr < ROWS and 0 <= nc < COLS):
            return False
        if grid[nr][nc] == 1:
            return False
        r, c = nr, nc
    return (r, c) == exit_pos