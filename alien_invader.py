import cv2
import json
import math
import numpy as np
import os
import random
import time
from hand_tracker import HandTracker, find_working_camera

# Ukuran Layar Game
WIDTH, HEIGHT = 800, 600
HIGHSCORE_FILE = "highscores.json"


def load_highscores():
    """Membaca daftar 5 skor tertinggi dari file JSON lokal."""
    if os.path.exists(HIGHSCORE_FILE):
        try:
            with open(HIGHSCORE_FILE, "r") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return sorted(data, reverse=True)[:5]
        except Exception:
            pass
    return []


def save_highscore(new_score):
    """Menyimpan skor baru jika > 0 dan mengembalikan (daftar_top_5, apakah_rekor_baru)."""
    scores = load_highscores()
    is_new_record = False
    if new_score > 0:
        if len(scores) == 0 or new_score > scores[0]:
            is_new_record = True
        scores.append(new_score)
        scores = sorted(scores, reverse=True)[:5]
        try:
            with open(HIGHSCORE_FILE, "w") as f:
                json.dump(scores, f)
        except Exception:
            pass
    return scores, is_new_record


def draw_retro_ship(canvas, x, y, is_shooting, has_buff=False, is_invulnerable=False, ult_active=False):
    """Menggambar pesawat luar angkasa pemain."""
    if is_invulnerable and not ult_active and int(time.time() * 15) % 2 == 0:
        return

    if ult_active:
        # Mega Laser Beam ke atas saat Ultimate aktif
        cv2.rectangle(canvas, (x - 28, 0), (x + 28, y - 20), (255, 180, 0), -1)
        cv2.rectangle(canvas, (x - 14, 0), (x + 14, y - 20), (255, 255, 220), -1)
        cv2.circle(canvas, (x, y), 42, (255, 200, 50), 3)
    elif has_buff:
        cv2.circle(canvas, (x, y), 34, (255, 255, 0), 2)

    color = (50, 230, 255) if ult_active else ((255, 220, 0) if is_shooting else (255, 255, 255))
    points = np.array([
        [x, y - 25],
        [x - 10, y - 5],
        [x - 28, y + 18],
        [x - 10, y + 12],
        [x - 6, y + 22],
        [x + 6, y + 22],
        [x + 10, y + 12],
        [x + 28, y + 18],
        [x + 10, y - 5]
    ], np.int32)
    cv2.fillPoly(canvas, [points], color)
    cv2.rectangle(canvas, (x - 4, y - 4), (x + 4, y + 8), (50, 230, 255), -1)


def draw_normal_alien(canvas, ax, ay, aw=40, ah=32):
    """Musuh 1: Biasa (Merah, kotak retro)."""
    cv2.rectangle(canvas, (ax, ay), (ax + aw, ay + ah), (65, 65, 255), -1)
    cv2.rectangle(canvas, (ax + 8, ay + 10), (ax + 14, ay + 16), (10, 10, 25), -1)
    cv2.rectangle(canvas, (ax + aw - 14, ay + 10), (ax + aw - 8, ay + 16), (10, 10, 25), -1)


def draw_shooter_alien(canvas, ax, ay, aw=46, ah=36):
    """Musuh 2: Penembak (Ungu terang, sayap bertanduk + meriam)."""
    cx = ax + aw // 2
    points = np.array([
        [ax + 6, ay],
        [ax + 14, ay + 8],
        [ax + aw - 14, ay + 8],
        [ax + aw - 6, ay],
        [ax + aw, ay + 18],
        [ax + aw - 10, ay + 28],
        [cx + 4, ay + ah],
        [cx - 4, ay + ah],
        [ax + 10, ay + 28],
        [ax, ay + 18]
    ], np.int32)
    cv2.fillPoly(canvas, [points], (230, 50, 200))
    cv2.rectangle(canvas, (ax + 12, ay + 13), (ax + 18, ay + 19), (50, 240, 255), -1)
    cv2.rectangle(canvas, (ax + aw - 18, ay + 13), (ax + aw - 12, ay + 19), (50, 240, 255), -1)
    cv2.rectangle(canvas, (cx - 3, ay + 26), (cx + 3, ay + ah), (0, 140, 255), -1)


def draw_shield_alien(canvas, ax, ay, aw=48, ah=38, shield_active=True):
    """Musuh 3: Shielded Alien (Heksagon hijau zamrud + cincin energi berkedip tiap 1 detik)."""
    cx = ax + aw // 2
    cy = ay + ah // 2

    points = np.array([
        [ax + 12, ay],
        [ax + aw - 12, ay],
        [ax + aw, cy],
        [ax + aw - 12, ay + ah],
        [ax + 12, ay + ah],
        [ax, cy]
    ], np.int32)
    cv2.fillPoly(canvas, [points], (160, 210, 40))

    core_color = (255, 220, 50) if shield_active else (0, 120, 255)
    cv2.circle(canvas, (cx, cy), 8, core_color, -1)

    if shield_active:
        cv2.circle(canvas, (cx, cy), 32, (255, 255, 0), 3)
        cv2.circle(canvas, (cx, cy), 28, (255, 180, 50), 1)


