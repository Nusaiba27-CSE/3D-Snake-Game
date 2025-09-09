from OpenGL.GL import *
from OpenGL.GLUT import *
from OpenGL.GLU import *
from OpenGL.GLUT import GLUT_BITMAP_HELVETICA_18, GLUT_BITMAP_TIMES_ROMAN_24
import random
import math

# --------------------
# Config / Constants
# --------------------
GAME_WIDTH = 800
GAME_HEIGHT = 800
BASE_SPEED_MS = 450 # initial (slower) speed: ms between moves
MIN_SPEED_MS = 100  # fastest speed (lower ms = faster)
SPACE_SIZE = 50
GRID_SIZE = GAME_WIDTH // SPACE_SIZE
BODY_PARTS_DEFAULT = 3

# Colors
SNAKE_COLOR = (0.0, 0.8, 0.2)
SNAKE_HEAD_COLOR = (0.2, 0.95, 0.3)
SNAKE_EYE_COLOR = (1.0, 0.0, 0.0)
FOOD_COLOR = (1.0, 0.3, 0.1)
BIG_FOOD_COLOR = (0.95, 0.5, 0.05)
GRID_COLOR = (0.3, 0.3, 0.3)
BACKGROUND_COLOR = (0.05, 0.05, 0.08)
LIFE_COLOR = (1.0, 0.2, 0.2)

# Floor colors for different stages
STAGE_1_FLOOR_COLOR1 = (0.05, 0.05, 0.05)  # Black
STAGE_1_FLOOR_COLOR2 = (0.9, 0.9, 0.9)     # White
STAGE_2_FLOOR_COLOR1 = (0.1, 0.2, 0.5)     # Dark blue
STAGE_2_FLOOR_COLOR2 = (0.4, 0.7, 1.0)     # Sky blue
STAGE_3_FLOOR_COLOR1 = (0.05, 0.05, 0.05)  # Black
STAGE_3_FLOOR_COLOR2 = (0.9, 0.9, 0.9)     # White

# Stages
STAGE_1 = 1
STAGE_2 = 2
STAGE_3 = 3
TARGET_POINTS_PER_STAGE = 10

# --------------------
# Game State globals
# --------------------
score = 0
stage = STAGE_1
stage_score = 0
lives = 3
stage_transition = False  # distinguishes stage-start pause from life-lost

class Snake:
    def __init__(self, size=BODY_PARTS_DEFAULT, start_pos=(0,0)):
        self.body_size = size
        self.coordinates = []
        self.direction = 'down'
        x0, y0 = start_pos
        for i in range(size):
            self.coordinates.append([x0 - i * SPACE_SIZE, y0])

snake = None
small_food = None
big_food = None
small_since_big = 0
walls = []

running = False
game_over = False
paused = False
speed_ms = BASE_SPEED_MS

# Camera / view
fovY = 60
orbit_angle = 45.0
orbit_height = 450.0
follow_mode = False

# pulse for big food
pulse_t = 0.0

# --------------------
# Utilities
# --------------------
def grid_rand_coord():
    half_cells = GRID_SIZE // 2
    cx = random.randint(-half_cells, half_cells - 1) * SPACE_SIZE
    cy = random.randint(-half_cells, half_cells - 1) * SPACE_SIZE
    return [cx, cy]

def point_in_walls(pt):
    x, y = pt
    for (x1, y1), (x2, y2) in walls:
        xa, xb = min(x1, x2), max(x1, x2)
        ya, yb = min(y1, y2), max(y1, y2)
        if xa <= x <= xb and ya <= y <= yb:
            return True
    return False

def spawn_small_food():
    global small_food
    attempts = 0
    while True:
        attempts += 1
        f = grid_rand_coord()
        if f not in snake.coordinates and not point_in_walls(f):
            small_food = f
            return
        if attempts > 2000:
            small_food = [0,0]
            return

def spawn_big_food():
    global big_food
    attempts = 0
    while True:
        attempts += 1
        f = grid_rand_coord()
        if f not in snake.coordinates and (small_food is None or f != small_food) and not point_in_walls(f):
            big_food = f
            return
        if attempts > 2000:
            big_food = None
            return

def reset_walls_for_stage(s):
    global walls
    walls = []
    g = GAME_WIDTH // 2
    thickness = SPACE_SIZE
    if s == STAGE_1:
        walls = []
    elif s == STAGE_2:
        # Border walls only for stage 2
        walls = [((-g, -g), (-g + thickness, g)),
                 ((g - thickness, -g), (g, g)),
                 ((-g, g - thickness), (g, g)),
                 ((-g, -g), (g, -g + thickness))]
    elif s == STAGE_3:
        # Simplified maze design for stage 3 - much easier and more open
        walls = []
        
        # Just a few simple barriers to create paths, not a complex maze
        barrier_size = 2 * SPACE_SIZE
        
        # Two horizontal barriers with gaps
        walls.append(((-barrier_size*1.5, barrier_size*0.8), (-barrier_size*0.3, barrier_size*0.8 + thickness)))
        walls.append(((barrier_size*0.3, barrier_size*0.8), (barrier_size*1.5, barrier_size*0.8 + thickness)))
        
        walls.append(((-barrier_size*1.5, -barrier_size*0.8 - thickness), (-barrier_size*0.3, -barrier_size*0.8)))
        walls.append(((barrier_size*0.3, -barrier_size*0.8 - thickness), (barrier_size*1.5, -barrier_size*0.8)))
        
        # Two vertical barriers with gaps
        walls.append(((barrier_size*0.8, -barrier_size*1.5), (barrier_size*0.8 + thickness, -barrier_size*0.3)))
        walls.append(((barrier_size*0.8, barrier_size*0.3), (barrier_size*0.8 + thickness, barrier_size*1.5)))
        
        walls.append(((-barrier_size*0.8 - thickness, -barrier_size*1.5), (-barrier_size*0.8, -barrier_size*0.3)))
        walls.append(((-barrier_size*0.8 - thickness, barrier_size*0.3), (-barrier_size*0.8, barrier_size*1.5)))

# --------------------
# Stage / game setup
# --------------------
def setup_stage(s):
    global snake, small_food, big_food, small_since_big, speed_ms, stage_score, running, game_over, lives
    reset_walls_for_stage(s)
    
    # Always start from center with same direction - no special positioning for stage 3
    snake = Snake(size=BODY_PARTS_DEFAULT, start_pos=(0, 0))
    snake.direction = 'down'  # Always start facing down
    
    # Set appropriate speed for each stage
    if s == STAGE_1:
        speed_ms = BASE_SPEED_MS
    elif s == STAGE_2:
        speed_ms = BASE_SPEED_MS + 50  # Slightly slower for stage 2
    elif s == STAGE_3:
        speed_ms = BASE_SPEED_MS + 100  # Slower for stage 3, but not too slow
    
    small_food = None
    big_food = None
    small_since_big = 0
    stage_score = 0
    spawn_small_food()
    running = False
    game_over = False

def reset_game_full():
    global score, stage, lives, stage_transition, speed_ms, paused
    score = 0
    stage = STAGE_1
    lives = 3
    stage_transition = False
    paused = False
    # Always reset to base speed when restarting the full game
    speed_ms = BASE_SPEED_MS
    setup_stage(stage)

# --------------------
# Collision checks & movement
# --------------------
def check_wall_collision(head):
    if stage == STAGE_1:
        return False
    elif stage == STAGE_2:
        # Stage 2 has border walls
        if point_in_walls(head):
            return True
        x,y = head
        half_w = GAME_WIDTH//2
        half_h = GAME_HEIGHT//2
        if x < -half_w or x >= half_w or y < -half_h or y >= half_h:
            return True
    elif stage == STAGE_3:
        # Stage 3 only has maze walls, no borders (wrapping enabled)
        if point_in_walls(head):
            return True
    return False