def draw_boss_mothership(canvas, boss):
    """Menggambar Boss Kapal Induk beserta efek laser telegraph/firing."""
    bx, by = int(boss["x"]), int(boss["y"])
    bw, bh = boss["w"], boss["h"]
    cx = bx + bw // 2
    cy = by + bh // 2
    is_enraged = boss["hp"] <= (boss["max_hp"] * 0.5)

    if boss["laser_state"] == "warning":
        for ly in range(by + bh, HEIGHT, 24):
            cv2.line(canvas, (cx, ly), (cx, min(HEIGHT, ly + 12)), (0, 60, 255), 2)
    elif boss["laser_state"] == "firing":
        cv2.rectangle(canvas, (cx - 16, by + bh - 5), (cx + 16, HEIGHT), (40, 40, 255), -1)
        cv2.rectangle(canvas, (cx - 6, by + bh - 5), (cx + 6, HEIGHT), (255, 255, 255), -1)

    hull_color = (40, 30, 190) if is_enraged else (140, 50, 130)
    trim_color = (0, 165, 255) if is_enraged else (255, 220, 50)

    hull_points = np.array([
        [bx + 25, by],
        [bx + bw - 25, by],
        [bx + bw, by + 28],
        [bx + bw - 15, by + bh - 12],
        [cx + 22, by + bh],
        [cx - 22, by + bh],
        [bx + 15, by + bh - 12],
        [bx, by + 28]
    ], np.int32)
    cv2.fillPoly(canvas, [hull_points], hull_color)
    cv2.polylines(canvas, [hull_points], True, trim_color, 3)

    cv2.rectangle(canvas, (bx + 12, by + bh - 16), (bx + 28, by + bh + 6), trim_color, -1)
    cv2.rectangle(canvas, (bx + bw - 28, by + bh - 16), (bx + bw - 12, by + bh + 6), trim_color, -1)

    pulse = int(abs(math.sin(time.time() * 8)) * 5)
    cv2.circle(canvas, (cx, cy + 4), 16 + pulse, (0, 80, 255) if is_enraged else (255, 180, 0), -1)
    cv2.circle(canvas, (cx, cy + 4), 9, (255, 255, 255), -1)


def draw_powerup_item(canvas, ix, iy, item_type):
    """Menggambar item bantuan yang jatuh."""
    if item_type == "health":
        cv2.rectangle(canvas, (ix - 14, iy - 14), (ix + 14, iy + 14), (60, 220, 60), -1)
        cv2.rectangle(canvas, (ix - 14, iy - 14), (ix + 14, iy + 14), (255, 255, 255), 2)
        cv2.rectangle(canvas, (ix - 3, iy - 9), (ix + 3, iy + 9), (255, 255, 255), -1)
        cv2.rectangle(canvas, (ix - 9, iy - 3), (ix + 9, iy + 3), (255, 255, 255), -1)
    elif item_type == "spread_shot":
        diamond = np.array([
            [ix, iy - 16],
            [ix + 16, iy],
            [ix, iy + 16],
            [ix - 16, iy]
        ], np.int32)
        cv2.fillPoly(canvas, [diamond], (255, 230, 0))
        cv2.polylines(canvas, [diamond], True, (255, 255, 255), 2)
        cv2.line(canvas, (ix, iy + 5), (ix, iy - 7), (25, 10, 10), 2)
        cv2.line(canvas, (ix, iy + 5), (ix - 7, iy - 5), (25, 10, 10), 2)
        cv2.line(canvas, (ix, iy + 5), (ix + 7, iy - 5), (25, 10, 10), 2)