def check_self_collision(head):
    for seg in snake.coordinates[1:]:
        if head[0] == seg[0] and head[1] == seg[1]:
            return True
    return False

def wrap_coord(pt):
    x,y = pt
    half_w = GAME_WIDTH//2
    half_h = GAME_HEIGHT//2
    if x >= half_w:
        x = -half_w
    if x < -half_w:
        x = half_w - SPACE_SIZE
    if y >= half_h:
        y = -half_h
    if y < -half_h:
        y = half_h - SPACE_SIZE
    return [x,y]

def get_direction_delta(dir_str):
    if dir_str == 'up':
        return (0, -SPACE_SIZE)
    if dir_str == 'down':
        return (0, SPACE_SIZE)
    if dir_str == 'left':
        return (SPACE_SIZE, 0)
    if dir_str == 'right':
        return (-SPACE_SIZE, 0)
    return (0,0)

def can_change_direction_to(new_dir):
    cur_dx, cur_dy = get_direction_delta(snake.direction)
    new_dx, new_dy = get_direction_delta(new_dir)
    if (cur_dx + new_dx == 0) and (cur_dy + new_dy == 0):
        return False
    return True

# --------------------
# Game tick / logic
# --------------------
def next_turn(timer_id=0):
    global running, game_over, score, stage, stage_score, small_since_big, big_food, small_food, speed_ms, lives, stage_transition

    if game_over or paused or not running:
        glutTimerFunc(speed_ms, next_turn, 0)
        return

    hx, hy = snake.coordinates[0]
    dx, dy = get_direction_delta(snake.direction)
    new_head = [hx + dx, hy + dy]

    # Wrapping logic
    if stage == STAGE_1 or stage == STAGE_3:
        # Stage 1 and Stage 3 allow wrapping
        new_head = wrap_coord(new_head)
    
    # Check wall collision (Stage 2 has borders, Stage 3 has maze walls)
    if check_wall_collision(new_head):
        handle_collision()
        return

    if check_self_collision(new_head):
        handle_collision()
        return

    snake.coordinates.insert(0, new_head)

    grew = 0
    # small food
    if small_food and new_head[0] == small_food[0] and new_head[1] == small_food[1]:
        score += 1
        stage_score += 1
        small_since_big += 1
        
        # Much more conservative speed increases for all stages
        if stage == STAGE_1:
            # Moderate speed increase for stage 1
            speed_ms = max(MIN_SPEED_MS, int(speed_ms * 0.97))
        elif stage == STAGE_2:
            # Slower speed increase for stage 2
            speed_ms = max(MIN_SPEED_MS + 100, int(speed_ms * 0.99))
        elif stage == STAGE_3:
            # Very slow speed increase for stage 3
            speed_ms = max(MIN_SPEED_MS + 150, int(speed_ms * 0.995))
        
        if stage == STAGE_1:
            grew += 1
        elif stage == STAGE_2:
            if stage_score % 3 == 0:
                grew += 1
        elif stage == STAGE_3:
            if stage_score % 2 == 0:
                grew += 1
        spawn_small_food()
        if small_since_big >= (4 if stage == STAGE_1 else 3):
            if big_food is None:
                spawn_big_food()
            small_since_big = 0

    # big food
    elif big_food and new_head[0] == big_food[0] and new_head[1] == big_food[1]:
        score += 5
        stage_score += 5
        grew += (5 if stage == STAGE_1 else 2)
        big_food = None
        
        # Conservative speed boosts for big food
        if stage == STAGE_1:
            speed_ms = max(MIN_SPEED_MS, int(speed_ms * 0.95))
        elif stage == STAGE_2:
            speed_ms = max(MIN_SPEED_MS + 100, int(speed_ms * 0.98))
        elif stage == STAGE_3:
            speed_ms = max(MIN_SPEED_MS + 150, int(speed_ms * 0.99))

    if grew == 0:
        if len(snake.coordinates) > 0:
            snake.coordinates.pop()

    # Stage progression - speed will be reset in setup_stage()
    if stage == STAGE_1 and stage_score >= TARGET_POINTS_PER_STAGE:
        stage = STAGE_2
        lives = 3  # Reset lives when entering stage 2
        stage_transition = True
        setup_stage(stage)  # This will reset speed appropriately for stage 2
        # Force a redisplay and restart the timer with the new speed
        glutPostRedisplay()
        glutTimerFunc(speed_ms, next_turn, 0)
        return
    elif stage == STAGE_2 and stage_score >= TARGET_POINTS_PER_STAGE:
        stage = STAGE_3
        lives = 3  # Reset lives when entering stage 3
        stage_transition = True
        setup_stage(stage)  # This will set appropriate speed for stage 3
        # Force a redisplay and restart the timer with the new speed
        glutPostRedisplay()
        glutTimerFunc(speed_ms, next_turn, 0)
        return

    glutPostRedisplay()
    glutTimerFunc(speed_ms, next_turn, 0)

def handle_collision():
    global game_over, running, lives, speed_ms
    if stage == STAGE_1:
        game_over = True
        running = False
    elif stage in [STAGE_2, STAGE_3]:
        lives -= 1
        if lives <= 0:
            game_over = True
            running = False
        else:
            # Reset snake position after losing a life - always center start
            start_pos = (0, 0)
            snake.direction = 'down'  # Always face down when respawning
            
            # Reset speed to appropriate stage default when losing a life
            if stage == STAGE_2:
                speed_ms = BASE_SPEED_MS + 50
            elif stage == STAGE_3:
                speed_ms = BASE_SPEED_MS + 100
            
            snake.coordinates = []
            for i in range(BODY_PARTS_DEFAULT):
                snake.coordinates.append([start_pos[0] - i * SPACE_SIZE, start_pos[1]])
            running = False
    glutPostRedisplay()
    # Use appropriate speed for the timer after collision
    glutTimerFunc(speed_ms, next_turn, 0)

# --------------------
# Input handlers
# --------------------
def keyboardListener(key, x, y):
    global running, paused, game_over
    try:
        k = key.decode('utf-8').lower()
    except:
        return

    if k == 's':
        if not running and not game_over:
            running = True
            glutTimerFunc(0, next_turn, 0)
        else:
            running = not running
            paused = not running
    elif k == 'r':
        reset_game_full()
        glutPostRedisplay()
    elif k == 'a':
        change_camera_height(30)
    elif k == 'd':
        change_camera_height(-30)
    elif k == 'q':
        orbit_left(12)
    elif k == 'e':
        orbit_right(12)

def specialKeyListener(key, x, y):
    if key == GLUT_KEY_UP and can_change_direction_to('up'):
        snake.direction = 'up'
    elif key == GLUT_KEY_DOWN and can_change_direction_to('down'):
        snake.direction = 'down'
    elif key == GLUT_KEY_LEFT and can_change_direction_to('left'):
        snake.direction = 'left'
    elif key == GLUT_KEY_RIGHT and can_change_direction_to('right'):
        snake.direction = 'right'
    glutPostRedisplay()

def mouseListener(button, state, x, y):
    global follow_mode
    if button == GLUT_RIGHT_BUTTON and state == GLUT_DOWN:
        follow_mode = not follow_mode
        glutPostRedisplay()

# --------------------
# Camera helpers
# --------------------
def change_camera_height(delta):
    global orbit_height
    orbit_height = max(120.0, min(1200.0, orbit_height + delta))
    glutPostRedisplay()

def orbit_left(amount_deg=10.0):
    global orbit_angle
    orbit_angle = (orbit_angle + amount_deg) % 360.0
    glutPostRedisplay()

def orbit_right(amount_deg=10.0):
    global orbit_angle
    orbit_angle = (orbit_angle - amount_deg) % 360.0
    glutPostRedisplay()