def spawn_boss(boss_level):
    """Membuat entitas Boss dengan HP bertambah dan kecepatan serangan +10% per iterasi."""
    max_hp = 80 + (boss_level - 1) * 40
    atk_speed_mult = 1.10 ** (boss_level - 1)
    now = time.time()
    return {
        "x": float(WIDTH // 2 - 85),
        "y": -90.0,
        "target_y": 85.0,
        "w": 170,
        "h": 75,
        "vx": 3.0 * atk_speed_mult,
        "hp": max_hp,
        "max_hp": max_hp,
        "level": boss_level,
        "atk_speed_mult": atk_speed_mult,
        "last_fan_shot": now,
        "last_radial_shot": now + (1.5 / atk_speed_mult),
        "radial_offset": 0.0,
        "laser_state": "idle",
        "laser_timer": now + (3.5 / atk_speed_mult)
    }


def main():
    cap = find_working_camera()
    if cap is None:
        print("ERROR: Kamera tidak ditemukan!")
        return

    tracker = HandTracker(model_path="hand_landmarker.task", max_hands=1)
    timestamp_ms = 0

    game_state = "START"
    highscores = load_highscores()
    is_new_record = False
    open_hand_hold_time = 0.0

    player_x = WIDTH // 2
    player_y = HEIGHT - 80
    bullets = []
    enemy_bullets = []
    aliens = []
    items = []
    stars = [[random.randint(0, WIDTH - 1), random.randint(0, HEIGHT - 1), random.randint(1, 3)] for _ in range(50)]

    score = 0
    lives = 3
    max_lives = 5
    enemies_killed = 0

    invulnerable_until = 0.0
    shot_cooldown = 0.20
    spread_end_time = 0.0
    last_shot_time = 0.0

    # Variabel Ultimate Bar & Mega Laser
    ult_charge = 0.0          # 0.0 sampai 100.0
    max_ult_charge = 100.0
    ult_end_time = 0.0
    ult_last_tick = 0.0
    back_hand_hold_time = 0.0
    shockwave_radius = 0      # Efek visual gelombang kejut saat ult aktif
    shockwave_origin = (0, 0)

    base_spawn_interval = 1.05
    spawn_interval = base_spawn_interval
    last_spawn_time = 0.0

    boss = None
    boss_level = 0
    bosses_defeated = 0
    normal_play_time = 0.0
    boss_spawn_interval = 30.0
    last_frame_time = time.time()

    window_name = "Hand-Controlled Retro Alien Invader"

    def reset_game():
        nonlocal score, lives, enemies_killed, spread_end_time, invulnerable_until
        nonlocal boss, boss_level, bosses_defeated, normal_play_time, spawn_interval
        nonlocal is_new_record, open_hand_hold_time, ult_charge, ult_end_time
        nonlocal back_hand_hold_time, shockwave_radius
        score = 0
        lives = 3
        enemies_killed = 0
        spread_end_time = 0.0
        invulnerable_until = 0.0
        boss = None
        boss_level = 0
        bosses_defeated = 0
        normal_play_time = 0.0
        spawn_interval = base_spawn_interval
        is_new_record = False
        open_hand_hold_time = 0.0
        ult_charge = 0.0
        ult_end_time = 0.0
        back_hand_hold_time = 0.0
        shockwave_radius = 0
        bullets.clear()
        enemy_bullets.clear()
        aliens.clear()
        items.clear()

    while True:
        current_time = time.time()
        dt = current_time - last_frame_time
        last_frame_time = current_time

        canvas = np.full((HEIGHT, WIDTH, 3), (25, 10, 10), dtype=np.uint8)

        has_spread_buff = current_time < spread_end_time
        ult_active = current_time < ult_end_time
        is_invulnerable = (current_time < invulnerable_until) or ult_active

        # 1. Baca Kamera & Deteksi Tangan (Telapak vs Punggung Tangan)
        success, img = cap.read()
        is_shooting = False
        hand_detected = False
        hand_facing = "UNKNOWN"
        hand_status_text = "Tangan Tidak Terdeteksi"
        mini_cam = None

        if success and img is not None:
            img = cv2.flip(img, 1)
            cam_h, cam_w, _ = img.shape
            timestamp_ms += 33

            img = tracker.find_hands(img, timestamp_ms, draw=True)
            lm_list = tracker.get_landmarks(img)

            if len(lm_list) != 0:
                hand_detected = True
                hand_facing = tracker.get_hand_facing(lm_list)
                raw_x, raw_y = lm_list[9][1], lm_list[9][2]
                target_x = int((raw_x / cam_w) * WIDTH)
                target_y = int((raw_y / cam_h) * HEIGHT)

                player_x += int((target_x - player_x) * 0.35)
                player_y += int((target_y - player_y) * 0.35)

                player_x = max(30, min(WIDTH - 30, player_x))
                player_y = max(40, min(HEIGHT - 30, player_y))

                fingers = tracker.fingers_up(lm_list)
                total_fingers = fingers.count(1)

                if hand_facing == "BACK":
                    is_shooting = False
                    hand_status_text = "PUNGGUNG TANGAN (ULTIMATE!)"
                elif total_fingers >= 3:
                    is_shooting = True
                    hand_status_text = "TELAPAK TERBUKA (TEMBAK)"
                elif total_fingers == 0:
                    is_shooting = False
                    hand_status_text = "MENGEPAL (TAHAN)"
                else:
                    hand_status_text = f"TELAPAK ({total_fingers} JARI)"

            mini_cam = cv2.resize(img, (180, 135))

        for star in stars:
            star[1] = (star[1] + star[2]) % HEIGHT
            cv2.circle(canvas, (star[0], star[1]), 1, (180, 150, 150), -1)

        # ==========================================================
        # STATE 1: START SCREEN & HIGHSCORE LEADERBOARD
        # ==========================================================
        if game_state == "START":
            cv2.putText(canvas, "RETRO ALIEN INVADER", (WIDTH // 2 - 265, 80),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.35, (50, 230, 255), 3)
            cv2.putText(canvas, "HAND-TRACKING EDITION", (WIDTH // 2 - 165, 115),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 220, 0), 2)

            panel_x, panel_y, panel_w, panel_h = WIDTH // 2 - 190, 140, 380, 205
            cv2.rectangle(canvas, (panel_x, panel_y), (panel_x + panel_w, panel_y + panel_h), (45, 25, 35), -1)
            cv2.rectangle(canvas, (panel_x, panel_y), (panel_x + panel_w, panel_y + panel_h), (255, 220, 0), 2)

            cv2.putText(canvas, "TOP 5 HIGHSCORES", (panel_x + 82, panel_y + 32),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.72, (255, 255, 255), 2)
            cv2.line(canvas, (panel_x + 20, panel_y + 44), (panel_x + panel_w - 20, panel_y + 44), (120, 120, 150), 1)

            if len(highscores) == 0:
                cv2.putText(canvas, "Belum ada rekor tersimpan", (panel_x + 62, panel_y + 120),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.62, (180, 180, 200), 1)
            else:
                for idx, hs in enumerate(highscores):
                    rank_color = (50, 230, 255) if idx == 0 else (230, 230, 230)
                    cv2.putText(canvas, f"#{idx + 1}   {hs} PTS", (panel_x + 115, panel_y + 74 + idx * 27),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.68, rank_color, 2)

            cv2.putText(canvas, "Buka Telapak Tangan 1 Detik atau Tekan 'SPACE' untuk Mulai",
                        (WIDTH // 2 - 295, 385), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (100, 255, 100), 2)
            cv2.putText(canvas, "Telapak Buka = Tembak | Kepal = Tahan | Punggung Tangan = ULTIMATE",
                        (WIDTH // 2 - 325, 412), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 220, 100), 1)

            if hand_detected and is_shooting and hand_facing == "PALM":
                open_hand_hold_time += dt
            else:
                open_hand_hold_time = max(0.0, open_hand_hold_time - dt * 1.5)

            bar_w = 260
            bar_x = WIDTH // 2 - bar_w // 2
            bar_y = 432
            progress = min(1.0, open_hand_hold_time / 1.0)
            cv2.rectangle(canvas, (bar_x, bar_y), (bar_x + bar_w, bar_y + 16), (60, 60, 80), -1)
            cv2.rectangle(canvas, (bar_x, bar_y), (bar_x + int(bar_w * progress), bar_y + 16), (60, 230, 60), -1)
            cv2.rectangle(canvas, (bar_x, bar_y), (bar_x + bar_w, bar_y + 16), (255, 255, 255), 1)

            if open_hand_hold_time >= 1.0:
                reset_game()
                game_state = "PLAYING"

            if hand_detected:
                draw_retro_ship(canvas, player_x, player_y, is_shooting)

        # ==========================================================
        # STATE 2: PLAYING (GAMEPLAY UTAMA)
        # ==========================================================
        elif game_state == "PLAYING":
            # 1. Cek Pemicu Ultimate (Bar 100% + Punggung Tangan menghadap kamera)
            if ult_charge >= max_ult_charge and not ult_active:
                if hand_detected and hand_facing == "BACK":
                    back_hand_hold_time += dt
                    if back_hand_hold_time >= 0.35:
                        # AKTIFKAN ULTIMATE: OMEGA BEAM & SHOCKWAVE
                        ult_charge = 0.0
                        back_hand_hold_time = 0.0
                        ult_end_time = current_time + 2.5
                        ult_last_tick = current_time
                        shockwave_radius = 20
                        shockwave_origin = (player_x, player_y)

                        # Sapu bersih peluru musuh & hancurkan semua alien biasa di layar
                        enemy_bullets.clear()
                        for alien in aliens[:]:
                            if alien["type"] == "shield":
                                score += 40
                            elif alien["type"] == "shooter":
                                score += 25
                            else:
                                score += 10
                            enemies_killed += 1
                        aliens.clear()
                else:
                    back_hand_hold_time = max(0.0, back_hand_hold_time - dt * 2.0)

            # Efek Gelombang Kejut Visual (Shockwave)
            if shockwave_radius > 0:
                shockwave_radius += 28
                cv2.circle(canvas, shockwave_origin, shockwave_radius, (255, 230, 50), 4)
                if shockwave_radius > WIDTH:
                    shockwave_radius = 0

            # Efek Damage Berkelanjutan Mega Laser saat Ultimate aktif
            if ult_active:
                # Hapus semua peluru musuh yang menyentuh kolom laser
                for eb in enemy_bullets[:]:
                    if abs(eb[0] - player_x) < 35 and eb[1] < player_y:
                        enemy_bullets.remove(eb)

                # Hancurkan musuh biasa yang terkena kolom laser
                for alien in aliens[:]:
                    acx = alien["x"] + alien["w"] // 2
                    if abs(acx - player_x) < (alien["w"] // 2 + 28) and alien["y"] < player_y:
                        aliens.remove(alien)
                        enemies_killed += 1
                        score += 40 if alien["type"] == "shield" else (25 if alien["type"] == "shooter" else 10)

                # Berikan damage besar ke Boss setiap 0.1 detik selama laser aktif
                if boss is not None and (current_time - ult_last_tick >= 0.10):
                    ult_last_tick = current_time
                    bx, by = int(boss["x"]), int(boss["y"])
                    bw, bh = boss["w"], boss["h"]
                    if (bx - 24 <= player_x <= bx + bw + 24) and (by < player_y):
                        boss["hp"] -= 3  # 30 damage per detik dari Mega Laser
                        cv2.circle(canvas, (player_x, by + bh), 18, (255, 255, 255), -1)
                        if boss["hp"] <= 0:
                            score += 150
                            enemies_killed += 1
                            bosses_defeated += 1
                            spawn_interval = max(0.35, base_spawn_interval * (0.85 ** bosses_defeated))
                            chosen_item = random.choice(["health", "spread_shot"])
                            items.append({
                                "x": int(boss["x"] + bw // 2),
                                "y": int(boss["y"] + bh // 2),
                                "type": chosen_item,
                                "speed": 3
                            })
                            boss = None

            # Hitung timer 30 detik menuju Boss berikutnya
            if boss is None:
                normal_play_time += dt
                if normal_play_time >= boss_spawn_interval:
                    normal_play_time = 0.0
                    boss_level += 1
                    boss = spawn_boss(boss_level)

            # Tembakan pemain biasa (saat tidak sedang Mega Laser)
            if not ult_active and is_shooting and (current_time - last_shot_time > shot_cooldown):
                bullet_speed = 13.0
                angles_deg = [-24, -12, 0, 12, 24] if has_spread_buff else [0]
                for deg in angles_deg:
                    rad = math.radians(deg)
                    vx = bullet_speed * math.sin(rad)
                    vy = -bullet_speed * math.cos(rad)
                    bullets.append([float(player_x), float(player_y - 30), vx, vy])
                last_shot_time = current_time

            # Spawn musuh biasa
            if boss is None and (current_time - last_spawn_time > spawn_interval):
                roll = random.random()
                speed_bonus = bosses_defeated
                if roll < 0.50:
                    enemy_type = "normal"
                    aw, ah = 40, 32
                    alien_speed = random.randint(3, 5) + speed_bonus
                elif roll < 0.75:
                    enemy_type = "shooter"
                    aw, ah = 46, 36
                    alien_speed = random.randint(2, 4) + speed_bonus
                else:
                    enemy_type = "shield"
                    aw, ah = 48, 38
                    alien_speed = random.randint(2, 3) + (speed_bonus // 2)

                alien_x = random.randint(45, WIDTH - 90)
                aliens.append({
                    "x": alien_x,
                    "y": -ah,
                    "w": aw,
                    "h": ah,
                    "speed": alien_speed,
                    "type": enemy_type,
                    "last_shot": current_time - random.uniform(0.3, 1.0),
                    "shield_active": True,
                    "last_shield_toggle": current_time
                })
                last_spawn_time = current_time

            # Update peluru pemain
            for b in bullets[:]:
                b[0] += b[2]
                b[1] += b[3]
                if b[1] < 0 or b[0] < 0 or b[0] > WIDTH:
                    bullets.remove(b)

            # Update peluru musuh & Boss
            for eb in enemy_bullets[:]:
                eb[0] += eb[2]
                eb[1] += eb[3]
                if eb[1] > HEIGHT + 20 or eb[1] < -20 or eb[0] < -20 or eb[0] > WIDTH + 20:
                    enemy_bullets.remove(eb)
                    continue

                hit_radius = eb[4] + 15
                if abs(eb[0] - player_x) < hit_radius and abs(eb[1] - player_y) < hit_radius:
                    enemy_bullets.remove(eb)
                    if not is_invulnerable:
                        lives -= 1
                        invulnerable_until = current_time + 1.0
                        if lives <= 0:
                            highscores, is_new_record = save_highscore(score)
                            game_state = "GAME_OVER"

            # Update Logika Boss & Mini Bullet Hell
            if boss is not None:
                is_enraged = boss["hp"] <= (boss["max_hp"] * 0.5)
                atk_mult = boss["atk_speed_mult"]
                bcx = boss["x"] + boss["w"] / 2
                bcy = boss["y"] + boss["h"] / 2

                if boss["y"] < boss["target_y"]:
                    boss["y"] += 2.2
                else:
                    if boss["laser_state"] != "firing":
                        enrage_move = 1.35 if is_enraged else 1.0
                        boss["x"] += boss["vx"] * enrage_move
                        if boss["x"] <= 30 or boss["x"] + boss["w"] >= WIDTH - 30:
                            boss["vx"] *= -1

                    fan_cd = (1.5 if is_enraged else 2.1) / atk_mult
                    if current_time - boss["last_fan_shot"] >= fan_cd:
                        spd = (6.0 if is_enraged else 5.0) * atk_mult
                        for deg in [-32, -16, 0, 16, 32]:
                            rad = math.radians(deg)
                            enemy_bullets.append([
                                bcx, boss["y"] + boss["h"],
                                spd * math.sin(rad), spd * math.cos(rad),
                                6, (0, 140, 255)
                            ])
                        boss["last_fan_shot"] = current_time

                    radial_cd = (2.4 if is_enraged else 3.2) / atk_mult
                    if current_time - boss["last_radial_shot"] >= radial_cd:
                        num_bullets = 16 if is_enraged else 12
                        spd = (4.4 if is_enraged else 3.6) * atk_mult
                        for i in range(num_bullets):
                            angle = (2 * math.pi * i / num_bullets) + boss["radial_offset"]
                            enemy_bullets.append([
                                bcx, bcy,
                                spd * math.cos(angle), spd * math.sin(angle),
                                5, (255, 80, 220)
                            ])
                        boss["radial_offset"] += 0.25
                        boss["last_radial_shot"] = current_time

                    if is_enraged:
                        if boss["laser_state"] == "idle" and current_time >= boss["laser_timer"]:
                            boss["laser_state"] = "warning"
                            boss["laser_timer"] = current_time + (1.2 / atk_mult)
                        elif boss["laser_state"] == "warning" and current_time >= boss["laser_timer"]:
                            boss["laser_state"] = "firing"
                            boss["laser_timer"] = current_time + (0.8 / atk_mult)
                        elif boss["laser_state"] == "firing" and current_time >= boss["laser_timer"]:
                            boss["laser_state"] = "idle"
                            boss["laser_timer"] = current_time + (4.2 / atk_mult)

                    if boss["laser_state"] == "firing":
                        if abs(player_x - bcx) < 24 and player_y > boss["y"] + boss["h"]:
                            if not is_invulnerable:
                                lives -= 1
                                invulnerable_until = current_time + 1.0
                                if lives <= 0:
                                    highscores, is_new_record = save_highscore(score)
                                    game_state = "GAME_OVER"

                # Cek peluru biasa pemain mengenai Boss
                bx, by = int(boss["x"]), int(boss["y"])
                bw, bh = boss["w"], boss["h"]
                for b in bullets[:]:
                    px, py = int(b[0]), int(b[1])
                    if (bx <= px <= bx + bw) and (by <= py <= by + bh):
                        bullets.remove(b)
                        boss["hp"] -= 1
                        cv2.circle(canvas, (px, py), 8, (255, 255, 255), -1)
                        if boss["hp"] <= 0:
                            score += 150
                            enemies_killed += 1
                            bosses_defeated += 1
                            if not ult_active:
                                ult_charge = min(max_ult_charge, ult_charge + 50.0)
                            spawn_interval = max(0.35, base_spawn_interval * (0.85 ** bosses_defeated))
                            chosen_item = random.choice(["health", "spread_shot"])
                            items.append({
                                "x": int(bcx),
                                "y": int(bcy),
                                "type": chosen_item,
                                "speed": 3
                            })
                            boss = None
                            break

                if boss is not None:
                    if abs(bcx - player_x) < (bw // 2 + 15) and abs(bcy - player_y) < (bh // 2 + 15):
                        if not is_invulnerable:
                            lives -= 1
                            invulnerable_until = current_time + 1.0
                            if lives <= 0:
                                highscores, is_new_record = save_highscore(score)
                                game_state = "GAME_OVER"

            # Update musuh biasa & cek tabrakan
            for alien in aliens[:]:
                alien["y"] += alien["speed"]
                ax, ay = alien["x"], alien["y"]
                aw, ah = alien["w"], alien["h"]

                if alien["type"] == "shooter" and ay > 10:
                    if current_time - alien["last_shot"] > 1.6:
                        enemy_bullets.append([float(ax + aw // 2), float(ay + ah + 4), 0.0, 8.0, 6, (0, 120, 255)])
                        alien["last_shot"] = current_time

                if alien["type"] == "shield":
                    if current_time - alien["last_shield_toggle"] >= 1.0:
                        alien["shield_active"] = not alien["shield_active"]
                        alien["last_shield_toggle"] = current_time

                hit_destroyed = False
                for b in bullets[:]:
                    bx, by = int(b[0]), int(b[1])
                    if (ax <= bx <= ax + aw) and (ay <= by <= ay + ah):
                        bullets.remove(b)
                        if alien["type"] == "shield" and alien["shield_active"]:
                            cv2.circle(canvas, (bx, by), 10, (255, 255, 0), 2)
                            continue

                        aliens.remove(alien)
                        enemies_killed += 1

                        # Tambah skor & isi Ultimate Bar saat membunuh alien
                        if alien["type"] == "shield":
                            score += 40
                            gain = 20.0
                        elif alien["type"] == "shooter":
                            score += 25
                            gain = 15.0
                        else:
                            score += 10
                            gain = 10.0

                        if not ult_active:
                            ult_charge = min(max_ult_charge, ult_charge + gain)

                        if enemies_killed % 5 == 0 and random.random() < 0.50:
                            chosen_item = random.choice(["health", "spread_shot"])
                            items.append({
                                "x": ax + aw // 2,
                                "y": ay + ah // 2,
                                "type": chosen_item,
                                "speed": 3
                            })

                        hit_destroyed = True
                        break

                if hit_destroyed:
                    continue

                hit_player = (abs((ax + aw // 2) - player_x) < 32) and (abs((ay + ah // 2) - player_y) < 32)
                if hit_player:
                    aliens.remove(alien)
                    if not is_invulnerable:
                        lives -= 1
                        invulnerable_until = current_time + 1.0
                        if lives <= 0:
                            highscores, is_new_record = save_highscore(score)
                            game_state = "GAME_OVER"
                elif ay > HEIGHT:
                    aliens.remove(alien)

            # Update pergerakan item bantuan
            for item in items[:]:
                item["y"] += item["speed"]
                if item["y"] > HEIGHT + 20:
                    items.remove(item)
                    continue

                if abs(item["x"] - player_x) < 35 and abs(item["y"] - player_y) < 35:
                    if item["type"] == "health":
                        lives = min(max_lives, lives + 1)
                    elif item["type"] == "spread_shot":
                        spread_end_time = current_time + 10.0
                    items.remove(item)

            # Render Entitas Gameplay
            bullet_color = (255, 255, 0) if has_spread_buff else (50, 230, 255)
            for b in bullets:
                bx, by = int(b[0]), int(b[1])
                if has_spread_buff:
                    cv2.circle(canvas, (bx, by), 5, bullet_color, -1)
                else:
                    cv2.rectangle(canvas, (bx - 3, by - 12), (bx + 3, by + 4), bullet_color, -1)

            for eb in enemy_bullets:
                ex, ey = int(eb[0]), int(eb[1])
                rad, col = eb[4], eb[5]
                cv2.circle(canvas, (ex, ey), rad, col, -1)
                cv2.circle(canvas, (ex, ey), max(2, rad // 2), (255, 255, 255), -1)

            for alien in aliens:
                if alien["type"] == "shooter":
                    draw_shooter_alien(canvas, alien["x"], alien["y"], alien["w"], alien["h"])
                elif alien["type"] == "shield":
                    draw_shield_alien(canvas, alien["x"], alien["y"], alien["w"], alien["h"], alien["shield_active"])
                else:
                    draw_normal_alien(canvas, alien["x"], alien["y"], alien["w"], alien["h"])

            if boss is not None:
                draw_boss_mothership(canvas, boss)
                bar_w = 360
                bar_x = WIDTH // 2 - bar_w // 2
                bar_y = 18
                hp_ratio = max(0.0, boss["hp"] / boss["max_hp"])
                cv2.rectangle(canvas, (bar_x, bar_y), (bar_x + bar_w, bar_y + 18), (50, 50, 70), -1)
                cv2.rectangle(canvas, (bar_x, bar_y), (bar_x + int(bar_w * hp_ratio), bar_y + 18), (50, 50, 255), -1)
                cv2.rectangle(canvas, (bar_x, bar_y), (bar_x + bar_w, bar_y + 18), (255, 255, 255), 2)
                atk_pct = int(round((boss["atk_speed_mult"] - 1.0) * 100))
                atk_label = f" (+{atk_pct}% ATK)" if atk_pct > 0 else ""
                cv2.putText(canvas, f"MOTHERSHIP LV.{boss['level']} ({max(0, boss['hp'])}/{boss['max_hp']}){atk_label}",
                            (bar_x + 25, bar_y + 36), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (255, 220, 50), 2)

            for item in items:
                draw_powerup_item(canvas, item["x"], item["y"], item["type"])

            draw_retro_ship(canvas, player_x, player_y, is_shooting, has_spread_buff, is_invulnerable, ult_active)

            # UI HUD Saat Bermain
            cv2.putText(canvas, f"SKOR: {score}  (KILL: {enemies_killed})", (20, 35),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.putText(canvas, f"NYAWA: {lives}", (WIDTH - 150, 35),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (65, 65, 255), 2)

            status_color = (255, 180, 50) if hand_facing == "BACK" else ((100, 255, 50) if is_shooting else (50, 230, 255))
            cv2.putText(canvas, hand_status_text, (20, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.58, status_color, 2)

            if boss is None:
                time_to_boss = max(0, int(boss_spawn_interval - normal_play_time))
                wave_text = f"BOSS IN: {time_to_boss}s"
                if bosses_defeated > 0:
                    wave_text += f"  |  WAVE {bosses_defeated + 1}"
                cv2.putText(canvas, wave_text, (20, 92),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 255), 2)

            if has_spread_buff:
                remaining = max(0.0, spread_end_time - current_time)
                cv2.putText(canvas, f"SPREAD SHOT (5X): {remaining:.1f}s", (WIDTH - 290, 68),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 230, 0), 2)

            # ======================================================
            # RENDER ULTIMATE BAR (Pojok Kanan Bawah)
            # ======================================================
            ub_w, ub_h = 220, 20
            ub_x = WIDTH - ub_w - 20
            ub_y = HEIGHT - 40

            cv2.rectangle(canvas, (ub_x, ub_y), (ub_x + ub_w, ub_y + ub_h), (45, 45, 65), -1)

            if ult_active:
                ult_rem = max(0.0, (ult_end_time - current_time) / 2.5)
                cv2.rectangle(canvas, (ub_x, ub_y), (ub_x + int(ub_w * ult_rem), ub_y + ub_h), (255, 230, 50), -1)
                ult_label = "OMEGA BEAM ACTIVE!"
                label_col = (255, 230, 50)
            else:
                fill_ratio = min(1.0, ult_charge / max_ult_charge)
                is_ready = ult_charge >= max_ult_charge
                # Berkedip terang jika Ultimate sudah 100% READY
                bar_col = (255, 220, 0) if (is_ready and int(current_time * 8) % 2 == 0) else (255, 140, 0)
                cv2.rectangle(canvas, (ub_x, ub_y), (ub_x + int(ub_w * fill_ratio), ub_y + ub_h), bar_col, -1)
                if is_ready:
                    ult_label = "ULT READY! (TUNJUKKAN PUNGGUNG TANGAN)"
                    label_col = (50, 255, 255)
                else:
                    ult_label = f"ULTIMATE: {int(ult_charge)}%"
                    label_col = (220, 220, 240)

            cv2.rectangle(canvas, (ub_x, ub_y), (ub_x + ub_w, ub_y + ub_h), (255, 255, 255), 2)
            text_x = ub_x - 140 if (ult_charge >= max_ult_charge and not ult_active) else ub_x
            cv2.putText(canvas, ult_label, (text_x, ub_y - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.52, label_col, 2)

        # ==========================================================
        # STATE 3: GAME OVER & RINGKASAN HIGHSCORE
        # ==========================================================
        elif game_state == "GAME_OVER":
            cv2.putText(canvas, "GAME OVER", (WIDTH // 2 - 140, 115),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.5, (65, 65, 255), 3)

            if is_new_record:
                cv2.putText(canvas, "NEW HIGHSCORE!", (WIDTH // 2 - 135, 155),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.85, (50, 230, 255), 2)

            cv2.putText(canvas, f"Skor Akhir: {score}  |  Total Kill: {enemies_killed}",
                        (WIDTH // 2 - 185, 195), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

            cv2.putText(canvas, "--- TOP HIGHSCORES ---", (WIDTH // 2 - 135, 250),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 220, 0), 2)
            for idx, hs in enumerate(highscores[:3]):
                cv2.putText(canvas, f"#{idx + 1}   {hs} PTS", (WIDTH // 2 - 80, 282 + idx * 28),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.65, (220, 220, 240), 2)

            cv2.putText(canvas, "Tekan 'R' Main Lagi  |  'M' ke Start Screen  |  'Q' Keluar",
                        (WIDTH // 2 - 295, 410), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (100, 255, 100), 2)

        if mini_cam is not None:
            canvas[HEIGHT - 150:HEIGHT - 15, 15:195] = mini_cam
            cv2.rectangle(canvas, (15, HEIGHT - 150), (195, HEIGHT - 15), (255, 255, 255), 2)

        cv2.imshow(window_name, canvas)

        key = cv2.waitKey(16) & 0xFF
        if key == ord('q') or cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
            break
        if game_state == "START" and key in (32, 13):
            reset_game()
            game_state = "PLAYING"
        elif game_state == "GAME_OVER":
            if key == ord('r'):
                reset_game()
                game_state = "PLAYING"
            elif key == ord('m'):
                reset_game()
                game_state = "START"

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()