# --------------------
# Drawing helpers
# --------------------
def draw_cube_at_cell(x, y, color):
    glPushMatrix()
    glTranslatef(x + SPACE_SIZE/2, y + SPACE_SIZE/2, SPACE_SIZE/2)
    glColor3f(*color)
    glutSolidCube(SPACE_SIZE * 0.95)
    glPopMatrix()

def draw_sphere_at_cell(x, y, radius, color):
    glPushMatrix()
    glTranslatef(x + SPACE_SIZE/2, y + SPACE_SIZE/2, radius)
    glColor3f(*color)
    quad = gluNewQuadric()
    gluSphere(quad, radius, 16, 16)
    glPopMatrix()

def draw_checkered_floor():
    """Draw a checkered floor pattern based on the current stage"""
    if stage == STAGE_1:
        color1, color2 = STAGE_1_FLOOR_COLOR1, STAGE_1_FLOOR_COLOR2
    elif stage == STAGE_2:
        color1, color2 = STAGE_2_FLOOR_COLOR1, STAGE_2_FLOOR_COLOR2
    else:  # STAGE_3
        color1, color2 = STAGE_3_FLOOR_COLOR1, STAGE_3_FLOOR_COLOR2
    
    for i in range(-GRID_SIZE//2, GRID_SIZE//2):
        for j in range(-GRID_SIZE//2, GRID_SIZE//2):
            x = i * SPACE_SIZE
            y = j * SPACE_SIZE
            
            # Checkered pattern
            if (i + j) % 2 == 0:
                glColor3f(*color1)
            else:
                glColor3f(*color2)
            
            glBegin(GL_QUADS)
            glVertex3f(x, y, 0)
            glVertex3f(x + SPACE_SIZE, y, 0)
            glVertex3f(x + SPACE_SIZE, y + SPACE_SIZE, 0)
            glVertex3f(x, y + SPACE_SIZE, 0)
            glEnd()

def draw_grid():
    glColor3f(*GRID_COLOR)
    glBegin(GL_LINES)
    for i in range(-GRID_SIZE//2, GRID_SIZE//2 + 1):
        x = i * SPACE_SIZE
        glVertex3f(x, -GAME_HEIGHT//2, 0.1)
        glVertex3f(x, GAME_HEIGHT//2, 0.1)
    for i in range(-GRID_SIZE//2, GRID_SIZE//2 + 1):
        y = i * SPACE_SIZE
        glVertex3f(-GAME_WIDTH//2, y, 0.1)
        glVertex3f(GAME_WIDTH//2, y, 0.1)
    glEnd()

def draw_walls():
    if not walls:
        return
    glColor3f(0.6, 0.2, 0.2)
    for (x1,y1), (x2,y2) in walls:
        h = SPACE_SIZE * 1.8
        glBegin(GL_QUADS)
        # top
        glVertex3f(x1, y1, h); glVertex3f(x2, y1, h); glVertex3f(x2, y2, h); glVertex3f(x1, y2, h)
        # side 1
        glVertex3f(x1, y1, 0); glVertex3f(x2, y1, 0); glVertex3f(x2, y1, h); glVertex3f(x1, y1, h)
        # side 2
        glVertex3f(x2, y1, 0); glVertex3f(x2, y2, 0); glVertex3f(x2, y2, h); glVertex3f(x2, y1, h)
        # side 3
        glVertex3f(x2, y2, 0); glVertex3f(x1, y2, 0); glVertex3f(x1, y2, h); glVertex3f(x2, y2, h)
        # side 4
        glVertex3f(x1, y2, 0); glVertex3f(x1, y1, 0); glVertex3f(x1, y1, h); glVertex3f(x1, y2, h)
        glEnd()

def draw_snake_head_with_features(x, y, direction):
    """Draw snake head with eyes and tongue"""
    head_radius = SPACE_SIZE * 0.45
    eye_radius = SPACE_SIZE * 0.08

    # Draw main head
    glPushMatrix()
    glTranslatef(x + SPACE_SIZE/2, y + SPACE_SIZE/2, head_radius)
    glColor3f(*SNAKE_HEAD_COLOR)
    quad = gluNewQuadric()
    gluSphere(quad, head_radius, 16, 16)
    glPopMatrix()

    # Calculate eye positions based on direction
    eye_offset = head_radius * 0.9
    eye_height = head_radius * 1.2

    if direction == 'up':
        eye1_pos = (x + SPACE_SIZE/2 - eye_offset/2, y + SPACE_SIZE/2 - eye_offset, eye_height)
        eye2_pos = (x + SPACE_SIZE/2 + eye_offset/2, y + SPACE_SIZE/2 - eye_offset, eye_height)
        tongue_dir = (0, -1)
    elif direction == 'down':
        eye1_pos = (x + SPACE_SIZE/2 - eye_offset/2, y + SPACE_SIZE/2 + eye_offset, eye_height)
        eye2_pos = (x + SPACE_SIZE/2 + eye_offset/2, y + SPACE_SIZE/2 + eye_offset, eye_height)
        tongue_dir = (0, 1)
    elif direction == 'left':
        eye1_pos = (x + SPACE_SIZE/2 - eye_offset, y + SPACE_SIZE/2 - eye_offset/2, eye_height)
        eye2_pos = (x + SPACE_SIZE/2 - eye_offset, y + SPACE_SIZE/2 + eye_offset/2, eye_height)
        tongue_dir = (-1, 0)
    else:  # right
        eye1_pos = (x + SPACE_SIZE/2 + eye_offset, y + SPACE_SIZE/2 - eye_offset/2, eye_height)
        eye2_pos = (x + SPACE_SIZE/2 + eye_offset, y + SPACE_SIZE/2 + eye_offset/2, eye_height)
        tongue_dir = (1, 0)

    # Draw eyes
    glColor3f(*SNAKE_EYE_COLOR)
    for eye_pos in [eye1_pos, eye2_pos]:
        glPushMatrix()
        glTranslatef(*eye_pos)
        glutSolidSphere(eye_radius, 8, 8)
        glPopMatrix()

    # Draw a small nose/mouth indicator
    nose_size = eye_radius * 0.8
    glColor3f(0.0, 0.0, 0.0)  # Black nose

    if direction == 'up':
        nose_pos = (x + SPACE_SIZE/2, y + SPACE_SIZE/2 - eye_offset * 1.5, eye_height)
    elif direction == 'down':
        nose_pos = (x + SPACE_SIZE/2, y + SPACE_SIZE/2 + eye_offset * 1.5, eye_height)
    elif direction == 'left':
        nose_pos = (x + SPACE_SIZE/2 - eye_offset * 1.5, y + SPACE_SIZE/2, eye_height)
    else:  # right
        nose_pos = (x + SPACE_SIZE/2 + eye_offset * 1.5, y + SPACE_SIZE/2, eye_height)

    glPushMatrix()
    glTranslatef(*nose_pos)
    glutSolidSphere(nose_size, 6, 6)
    glPopMatrix()

    # Draw tongue (red cylinder)
    tongue_length = SPACE_SIZE * 0.5
    tongue_radius = eye_radius * 0.4
    tongue_x = nose_pos[0] + tongue_dir[0] * tongue_length * 0.7
    tongue_y = nose_pos[1] + tongue_dir[1] * tongue_length * 0.7
    tongue_z = nose_pos[2]
    glPushMatrix()
    glColor3f(1.0, 0.0, 0.0)  # Red tongue
    glTranslatef(nose_pos[0], nose_pos[1], nose_pos[2])
    if direction == 'up':
        glRotatef(90, 1, 0, 0)
    elif direction == 'down':
        glRotatef(-90, 1, 0, 0)
    elif direction == 'left':
        glRotatef(90, 0, 1, 0)
    elif direction == 'right':
        glRotatef(-90, 0, 1, 0)
    quad = gluNewQuadric()
    gluCylinder(quad, tongue_radius, tongue_radius, tongue_length, 8, 1)
    glPopMatrix()

def draw_snake():
    for i, (x,y) in enumerate(snake.coordinates):
        if i == 0:
            # Draw head with features
            draw_snake_head_with_features(x, y, snake.direction)
        else:
            # Draw body segments
            draw_sphere_at_cell(x, y, SPACE_SIZE*0.4, SNAKE_COLOR)

def draw_foods():
    global pulse_t
    if small_food:
        draw_sphere_at_cell(small_food[0], small_food[1], SPACE_SIZE*0.28, FOOD_COLOR)
    if big_food:
        pulse_t += 0.05
        scale = 0.8 + 0.2 * math.sin(pulse_t * 4.0)
        draw_sphere_at_cell(big_food[0], big_food[1], SPACE_SIZE*0.6 * scale, BIG_FOOD_COLOR)

def draw_hud_background(x, y, width, height):
    glColor4f(0.1, 0.1, 0.15, 0.9)
    glBegin(GL_QUADS)
    glVertex2f(x, y); glVertex2f(x + width, y); glVertex2f(x + width, y + height); glVertex2f(x, y + height)
    glEnd()

def draw_text(x, y, text, font=GLUT_BITMAP_HELVETICA_18, color=(1,1,1)):
    glColor3f(*color)
    # glWindowPos2f is more robust for raster text placement in this context
    glWindowPos2f(x, y)
    for ch in text:
        glutBitmapCharacter(font, ord(ch))

# --------------------
# Camera / GL setup
# --------------------
def setupCamera(window_w=1000, window_h=800):
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(fovY, window_w/float(window_h), 0.1, 4000)
    glMatrixMode(GL_MODELVIEW)
    glLoadIdentity()
    if follow_mode and snake and len(snake.coordinates) > 0:
        hx, hy = snake.coordinates[0]
        dx, dy = get_direction_delta(snake.direction)
        cam_x = hx - dx * 0.5; cam_y = hy - dy * 0.5; cam_z = SPACE_SIZE * 1.2
        look_x = hx + dx * 2.0; look_y = hy + dy * 2.0
        gluLookAt(cam_x, cam_y, cam_z, look_x, look_y, cam_z, 0,0,1)
    else:
        r = (GAME_WIDTH//2) * 1.4
        ang = math.radians(orbit_angle)
        cx = r * math.cos(ang); cy = r * math.sin(ang); cz = orbit_height
        gluLookAt(cx, cy, cz,  0, 0, 0,  0,0,1)

# --------------------
# Main display
# --------------------
def showScreen():
    global stage_transition
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    glViewport(0, 0, 1000, 800)

    setupCamera(1000, 800)
    glDisable(GL_LIGHTING)
    glDisable(GL_CULL_FACE)

    # Draw checkered floor based on stage
    draw_checkered_floor()
    
    draw_grid()
    draw_walls()
    draw_foods()
    draw_snake()

    # HUD 2D pass
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    gluOrtho2D(0, 1000, 0, 800)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    # Top-left stats background
    draw_hud_background(10, 740, 300, 70)
    draw_text(20, 790, f"SCORE: {score}", GLUT_BITMAP_HELVETICA_18, (0.9,0.9,1.0))
    stage_names = ["", "STAGE 1: NO WALLS", "STAGE 2: BORDER", "STAGE 3: MAZE"]
    stage_name = stage_names[stage] if stage <= 3 else f"STAGE {stage}"
    draw_text(20, 770, stage_name, GLUT_BITMAP_HELVETICA_18, (1.0, 0.8, 0.2))
    draw_text(20, 750, f"Stage Points: {stage_score}/{TARGET_POINTS_PER_STAGE}", GLUT_BITMAP_HELVETICA_18, (0.7,0.9,0.7))

    # Lives display for stages 2 and 3
    if stage in [STAGE_2, STAGE_3]:
        draw_hud_background(10, 680, 200, 50)
        draw_text(20, 710, f"LIVES LEFT: {lives}", GLUT_BITMAP_HELVETICA_18, (1.0,0.3,0.3))
        for i in range(max(lives, 0)):
            glPushMatrix()
            glTranslatef(40 + i * 30, 690, 0)
            glColor3f(*LIFE_COLOR)
            glutSolidSphere(8, 12, 12)
            glPopMatrix()

    # Controls help (bottom-left)
    draw_hud_background(10, 10, 350, 120)
    draw_text(20, 120, "CONTROLS:", GLUT_BITMAP_HELVETICA_18, (1.0,1.0,0.5))
    draw_text(20, 100, "S: Start/Pause Game", color=(0.9,0.9,0.9))
    draw_text(20, 80, "R: Restart Game", color=(0.9,0.9,0.9))
    draw_text(20, 60, "Arrow Keys: Move Snake", color=(0.9,0.9,0.9))
    draw_text(20, 40, "Right Click: Toggle Follow Camera", color=(0.9,0.9,0.9))
    draw_text(20, 20, "A/D: Camera Height  Q/E: Orbit Camera", color=(0.9,0.9,0.9))

    # Game status overlays
    if game_over:
        draw_hud_background(300, 340, 400, 130)
        draw_text(420, 450, "GAME OVER", GLUT_BITMAP_TIMES_ROMAN_24, (1.0,0.2,0.2))
        draw_text(420, 420, f"Final Score: {score}", GLUT_BITMAP_HELVETICA_18, (1.0,1.0,1.0))
        draw_text(400, 395, "Press 'R' to restart", GLUT_BITMAP_HELVETICA_18, (0.8,0.8,1.0))
    elif not running and stage in [STAGE_2, STAGE_3] and lives > 0:
        # show welcome message after stage transition, otherwise show life lost
        if stage_transition:
            draw_hud_background(300, 360, 400, 100)
            draw_text(360, 420, f"WELCOME TO STAGE {stage}", GLUT_BITMAP_HELVETICA_18, (0.5,1.0,0.5))
            draw_text(400, 400, "Press 'S' to continue", color=(0.8,0.8,1.0))
            stage_transition = False
        else:
            draw_hud_background(340, 360, 320, 100)
            draw_text(420, 430, "WELCOME TO STAGE {stage}", GLUT_BITMAP_HELVETICA_18, (1.0,0.5,0.2))
            draw_text(380, 410, f"Lives Remaining: {lives}", color=(1.0,0.8,0.8))
            draw_text(400, 390, "Press 'S' to continue", color=(0.8,0.8,1.0))
    elif not running:
        draw_hud_background(380, 360, 260, 100)
        draw_text(470, 430, "READY", GLUT_BITMAP_HELVETICA_18, (0.5,1.0,0.5))
        draw_text(420, 410, "Press 'S' to start", color=(0.8,0.8,1.0))
        if paused:
            draw_text(470, 390, "PAUSED", color=(1.0,1.0,0.5))

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)

    glutSwapBuffers()

# --------------------
# Init / main
# --------------------
def init_gl_state():
    glClearColor(*BACKGROUND_COLOR, 1.0)
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

def main():
    random.seed(42)
    glutInit()
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
    glutInitWindowSize(1000, 800)
    glutInitWindowPosition(50, 50)
    glutCreateWindow(b"3D Snake - Enhanced with Features")
    init_gl_state()
    reset_game_full()
    glutDisplayFunc(showScreen)
    glutKeyboardFunc(keyboardListener)
    glutSpecialFunc(specialKeyListener)
    glutMouseFunc(mouseListener)
    glutIdleFunc(lambda: None)
    glutMainLoop()

if __name__ == "__main__":
    main()
