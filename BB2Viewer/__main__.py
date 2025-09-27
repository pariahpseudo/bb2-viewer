# # main.py
# from .cwrc import Cwrc, CwrcError

# PID = 0x2080  # 実機の Product ID に置き換えてください
# READ_START = 0x1000
# READ_SIZE  = 64

# if __name__ == "__main__":
#     cwrc = Cwrc()  # DLL が同じフォルダ or PATHにある前提。別場所なら Cwrc(r"C:\path\CWRC.dll")
#     try:
#         cwrc.connect(PID)
#         print("Connected.")

#         # 読み出し
#         cwrc.read_region(READ_START, READ_SIZE)
#         val_u16 = cwrc.get_uword(READ_START)  # 最上位バイトのアドレス指定
#         print(f"U16@0x{READ_START:04X} = {val_u16}")

#         # 書き込み（例）
#         cwrc.write_byte(0x2000, 0xAB)
#         cwrc.write_execute()
#         print("Write executed.")

#         # 永続化（必要なときのみ）
#         # cwrc.flash_execute()
#         # print("Flashed.")

#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         cwrc.disconnect()
#         print("Disconnected.")


# # BB2Viewer/__main__.py
# from .cwrc import Cwrc, CwrcError
# import time

# PID = 0x2080             # 実機の Product ID に置き換え
# ADDR_FLAG = 3            # unsigned char (1 byte)
# ADDR_GYRO_MSB = 104      # short (2 byte) の最上位バイト
# SAMPLE_PERIOD_S = 0.002  # 2 ms

# def main():
#     cwrc = Cwrc()
#     try:
#         cwrc.connect(PID)
#         print("Connected.")

#         # ---- 読み取りレンジ指定（2レンジ）----
#         # 実装が「上書き型」でも安全のため、ループ内で毎回指定してから ReadExecute する方式にします。
#         print("Sampling gyro every 2 ms while motor-control flag is ON. Ctrl+C to stop.")
#         next_t = time.perf_counter()

#         while True:
#             # 2msペーシング
#             now = time.perf_counter()
#             if now < next_t:
#                 time.sleep(max(0.0, next_t - now))
#             next_t += SAMPLE_PERIOD_S

#             # 2レンジを指定 → 一括実行で最新化
#             ok = 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1)
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GYRO_MSB, 2)   # 104,105 の2バイト
#             if not ok or cwrc._dll.CWRC_ReadExecute() != 1:
#                 # 読み失敗はスキップ（必要なら例外化）
#                 continue

#             # フラグが非0の時だけジャイロ取得
#             if cwrc.get_ubyte(ADDR_FLAG):
#                 gyro = cwrc.get_sword(ADDR_GYRO_MSB)  # short: 最上位バイトのアドレス=104
#                 print(gyro)

#     except KeyboardInterrupt:
#         print("\nStopped by user.")
#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         cwrc.disconnect()
#         print("Disconnected.")

# if __name__ == "__main__":
#     main()


# # BB2Viewer/__main__.py
# from .cwrc import Cwrc, CwrcError
# import time
# import threading
# import msvcrt  # Windows

# PID = 0x2080
# ADDR_FLAG = 3                # 1 byte (uchar)
# ADDR_GYRO_MSB = 104          # 2 byte (short), MSB addr
# SAMPLE_PERIOD_S = 0.002      # 2 ms
# PRINT_EVERY_N = 10           # 2ms×10=20msごとに表示

# flag_state = 0
# flag_lock = threading.Lock()
# running = True

# def key_listener(cwrc):
#     global flag_state, running
#     while running:
#         if msvcrt.kbhit():
#             ch = msvcrt.getch()
#             if ch == b'\r':  # Enterでトグル
#                 with flag_lock:
#                     flag_state ^= 1
#                     cwrc.set_ubyte(ADDR_FLAG, flag_state)
#                     cwrc.write_execute()
#                     print(f"[KEY] Motor flag -> {flag_state}")
#             elif ch in (b'q', b'Q'):
#                 running = False
#                 break
#         time.sleep(0.03)

# def main():
#     global running
#     cwrc = Cwrc()
#     try:
#         cwrc.connect(PID)
#         print("Connected. Enter=toggle motor flag, q=quit")

#         # --- レンジ登録は一度だけ ---
#         if cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1) != 1:
#             raise CwrcError("ReadMemMap flag failed")
#         if cwrc._dll.CWRC_ReadMemMap(ADDR_GYRO_MSB, 2) != 1:
#             raise CwrcError("ReadMemMap gyro failed")

#         # 入力スレッド
#         th = threading.Thread(target=key_listener, args=(cwrc,), daemon=True)
#         th.start()

#         next_t = time.perf_counter()
#         sample_idx = 0

#         while running:
#             # ペーシング
#             now = time.perf_counter()
#             if now < next_t:
#                 time.sleep(max(0.0, next_t - now))
#             next_t += SAMPLE_PERIOD_S

#             # --- 実読（時間計測つき）---
#             t0 = time.perf_counter()
#             if cwrc._dll.CWRC_ReadExecute() != 1:
#                 # 読み出し失敗はスキップ
#                 continue
#             t1 = time.perf_counter()

#             # 過大遅延(>1ms)を検知したら次ループで余裕を持たせる
#             if (t1 - t0) > 0.001:
#                 # 軽く譲る
#                 time.sleep(0.001)

#             # 実機のフラグで判定
#             if cwrc.get_ubyte(ADDR_FLAG):
#                 gyro = cwrc.get_sword(ADDR_GYRO_MSB)
#                 sample_idx += 1
#                 if sample_idx % PRINT_EVERY_N == 0:
#                     # 20msごとに表示（コンソール詰まり対策）
#                     print(f"gyro={gyro}")
#             else:
#                 # 必要ならOFF時の状態表示
#                 pass

#     except KeyboardInterrupt:
#         pass
#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         running = False
#         cwrc.disconnect()
#         print("Disconnected.")

# if __name__ == "__main__":
#     main()


# # BB2Viewer/__main__.py
# from .cwrc import Cwrc, CwrcError
# import threading
# import time
# import collections
# import queue
# import tkinter as tk

# PID = 0x2080
# ADDR_FLAG = 3
# ADDR_GYRO_MSB = 104

# SAMPLE_PERIOD_S = 0.002   # 2 ms
# PLOT_HZ = 50              # 20 ms ごと描画
# N_PLOT_SAMPLES = 3000     # 直近3000サンプルを描画
# BUF_MAX = 20000           # バッファ最大（余裕）

# CANVAS_W = 900
# CANVAS_H = 300
# Y_MIN, Y_MAX = -32768, 32767

# running = True
# samples_q = queue.Queue()
# buf = collections.deque(maxlen=BUF_MAX)  # (t, gyro, flag)

# def reader_thread(cwrc: Cwrc):
#     """2ms周期で毎回 ReadMemMap→ReadExecute→GetMem_*。コンソールに詳細ログを出す。"""
#     global running
#     next_t = time.perf_counter()
#     t0 = time.perf_counter()

#     while running:
#         now = time.perf_counter()
#         if now < next_t:
#             time.sleep(max(0.0, next_t - now))
#         next_t += SAMPLE_PERIOD_S

#         # --- デバッグ：毎回レンジ登録 → 実行 ---
#         ok1 = cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1)
#         if ok1 != 1:
#             print("[DBG] ReadMemMap(flag) returned 0 (未接続/範囲外?)")
#             continue

#         ok2 = cwrc._dll.CWRC_ReadMemMap(ADDR_GYRO_MSB, 2)
#         if ok2 != 1:
#             print("[DBG] ReadMemMap(gyro) returned 0 (未接続/範囲外?)")
#             continue

#         ok3 = cwrc._dll.CWRC_ReadExecute()
#         if ok3 != 1:
#             print("[DBG] ReadExecute returned 0 (ボード応答なし/一時的な失敗)")
#             continue

#         # --- ここからキャッシュから読む ---
#         try:
#             flag = cwrc.get_ubyte(ADDR_FLAG)
#             gyro = cwrc.get_sword(ADDR_GYRO_MSB)
#         except Exception as e:
#             print(f"[DBG] GetMem_* failed: {e}")
#             continue

#         t = time.perf_counter() - t0

#         # ★ 取得した生データをコンソールに出す（確認用）
#         print(f"{t:8.3f}s  gyro={gyro:6d}  flag={flag}")

#         # GUIへ
#         try:
#             samples_q.put_nowait((t, gyro, flag))
#         except queue.Full:
#             pass

# def launch_gui(cwrc: Cwrc):
#     """Tkinter GUI: 直近3000サンプルの波形を描画。Enterでフラグ切替、Qで終了。"""
#     global running

#     root = tk.Tk()
#     root.title("Gyro Live – last 3000 samples  |  Enter: toggle motor, Q: quit")

#     status_var = tk.StringVar(value="Motor: ?  |  rate: -- Hz  |  samples: 0")
#     tk.Label(root, textvariable=status_var, font=("Segoe UI", 10)).pack(anchor="w")

#     canvas = tk.Canvas(root, width=CANVAS_W, height=CANVAS_H, bg="white",
#                        highlightthickness=1, highlightbackground="#aaa")
#     canvas.pack(fill="both", expand=False)

#     def map_x(t, tmin, tmax):
#         if tmax <= tmin:
#             return 0
#         return int((t - tmin) / (tmax - tmin) * CANVAS_W)

#     def map_y(y):
#         rng = (Y_MAX - Y_MIN) or 1
#         return int((1 - (y - Y_MIN) / rng) * CANVAS_H)

#     def draw_grid():
#         canvas.delete("grid")
#         canvas.create_rectangle(0, 0, CANVAS_W, CANVAS_H, outline="#ddd", tags="grid")
#         mid = map_y(0)
#         canvas.create_line(0, mid, CANVAS_W, mid, fill="#eee", tags="grid")

#     draw_grid()

#     # キー操作（Enterで実機フラグをトグル、Qで終了）
#     def on_key(event):
#         key = event.keysym.lower()
#         if key in ("return", "kp_enter"):
#             try:
#                 cur = cwrc.get_ubyte(ADDR_FLAG)
#                 new = 0 if cur else 1
#                 cwrc.set_ubyte(ADDR_FLAG, new)
#                 cwrc.write_execute()
#                 status_var.set(f"Motor: {'ON' if new else 'OFF'}  |  rate: updating...  |  samples: ...")
#             except Exception as e:
#                 status_var.set(f"Toggle failed: {e}")
#         elif key == "q":
#             stop_and_close()
#     root.bind("<Key>", on_key)

#     def stop_and_close():
#         nonlocal root
#         global running
#         running = False
#         try:
#             root.after_cancel(ticker_id)
#         except Exception:
#             pass
#         root.quit()
#         root.destroy()

#     root.protocol("WM_DELETE_WINDOW", stop_and_close)

#     last_draw = time.perf_counter()
#     last_count = 0
#     last_rate_t = time.perf_counter()

#     def tick():
#         nonlocal last_draw, last_count, last_rate_t, ticker_id

#         # キュー→バッファ
#         while True:
#             try:
#                 item = samples_q.get_nowait()
#             except queue.Empty:
#                 break
#             else:
#                 buf.append(item)

#         # ステータス（0.5sごと）
#         now = time.perf_counter()
#         if now - last_rate_t >= 0.5:
#             n = len(buf)
#             dn = n - last_count
#             rate = dn / (now - last_rate_t) if (now - last_rate_t) > 0 else 0.0
#             cur_flag = buf[-1][2] if buf else 0
#             status_var.set(f"Motor: {'ON' if cur_flag else 'OFF'}  |  rate: {rate:.0f} Hz  |  samples: {n}")
#             last_count = n
#             last_rate_t = now

#         # 描画（20msごと）— 直近3000サンプルのみ
#         if now - last_draw >= (1.0 / PLOT_HZ):
#             last_draw = now
#             canvas.delete("wave")
#             if len(buf) >= 2:
#                 view = list(buf)[-N_PLOT_SAMPLES:]
#                 tmin = view[0][0]
#                 tmax = view[-1][0]
#                 if tmax == tmin:
#                     tmax = tmin + 1e-6

#                 # 間引き
#                 MAX_POINTS = 1000
#                 step = max(1, len(view) // MAX_POINTS)
#                 coords = []
#                 for (tt, yy, _fl) in view[::step]:
#                     x = map_x(tt, tmin, tmax)
#                     yy2 = map_y(yy)
#                     coords.extend((x, yy2))

#                 if len(coords) >= 4:
#                     cur_flag = view[-1][2]
#                     color = "#1f77b4" if cur_flag else "#aaaaaa"
#                     canvas.create_line(*coords, width=1, fill=color, tags="wave")
#             draw_grid()

#         ticker_id = root.after(int(1000 / PLOT_HZ), tick)

#     ticker_id = root.after(int(1000 / PLOT_HZ), tick)
#     root.mainloop()

# def main():
#     global running
#     cwrc = Cwrc()
#     try:
#         cwrc.connect(PID)
#         print("Connected. （ウィンドウをクリックしてフォーカス → EnterでON/OFF, Qで終了）")

#         th = threading.Thread(target=reader_thread, args=(cwrc,), daemon=True)
#         th.start()

#         launch_gui(cwrc)

#     except KeyboardInterrupt:
#         pass
#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         running = False
#         cwrc.disconnect()
#         print("Disconnected.")

# if __name__ == "__main__":
#     main()


# # BB2Viewer/__main__.py
# from .cwrc import Cwrc, CwrcError
# import threading
# import time
# import collections
# import queue
# import tkinter as tk

# PID = 0x2080
# ADDR_FLAG = 3
# ADDR_GYRO_MSB = 104

# SAMPLE_PERIOD_S = 0.002   # 2 ms (500 Hz)
# PLOT_HZ = 50              # 20 ms ごと描画
# WINDOW_SEC = 3.0          # ★ 直近3秒のみ保持・描画

# CANVAS_W = 900
# CANVAS_H = 300
# Y_MIN, Y_MAX = -32768, 32767

# running = True
# samples_q = queue.Queue()
# buf = collections.deque()  # (t, gyro, flag) — maxlenなし。時間でトリムする

# def reader_thread(cwrc: Cwrc):
#     """2ms周期で毎回 ReadMemMap→ReadExecute→GetMem_*。コンソールに詳細ログを出す。"""
#     global running
#     next_t = time.perf_counter()
#     t0 = time.perf_counter()

#     while running:
#         now = time.perf_counter()
#         if now < next_t:
#             time.sleep(max(0.0, next_t - now))
#         next_t += SAMPLE_PERIOD_S

#         # 毎回レンジ登録 → 実行
#         if cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1) != 1:
#             print("[DBG] ReadMemMap(flag)=0")
#             continue
#         if cwrc._dll.CWRC_ReadMemMap(ADDR_GYRO_MSB, 2) != 1:
#             print("[DBG] ReadMemMap(gyro)=0")
#             continue
#         if cwrc._dll.CWRC_ReadExecute() != 1:
#             print("[DBG] ReadExecute=0")
#             continue

#         try:
#             flag = cwrc.get_ubyte(ADDR_FLAG)
#             gyro = cwrc.get_sword(ADDR_GYRO_MSB)
#         except Exception as e:
#             print(f"[DBG] GetMem_* failed: {e}")
#             continue

#         t = time.perf_counter() - t0

#         # コンソール出力（ログ確認）
#         print(f"{t:8.3f}s  gyro={gyro:6d}  flag={flag}")

#         # GUIへ（満杯なら捨てる）
#         try:
#             samples_q.put_nowait((t, gyro, flag))
#         except queue.Full:
#             pass

# def launch_gui(cwrc: Cwrc):
#     """Tkinter GUI: 直近3秒のみ保持・描画。Enterでフラグ切替、Qで終了。"""
#     global running

#     root = tk.Tk()
#     root.title("Gyro Live – last 3 seconds  |  Enter: toggle motor, Q: quit")

#     status_var = tk.StringVar(value="Motor: ?  |  rate: -- Hz  |  samples(3s): 0")
#     tk.Label(root, textvariable=status_var, font=("Segoe UI", 10)).pack(anchor="w")

#     canvas = tk.Canvas(root, width=CANVAS_W, height=CANVAS_H, bg="white",
#                        highlightthickness=1, highlightbackground="#aaa")
#     canvas.pack(fill="both", expand=False)

#     def map_x(t, tmin, tmax):
#         if tmax <= tmin:
#             return 0
#         return int((t - tmin) / (tmax - tmin) * CANVAS_W)

#     def map_y(y):
#         rng = (Y_MAX - Y_MIN) or 1
#         return int((1 - (y - Y_MIN) / rng) * CANVAS_H)

#     def draw_grid():
#         canvas.delete("grid")
#         canvas.create_rectangle(0, 0, CANVAS_W, CANVAS_H, outline="#ddd", tags="grid")
#         mid = map_y(0)
#         canvas.create_line(0, mid, CANVAS_W, mid, fill="#eee", tags="grid")

#     draw_grid()

#     # キー操作（Enterで実機フラグをトグル、Qで終了）
#     def on_key(event):
#         key = event.keysym.lower()
#         if key in ("return", "kp_enter"):
#             try:
#                 cur = cwrc.get_ubyte(ADDR_FLAG)
#                 new = 0 if cur else 1
#                 cwrc.set_ubyte(ADDR_FLAG, new)
#                 cwrc.write_execute()
#                 status_var.set(f"Motor: {'ON' if new else 'OFF'}  |  rate: updating...  |  samples(3s): ...")
#             except Exception as e:
#                 status_var.set(f"Toggle failed: {e}")
#         elif key == "q":
#             stop_and_close()
#     root.bind("<Key>", on_key)

#     def stop_and_close():
#         nonlocal root
#         global running
#         running = False
#         try:
#             root.after_cancel(ticker_id)
#         except Exception:
#             pass
#         root.quit()
#         root.destroy()

#     root.protocol("WM_DELETE_WINDOW", stop_and_close)

#     last_draw = time.perf_counter()
#     last_count = 0
#     last_rate_t = time.perf_counter()

#     def tick():
#         nonlocal last_draw, last_count, last_rate_t, ticker_id

#         # ★ キュー→バッファ（追加しつつ古いデータを時間で捨てる）
#         newest_t = None
#         while True:
#             try:
#                 item = samples_q.get_nowait()  # (t, gyro, flag)
#             except queue.Empty:
#                 break
#             else:
#                 buf.append(item)
#                 newest_t = item[0]

#         # ★ 3秒窓でトリム
#         if newest_t is None and buf:
#             newest_t = buf[-1][0]
#         if newest_t is not None:
#             tmin_keep = newest_t - WINDOW_SEC
#             while buf and buf[0][0] < tmin_keep:
#                 buf.popleft()

#         # ステータス（0.5sごと）
#         now = time.perf_counter()
#         if now - last_rate_t >= 0.5:
#             n = len(buf)              # 直近3秒のサンプル数
#             dn = n - last_count
#             rate = dn / (now - last_rate_t) if (now - last_rate_t) > 0 else 0.0
#             cur_flag = buf[-1][2] if buf else 0
#             status_var.set(f"Motor: {'ON' if cur_flag else 'OFF'}  |  rate: {rate:.0f} Hz  |  samples(3s): {n}")
#             last_count = n
#             last_rate_t = now

#         # 描画（20msごと）— buf は既に3秒分だけ
#         if now - last_draw >= (1.0 / PLOT_HZ):
#             last_draw = now
#             canvas.delete("wave")
#             if len(buf) >= 2:
#                 tmin = buf[0][0]
#                 tmax = buf[-1][0]
#                 if tmax == tmin:
#                     tmax = tmin + 1e-6

#                 # 軽量化のため適度に間引き（描画点は最大 ~1000）
#                 MAX_POINTS = 1000
#                 step = max(1, len(buf) // MAX_POINTS)

#                 coords = []
#                 for (tt, yy, _fl) in list(buf)[::step]:
#                     x = map_x(tt, tmin, tmax)
#                     yy2 = map_y(yy)
#                     coords.extend((x, yy2))

#                 if len(coords) >= 4:
#                     cur_flag = buf[-1][2]
#                     color = "#1f77b4" if cur_flag else "#aaaaaa"
#                     canvas.create_line(*coords, width=1, fill=color, tags="wave")

#             draw_grid()

#         ticker_id = root.after(int(1000 / PLOT_HZ), tick)

#     ticker_id = root.after(int(1000 / PLOT_HZ), tick)
#     root.mainloop()

# def main():
#     global running
#     cwrc = Cwrc()
#     try:
#         cwrc.connect(PID)
#         print("Connected. （ウィンドウをクリックしてフォーカス → EnterでON/OFF, Qで終了）")

#         th = threading.Thread(target=reader_thread, args=(cwrc,), daemon=True)
#         th.start()

#         launch_gui(cwrc)

#     except KeyboardInterrupt:
#         pass
#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         running = False
#         cwrc.disconnect()
#         print("Disconnected.")

# if __name__ == "__main__":
#     main()


# # BB2Viewer/__main__.py
# from .cwrc import Cwrc, CwrcError
# import threading
# import time
# import collections
# import queue
# import tkinter as tk
# from math import pi

# PID = 0x2080

# # ===== メモリマップ =====
# ADDR_FLAG       = 3    # unsigned char (1 byte)
# ADDR_ANGVEL_MSB = 16   # double (8 byte) 最上位バイトのアドレス：本体角速度 [rad/s]
# ADDR_ANGLE_MSB  = 24   # double (8 byte) 最上位バイトのアドレス：本体角度   [rad]

# # ===== タイミング =====
# SAMPLE_PERIOD_S = 0.002   # 2 ms (500 Hz)
# PLOT_HZ         = 50      # 20 ms ごと描画
# WINDOW_SEC      = 3.0     # 直近3秒のみ保持・描画

# # ===== 共有状態 =====
# running   = True
# samples_q = queue.Queue()
# # buf: 直近3秒だけ保持（tickで時刻トリム）
# # 要素は (t[s], angle[rad], angvel[rad/s], flag)
# buf = collections.deque()

# def reader_thread(cwrc: Cwrc):
#     """2ms 周期で毎回 ReadMemMap→ReadExecute→GetMem_*。"""
#     global running
#     next_t = time.perf_counter()
#     t0 = time.perf_counter()

#     while running:
#         now = time.perf_counter()
#         if now < next_t:
#             time.sleep(max(0.0, next_t - now))
#         next_t += SAMPLE_PERIOD_S

#         # --- 毎回レンジ登録 → 一括実行 ---
#         if cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1) != 1:
#             # 失敗はスキップ（必要なら print でデバッグ）
#             continue
#         if cwrc._dll.CWRC_ReadMemMap(ADDR_ANGVEL_MSB, 8) != 1:
#             continue
#         if cwrc._dll.CWRC_ReadMemMap(ADDR_ANGLE_MSB, 8) != 1:
#             continue
#         if cwrc._dll.CWRC_ReadExecute() != 1:
#             continue

#         try:
#             flag   = cwrc.get_ubyte(ADDR_FLAG)
#             ang    = cwrc.get_double(ADDR_ANGLE_MSB)   # [rad]
#             angvel = cwrc.get_double(ADDR_ANGVEL_MSB)  # [rad/s]
#         except Exception:
#             continue

#         t = time.perf_counter() - t0

#         # GUI へ（詰まったら捨てる）
#         try:
#             samples_q.put_nowait((t, ang, angvel, flag))
#         except queue.Full:
#             pass

# def launch_gui(cwrc: Cwrc):
#     """Tkinter GUI：2枚のグラフ（角度/角速度）。Enterでフラグ切替、Qで終了。"""
#     global running

#     root = tk.Tk()
#     root.title("Angle & Angular Velocity — last 3 seconds  |  Enter: toggle motor, Q: quit")

#     # ステータス行
#     status_var = tk.StringVar(value="Motor: ?  |  rate: -- Hz  |  samples(3s): 0")
#     tk.Label(root, textvariable=status_var, font=("Segoe UI", 10)).pack(anchor="w")

#     # 2段のキャンバス
#     CANVAS_W, CANVAS_H = 900, 260
#     frame = tk.Frame(root)
#     frame.pack(fill="both", expand=False)

#     canvas_ang = tk.Canvas(frame, width=CANVAS_W, height=CANVAS_H, bg="white",
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_ang.pack(fill="both", expand=False, padx=0, pady=(0, 4))

#     canvas_vel = tk.Canvas(frame, width=CANVAS_W, height=CANVAS_H, bg="white",
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_vel.pack(fill="both", expand=False)

#     # 軸描画
#     def draw_grid(canvas, y0, y1, ylabel):
#         canvas.delete("grid")
#         # 枠
#         canvas.create_rectangle(0, 0, CANVAS_W, CANVAS_H, outline="#ddd", tags="grid")
#         # 中央線（0 rad など）
#         if y0 < 0 < y1:
#             mid_y = map_y(0.0, y0, y1, CANVAS_H)
#             canvas.create_line(0, mid_y, CANVAS_W, mid_y, fill="#eee", tags="grid")
#         # ラベル
#         canvas.delete("ylabel")
#         canvas.create_text(6, 12, anchor="w", text=ylabel, fill="#666", font=("Segoe UI", 9), tags="ylabel")

#     # 座標変換
#     def map_x(t, tmin, tmax, W):
#         if tmax <= tmin:
#             return 0
#         return int((t - tmin) / (tmax - tmin) * W)

#     def map_y(y, ymin, ymax, H):
#         rng = (ymax - ymin) or 1e-9
#         # 上が大きくなるように上下反転
#         return int((1.0 - (y - ymin) / rng) * H)

#     # キー操作（Enter: フラグトグル、Q: 終了）
#     def on_key(event):
#         key = event.keysym.lower()
#         if key in ("return", "kp_enter"):
#             try:
#                 cur = cwrc.get_ubyte(ADDR_FLAG)
#                 new = 0 if cur else 1
#                 cwrc.set_ubyte(ADDR_FLAG, new)
#                 cwrc.write_execute()
#                 status_var.set(f"Motor: {'ON' if new else 'OFF'}  |  rate: updating...  |  samples(3s): ...")
#             except Exception as e:
#                 status_var.set(f"Toggle failed: {e}")
#         elif key == "q":
#             stop_and_close()
#     root.bind("<Key>", on_key)

#     def stop_and_close():
#         nonlocal root
#         global running
#         running = False
#         try:
#             root.after_cancel(ticker_id)
#         except Exception:
#             pass
#         root.quit()
#         root.destroy()

#     root.protocol("WM_DELETE_WINDOW", stop_and_close)

#     last_draw  = time.perf_counter()
#     last_count = 0
#     last_rate_t = time.perf_counter()

#     def autoscale(vals, fallback_halfspan, symmetric=True, pad=0.1):
#         """直近3秒のデータからYレンジを自動決定。狭すぎる時は既定値にフォールバック。
#            symmetric=True のときは ±max(|min|,|max|) 対称に。"""
#         if not vals:
#             L = fallback_halfspan
#             return (-L, L)
#         vmin = min(vals)
#         vmax = max(vals)
#         span = vmax - vmin
#         if span < 1e-6:  # ほぼ一定 → 既定値
#             L = max(fallback_halfspan, abs(vmax) * 1.2 + 1e-3)
#             return (-L, L) if symmetric else (vmax - L, vmax + L)
#         if symmetric:
#             M = max(abs(vmin), abs(vmax))
#             ymin, ymax = -M, +M
#         else:
#             ymin, ymax = vmin, vmax
#         padv = (ymax - ymin) * pad
#         return (ymin - padv, ymax + padv)

#     def tick():
#         nonlocal last_draw, last_count, last_rate_t, ticker_id

#         # キュー→バッファ（到着分を追加）
#         newest_t = None
#         while True:
#             try:
#                 item = samples_q.get_nowait()  # (t, ang, angvel, flag)
#             except queue.Empty:
#                 break
#             else:
#                 buf.append(item)
#                 newest_t = item[0]

#         # 3秒窓トリム
#         if newest_t is None and buf:
#             newest_t = buf[-1][0]
#         if newest_t is not None:
#             tmin_keep = newest_t - WINDOW_SEC
#             while buf and buf[0][0] < tmin_keep:
#                 buf.popleft()

#         # ステータス（0.5s毎）
#         now = time.perf_counter()
#         if now - last_rate_t >= 0.5:
#             n = len(buf)
#             dn = n - last_count
#             rate = dn / (now - last_rate_t) if (now - last_rate_t) > 0 else 0.0
#             cur_flag = buf[-1][3] if buf else 0
#             status_var.set(f"Motor: {'ON' if cur_flag else 'OFF'}  |  rate: {rate:.0f} Hz  |  samples(3s): {n}")
#             last_count = n
#             last_rate_t = now

#         # 描画（20ms毎）
#         if now - last_draw >= (1.0 / PLOT_HZ):
#             last_draw = now

#             # クリア
#             canvas_ang.delete("wave")
#             canvas_vel.delete("wave")

#             if len(buf) >= 2:
#                 tmin = buf[0][0]
#                 tmax = buf[-1][0]
#                 if tmax <= tmin:
#                     tmax = tmin + 1e-6

#                 # データ抽出
#                 data = list(buf)  # [(t, ang, angvel, flag), ...]
#                 ang_vals    = [a for (_, a, _, _) in data]
#                 angvel_vals = [w for (_, _, w, _) in data]

#                 # 縦軸自動スケール（角度は対称±、角速度は非対称でもOKだがここでは対称に）
#                 # 既定ハーフスパン：角度=π、角速度=1.0 rad/s（好みで）
#                 ymin_a, ymax_a = autoscale(ang_vals,    fallback_halfspan=pi,   symmetric=True,  pad=0.1)
#                 ymin_w, ymax_w = autoscale(angvel_vals, fallback_halfspan=1.0,  symmetric=True,  pad=0.1)

#                 # グリッド更新（ラベルに単位を明示）
#                 draw_grid(canvas_ang, ymin_a, ymax_a, "Angle [rad] (last 3 s)")
#                 draw_grid(canvas_vel, ymin_w, ymax_w, "Angular velocity [rad/s] (last 3 s)")

#                 # 軽量化のため最大点数を制限
#                 MAX_POINTS = 1200
#                 step = max(1, len(data) // MAX_POINTS)

#                 # 折れ線（角度）
#                 coords = []
#                 for (tt, a, _w, _f) in data[::step]:
#                     x  = map_x(tt, tmin, tmax, CANVAS_W)
#                     yy = map_y(a, ymin_a, ymax_a, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_ang.create_line(*coords, width=1, fill="#1f77b4", tags="wave")

#                 # 折れ線（角速度）
#                 coords = []
#                 for (tt, _a, w, _f) in data[::step]:
#                     x  = map_x(tt, tmin, tmax, CANVAS_W)
#                     yy = map_y(w, ymin_w, ymax_w, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_vel.create_line(*coords, width=1, fill="#d62728", tags="wave")

#         # 次回
#         ticker_id = root.after(int(1000 / PLOT_HZ), tick)

#     # 起動
#     ticker_id = root.after(int(1000 / PLOT_HZ), tick)
#     root.mainloop()

# def main():
#     global running
#     cwrc = Cwrc()
#     try:
#         cwrc.connect(PID)
#         print("Connected. （ウィンドウをクリックしてフォーカス → EnterでON/OFF, Qで終了）")

#         # 取得スレッド
#         th = threading.Thread(target=reader_thread, args=(cwrc,), daemon=True)
#         th.start()

#         # GUI
#         launch_gui(cwrc)

#     except KeyboardInterrupt:
#         pass
#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         running = False
#         cwrc.disconnect()
#         print("Disconnected.")

# if __name__ == "__main__":
#     main()


# # BB2Viewer/__main__.py
# from .cwrc import Cwrc, CwrcError
# import threading
# import time
# import collections
# import queue
# import tkinter as tk
# from math import pi

# PID = 0x2080

# # ===== メモリマップ =====
# ADDR_FLAG        = 3     # unsigned char (1 byte)
# ADDR_ANGVEL_MSB  = 16    # double (8B) 本体角速度 [rad/s] の最上位バイト
# ADDR_ANGLE_MSB   = 24    # double (8B) 本体角度   [rad]   の最上位バイト
# ADDR_KP_MSB      = 312   # double (8B) P制御ゲイン
# ADDR_KD_MSB      = 320   # double (8B) D制御ゲイン
# ADDR_KI_MSB      = 328   # double (8B) I制御ゲイン

# # ===== タイミング =====
# SAMPLE_PERIOD_S = 0.002   # 2 ms (500 Hz)
# PLOT_HZ         = 50      # 20 ms ごと描画
# WINDOW_SEC      = 3.0     # 直近3秒のみ保持・描画

# # ===== 共有状態 =====
# running    = True
# samples_q  = queue.Queue()
# # buf 要素: (t, angle, angvel, flag, kp, kd, ki)
# buf        = collections.deque()
# cwrc_lock  = threading.Lock()  # 読み書きの競合回避

# # スライダ更新時に「デバイス読み取りによる書き換え」と「ユーザ操作」を区別するフラグ
# slider_updating = {"kp": False, "kd": False, "ki": False}

# def reader_thread(cwrc: Cwrc):
#     """2ms 周期で毎回 ReadMemMap→ReadExecute→GetMem_*。角度/角速度/フラグ/ゲインを読む"""
#     global running
#     next_t = time.perf_counter()
#     t0 = time.perf_counter()

#     while running:
#         now = time.perf_counter()
#         if now < next_t:
#             time.sleep(max(0.0, next_t - now))
#         next_t += SAMPLE_PERIOD_S

#         # --- 毎回レンジ登録 → 一括実行（競合回避のためロック）---
#         with cwrc_lock:
#             ok  = cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGVEL_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGLE_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_KP_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_KD_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_KI_MSB, 8) == 1
#             if not ok or cwrc._dll.CWRC_ReadExecute() != 1:
#                 continue

#             try:
#                 flag   = cwrc.get_ubyte(ADDR_FLAG)
#                 angle  = cwrc.get_double(ADDR_ANGLE_MSB)    # [rad]
#                 angvel = cwrc.get_double(ADDR_ANGVEL_MSB)   # [rad/s]
#                 kp     = cwrc.get_double(ADDR_KP_MSB)
#                 kd     = cwrc.get_double(ADDR_KD_MSB)
#                 ki     = cwrc.get_double(ADDR_KI_MSB)
#             except Exception:
#                 continue

#         t = time.perf_counter() - t0

#         # GUI へ（詰まったら捨てる）
#         try:
#             samples_q.put_nowait((t, angle, angvel, flag, kp, kd, ki))
#         except queue.Full:
#             pass

# def launch_gui(cwrc: Cwrc):
#     """Tkinter GUI：角度/角速度の2グラフ + P/D/Iゲインの表示＆スライダ。Enterでフラグ切替、Qで終了。"""
#     global running

#     root = tk.Tk()
#     root.title("Angle & Angular Velocity (last 3 s) + PID gains  |  Enter: toggle motor, Q: quit")

#     # ==== 上部: ステータス ====
#     status_var = tk.StringVar(value="Motor: ?  |  rate: -- Hz  |  samples(3s): 0")
#     tk.Label(root, textvariable=status_var, font=("Segoe UI", 10)).pack(anchor="w")

#     # ==== 中央: 2段のキャンバス ====
#     CANVAS_W, CANVAS_H = 900, 240
#     frame_plot = tk.Frame(root, bg="gray")
#     frame_plot.pack(fill="both", expand=False)

#     canvas_ang = tk.Canvas(frame_plot, width=CANVAS_W, height=CANVAS_H, bg="gray",
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_ang.pack(fill="both", expand=False, padx=0, pady=(0, 4))

#     canvas_vel = tk.Canvas(frame_plot, width=CANVAS_W, height=CANVAS_H, bg="gray",
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_vel.pack(fill="both", expand=False)

#     # ==== 下部: PID ゲイン表示＋スライダ ====
#     frame_pid = tk.Frame(root)
#     frame_pid.pack(fill="x", expand=False, pady=(8, 4))

#     # 変数（テキスト表示用）
#     kp_var = tk.DoubleVar(value=0.0)
#     kd_var = tk.DoubleVar(value=0.0)
#     ki_var = tk.DoubleVar(value=0.0)

#     def make_pid_row(parent, label, varname, var, on_change):
#         row = tk.Frame(parent)
#         row.pack(fill="x", expand=False, pady=2)
#         tk.Label(row, text=label, width=10, anchor="w").pack(side="left")
#         val_lbl = tk.Label(row, textvariable=var, width=16, anchor="e")
#         val_lbl.pack(side="right", padx=(6, 0))
#         # スライダ範囲：-10〜10、分解能 0.001（必要に応じて調整）
#         scl = tk.Scale(row, from_=-50000.0, to=50000.0, resolution=0.001,
#                        orient="horizontal", length=650,
#                        command=lambda s: on_change(varname, s))
#         scl.pack(side="left", fill="x", expand=True)
#         return scl

#     def write_gain(addr, value):
#         # GUI からの変更は即書き込み（競合回避ロック）
#         with cwrc_lock:
#             cwrc.set_double(addr, float(value))
#             cwrc.write_execute()

#     def on_gain_change(name, s):
#         # スライダ操作 → 書き込み（デバイスからの反映中は無視）
#         if slider_updating[name]:
#             return
#         v = float(s)
#         if name == "kp":
#             kp_var.set(v); write_gain(ADDR_KP_MSB, v)
#         elif name == "kd":
#             kd_var.set(v); write_gain(ADDR_KD_MSB, v)
#         elif name == "ki":
#             ki_var.set(v); write_gain(ADDR_KI_MSB, v)

#     scl_kp = make_pid_row(frame_pid, "P gain", "kp", kp_var, on_gain_change)
#     scl_kd = make_pid_row(frame_pid, "D gain", "kd", kd_var, on_gain_change)
#     scl_ki = make_pid_row(frame_pid, "I gain", "ki", ki_var, on_gain_change)

#     # 軸・座標変換
#     def draw_grid(canvas, y0, y1, ylabel):
#         canvas.delete("grid")
#         canvas.create_rectangle(0, 0, CANVAS_W, CANVAS_H, outline="#ddd", tags="grid")
#         if y0 < 0 < y1:
#             mid_y = map_y(0.0, y0, y1, CANVAS_H)
#             canvas.create_line(0, mid_y, CANVAS_W, mid_y, fill="#eee", tags="grid")
#         canvas.delete("ylabel")
#         canvas.create_text(6, 12, anchor="w", text=ylabel, fill="#666", font=("Segoe UI", 9), tags="ylabel")

#     def map_x(t, tmin, tmax, W):
#         if tmax <= tmin:
#             return 0
#         return int((t - tmin) / (tmax - tmin) * W)

#     def map_y(y, ymin, ymax, H):
#         rng = (ymax - ymin) or 1e-9
#         return int((1.0 - (y - ymin) / rng) * H)

#     # キー操作（Enter: フラグトグル、Q: 終了）
#     def on_key(event):
#         key = event.keysym.lower()
#         if key in ("return", "kp_enter"):
#             try:
#                 with cwrc_lock:
#                     cur = cwrc.get_ubyte(ADDR_FLAG)
#                     new = 0 if cur else 1
#                     cwrc.set_ubyte(ADDR_FLAG, new)
#                     cwrc.write_execute()
#                 status_var.set(f"Motor: {'ON' if new else 'OFF'}  |  rate: updating...  |  samples(3s): ...")
#             except Exception as e:
#                 status_var.set(f"Toggle failed: {e}")
#         elif key == "q":
#             stop_and_close()
#     root.bind("<Key>", on_key)

#     def stop_and_close():
#         nonlocal root
#         global running
#         running = False
#         try:
#             root.after_cancel(ticker_id)
#         except Exception:
#             pass
#         root.quit()
#         root.destroy()

#     root.protocol("WM_DELETE_WINDOW", stop_and_close)

#     last_draw   = time.perf_counter()
#     last_count  = 0
#     last_rate_t = time.perf_counter()

#     def autoscale(vals, fallback_halfspan, symmetric=True, pad=0.1):
#         if not vals:
#             L = fallback_halfspan
#             return (-L, L)
#         vmin = min(vals); vmax = max(vals)
#         span = vmax - vmin
#         if span < 1e-6:
#             L = max(fallback_halfspan, abs(vmax) * 1.2 + 1e-3)
#             return (-L, L) if symmetric else (vmax - L, vmax + L)
#         if symmetric:
#             M = max(abs(vmin), abs(vmax))
#             ymin, ymax = -M, +M
#         else:
#             ymin, ymax = vmin, vmax
#         padv = (ymax - ymin) * pad
#         return (ymin - padv, ymax + padv)

#     def tick():
#         nonlocal last_draw, last_count, last_rate_t, ticker_id

#         # 受信 → バッファへ
#         newest_t = None
#         while True:
#             try:
#                 item = samples_q.get_nowait()  # (t, angle, angvel, flag, kp, kd, ki)
#             except queue.Empty:
#                 break
#             else:
#                 buf.append(item)
#                 newest_t = item[0]

#         # 3秒窓トリム
#         if newest_t is None and buf:
#             newest_t = buf[-1][0]
#         if newest_t is not None:
#             tmin_keep = newest_t - WINDOW_SEC
#             while buf and buf[0][0] < tmin_keep:
#                 buf.popleft()

#         # ステータス更新（0.5s毎）
#         now = time.perf_counter()
#         if now - last_rate_t >= 0.5:
#             n = len(buf)
#             dn = n - last_count
#             rate = dn / (now - last_rate_t) if (now - last_rate_t) > 0 else 0.0
#             cur_flag = buf[-1][3] if buf else 0
#             status_var.set(f"Motor: {'ON' if cur_flag else 'OFF'}  |  rate: {rate:.0f} Hz  |  samples(3s): {n}")
#             last_count = n
#             last_rate_t = now

#         # 最新のゲイン値でスライダ＆表示を追従（デバイス→GUI 反映）
#         if buf:
#             _, _, _, _, kp, kd, ki = buf[-1]
#             # 反映時にユーザ操作扱いにならないようガード
#             slider_updating["kp"] = True; slider_updating["kd"] = True; slider_updating["ki"] = True
#             try:
#                 kp_var.set(kp); kd_var.set(kd); ki_var.set(ki)
#                 scl_kp.set(kp); scl_kd.set(kd); scl_ki.set(ki)
#             finally:
#                 slider_updating["kp"] = False; slider_updating["kd"] = False; slider_updating["ki"] = False

#         # 描画（20ms毎）
#         if now - last_draw >= (1.0 / PLOT_HZ):
#             last_draw = now
#             canvas_ang.delete("wave")
#             canvas_vel.delete("wave")
#             if len(buf) >= 2:
#                 tmin = buf[0][0]
#                 tmax = buf[-1][0]
#                 if tmax <= tmin:
#                     tmax = tmin + 1e-6

#                 data = list(buf)
#                 ang_vals    = [a for (_, a, _, _, _, _, _) in data]
#                 angvel_vals = [w for (_, _, w, _, _, _, _) in data]

#                 # Y軸はラジアン。見やすさ優先で±対称オートスケール（角度: π を既定、角速度: 1.0 rad/s を既定）
#                 ymin_a, ymax_a = autoscale(ang_vals,    fallback_halfspan=pi,  symmetric=True, pad=0.1)
#                 ymin_w, ymax_w = autoscale(angvel_vals, fallback_halfspan=1.0, symmetric=True, pad=0.1)

#                 draw_grid(canvas_ang, ymin_a, ymax_a, "Angle [rad] (last 3 s)")
#                 draw_grid(canvas_vel, ymin_w, ymax_w, "Angular velocity [rad/s] (last 3 s)")

#                 # 軽量化
#                 MAX_POINTS = 1200
#                 step = max(1, len(data) // MAX_POINTS)

#                 # 角度
#                 coords = []
#                 for (tt, a, _w, _f, *_g) in data[::step]:
#                     x  = map_x(tt, tmin, tmax, CANVAS_W)
#                     yy = map_y(a, ymin_a, ymax_a, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_ang.create_line(*coords, width=1, fill="#90ee90", tags="wave")

#                 # 角速度
#                 coords = []
#                 for (tt, _a, w, _f, *_g) in data[::step]:
#                     x  = map_x(tt, tmin, tmax, CANVAS_W)
#                     yy = map_y(w, ymin_w, ymax_w, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_vel.create_line(*coords, width=1, fill="#87ceeb", tags="wave")

#         ticker_id = root.after(int(1000 / PLOT_HZ), tick)

#     # 起動
#     ticker_id = root.after(int(1000 / PLOT_HZ), tick)
#     root.mainloop()

# def main():
#     global running
#     cwrc = Cwrc()
#     try:
#         cwrc.connect(PID)
#         print("Connected. （ウィンドウをクリックしてフォーカス → EnterでON/OFF, Qで終了）")

#         # 取得スレッド
#         th = threading.Thread(target=reader_thread, args=(cwrc,), daemon=True)
#         th.start()

#         # GUI
#         launch_gui(cwrc)

#     except KeyboardInterrupt:
#         pass
#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         running = False
#         cwrc.disconnect()
#         print("Disconnected.")

# if __name__ == "__main__":
#     main()


# # BB2Viewer/__main__.py
# from .cwrc import Cwrc, CwrcError
# import threading
# import time
# import collections
# import queue
# import tkinter as tk
# from math import pi

# PID = 0x2080

# # ===== メモリマップ =====
# ADDR_FLAG        = 3     # unsigned char (1 byte)
# ADDR_ANGVEL_MSB  = 16    # double (8B) 本体角速度 [rad/s] の最上位バイト
# ADDR_ANGLE_MSB   = 24    # double (8B) 本体角度   [rad]   の最上位バイト
# ADDR_KP_MSB      = 312   # double (8B) P制御ゲイン
# ADDR_KD_MSB      = 320   # double (8B) D制御ゲイン
# ADDR_KI_MSB      = 328   # double (8B) I制御ゲイン

# # ===== タイミング =====
# SAMPLE_PERIOD_S = 0.002   # 2 ms (500 Hz)
# PLOT_HZ         = 50      # 20 ms ごと描画
# WINDOW_SEC      = 3.0     # 直近3秒のみ保持・描画

# # ===== 共有状態 =====
# running    = True
# samples_q  = queue.Queue()
# # buf: (t, angle[rad], angvel[rad/s], flag, kp, kd, ki)
# buf        = collections.deque()
# cwrc_lock  = threading.Lock()
# slider_updating = {"kp": False, "kd": False, "ki": False}

# # ===== グラフ色・背景 =====
# BG = "#d3d3d3"          # 背景グレー
# COL_ANGLE = "#90ee90"   # ライトグリーン
# COL_VEL   = "#87ceeb"   # スカイブルー

# def reader_thread(cwrc: Cwrc):
#     """2ms 周期で毎回 ReadMemMap→ReadExecute→GetMem_*。角度/角速度/フラグ/ゲインを読む"""
#     global running
#     next_t = time.perf_counter()
#     t0 = time.perf_counter()

#     while running:
#         now = time.perf_counter()
#         if now < next_t:
#             time.sleep(max(0.0, next_t - now))
#         next_t += SAMPLE_PERIOD_S

#         with cwrc_lock:
#             ok  = cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGVEL_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGLE_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_KP_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_KD_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_KI_MSB, 8) == 1
#             if not ok or cwrc._dll.CWRC_ReadExecute() != 1:
#                 continue

#             try:
#                 flag   = cwrc.get_ubyte(ADDR_FLAG)
#                 angle  = cwrc.get_double(ADDR_ANGLE_MSB)    # [rad]
#                 angvel = cwrc.get_double(ADDR_ANGVEL_MSB)   # [rad/s]
#                 kp     = cwrc.get_double(ADDR_KP_MSB)
#                 kd     = cwrc.get_double(ADDR_KD_MSB)
#                 ki     = cwrc.get_double(ADDR_KI_MSB)
#             except Exception:
#                 continue

#         t = time.perf_counter() - t0
#         try:
#             samples_q.put_nowait((t, angle, angvel, flag, kp, kd, ki))
#         except queue.Full:
#             pass

# def launch_gui(cwrc: Cwrc):
#     """Tkinter GUI：角度/角速度の2グラフ + P/D/Iゲイン（値表示＋可変レンジスライダ）。Enterでフラグ切替、Qで終了。"""
#     global running

#     root = tk.Tk()
#     root.title("Angle & Angular Velocity (last 3 s) + PID gains  |  Enter: toggle motor, Q: quit")
#     root.configure(bg=BG)

#     # ==== 上部: ステータス ====
#     status_var = tk.StringVar(value="Motor: ?  |  rate: -- Hz  |  samples(3s): 0")
#     tk.Label(root, textvariable=status_var, font=("Segoe UI", 10), bg=BG).pack(anchor="w")

#     # ==== 中央: 2段のキャンバス ====
#     CANVAS_W, CANVAS_H = 900, 240
#     frame_plot = tk.Frame(root, bg=BG)
#     frame_plot.pack(fill="both", expand=False)

#     canvas_ang = tk.Canvas(frame_plot, width=CANVAS_W, height=CANVAS_H, bg=BG,
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_ang.pack(fill="both", expand=False, padx=0, pady=(0, 4))

#     canvas_vel = tk.Canvas(frame_plot, width=CANVAS_W, height=CANVAS_H, bg=BG,
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_vel.pack(fill="both", expand=False)

#     # ==== 下部: PID ゲイン表示＋スライダ＋レンジ入力 ====
#     frame_pid = tk.Frame(root, bg=BG)
#     frame_pid.pack(fill="x", expand=False, pady=(8, 4))

#     # 表示用の DoubleVar
#     kp_var = tk.DoubleVar(value=0.0)
#     kd_var = tk.DoubleVar(value=0.0)
#     ki_var = tk.DoubleVar(value=0.0)

#     # 各ゲインのレンジ保持（初期±50000）
#     ranges = {
#         "kp": {"min": tk.StringVar(value="-50000"), "max": tk.StringVar(value="50000")},
#         "kd": {"min": tk.StringVar(value="-50000"), "max": tk.StringVar(value="50000")},
#         "ki": {"min": tk.StringVar(value="-50000"), "max": tk.StringVar(value="50000")},
#     }

#     sliders = {}  # name -> Scale

#     def write_gain(addr, value: float):
#         with cwrc_lock:
#             cwrc.set_double(addr, float(value))
#             cwrc.write_execute()

#     def on_gain_change(name, s):
#         if slider_updating[name]:
#             return
#         v = float(s)
#         if name == "kp":
#             kp_var.set(v); write_gain(ADDR_KP_MSB, v)
#         elif name == "kd":
#             kd_var.set(v); write_gain(ADDR_KD_MSB, v)
#         elif name == "ki":
#             ki_var.set(v); write_gain(ADDR_KI_MSB, v)

#     def apply_range(name):
#         """Entry の min/max を読み、スライダ範囲を更新。値が外れていたら丸めて即書き込み。"""
#         try:
#             mn = float(ranges[name]["min"].get())
#             mx = float(ranges[name]["max"].get())
#         except ValueError:
#             return  # 無効入力は無視（必要なら色変更などで通知可）

#         # min/max の順序補正
#         if mn > mx:
#             mn, mx = mx, mn
#             ranges[name]["min"].set(str(mn))
#             ranges[name]["max"].set(str(mx))

#         scl = sliders[name]
#         cur = scl.get()

#         # スライダに反映
#         scl.configure(from_=mn, to=mx)

#         # 現在値がレンジ外なら丸めて反映（デバイスにも書き込み）
#         clamped = min(max(cur, mn), mx)
#         if clamped != cur:
#             slider_updating[name] = True
#             try:
#                 scl.set(clamped)
#                 if name == "kp":
#                     kp_var.set(clamped); write_gain(ADDR_KP_MSB, clamped)
#                 elif name == "kd":
#                     kd_var.set(clamped); write_gain(ADDR_KD_MSB, clamped)
#                 elif name == "ki":
#                     ki_var.set(clamped); write_gain(ADDR_KI_MSB, clamped)
#             finally:
#                 slider_updating[name] = False

#     def make_pid_row(parent, label, varname, var, on_change):
#         row = tk.Frame(parent, bg=BG)
#         row.pack(fill="x", expand=False, pady=4)

#         # 左：ラベル
#         tk.Label(row, text=label, width=10, anchor="w", bg=BG).pack(side="left", padx=(0, 6))

#         # 中央：スライダ
#         scl = tk.Scale(row, from_=-50000.0, to=50000.0, resolution=0.001,
#                        orient="horizontal", length=520, bg=BG, highlightthickness=0,
#                        troughcolor="#c0c0c0",
#                        command=lambda s: on_change(varname, s))
#         scl.pack(side="left", fill="x", expand=True)
#         sliders[varname] = scl

#         # 右：現在値表示
#         tk.Label(row, textvariable=var, width=16, anchor="e", bg=BG).pack(side="left", padx=(6, 10))

#         # さらに右：min/max 入力 + Apply
#         sub = tk.Frame(row, bg=BG)
#         sub.pack(side="right")

#         tk.Label(sub, text="min", bg=BG).grid(row=0, column=0, padx=(0, 2))
#         ent_min = tk.Entry(sub, width=9, textvariable=ranges[varname]["min"])
#         ent_min.grid(row=0, column=1, padx=(0, 6))

#         tk.Label(sub, text="max", bg=BG).grid(row=0, column=2, padx=(0, 2))
#         ent_max = tk.Entry(sub, width=9, textvariable=ranges[varname]["max"])
#         ent_max.grid(row=0, column=3, padx=(0, 6))

#         def on_apply(_evt=None):
#             apply_range(varname)

#         btn = tk.Button(sub, text="Apply", command=on_apply)
#         btn.grid(row=0, column=4)

#         # Enterで適用
#         ent_min.bind("<Return>", on_apply)
#         ent_max.bind("<Return>", on_apply)

#         return scl

#     # 行を作成
#     scl_kp = make_pid_row(frame_pid, "P gain", "kp", kp_var, on_gain_change)
#     scl_kd = make_pid_row(frame_pid, "D gain", "kd", kd_var, on_gain_change)
#     scl_ki = make_pid_row(frame_pid, "I gain", "ki", ki_var, on_gain_change)

#     # === 軸・座標変換 ===
#     def draw_grid(canvas, y0, y1, ylabel):
#         canvas.delete("grid")
#         canvas.create_rectangle(0, 0, CANVAS_W, CANVAS_H, outline="#bbb", tags="grid")
#         if y0 < 0 < y1:
#             mid_y = map_y(0.0, y0, y1, CANVAS_H)
#             canvas.create_line(0, mid_y, CANVAS_W, mid_y, fill="#cccccc", tags="grid")
#         canvas.delete("ylabel")
#         canvas.create_text(6, 12, anchor="w", text=ylabel, fill="#444", font=("Segoe UI", 9), tags="ylabel")

#     def map_x(t, tmin, tmax, W):
#         if tmax <= tmin:
#             return 0
#         return int((t - tmin) / (tmax - tmin) * W)

#     def map_y(y, ymin, ymax, H):
#         rng = (ymax - ymin) or 1e-9
#         return int((1.0 - (y - ymin) / rng) * H)

#     # ==== キー操作（Enter: フラグトグル、Q: 終了） ====
#     def on_key(event):
#         key = event.keysym.lower()
#         if key in ("return", "kp_enter"):
#             try:
#                 with cwrc_lock:
#                     cur = cwrc.get_ubyte(ADDR_FLAG)
#                     new = 0 if cur else 1
#                     cwrc.set_ubyte(ADDR_FLAG, new)
#                     cwrc.write_execute()
#                 status_var.set(f"Motor: {'ON' if new else 'OFF'}  |  rate: updating...  |  samples(3s): ...")
#             except Exception as e:
#                 status_var.set(f"Toggle failed: {e}")
#         elif key == "q":
#             stop_and_close()
#     root.bind("<Key>", on_key)

#     def stop_and_close():
#         nonlocal root
#         global running
#         running = False
#         try:
#             root.after_cancel(ticker_id)
#         except Exception:
#             pass
#         root.quit()
#         root.destroy()

#     root.protocol("WM_DELETE_WINDOW", stop_and_close)

#     last_draw   = time.perf_counter()
#     last_count  = 0
#     last_rate_t = time.perf_counter()

#     def autoscale(vals, fallback_halfspan, symmetric=True, pad=0.1):
#         if not vals:
#             L = fallback_halfspan
#             return (-L, L)
#         vmin = min(vals); vmax = max(vals)
#         span = vmax - vmin
#         if span < 1e-6:
#             L = max(fallback_halfspan, abs(vmax) * 1.2 + 1e-3)
#             return (-L, L) if symmetric else (vmax - L, vmax + L)
#         if symmetric:
#             M = max(abs(vmin), abs(vmax))
#             ymin, ymax = -M, +M
#         else:
#             ymin, ymax = vmin, vmax
#         padv = (ymax - ymin) * pad
#         return (ymin - padv, ymax + padv)

#     def tick():
#         nonlocal last_draw, last_count, last_rate_t, ticker_id

#         # 受信 → バッファへ
#         newest_t = None
#         while True:
#             try:
#                 item = samples_q.get_nowait()  # (t, angle, angvel, flag, kp, kd, ki)
#             except queue.Empty:
#                 break
#             else:
#                 buf.append(item)
#                 newest_t = item[0]

#         # 3秒窓トリム
#         if newest_t is None and buf:
#             newest_t = buf[-1][0]
#         if newest_t is not None:
#             tmin_keep = newest_t - WINDOW_SEC
#             while buf and buf[0][0] < tmin_keep:
#                 buf.popleft()

#         # ステータス更新（0.5s毎）
#         now = time.perf_counter()
#         if now - last_rate_t >= 0.5:
#             n = len(buf)
#             dn = n - last_count
#             rate = dn / (now - last_rate_t) if (now - last_rate_t) > 0 else 0.0
#             cur_flag = buf[-1][3] if buf else 0
#             status_var.set(f"Motor: {'ON' if cur_flag else 'OFF'}  |  rate: {rate:.0f} Hz  |  samples(3s): {n}")
#             last_count = n
#             last_rate_t = now

#         # デバイスの最新ゲイン値でスライダ/表示を追従
#         if buf:
#             _, _, _, _, kp, kd, ki = buf[-1]
#             slider_updating["kp"] = slider_updating["kd"] = slider_updating["ki"] = True
#             try:
#                 kp_var.set(kp); kd_var.set(kd); ki_var.set(ki)
#                 sliders["kp"].set(kp); sliders["kd"].set(kd); sliders["ki"].set(ki)
#             finally:
#                 slider_updating["kp"] = slider_updating["kd"] = slider_updating["ki"] = False

#         # 描画（20ms毎）
#         if now - last_draw >= (1.0 / PLOT_HZ):
#             last_draw = now
#             canvas_ang.delete("wave")
#             canvas_vel.delete("wave")
#             if len(buf) >= 2:
#                 tmin = buf[0][0]
#                 tmax = buf[-1][0]
#                 if tmax <= tmin:
#                     tmax = tmin + 1e-6

#                 data = list(buf)
#                 ang_vals    = [a for (_, a, _, _, _, _, _) in data]
#                 angvel_vals = [w for (_, _, w, _, _, _, _) in data]

#                 ymin_a, ymax_a = autoscale(ang_vals,    fallback_halfspan=pi,  symmetric=True, pad=0.1)
#                 ymin_w, ymax_w = autoscale(angvel_vals, fallback_halfspan=1.0, symmetric=True, pad=0.1)

#                 draw_grid(canvas_ang, ymin_a, ymax_a, "Angle [rad] (last 3 s)")
#                 draw_grid(canvas_vel, ymin_w, ymax_w, "Angular velocity [rad/s] (last 3 s)")

#                 MAX_POINTS = 1200
#                 step = max(1, len(data) // MAX_POINTS)

#                 # 角度
#                 coords = []
#                 for (tt, a, _w, _f, *_g) in data[::step]:
#                     x  = map_x(tt, tmin, tmax, CANVAS_W)
#                     yy = map_y(a, ymin_a, ymax_a, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_ang.create_line(*coords, width=2, fill=COL_ANGLE, tags="wave")

#                 # 角速度
#                 coords = []
#                 for (tt, _a, w, _f, *_g) in data[::step]:
#                     x  = map_x(tt, tmin, tmax, CANVAS_W)
#                     yy = map_y(w, ymin_w, ymax_w, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_vel.create_line(*coords, width=2, fill=COL_VEL, tags="wave")

#         ticker_id = root.after(int(1000 / PLOT_HZ), tick)

#     # 起動
#     ticker_id = root.after(int(1000 / PLOT_HZ), tick)
#     root.mainloop()

# def main():
#     global running
#     cwrc = Cwrc()
#     try:
#         cwrc.connect(PID)
#         print("Connected. （ウィンドウをクリックしてフォーカス → EnterでON/OFF, Qで終了）")

#         # 取得スレッド
#         th = threading.Thread(target=reader_thread, args=(cwrc,), daemon=True)
#         th.start()

#         # GUI
#         launch_gui(cwrc)

#     except KeyboardInterrupt:
#         pass
#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         running = False
#         cwrc.disconnect()
#         print("Disconnected.")

# if __name__ == "__main__":
#     main()


# # BB2Viewer/__main__.py
# from .cwrc import Cwrc, CwrcError
# import threading
# import time
# import collections
# import queue
# import tkinter as tk
# from math import pi

# PID = 0x2080

# # ===== メモリマップ =====
# ADDR_FLAG        = 3     # unsigned char (1 byte)
# ADDR_ANGVEL_MSB  = 16    # double (8B) 本体角速度 [rad/s] の最上位バイト
# ADDR_ANGLE_MSB   = 24    # double (8B) 本体角度   [rad]   の最上位バイト
# ADDR_KP_MSB      = 312   # double (8B) P制御ゲイン
# ADDR_KD_MSB      = 320   # double (8B) D制御ゲイン
# ADDR_KI_MSB      = 328   # double (8B) I制御ゲイン

# # ===== タイミング =====
# SAMPLE_PERIOD_S = 0.002   # 2 ms (500 Hz)
# PLOT_HZ         = 50      # 20 ms ごと描画
# WINDOW_SEC      = 3.0     # 直近3秒のみ保持・描画

# # ===== 共有状態 =====
# running    = True
# samples_q  = queue.Queue()
# # buf: (t, angle[rad], angvel[rad/s], flag, kp, kd, ki)
# buf        = collections.deque()
# cwrc_lock  = threading.Lock()

# # ===== グラフ色・背景 =====
# BG = "#d3d3d3"          # 背景グレー
# COL_ANGLE = "#90ee90"   # ライトグリーン
# COL_VEL   = "#87ceeb"   # スカイブルー

# def reader_thread(cwrc: Cwrc):
#     """2ms 周期で毎回 ReadMemMap→ReadExecute→GetMem_*。角度/角速度/フラグ/ゲインを読む"""
#     global running
#     next_t = time.perf_counter()
#     t0 = time.perf_counter()

#     while running:
#         now = time.perf_counter()
#         if now < next_t:
#             time.sleep(max(0.0, next_t - now))
#         next_t += SAMPLE_PERIOD_S

#         with cwrc_lock:
#             ok  = cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGVEL_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGLE_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_KP_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_KD_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_KI_MSB, 8) == 1
#             if not ok or cwrc._dll.CWRC_ReadExecute() != 1:
#                 continue

#             try:
#                 flag   = cwrc.get_ubyte(ADDR_FLAG)
#                 angle  = cwrc.get_double(ADDR_ANGLE_MSB)    # [rad]
#                 angvel = cwrc.get_double(ADDR_ANGVEL_MSB)   # [rad/s]
#                 kp     = cwrc.get_double(ADDR_KP_MSB)
#                 kd     = cwrc.get_double(ADDR_KD_MSB)
#                 ki     = cwrc.get_double(ADDR_KI_MSB)
#             except Exception:
#                 continue

#         t = time.perf_counter() - t0
#         try:
#             samples_q.put_nowait((t, angle, angvel, flag, kp, kd, ki))
#         except queue.Full:
#             pass

# def launch_gui(cwrc: Cwrc):
#     """Tkinter GUI：角度/角速度の2グラフ + P/D/Iゲイン（値表示＋可変レンジスライダ）。Enterでフラグ切替、Qで終了。"""
#     global running

#     root = tk.Tk()
#     root.title("Angle & Angular Velocity (last 3 s) + PID gains  |  Enter: toggle motor, Q: quit")
#     root.configure(bg=BG)

#     # ==== 上部: ステータス ====
#     status_var = tk.StringVar(value="Motor: ?  |  rate: -- Hz  |  samples(3s): 0")
#     tk.Label(root, textvariable=status_var, font=("Segoe UI", 10), bg=BG).pack(anchor="w")

#     # ==== 中央: 2段のキャンバス ====
#     CANVAS_W, CANVAS_H = 900, 240
#     frame_plot = tk.Frame(root, bg=BG)
#     frame_plot.pack(fill="both", expand=False)

#     canvas_ang = tk.Canvas(frame_plot, width=CANVAS_W, height=CANVAS_H, bg=BG,
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_ang.pack(fill="both", expand=False, padx=0, pady=(0, 4))

#     canvas_vel = tk.Canvas(frame_plot, width=CANVAS_W, height=CANVAS_H, bg=BG,
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_vel.pack(fill="both", expand=False)

#     # ==== 下部: PID ゲイン表示＋スライダ＋レンジ入力 ====
#     frame_pid = tk.Frame(root, bg=BG)
#     frame_pid.pack(fill="x", expand=False, pady=(8, 4))

#     # 表示用の DoubleVar
#     kp_var = tk.DoubleVar(value=0.0)
#     kd_var = tk.DoubleVar(value=0.0)
#     ki_var = tk.DoubleVar(value=0.0)

#     # 各ゲインのレンジ保持（初期±50000）
#     ranges = {
#         "kp": {"min": tk.StringVar(value="-50000"), "max": tk.StringVar(value="50000")},
#         "kd": {"min": tk.StringVar(value="-50000"), "max": tk.StringVar(value="50000")},
#         "ki": {"min": tk.StringVar(value="-50000"), "max": tk.StringVar(value="50000")},
#     }

#     sliders = {}  # name -> Scale

#     def write_gain(addr, value: float):
#         with cwrc_lock:
#             cwrc.set_double(addr, float(value))
#             cwrc.write_execute()

#     def on_gain_change(name, s):
#         if slider_updating[name]:
#             return
#         v = float(s)
#         if name == "kp":
#             kp_var.set(v); write_gain(ADDR_KP_MSB, v)
#         elif name == "kd":
#             kd_var.set(v); write_gain(ADDR_KD_MSB, v)
#         elif name == "ki":
#             ki_var.set(v); write_gain(ADDR_KI_MSB, v)

#     def apply_range(name):
#         """Entry の min/max を読み、スライダ範囲を更新。値が外れていたら丸めて即書き込み。"""
#         try:
#             mn = float(ranges[name]["min"].get())
#             mx = float(ranges[name]["max"].get())
#         except ValueError:
#             return  # 無効入力は無視（必要なら色変更などで通知可）

#         # min/max の順序補正
#         if mn > mx:
#             mn, mx = mx, mn
#             ranges[name]["min"].set(str(mn))
#             ranges[name]["max"].set(str(mx))

#         scl = sliders[name]
#         cur = scl.get()

#         # スライダに反映
#         scl.configure(from_=mn, to=mx)

#         # 現在値がレンジ外なら丸めて反映（デバイスにも書き込み）
#         clamped = min(max(cur, mn), mx)
#         if clamped != cur:
#             slider_updating[name] = True
#             try:
#                 scl.set(clamped)
#                 if name == "kp":
#                     kp_var.set(clamped); write_gain(ADDR_KP_MSB, clamped)
#                 elif name == "kd":
#                     kd_var.set(clamped); write_gain(ADDR_KD_MSB, clamped)
#                 elif name == "ki":
#                     ki_var.set(clamped); write_gain(ADDR_KI_MSB, clamped)
#             finally:
#                 slider_updating[name] = False

#     def make_pid_row(parent, label, varname, var, on_change):
#         row = tk.Frame(parent, bg=BG)
#         row.pack(fill="x", expand=False, pady=4)

#         # 左：ラベル
#         tk.Label(row, text=label, width=10, anchor="w", bg=BG).pack(side="left", padx=(0, 6))

#         # 中央：スライダ
#         scl = tk.Scale(row, from_=-50000.0, to=50000.0, resolution=0.001,
#                        orient="horizontal", length=520, bg=BG, highlightthickness=0,
#                        troughcolor="#c0c0c0",
#                        command=lambda s: on_change(varname, s))
#         scl.pack(side="left", fill="x", expand=True)
#         sliders[varname] = scl

#         # 右：現在値表示
#         tk.Label(row, textvariable=var, width=16, anchor="e", bg=BG).pack(side="left", padx=(6, 10))

#         # さらに右：min/max 入力 + Apply
#         sub = tk.Frame(row, bg=BG)
#         sub.pack(side="right")

#         tk.Label(sub, text="min", bg=BG).grid(row=0, column=0, padx=(0, 2))
#         ent_min = tk.Entry(sub, width=9, textvariable=ranges[varname]["min"])
#         ent_min.grid(row=0, column=1, padx=(0, 6))

#         tk.Label(sub, text="max", bg=BG).grid(row=0, column=2, padx=(0, 2))
#         ent_max = tk.Entry(sub, width=9, textvariable=ranges[varname]["max"])
#         ent_max.grid(row=0, column=3, padx=(0, 6))

#         def on_apply(_evt=None):
#             apply_range(varname)

#         btn = tk.Button(sub, text="Apply", command=on_apply)
#         btn.grid(row=0, column=4)

#         # Enterで適用
#         ent_min.bind("<Return>", on_apply)
#         ent_max.bind("<Return>", on_apply)

#         return scl

#     # 行を作成
#     scl_kp = make_pid_row(frame_pid, "P gain", "kp", kp_var, on_gain_change)
#     scl_kd = make_pid_row(frame_pid, "D gain", "kd", kd_var, on_gain_change)
#     scl_ki = make_pid_row(frame_pid, "I gain", "ki", ki_var, on_gain_change)

#     # === 軸・座標変換 ===
#     def draw_grid(canvas, y0, y1, ylabel):
#         canvas.delete("grid")
#         canvas.create_rectangle(0, 0, CANVAS_W, CANVAS_H, outline="#bbb", tags="grid")
#         if y0 < 0 < y1:
#             mid_y = map_y(0.0, y0, y1, CANVAS_H)
#             canvas.create_line(0, mid_y, CANVAS_W, mid_y, fill="#cccccc", tags="grid")
#         canvas.delete("ylabel")
#         canvas.create_text(6, 12, anchor="w", text=ylabel, fill="#444", font=("Segoe UI", 9), tags="ylabel")

#     def map_x(t, tmin, tmax, W):
#         if tmax <= tmin:
#             return 0
#         return int((t - tmin) / (tmax - tmin) * W)

#     def map_y(y, ymin, ymax, H):
#         rng = (ymax - ymin) or 1e-9
#         return int((1.0 - (y - ymin) / rng) * H)

#     # ==== キー操作（Enter: フラグトグル、Q: 終了） ====
#     def on_key(event):
#         key = event.keysym.lower()
#         if key in ("return", "kp_enter"):
#             try:
#                 with cwrc_lock:
#                     cur = cwrc.get_ubyte(ADDR_FLAG)
#                     new = 0 if cur else 1
#                     cwrc.set_ubyte(ADDR_FLAG, new)
#                     cwrc.write_execute()
#                 status_var.set(f"Motor: {'ON' if new else 'OFF'}  |  rate: updating...  |  samples(3s): ...")
#             except Exception as e:
#                 status_var.set(f"Toggle failed: {e}")
#         elif key == "q":
#             stop_and_close()
#     root.bind("<Key>", on_key)

#     def stop_and_close():
#         nonlocal root
#         global running
#         running = False
#         try:
#             root.after_cancel(ticker_id)
#         except Exception:
#             pass
#         root.quit()
#         root.destroy()

#     root.protocol("WM_DELETE_WINDOW", stop_and_close)

#     last_draw   = time.perf_counter()
#     last_count  = 0
#     last_rate_t = time.perf_counter()

#     def autoscale(vals, fallback_halfspan, symmetric=True, pad=0.1):
#         if not vals:
#             L = fallback_halfspan
#             return (-L, L)
#         vmin = min(vals); vmax = max(vals)
#         span = vmax - vmin
#         if span < 1e-6:
#             L = max(fallback_halfspan, abs(vmax) * 1.2 + 1e-3)
#             return (-L, L) if symmetric else (vmax - L, vmax + L)
#         if symmetric:
#             M = max(abs(vmin), abs(vmax))
#             ymin, ymax = -M, +M
#         else:
#             ymin, ymax = vmin, vmax
#         padv = (ymax - ymin) * pad
#         return (ymin - padv, ymax + padv)

#     def tick():
#         nonlocal last_draw, last_count, last_rate_t, ticker_id

#         # 受信 → バッファへ
#         newest_t = None
#         while True:
#             try:
#                 item = samples_q.get_nowait()  # (t, angle, angvel, flag, kp, kd, ki)
#             except queue.Empty:
#                 break
#             else:
#                 buf.append(item)
#                 newest_t = item[0]

#         # 3秒窓トリム
#         if newest_t is None and buf:
#             newest_t = buf[-1][0]
#         if newest_t is not None:
#             tmin_keep = newest_t - WINDOW_SEC
#             while buf and buf[0][0] < tmin_keep:
#                 buf.popleft()

#         # ステータス更新（0.5s毎）
#         now = time.perf_counter()
#         if now - last_rate_t >= 0.5:
#             n = len(buf)
#             dn = n - last_count
#             rate = dn / (now - last_rate_t) if (now - last_rate_t) > 0 else 0.0
#             cur_flag = buf[-1][3] if buf else 0
#             status_var.set(f"Motor: {'ON' if cur_flag else 'OFF'}  |  rate: {rate:.0f} Hz  |  samples(3s): {n}")
#             last_count = n
#             last_rate_t = now

#         # デバイスの最新ゲイン値はラベル表示だけ更新（スライダは動かさない）
#         if buf:
#             _, _, _, _, kp, kd, ki = buf[-1]
#             kp_var.set(kp); kd_var.set(kd); ki_var.set(ki)

#         # 描画（20ms毎）
#         if now - last_draw >= (1.0 / PLOT_HZ):
#             last_draw = now
#             canvas_ang.delete("wave")
#             canvas_vel.delete("wave")
#             if len(buf) >= 2:
#                 tmin = buf[0][0]
#                 tmax = buf[-1][0]
#                 if tmax <= tmin:
#                     tmax = tmin + 1e-6

#                 data = list(buf)
#                 ang_vals    = [a for (_, a, _, _, _, _, _) in data]
#                 angvel_vals = [w for (_, _, w, _, _, _, _) in data]

#                 ymin_a, ymax_a = autoscale(ang_vals,    fallback_halfspan=pi,  symmetric=True, pad=0.1)
#                 ymin_w, ymax_w = autoscale(angvel_vals, fallback_halfspan=1.0, symmetric=True, pad=0.1)

#                 draw_grid(canvas_ang, ymin_a, ymax_a, "Angle [rad] (last 3 s)")
#                 draw_grid(canvas_vel, ymin_w, ymax_w, "Angular velocity [rad/s] (last 3 s)")

#                 MAX_POINTS = 1200
#                 step = max(1, len(data) // MAX_POINTS)

#                 # 角度
#                 coords = []
#                 for (tt, a, _w, _f, *_g) in data[::step]:
#                     x  = map_x(tt, tmin, tmax, CANVAS_W)
#                     yy = map_y(a, ymin_a, ymax_a, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_ang.create_line(*coords, width=2, fill=COL_ANGLE, tags="wave")

#                 # 角速度
#                 coords = []
#                 for (tt, _a, w, _f, *_g) in data[::step]:
#                     x  = map_x(tt, tmin, tmax, CANVAS_W)
#                     yy = map_y(w, ymin_w, ymax_w, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_vel.create_line(*coords, width=2, fill=COL_VEL, tags="wave")

#         ticker_id = root.after(int(1000 / PLOT_HZ), tick)

#     # 起動
#     ticker_id = root.after(int(1000 / PLOT_HZ), tick)
#     root.mainloop()

# def main():
#     global running
#     cwrc = Cwrc()
#     try:
#         cwrc.connect(PID)
#         print("Connected. （ウィンドウをクリックしてフォーカス → EnterでON/OFF, Qで終了）")

#         # 取得スレッド
#         th = threading.Thread(target=reader_thread, args=(cwrc,), daemon=True)
#         th.start()

#         # GUI
#         launch_gui(cwrc)

#     except KeyboardInterrupt:
#         pass
#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         running = False
#         cwrc.disconnect()
#         print("Disconnected.")

# if __name__ == "__main__":
#     main()


# # BB2Viewer/__main__.py
# from .cwrc import Cwrc, CwrcError
# import threading
# import time
# import collections
# import queue
# import tkinter as tk
# from math import pi

# PID = 0x2080

# # ===== メモリマップ =====
# ADDR_FLAG        = 3     # unsigned char (1B)
# ADDR_ANGVEL_MSB  = 16    # double (8B) 本体角速度 [rad/s]
# ADDR_ANGLE_MSB   = 24    # double (8B) 本体角度 [rad]

# # ★ ここが新規：ゲイン計算の元パラメータ（読み出しのみ）
# ADDR_GAIN_BODY            = 216  # double (8B) memmap.values.GAIN_BODY
# ADDR_GAIN_BODY_ANGLE      = 240  # double (8B) memmap.values.GAIN_BODY_ANGLE
# ADDR_GAIN_BODY_ANGSPD     = 248  # double (8B) memmap.values.GAIN_BODY_ANGULAR_SPD

# # ===== タイミング =====
# SAMPLE_PERIOD_S = 0.002   # 2 ms (500 Hz)
# PLOT_HZ         = 50      # 20 ms ごと描画
# WINDOW_SEC      = 3.0     # 直近3秒のみ保持・描画

# # ===== 配色 =====
# BG = "gray"            # 背景
# COL_ANGLE = "#90ee90"     # ライトグリーン
# COL_VEL   = "#87ceeb"     # スカイブルー

# # ===== 共有状態 =====
# running    = True
# samples_q  = queue.Queue()
# # buf: (t, angle[rad], angvel[rad/s], flag, p_gain, d_gain, i_gain)
# buf        = collections.deque()
# cwrc_lock  = threading.Lock()

# def reader_thread(cwrc: Cwrc):
#     """2ms周期で毎回 ReadMemMap→ReadExecute→GetMem_*。"""
#     global running
#     next_t = time.perf_counter()
#     t0 = time.perf_counter()

#     while running:
#         now = time.perf_counter()
#         if now < next_t:
#             time.sleep(max(0.0, next_t - now))
#         next_t += SAMPLE_PERIOD_S

#         with cwrc_lock:
#             ok  = cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGVEL_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGLE_MSB, 8) == 1
#             # 新規：ゲイン元パラメータを読む
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_BODY, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_BODY_ANGLE, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_BODY_ANGSPD, 8) == 1
#             if not ok or cwrc._dll.CWRC_ReadExecute() != 1:
#                 continue

#             try:
#                 flag   = cwrc.get_ubyte(ADDR_FLAG)
#                 angle  = cwrc.get_double(ADDR_ANGLE_MSB)    # [rad]
#                 angvel = cwrc.get_double(ADDR_ANGVEL_MSB)   # [rad/s]

#                 g_body = cwrc.get_double(ADDR_GAIN_BODY)
#                 g_ang  = cwrc.get_double(ADDR_GAIN_BODY_ANGLE)
#                 g_w    = cwrc.get_double(ADDR_GAIN_BODY_ANGSPD)

#                 # 派生ゲイン（表示用）
#                 p_gain = g_body * g_ang
#                 d_gain = g_body * g_w
#                 i_gain = g_body
#             except Exception:
#                 continue

#         t = time.perf_counter() - t0
#         try:
#             samples_q.put_nowait((t, angle, angvel, flag, p_gain, d_gain, i_gain))
#         except queue.Full:
#             pass

# def launch_gui(cwrc: Cwrc):
#     """Tkinter GUI：角度/角速度2グラフ + 派生ゲイン（表示のみ）。Enterでフラグ切替、Qで終了。"""
#     global running

#     root = tk.Tk()
#     root.title("Angle & Angular Velocity (last 3 s) + Gains (view only)  |  Enter: toggle motor, Q: quit")
#     root.configure(bg=BG)

#     # ==== 上部: ステータス ====
#     status_var = tk.StringVar(value="Motor: ?  |  rate: -- Hz  |  samples(3s): 0")
#     tk.Label(root, textvariable=status_var, font=("Segoe UI", 10), bg=BG).pack(anchor="w")

#     # ==== 中央: 2段のキャンバス ====
#     CANVAS_W, CANVAS_H = 900, 240
#     frame_plot = tk.Frame(root, bg=BG); frame_plot.pack(fill="both", expand=False)

#     canvas_ang = tk.Canvas(frame_plot, width=CANVAS_W, height=CANVAS_H, bg=BG,
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_ang.pack(fill="both", expand=False, padx=0, pady=(0, 4))

#     canvas_vel = tk.Canvas(frame_plot, width=CANVAS_W, height=CANVAS_H, bg=BG,
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_vel.pack(fill="both", expand=False)

#     # ==== 下部: 派生ゲインの表示（読み取り専用）====
#     frame_gains = tk.Frame(root, bg=BG); frame_gains.pack(fill="x", expand=False, pady=(8, 6))
#     p_var = tk.DoubleVar(value=0.0)
#     d_var = tk.DoubleVar(value=0.0)
#     i_var = tk.DoubleVar(value=0.0)

#     def make_gain_label(parent, text, var):
#         row = tk.Frame(parent, bg=BG); row.pack(fill="x", expand=False, pady=2)
#         tk.Label(row, text=text, width=18, anchor="w", bg=BG).pack(side="left")
#         tk.Label(row, textvariable=var, width=20, anchor="w", bg=BG).pack(side="left")
#         return row

#     make_gain_label(frame_gains, "P gain (view):", p_var)
#     make_gain_label(frame_gains, "D gain (view):", d_var)
#     make_gain_label(frame_gains, "I gain (view):", i_var)

#     # === 軸・座標変換 ===
#     def draw_grid(canvas, y0, y1, ylabel):
#         canvas.delete("grid")
#         canvas.create_rectangle(0, 0, CANVAS_W, CANVAS_H, outline="#bbb", tags="grid")
#         if y0 < 0 < y1:
#             mid_y = map_y(0.0, y0, y1, CANVAS_H)
#             canvas.create_line(0, mid_y, CANVAS_W, mid_y, fill="#cccccc", tags="grid")
#         canvas.delete("ylabel")
#         canvas.create_text(6, 12, anchor="w", text=ylabel, fill="#444", font=("Segoe UI", 9), tags="ylabel")

#     def map_x(t, tmin, tmax, W):
#         if tmax <= tmin:
#             return 0
#         return int((t - tmin) / (tmax - tmin) * W)

#     def map_y(y, ymin, ymax, H):
#         rng = (ymax - ymin) or 1e-9
#         return int((1.0 - (y - ymin) / rng) * H)

#     # ==== キー操作（Enter: フラグトグル、Q: 終了） ====
#     def on_key(event):
#         key = event.keysym.lower()
#         if key in ("return", "kp_enter"):
#             try:
#                 with cwrc_lock:
#                     cur = cwrc.get_ubyte(ADDR_FLAG)
#                     new = 0 if cur else 1
#                     cwrc.set_ubyte(ADDR_FLAG, new)
#                     cwrc.write_execute()
#                 status_var.set(f"Motor: {'ON' if new else 'OFF'}  |  rate: updating...  |  samples(3s): ...")
#             except Exception as e:
#                 status_var.set(f"Toggle failed: {e}")
#         elif key == "q":
#             stop_and_close()
#     root.bind("<Key>", on_key)

#     def stop_and_close():
#         nonlocal root
#         global running
#         running = False
#         try:
#             root.after_cancel(ticker_id)
#         except Exception:
#             pass
#         root.quit(); root.destroy()
#     root.protocol("WM_DELETE_WINDOW", stop_and_close)

#     last_draw   = time.perf_counter()
#     last_count  = 0
#     last_rate_t = time.perf_counter()

#     def autoscale(vals, fallback_halfspan, symmetric=True, pad=0.1):
#         if not vals:
#             L = fallback_halfspan
#             return (-L, L)
#         vmin = min(vals); vmax = max(vals)
#         span = vmax - vmin
#         if span < 1e-6:
#             L = max(fallback_halfspan, abs(vmax) * 1.2 + 1e-3)
#             return (-L, L) if symmetric else (vmax - L, vmax + L)
#         if symmetric:
#             M = max(abs(vmin), abs(vmax))
#             ymin, ymax = -M, +M
#         else:
#             ymin, ymax = vmin, vmax
#         padv = (ymax - ymin) * pad
#         return (ymin - padv, ymax + padv)

#     def tick():
#         nonlocal last_draw, last_count, last_rate_t, ticker_id

#         # 受信 → バッファへ（3秒窓トリム）
#         newest_t = None
#         while True:
#             try:
#                 item = samples_q.get_nowait()  # (t, angle, angvel, flag, p, d, i)
#             except queue.Empty:
#                 break
#             else:
#                 buf.append(item); newest_t = item[0]

#         if newest_t is None and buf:
#             newest_t = buf[-1][0]
#         if newest_t is not None:
#             tmin_keep = newest_t - WINDOW_SEC
#             while buf and buf[0][0] < tmin_keep:
#                 buf.popleft()

#         # ステータス（0.5s毎）
#         now = time.perf_counter()
#         if now - last_rate_t >= 0.5:
#             n = len(buf)
#             dn = n - last_count
#             rate = dn / (now - last_rate_t) if (now - last_rate_t) > 0 else 0.0
#             cur_flag = buf[-1][3] if buf else 0
#             status_var.set(f"Motor: {'ON' if cur_flag else 'OFF'}  |  rate: {rate:.0f} Hz  |  samples(3s): {n}")
#             last_count = n; last_rate_t = now

#         # 最新の派生ゲインをラベル表示（スライダ等のUIは無し）
#         if buf:
#             _, _, _, _, p_gain, d_gain, i_gain = buf[-1]
#             p_var.set(p_gain); d_var.set(d_gain); i_var.set(i_gain)

#         # 描画（20ms毎）
#         if now - last_draw >= (1.0 / PLOT_HZ):
#             last_draw = now
#             canvas_ang.delete("wave"); canvas_vel.delete("wave")
#             if len(buf) >= 2:
#                 tmin = buf[0][0]; tmax = buf[-1][0]
#                 if tmax <= tmin: tmax = tmin + 1e-6

#                 data = list(buf)
#                 ang_vals    = [a for (_, a, _, _, _, _, _) in data]
#                 angvel_vals = [w for (_, _, w, _, _, _, _) in data]

#                 ymin_a, ymax_a = autoscale(ang_vals,    fallback_halfspan=pi,  symmetric=True, pad=0.1)
#                 ymin_w, ymax_w = autoscale(angvel_vals, fallback_halfspan=1.0, symmetric=True, pad=0.1)

#                 draw_grid(canvas_ang, ymin_a, ymax_a, "Angle [rad] (last 3 s)")
#                 draw_grid(canvas_vel, ymin_w, ymax_w, "Angular velocity [rad/s] (last 3 s)")

#                 MAX_POINTS = 1200
#                 step = max(1, len(data) // MAX_POINTS)

#                 # 角度（ライトグリーン）
#                 coords = []
#                 for (tt, a, _w, *_rest) in data[::step]:
#                     x  = map_x(tt, tmin, tmax, CANVAS_W)
#                     yy = map_y(a, ymin_a, ymax_a, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_ang.create_line(*coords, width=2, fill=COL_ANGLE, tags="wave")

#                 # 角速度（スカイブルー）
#                 coords = []
#                 for (tt, _a, w, *_rest) in data[::step]:
#                     x  = map_x(tt, tmin, tmax, CANVAS_W)
#                     yy = map_y(w, ymin_w, ymax_w, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_vel.create_line(*coords, width=2, fill=COL_VEL, tags="wave")

#         ticker_id = root.after(int(1000 / PLOT_HZ), tick)

#     # 起動
#     ticker_id = root.after(int(1000 / PLOT_HZ), tick)
#     root.mainloop()

# def main():
#     global running
#     cwrc = Cwrc()
#     try:
#         cwrc.connect(PID)
#         print("Connected. （ウィンドウをクリックしてフォーカス → EnterでON/OFF, Qで終了）")

#         th = threading.Thread(target=reader_thread, args=(cwrc,), daemon=True)
#         th.start()
#         launch_gui(cwrc)

#     except KeyboardInterrupt:
#         pass
#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         running = False
#         cwrc.disconnect()
#         print("Disconnected.")

# if __name__ == "__main__":
#     main()


# # BB2Viewer/__main__.py
# from .cwrc import Cwrc, CwrcError
# import threading, time, collections, queue, tkinter as tk
# from math import pi

# PID = 0x2080

# # ===== メモリマップ =====
# ADDR_FLAG        = 3     # uchar
# ADDR_ANGVEL_MSB  = 16    # double (8B) 角速度 [rad/s]
# ADDR_ANGLE_MSB   = 24    # double (8B) 角度   [rad]
# ADDR_GAIN_BODY   = 216   # double (8B) GAIN_BODY
# ADDR_GAIN_B_ANG  = 240   # double (8B) GAIN_BODY_ANGLE
# ADDR_GAIN_B_W    = 248   # double (8B) GAIN_BODY_ANGULAR_SPD

# # ===== タイミング =====
# SAMPLE_PERIOD_S = 0.002
# PLOT_HZ         = 50
# WINDOW_SEC      = 3.0

# # ===== 配色 =====
# BG         = "gray"
# COL_ANGLE  = "#90ee90"  # ライトグリーン
# COL_VEL    = "#87ceeb"  # スカイブルー

# # ===== 共有状態 =====
# running    = True
# samples_q  = queue.Queue()
# # buf: (t, angle, angvel, flag, g_body, g_ang, g_w, p_gain, d_gain, i_gain)
# buf        = collections.deque()
# cwrc_lock  = threading.Lock()

# def reader_thread(cwrc: Cwrc):
#     global running
#     next_t = time.perf_counter()
#     t0 = time.perf_counter()
#     while running:
#         now = time.perf_counter()
#         if now < next_t:
#             time.sleep(max(0.0, next_t - now))
#         next_t += SAMPLE_PERIOD_S

#         with cwrc_lock:
#             ok  = cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGVEL_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGLE_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_BODY, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_B_ANG, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_B_W, 8) == 1
#             if not ok or cwrc._dll.CWRC_ReadExecute() != 1:
#                 continue
#             try:
#                 flag   = cwrc.get_ubyte(ADDR_FLAG)
#                 angle  = cwrc.get_double(ADDR_ANGLE_MSB)
#                 angvel = cwrc.get_double(ADDR_ANGVEL_MSB)
#                 g_body = cwrc.get_double(ADDR_GAIN_BODY)
#                 g_ang  = cwrc.get_double(ADDR_GAIN_B_ANG)
#                 g_w    = cwrc.get_double(ADDR_GAIN_B_W)
#             except Exception:
#                 continue

#         # 派生ゲイン（表示用）
#         p_gain = g_body * g_ang
#         d_gain = g_body * g_w
#         i_gain = g_body
#         t = time.perf_counter() - t0
#         try:
#             samples_q.put_nowait((t, angle, angvel, flag, g_body, g_ang, g_w, p_gain, d_gain, i_gain))
#         except queue.Full:
#             pass

# def launch_gui(cwrc: Cwrc):
#     global running

#     root = tk.Tk()
#     root.title("Angle/Angular Velocity (last 3s) + GAIN_BODY family (editable)  |  Enter: toggle motor, Q: quit")
#     root.configure(bg=BG)

#     # ===== ステータス =====
#     status_var = tk.StringVar(value="Motor: ?  |  rate: -- Hz  |  samples(3s): 0")
#     tk.Label(root, textvariable=status_var, font=("Segoe UI", 10), bg=BG).pack(anchor="w")

#     # ===== プロット（2段）=====
#     CANVAS_W, CANVAS_H = 900, 240
#     plot_frame = tk.Frame(root, bg=BG); plot_frame.pack(fill="both", expand=False)
#     canvas_ang = tk.Canvas(plot_frame, width=CANVAS_W, height=CANVAS_H, bg=BG,
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_ang.pack(fill="both", expand=False, padx=0, pady=(0, 4))
#     canvas_vel = tk.Canvas(plot_frame, width=CANVAS_W, height=CANVAS_H, bg=BG,
#                            highlightthickness=1, highlightbackground="#aaa")
#     canvas_vel.pack(fill="both", expand=False)

#     # ===== GAIN_BODY 系（操作可） + 派生ゲイン（表示のみ）=====
#     gains_frame = tk.Frame(root, bg=BG); gains_frame.pack(fill="x", expand=False, pady=(8, 6))

#     # 実機値表示（読み取り表示用）
#     g_body_var = tk.DoubleVar(value=0.0)
#     g_ang_var  = tk.DoubleVar(value=0.0)
#     g_w_var    = tk.DoubleVar(value=0.0)
#     p_var      = tk.DoubleVar(value=0.0)
#     d_var      = tk.DoubleVar(value=0.0)
#     i_var      = tk.DoubleVar(value=0.0)

#     # スライダレンジ（文字列Var）— 初期 ±50000
#     ranges = {
#         "g_body": {"min": tk.StringVar(value="-50000"), "max": tk.StringVar(value="50000")},
#         "g_ang":  {"min": tk.StringVar(value="-50000"), "max": tk.StringVar(value="50000")},
#         "g_w":    {"min": tk.StringVar(value="-50000"), "max": tk.StringVar(value="50000")},
#     }
#     sliders = {}  # name -> Scale

#     def write_double(addr: int, value: float):
#         with cwrc_lock:
#             cwrc.set_double(addr, float(value))
#             cwrc.write_execute()

#     def on_slider(name: str, s: str):
#         """スライダ＝入力専用。動かした瞬間に実機へ書き込み。"""
#         v = float(s)
#         if name == "g_body": g_body_var.set(v); write_double(ADDR_GAIN_BODY, v)
#         elif name == "g_ang": g_ang_var.set(v); write_double(ADDR_GAIN_B_ANG, v)
#         elif name == "g_w":   g_w_var.set(v);   write_double(ADDR_GAIN_B_W, v)

#     def apply_range(name: str):
#         """min/max Entry → スライダレンジ更新。値が外なら丸める（丸めたら書込）"""
#         try:
#             mn = float(ranges[name]["min"].get())
#             mx = float(ranges[name]["max"].get())
#         except ValueError:
#             return
#         if mn > mx:
#             mn, mx = mx, mn
#             ranges[name]["min"].set(str(mn))
#             ranges[name]["max"].set(str(mx))
#         scl = sliders[name]
#         cur = scl.get()
#         scl.configure(from_=mn, to=mx)
#         clamped = min(max(cur, mn), mx)
#         if clamped != cur:
#             scl.set(clamped)
#             # レンジ外にあった場合のみ丸め値を即書き込み
#             if name == "g_body": g_body_var.set(clamped); write_double(ADDR_GAIN_BODY, clamped)
#             elif name == "g_ang": g_ang_var.set(clamped); write_double(ADDR_GAIN_B_ANG, clamped)
#             elif name == "g_w":   g_w_var.set(clamped);   write_double(ADDR_GAIN_B_W, clamped)

#     def make_editable_row(parent, label_text: str, name: str, value_var: tk.DoubleVar, addr: int):
#         row = tk.Frame(parent, bg=BG); row.pack(fill="x", expand=False, pady=4)
#         # 左：ラベル
#         tk.Label(row, text=label_text, width=20, anchor="w", bg=BG).pack(side="left", padx=(0, 6))
#         # 中央：スライダ（入力専用）
#         scl = tk.Scale(row, from_=-50000.0, to=50000.0, resolution=0.001,
#                        orient="horizontal", length=520, bg=BG, highlightthickness=0,
#                        troughcolor="#c0c0c0",
#                        command=lambda s: on_slider(name, s))
#         scl.pack(side="left", fill="x", expand=True)
#         sliders[name] = scl
#         # 右：現在の実機値（読み取り表示）
#         tk.Label(row, textvariable=value_var, width=18, anchor="e", bg=BG).pack(side="left", padx=(6, 10))
#         # さらに右：min/max + Apply
#         sub = tk.Frame(row, bg=BG); sub.pack(side="right")
#         tk.Label(sub, text="min", bg=BG).grid(row=0, column=0, padx=(0, 2))
#         ent_min = tk.Entry(sub, width=9, textvariable=ranges[name]["min"]); ent_min.grid(row=0, column=1, padx=(0, 6))
#         tk.Label(sub, text="max", bg=BG).grid(row=0, column=2, padx=(0, 2))
#         ent_max = tk.Entry(sub, width=9, textvariable=ranges[name]["max"]); ent_max.grid(row=0, column=3, padx=(0, 6))
#         def on_apply(_evt=None): apply_range(name)
#         tk.Button(sub, text="Apply", command=on_apply).grid(row=0, column=4)
#         ent_min.bind("<Return>", on_apply); ent_max.bind("<Return>", on_apply)
#         return scl

#     # 操作可能な 3 パラメータ（GAIN_BODY 系）
#     make_editable_row(gains_frame, "GAIN_BODY",              "g_body", g_body_var, ADDR_GAIN_BODY)
#     make_editable_row(gains_frame, "GAIN_BODY_ANGLE",        "g_ang",  g_ang_var,  ADDR_GAIN_B_ANG)
#     make_editable_row(gains_frame, "GAIN_BODY_ANGULAR_SPD",  "g_w",    g_w_var,    ADDR_GAIN_B_W)

#     # 派生ゲイン表示（読み取り専用）
#     view_frame = tk.Frame(root, bg=BG); view_frame.pack(fill="x", expand=False, pady=(4, 8))
#     def make_view_row(parent, label, var):
#         row = tk.Frame(parent, bg=BG); row.pack(fill="x", expand=False, pady=2)
#         tk.Label(row, text=label, width=20, anchor="w", bg=BG).pack(side="left")
#         tk.Label(row, textvariable=var, width=20, anchor="w", bg=BG).pack(side="left")
#     make_view_row(view_frame, "P gain = BODY × ANGLE",       p_var)
#     make_view_row(view_frame, "D gain = BODY × ANG_SPD",     d_var)
#     make_view_row(view_frame, "I gain = BODY",               i_var)

#     # ==== 軸・座標変換 ====
#     def draw_grid(canvas, y0, y1, ylabel):
#         canvas.delete("grid")
#         canvas.create_rectangle(0, 0, CANVAS_W, CANVAS_H, outline="#bbb", tags="grid")
#         if y0 < 0 < y1:
#             mid_y = map_y(0.0, y0, y1, CANVAS_H)
#             canvas.create_line(0, mid_y, CANVAS_W, mid_y, fill="#cccccc", tags="grid")
#         canvas.delete("ylabel")
#         canvas.create_text(6, 12, anchor="w", text=ylabel, fill="#444", font=("Segoe UI", 9), tags="ylabel")

#     def map_x(t, tmin, tmax, W):
#         if tmax <= tmin: return 0
#         return int((t - tmin) / (tmax - tmin) * W)

#     def map_y(y, ymin, ymax, H):
#         rng = (ymax - ymin) or 1e-9
#         return int((1.0 - (y - ymin) / rng) * H)

#     # ==== キー操作 ====
#     def on_key(event):
#         key = event.keysym.lower()
#         if key in ("return", "kp_enter"):
#             try:
#                 with cwrc_lock:
#                     cur = cwrc.get_ubyte(ADDR_FLAG)
#                     new = 0 if cur else 1
#                     cwrc.set_ubyte(ADDR_FLAG, new)
#                     cwrc.write_execute()

#                     # ★ OFF→ON になったときだけ初期化
#                     if new == 1 and cur == 0:
#                         cwrc.set_short(4, 0)   # 4番地を0で埋める
#                         cwrc.set_short(6, 0)   # 6番地を0で埋める
#                         cwrc.write_execute()

#                 status_var.set(f"Motor: {'ON' if new else 'OFF'}  |  rate: updating...  |  samples(3s): ...")
#             except Exception as e:
#                 status_var.set(f"Toggle failed: {e}")
#         elif key == "q":
#             stop_and_close()
#     root.bind("<Key>", on_key)

#     def stop_and_close():
#         nonlocal root
#         global running
#         running = False
#         try: root.after_cancel(ticker_id)
#         except Exception: pass
#         root.quit(); root.destroy()
#     root.protocol("WM_DELETE_WINDOW", stop_and_close)

#     # ===== メイン更新ループ =====
#     last_draw   = time.perf_counter()
#     last_count  = 0
#     last_rate_t = time.perf_counter()

#     def autoscale(vals, fallback_halfspan, symmetric=True, pad=0.1):
#         if not vals:
#             L = fallback_halfspan; return (-L, L)
#         vmin, vmax = min(vals), max(vals)
#         span = vmax - vmin
#         if span < 1e-6:
#             L = max(fallback_halfspan, abs(vmax) * 1.2 + 1e-3)
#             return (-L, L) if symmetric else (vmax - L, vmax + L)
#         if symmetric:
#             M = max(abs(vmin), abs(vmax)); ymin, ymax = -M, +M
#         else:
#             ymin, ymax = vmin, vmax
#         padv = (ymax - ymin) * pad
#         return (ymin - padv, ymax + padv)

#     def tick():
#         nonlocal last_draw, last_count, last_rate_t, ticker_id

#         # 受信→buf、3秒窓トリム
#         newest_t = None
#         while True:
#             try:
#                 item = samples_q.get_nowait()
#             except queue.Empty:
#                 break
#             else:
#                 buf.append(item); newest_t = item[0]
#         if newest_t is None and buf:
#             newest_t = buf[-1][0]
#         if newest_t is not None:
#             tmin_keep = newest_t - WINDOW_SEC
#             while buf and buf[0][0] < tmin_keep:
#                 buf.popleft()

#         # ステータス（0.5s）
#         now = time.perf_counter()
#         if now - last_rate_t >= 0.5:
#             n = len(buf); dn = n - last_count
#             rate = dn / (now - last_rate_t) if (now - last_rate_t) > 0 else 0.0
#             cur_flag = buf[-1][3] if buf else 0
#             status_var.set(f"Motor: {'ON' if cur_flag else 'OFF'}  |  rate: {rate:.0f} Hz  |  samples(3s): {n}")
#             last_count = n; last_rate_t = now

#         # 最新の実機値→ラベル（スライダは一切動かさない）
#         if buf:
#             _, _, _, _, g_body, g_ang, g_w, p_gain, d_gain, i_gain = buf[-1]
#             g_body_var.set(g_body); g_ang_var.set(g_ang); g_w_var.set(g_w)
#             p_var.set(p_gain); d_var.set(d_gain); i_var.set(i_gain)

#         # 描画（20ms）
#         if now - last_draw >= (1.0 / PLOT_HZ):
#             last_draw = now
#             canvas_ang.delete("wave"); canvas_vel.delete("wave")
#             if len(buf) >= 2:
#                 tmin = buf[0][0]; tmax = buf[-1][0]
#                 if tmax <= tmin: tmax = tmin + 1e-6
#                 data = list(buf)
#                 ang_vals    = [a for (_, a, _, *_) in data]
#                 angvel_vals = [w for (_, _, w, *_) in data]
#                 ymin_a, ymax_a = autoscale(ang_vals,    fallback_halfspan=pi,  symmetric=True, pad=0.1)
#                 ymin_w, ymax_w = autoscale(angvel_vals, fallback_halfspan=1.0, symmetric=True, pad=0.1)
#                 draw_grid(canvas_ang, ymin_a, ymax_a, "Angle [rad] (last 3 s)")
#                 draw_grid(canvas_vel, ymin_w, ymax_w, "Angular velocity [rad/s] (last 3 s)")
#                 MAX_POINTS = 1200
#                 step = max(1, len(data) // MAX_POINTS)
#                 coords = []
#                 for (tt, a, *_rest) in data[::step]:
#                     x = map_x(tt, tmin, tmax, CANVAS_W); yy = map_y(a, ymin_a, ymax_a, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_ang.create_line(*coords, width=2, fill=COL_ANGLE, tags="wave")
#                 coords = []
#                 for (tt, _a, w, *_rest) in data[::step]:
#                     x = map_x(tt, tmin, tmax, CANVAS_W); yy = map_y(w, ymin_w, ymax_w, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_vel.create_line(*coords, width=2, fill=COL_VEL, tags="wave")

#         ticker_id = root.after(int(1000 / PLOT_HZ), tick)

#     ticker_id = root.after(int(1000 / PLOT_HZ), tick)
#     root.mainloop()

# def main():
#     global running
#     cwrc = Cwrc()
#     try:
#         cwrc.connect(PID)
#         print("Connected. （ウィンドウをクリックしてフォーカス → Enter=ON/OFF, Q=終了）")
#         threading.Thread(target=reader_thread, args=(cwrc,), daemon=True).start()
#         launch_gui(cwrc)
#     except KeyboardInterrupt:
#         pass
#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         running = False
#         cwrc.disconnect()
#         print("Disconnected.")

# if __name__ == "__main__":
#     main()


# # BB2Viewer/__main__.py
# from .cwrc import Cwrc, CwrcError
# import threading, time, collections, queue, tkinter as tk
# from math import pi

# PID = 0x2080

# # ===== メモリマップ =====
# ADDR_FLAG        = 3     # uchar
# ADDR_ANGVEL_MSB  = 16    # double (8B) 角速度 [rad/s]
# ADDR_ANGLE_MSB   = 24    # double (8B) 角度   [rad]
# ADDR_GAIN_BODY   = 216   # double (8B) GAIN_BODY
# ADDR_GAIN_B_ANG  = 240   # double (8B) GAIN_BODY_ANGLE
# ADDR_GAIN_B_W    = 248   # double (8B) GAIN_BODY_ANGULAR_SPD
# ADDR_VSC3_MAXSPD = 312   # ★ 追加：VSC3_MOVE_MAX_SPEED (double, 8B)

# # ===== タイミング =====
# SAMPLE_PERIOD_S = 0.002
# PLOT_HZ         = 50
# WINDOW_SEC      = 3.0

# # ===== レイアウト寸法（★追加）=====
# CANVAS_W = 560       # 左ペインの各グラフ幅
# CANVAS_H = 200       # 左ペインの各グラフ高さ（2段で合計 440px）
# RIGHT_W  = 560       # 右ペインの幅（スライダ/表示/PID）
# PAD_OUT  = 12        # 外側余白
# PAD_IN   = 6         # 内側余白

# # ウィンドウ全体サイズ（★追加：固定サイズにするための基準）
# WINDOW_W = CANVAS_W + RIGHT_W + PAD_OUT*3   # 左右と内側スペース分
# WINDOW_H = CANVAS_H*2 + PAD_OUT*3 + 20      # 上下と内側スペース + ステータス高さ見込み

# # ===== 配色 =====
# BG         = "gray"
# COL_ANGLE  = "#90ee90"  # ライトグリーン
# COL_VEL    = "#87ceeb"  # スカイブルー

# # ===== 共有状態 =====
# running    = True
# paused     = False   # ★ 追加：ポーズ中かどうか
# samples_q  = queue.Queue()
# # buf: (t, angle, angvel, flag, g_body, g_ang, g_w, p_gain, d_gain, i_gain)
# buf        = collections.deque()
# cwrc_lock  = threading.Lock()

# def reader_thread(cwrc: Cwrc):
#     global running, paused
#     next_t = time.perf_counter()
#     t0 = time.perf_counter()
#     while running:
#         # ★ 追加：ポーズ中は軽く待ってスキップ（取得もputもしない）
#         if paused:
#             time.sleep(0.02)
#             # 次の周期基準も更新しておくと復帰時のズレが小さい
#             next_t = time.perf_counter() + SAMPLE_PERIOD_S
#             continue
        
#         now = time.perf_counter()
#         if now < next_t:
#             time.sleep(max(0.0, next_t - now))
#         next_t += SAMPLE_PERIOD_S

#         with cwrc_lock:
#             ok  = cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGVEL_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGLE_MSB, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_BODY, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_B_ANG, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_B_W, 8) == 1
#             ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_VSC3_MAXSPD, 8) == 1   # ★ 追加
#             if not ok or cwrc._dll.CWRC_ReadExecute() != 1:
#                 continue
#             try:
#                 flag   = cwrc.get_ubyte(ADDR_FLAG)
#                 angle  = cwrc.get_double(ADDR_ANGLE_MSB)
#                 angvel = cwrc.get_double(ADDR_ANGVEL_MSB)
#                 g_body = cwrc.get_double(ADDR_GAIN_BODY)
#                 g_ang  = cwrc.get_double(ADDR_GAIN_B_ANG)
#                 g_w    = cwrc.get_double(ADDR_GAIN_B_W)
#                 vsc3   = cwrc.get_double(ADDR_VSC3_MAXSPD)             # ★ 追加
#             except Exception:
#                 continue

#         # 派生ゲイン
#         p_gain = g_body * g_ang
#         d_gain = g_body * g_w
#         i_gain = g_body

#         # ★ 修正：正しい時刻を送る（t0ではなく経過時間 t）
#         t = time.perf_counter() - t0

#         # ★ 修正：キュー満杯で落ちないようにする
#         try:
#             samples_q.put_nowait((t, angle, angvel, flag, g_body, g_ang, g_w, p_gain, d_gain, i_gain, vsc3))
#         except queue.Full:
#             pass

# def launch_gui(cwrc: Cwrc):
#     global running

#     root = tk.Tk()
#     root.title("Angle/Angular Velocity (last 3s) + GAIN_BODY family (editable)  |  Enter: toggle motor, Q: quit")
#     root.configure(bg=BG)

#     # ★ 追加：固定サイズ（普遍）にする
#     root.geometry(f"{WINDOW_W}x{WINDOW_H}")  # 初期サイズだけ
#     root.resizable(True, True)               # リサイズ可

#     # ===== ステータス =====
#     status_var = tk.StringVar(value="Motor: ?  |  rate: -- Hz  |  samples(3s): 0")
#     tk.Label(root, textvariable=status_var, font=("Segoe UI", 10), bg=BG).pack(anchor="w")

#     # ★ 追加：2カラムのメインコンテナ（左=グラフ、右=操作）
#     main = tk.Frame(root, bg=BG)
#     main.pack(fill="both", expand=False, padx=PAD_OUT, pady=(0, PAD_OUT))

#     # 2カラムレイアウトのリサイズ設定：左（グラフ）を伸ばし、右（操作）は固定気味
#     main.grid_columnconfigure(0, weight=1)  # 左カラム：可変
#     main.grid_columnconfigure(1, weight=0)  # 右カラム：固定
#     main.grid_rowconfigure(0, weight=1)     # 行方向も左ペインを伸ばす

#     # ===== プロット（左カラム：2段）=====
#     plot_frame = tk.Frame(main, bg=BG, width=CANVAS_W)
#     plot_frame.grid(row=0, column=0, rowspan=3, sticky="nsew", padx=(0, PAD_OUT))

#     canvas_ang = tk.Canvas(
#         plot_frame,
#         width=CANVAS_W,
#         height=CANVAS_H,
#         bg=BG,                           # ★ 背景を常にグレーに
#         highlightthickness=1,
#         highlightbackground="#aaa"
#     )
#     canvas_ang.pack(fill="both", expand=True, padx=0, pady=(0, PAD_IN))

#     canvas_vel = tk.Canvas(
#         plot_frame,
#         width=CANVAS_W,
#         height=CANVAS_H,
#         bg=BG,                           # ★ 背景を常にグレーに
#         highlightthickness=1,
#         highlightbackground="#aaa"
#     )
#     canvas_vel.pack(fill="both", expand=True)
        
#     # ===== 右カラム =====
#     right_col = tk.Frame(main, bg=BG, width=RIGHT_W)
#     right_col.grid(row=0, column=1, sticky="nw")

#     # --- スライダ群（操作可） ---
#     gains_frame = tk.Frame(right_col, bg=BG, width=RIGHT_W)
#     gains_frame.pack(fill="x", expand=False, pady=(0, PAD_IN))

#     # --- 派生ゲイン（表示のみ） ---
#     view_frame = tk.Frame(right_col, bg=BG, width=RIGHT_W)
#     view_frame.pack(fill="x", expand=False, pady=(0, PAD_IN))

#     # --- PID 直接入力 ---
#     pid_frame = tk.Frame(right_col, bg=BG, width=RIGHT_W)
#     pid_frame.pack(fill="x", expand=False)

#     # 実機値表示（読み取り表示用）
#     g_body_var = tk.DoubleVar(value=0.0)
#     g_ang_var  = tk.DoubleVar(value=0.0)
#     g_w_var    = tk.DoubleVar(value=0.0)
#     vsc3_var   = tk.DoubleVar(value=0.0)          # ★ 追加
#     p_var      = tk.DoubleVar(value=0.0)
#     d_var      = tk.DoubleVar(value=0.0)
#     i_var      = tk.DoubleVar(value=0.0)

#     # スライダレンジ（文字列Var）— 初期 ±50000
#     ranges = {
#         "g_body": {"min": tk.StringVar(value="0"), "max": tk.StringVar(value="2")},
#         "g_ang":  {"min": tk.StringVar(value="-40000"), "max": tk.StringVar(value="30000")},
#         "g_w":    {"min": tk.StringVar(value="-6000"), "max": tk.StringVar(value="-4000")},
#         "vsc3":   {"min": tk.StringVar(value="0"), "max": tk.StringVar(value="20")},
#     }
#     # ★ 追加：直接入力用のエントリ（文字列Var）
#     value_entries = {
#         "g_body": tk.StringVar(value="0"),
#         "g_ang":  tk.StringVar(value="0"),
#         "g_w":    tk.StringVar(value="0"),
#         "vsc3":   tk.StringVar(value="0"),  # ← 以前の KeyError 対策も兼ねて追加
#     }
#     sliders = {}  # name -> Scale

#     def write_double(addr: int, value: float):
#         with cwrc_lock:
#             cwrc.set_double(addr, float(value))
#             cwrc.write_execute()

#     # ★ 追加：PID 直接入力欄
#     tk.Label(pid_frame, text="(Direct) PID gains → BODY/ANGLE/ANG_SPD", bg=BG).pack(anchor="w")

#     pid_entries = {
#         "p": tk.StringVar(value="0"),
#         "i": tk.StringVar(value="0"),
#         "d": tk.StringVar(value="0"),
#     }

#     def apply_pid_values():
#         """P,I,D を直接入力 → GAIN_BODY/ANGLE/ANG_SPD に変換して即反映"""
#         # 取得
#         try:
#             P = float(pid_entries["p"].get())
#             I = float(pid_entries["i"].get())
#             D = float(pid_entries["d"].get())
#         except ValueError:
#             status_var.set("PID入力が数値ではありません。")
#             return

#         # I=0 は不可（割り算のため）
#         if abs(I) < 1e-12:
#             status_var.set("I(=GAIN_BODY) が 0 だと P/I, D/I を計算できません。I を 0 以外にしてください。")
#             return

#         # 逆写像
#         new_body = I
#         new_ang  = P / I
#         new_w    = D / I

#         # レンジでクランプ
#         def clamp(name, v):
#             mn = float(ranges[name]["min"].get())
#             mx = float(ranges[name]["max"].get())
#             if mn > mx:
#                 mn, mx = mx, mn
#                 ranges[name]["min"].set(str(mn))
#                 ranges[name]["max"].set(str(mx))
#             return min(max(v, mn), mx)

#         body_c = clamp("g_body", new_body)
#         ang_c  = clamp("g_ang",  new_ang)
#         w_c    = clamp("g_w",    new_w)

#         # スライダを“ユーザー操作の一部”として同期
#         sliders["g_body"].set(body_c)
#         sliders["g_ang"].set(ang_c)
#         sliders["g_w"].set(w_c)

#         # 実機へ反映
#         g_body_var.set(body_c); write_double(ADDR_GAIN_BODY, body_c)
#         g_ang_var.set(ang_c);   write_double(ADDR_GAIN_B_ANG, ang_c)
#         g_w_var.set(w_c);       write_double(ADDR_GAIN_B_W,   w_c)

#         status_var.set(f"PID→GAINS 適用: BODY={body_c:.6g}, ANGLE={ang_c:.6g}, ANG_SPD={w_c:.6g}")

#     def sync_pid_from_current():
#         """最新の実機状態（bufの末尾）から P/I/D をPID入力欄にコピーする"""
#         if not buf:
#             status_var.set("同期できるデータがありません。")
#             return
#         # buf 要素: (t, angle, angvel, flag, g_body, g_ang, g_w, p_gain, d_gain, i_gain, vsc3)
#         try:
#             _t, _a, _w, _flag, _gb, _ga, _gw, p_gain, d_gain, i_gain, _v = buf[-1]
#         except Exception:
#             status_var.set("同期に失敗しました。")
#             return

#         pid_entries["p"].set(str(p_gain))
#         pid_entries["i"].set(str(i_gain))
#         pid_entries["d"].set(str(d_gain))
#         status_var.set("現状のPIDを入力欄にコピーしました。")

#     # ★ PID 入力 UI（1行目：P I D + Apply）
#     row = tk.Frame(pid_frame, bg=BG); row.pack(fill="x", expand=False, pady=2)
#     tk.Label(row, text="P", width=2, anchor="w", bg=BG).pack(side="left")
#     tk.Entry(row, width=12, textvariable=pid_entries["p"]).pack(side="left", padx=(2, 8))
#     tk.Label(row, text="I", width=2, anchor="w", bg=BG).pack(side="left")
#     tk.Entry(row, width=12, textvariable=pid_entries["i"]).pack(side="left", padx=(2, 8))
#     tk.Label(row, text="D", width=2, anchor="w", bg=BG).pack(side="left")
#     tk.Entry(row, width=12, textvariable=pid_entries["d"]).pack(side="left", padx=(2, 8))

#     btn_apply_pid = tk.Button(row, text="Apply PID → Gains", command=apply_pid_values)
#     btn_apply_pid.pack(side="left", padx=(6, 0))

#     # Enter キーで即適用（どのエントリにフォーカスでも動く）
#     for key in ("p","i","d"):
#         def _bind_factory(k):
#             return lambda _e: apply_pid_values()
#         row.children[list(row.children.keys())[2*list(pid_entries.keys()).index(key)+1]].bind("<Return>", _bind_factory(key))

#     def on_slider(name: str, s: str):
#         """スライダ＝入力専用。動かした瞬間に実機へ書き込み。"""
#         v = float(s)
#         if name == "g_body": g_body_var.set(v); write_double(ADDR_GAIN_BODY, v)
#         elif name == "g_ang": g_ang_var.set(v); write_double(ADDR_GAIN_B_ANG, v)
#         elif name == "g_w":   g_w_var.set(v);   write_double(ADDR_GAIN_B_W, v)
#         elif name == "vsc3":  vsc3_var.set(v);  write_double(ADDR_VSC3_MAXSPD, v)

#     def apply_range(name: str):
#         """min/max Entry → スライダレンジ更新。値が外なら丸める（丸めたら書込）"""
#         try:
#             mn = float(ranges[name]["min"].get())
#             mx = float(ranges[name]["max"].get())
#         except ValueError:
#             return
#         if mn > mx:
#             mn, mx = mx, mn
#             ranges[name]["min"].set(str(mn))
#             ranges[name]["max"].set(str(mx))
#         scl = sliders[name]
#         cur = scl.get()
#         scl.configure(from_=mn, to=mx)
#         clamped = min(max(cur, mn), mx)
#         if clamped != cur:
#             scl.set(clamped)
#             # レンジ外にあった場合のみ丸め値を即書き込み
#             if name == "g_body": g_body_var.set(clamped); write_double(ADDR_GAIN_BODY, clamped)
#             elif name == "g_ang": g_ang_var.set(clamped); write_double(ADDR_GAIN_B_ANG, clamped)
#             elif name == "g_w":   g_w_var.set(clamped);   write_double(ADDR_GAIN_B_W, clamped)
#             elif name == "vsc3":  vsc3_var.set(clamped);  write_double(ADDR_VSC3_MAXSPD, clamped)

#     def apply_value(name: str):
#         """Entryの数値を読み取り、レンジでクランプして即書き込み。スライダ位置も“ユーザー操作の一部”として反映。"""
#         try:
#             v = float(value_entries[name].get())
#         except ValueError:
#             return  # 数値でなければ無視（必要なら色変化などで通知可）

#         scl = sliders[name]
#         mn = float(ranges[name]["min"].get())
#         mx = float(ranges[name]["max"].get())
#         if mn > mx:
#             mn, mx = mx, mn
#             ranges[name]["min"].set(str(mn))
#             ranges[name]["max"].set(str(mx))

#         clamped = min(max(v, mn), mx)

#         # スライダは“入力UI”として動かす（自動追従ではなく、この操作の一部）
#         scl.set(clamped)

#         if name == "g_body":
#             g_body_var.set(clamped); write_double(ADDR_GAIN_BODY, clamped)
#         elif name == "g_ang":
#             g_ang_var.set(clamped);  write_double(ADDR_GAIN_B_ANG, clamped)
#         elif name == "g_w":
#             g_w_var.set(clamped);    write_double(ADDR_GAIN_B_W, clamped)

#     def make_editable_row(parent, label_text: str, name: str, value_var: tk.DoubleVar, addr: int):
#         # 上段：ラベル / スライダ / 直接入力 / Set / 現在値
#         top = tk.Frame(parent, bg=BG); top.pack(fill="x", expand=False, pady=PAD_IN)

#         tk.Label(top, text=label_text, width=18, anchor="w", bg=BG).pack(side="left", padx=(0, 6))

#         # 右ペイン幅に応じてスライダ長を控えめに（min/maxを下段に出すので余裕は大きく要らない）
#         SLIDER_LEN = max(220, RIGHT_W - 340)
#         scl = tk.Scale(top, from_=-50000.0, to=50000.0, resolution=0.001,
#                     orient="horizontal", length=SLIDER_LEN, bg=BG, highlightthickness=0,
#                     troughcolor="#c0c0c0",
#                     command=lambda s: on_slider(name, s))
#         scl.pack(side="left", fill="x", expand=False)
#         sliders[name] = scl

#         ent = tk.Entry(top, width=10, textvariable=value_entries[name])
#         ent.pack(side="left", padx=(8, 4))
#         tk.Button(top, text="Set", command=lambda n=name: apply_value(n)).pack(side="left", padx=(0, 8))
#         ent.bind("<Return>", lambda _e, n=name: apply_value(n))

#         tk.Label(top, textvariable=value_var, width=12, anchor="e", bg=BG).pack(side="left", padx=(6, 6))

#         # 下段：min / max / Apply（必ず表示される）
#         bottom = tk.Frame(parent, bg=BG); bottom.pack(fill="x", expand=False, pady=(0, PAD_IN//2))
#         tk.Label(bottom, text="min", bg=BG).pack(side="left")
#         ent_min = tk.Entry(bottom, width=10, textvariable=ranges[name]["min"]); ent_min.pack(side="left", padx=(4, 10))
#         tk.Label(bottom, text="max", bg=BG).pack(side="left")
#         ent_max = tk.Entry(bottom, width=10, textvariable=ranges[name]["max"]); ent_max.pack(side="left", padx=(4, 10))
#         tk.Button(bottom, text="Apply", command=lambda: apply_range(name)).pack(side="left", padx=(4, 0))
#         ent_min.bind("<Return>", lambda _e: apply_range(name))
#         ent_max.bind("<Return>", lambda _e: apply_range(name))

#         return scl

#     # 操作可能な 3 パラメータ（GAIN_BODY 系）
#     make_editable_row(gains_frame, "GAIN_BODY",           "g_body", g_body_var, ADDR_GAIN_BODY)
#     make_editable_row(gains_frame, "GAIN_ANGLE",          "g_ang",  g_ang_var,  ADDR_GAIN_B_ANG)   # ← 表示名のみ
#     make_editable_row(gains_frame, "GAIN_ANGULAR_SPD",    "g_w",    g_w_var,    ADDR_GAIN_B_W)
#     make_editable_row(gains_frame, "VSC3_MOVE_MAX_SPEED",    "vsc3",   vsc3_var,   ADDR_VSC3_MAXSPD)

#     def make_view_row(parent, label, var):
#         row = tk.Frame(parent, bg=BG); row.pack(fill="x", expand=False, pady=2)
#         tk.Label(row, text=label, width=20, anchor="w", bg=BG).pack(side="left", padx=(0, 6))
#         tk.Label(row, textvariable=var, width=16, anchor="w", bg=BG).pack(side="left")

#     make_view_row(view_frame, "P gain = BODY × ANGLE",       p_var)
#     make_view_row(view_frame, "D gain = BODY × ANG_SPD",     d_var)
#     make_view_row(view_frame, "I gain = BODY",               i_var)

#     # ==== 軸・座標変換 ====
#     def draw_grid(canvas, y0, y1, ylabel, W, H):
#         canvas.delete("grid")
#         canvas.create_rectangle(0, 0, W, H, outline="#bbb", tags="grid")
#         if y0 < 0 < y1:
#             mid_y = map_y(0.0, y0, y1, H)
#             canvas.create_line(0, mid_y, W, mid_y, fill="#cccccc", tags="grid")
#         canvas.delete("ylabel")
#         canvas.create_text(6, 12, anchor="w", text=ylabel, fill="#444", font=("Segoe UI", 9), tags="ylabel")

#     def map_x(t, tmin, tmax, W):
#         if tmax <= tmin: return 0
#         return int((t - tmin) / (tmax - tmin) * W)

#     def map_y(y, ymin, ymax, H):
#         rng = (ymax - ymin) or 1e-9
#         return int((1.0 - (y - ymin) / rng) * H)

#     # ==== キー操作 ====
#     def on_key(event):
#         global paused
#         key = event.keysym.lower()
#         if key in ("return", "kp_enter"):
#             try:
#                 with cwrc_lock:
#                     cur = cwrc.get_ubyte(ADDR_FLAG)
#                     new = 0 if cur else 1
#                     cwrc.set_ubyte(ADDR_FLAG, new)
#                     cwrc.write_execute()

#                     # ★ OFF→ON になったときだけ初期化
#                     if new == 1 and cur == 0:
#                         cwrc.set_short(4, 0)   # 4番地を0で埋める
#                         cwrc.set_short(6, 0)   # 6番地を0で埋める
#                         cwrc.write_execute()

#                 status_var.set(f"Motor: {'ON' if new else 'OFF'}  |  rate: updating...  |  samples(3s): ...")
#             except Exception as e:
#                 status_var.set(f"Toggle failed: {e}")
#         elif key == "q":
#             stop_and_close()
#         elif key == "space":             # ★ 追加：スペースでポーズ切替
#                 paused = not paused
#                 status = "PAUSED" if paused else "RUNNING"
#                 status_var.set(f"{status}  |  " + status_var.get().split("  |  ", 1)[-1])
#     root.bind("<Key>", on_key)

#     def stop_and_close():
#         nonlocal root
#         global running
#         running = False
#         try: root.after_cancel(ticker_id)
#         except Exception: pass
#         root.quit(); root.destroy()
#     root.protocol("WM_DELETE_WINDOW", stop_and_close)

#     # ===== メイン更新ループ =====
#     last_draw   = time.perf_counter()
#     last_count  = 0
#     last_rate_t = time.perf_counter()

#     def autoscale(vals, fallback_halfspan, symmetric=True, pad=0.1):
#         if not vals:
#             L = fallback_halfspan; return (-L, L)
#         vmin, vmax = min(vals), max(vals)
#         span = vmax - vmin
#         if span < 1e-6:
#             L = max(fallback_halfspan, abs(vmax) * 1.2 + 1e-3)
#             return (-L, L) if symmetric else (vmax - L, vmax + L)
#         if symmetric:
#             M = max(abs(vmin), abs(vmax)); ymin, ymax = -M, +M
#         else:
#             ymin, ymax = vmin, vmax
#         padv = (ymax - ymin) * pad
#         return (ymin - padv, ymax + padv)

#     def tick():
#         nonlocal last_draw, last_count, last_rate_t, ticker_id
#         global paused
#         # ★ ポーズ中は何もしない（ステータスだけ更新し軽く再スケジュール）
#         if paused:
#             # 0.5s毎の簡易ステータス更新（samplesの数やflagは据え置き）
#             ticker_id = root.after(int(1000 / PLOT_HZ), tick)
#             return

#         # 受信→buf、3秒窓トリム
#         newest_t = None
#         while True:
#             try:
#                 item = samples_q.get_nowait()
#             except queue.Empty:
#                 break
#             else:
#                 buf.append(item); newest_t = item[0]
#         if newest_t is None and buf:
#             newest_t = buf[-1][0]
#         if newest_t is not None:
#             tmin_keep = newest_t - WINDOW_SEC
#             while buf and buf[0][0] < tmin_keep:
#                 buf.popleft()

#         # ステータス（0.5s）
#         now = time.perf_counter()
#         # 描画（20ms）
#         if now - last_draw >= (1.0 / PLOT_HZ):
#             last_draw = now
#             canvas_ang.delete("wave"); canvas_vel.delete("wave")
#             if len(buf) >= 2:
#                 # ★ ここで現在サイズを取得（初期直後は 1 が返ることがあるのでフォールバック）
#                 W_a = max(1, canvas_ang.winfo_width()); H_a = max(1, canvas_ang.winfo_height())
#                 W_w = max(1, canvas_vel.winfo_width()); H_w = max(1, canvas_vel.winfo_height())

#                 tmin = buf[0][0]; tmax = buf[-1][0]
#                 if tmax <= tmin: tmax = tmin + 1e-6
#                 data = list(buf)

#                 ang_vals    = [a for (_, a, _, *_) in data]
#                 angvel_vals = [w for (_, _, w, *_) in data]
#                 ymin_a, ymax_a = autoscale(ang_vals,    fallback_halfspan=pi,  symmetric=True, pad=0.1)
#                 ymin_w, ymax_w = autoscale(angvel_vals, fallback_halfspan=1.0, symmetric=True, pad=0.1)

#                 draw_grid(canvas_ang, ymin_a, ymax_a, "Angle [rad] (last 3 s)", W_a, H_a)
#                 draw_grid(canvas_vel, ymin_w, ymax_w, "Angular velocity [rad/s] (last 3 s)", W_w, H_w)

#                 MAX_POINTS = 1200
#                 step = max(1, len(data) // MAX_POINTS)

#                 coords = []
#                 for (tt, a, *_rest) in data[::step]:
#                     x = map_x(tt, tmin, tmax, W_a); yy = map_y(a, ymin_a, ymax_a, H_a)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_ang.create_line(*coords, width=2, fill=COL_ANGLE, tags="wave")

#                 coords = []
#                 for (tt, _a, w, *_rest) in data[::step]:
#                     x = map_x(tt, tmin, tmax, W_w); yy = map_y(w, ymin_w, ymax_w, H_w)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_vel.create_line(*coords, width=2, fill=COL_VEL, tags="wave")


#         # 最新の実機値→ラベル（スライダは一切動かさない）
#         if buf:
#             _, _, _, _, g_body, g_ang, g_w, p_gain, d_gain, i_gain, vsc3 = buf[-1]
#             g_body_var.set(g_body); g_ang_var.set(g_ang); g_w_var.set(g_w)
#             p_var.set(p_gain); d_var.set(d_gain); i_var.set(i_gain)

#         # 描画（20ms）
#         if now - last_draw >= (1.0 / PLOT_HZ):
#             last_draw = now
#             canvas_ang.delete("wave"); canvas_vel.delete("wave")
#             if len(buf) >= 2:
#                 tmin = buf[0][0]; tmax = buf[-1][0]
#                 if tmax <= tmin: tmax = tmin + 1e-6
#                 data = list(buf)
#                 ang_vals    = [a for (_, a, _, *_) in data]
#                 angvel_vals = [w for (_, _, w, *_) in data]
#                 ymin_a, ymax_a = autoscale(ang_vals,    fallback_halfspan=pi,  symmetric=True, pad=0.1)
#                 ymin_w, ymax_w = autoscale(angvel_vals, fallback_halfspan=1.0, symmetric=True, pad=0.1)
#                 draw_grid(canvas_ang, ymin_a, ymax_a, "Angle [rad] (last 3 s)")
#                 draw_grid(canvas_vel, ymin_w, ymax_w, "Angular velocity [rad/s] (last 3 s)")
#                 MAX_POINTS = 1200
#                 step = max(1, len(data) // MAX_POINTS)
#                 coords = []
#                 for (tt, a, *_rest) in data[::step]:
#                     x = map_x(tt, tmin, tmax, CANVAS_W); yy = map_y(a, ymin_a, ymax_a, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_ang.create_line(*coords, width=2, fill=COL_ANGLE, tags="wave")
#                 coords = []
#                 for (tt, _a, w, *_rest) in data[::step]:
#                     x = map_x(tt, tmin, tmax, CANVAS_W); yy = map_y(w, ymin_w, ymax_w, CANVAS_H)
#                     coords.extend((x, yy))
#                 if len(coords) >= 4:
#                     canvas_vel.create_line(*coords, width=2, fill=COL_VEL, tags="wave")

#         ticker_id = root.after(int(1000 / PLOT_HZ), tick)

#     ticker_id = root.after(int(1000 / PLOT_HZ), tick)
#     root.mainloop()

# def main():
#     global running
#     cwrc = Cwrc()
#     try:
#         cwrc.connect(PID)
#         print("Connected. （ウィンドウをクリックしてフォーカス → Enter=ON/OFF, Q=終了）")
#         threading.Thread(target=reader_thread, args=(cwrc,), daemon=True).start()
#         launch_gui(cwrc)
#     except KeyboardInterrupt:
#         pass
#     except CwrcError as e:
#         print("CWRC error:", e)
#     finally:
#         running = False
#         cwrc.disconnect()
#         print("Disconnected.")

# if __name__ == "__main__":
#     main()


# BB2Viewer/__main__.py
from .cwrc import Cwrc, CwrcError
import threading, time, collections, queue, tkinter as tk
from math import pi

# 先頭の import 群のすぐ下に ★追加
try:
    import winsound
except Exception:
    winsound = None  # 非Windowsなどは無効

PID = 0x2080

# ===== メモリマップ =====
ADDR_FLAG        = 3     # uchar
ADDR_ANGVEL_MSB  = 16    # double (8B) 角速度 [rad/s]
ADDR_ANGLE_MSB   = 24    # double (8B) 角度   [rad]
ADDR_GAIN_BODY   = 216   # double (8B) GAIN_BODY
ADDR_GAIN_B_ANG  = 240   # double (8B) GAIN_BODY_ANGLE
ADDR_GAIN_B_W    = 248   # double (8B) GAIN_BODY_ANGULAR_SPD
ADDR_VSC3_MAXSPD = 312   # ★ 追加：VSC3_MOVE_MAX_SPEED (double, 8B)

# ===== タイミング =====
SAMPLE_PERIOD_S = 0.002
PLOT_HZ         = 50
WINDOW_SEC      = 3.0

# ===== レイアウト寸法（★追加）=====
CANVAS_W = 560       # 左ペインの各グラフ幅
CANVAS_H = 200       # 左ペインの各グラフ高さ（2段で合計 440px）
RIGHT_W  = 560       # 右ペインの幅（スライダ/表示/PID）
PAD_OUT  = 12        # 外側余白
PAD_IN   = 6         # 内側余白

# ウィンドウ全体サイズ（★追加：固定サイズにするための基準）
WINDOW_W = CANVAS_W + RIGHT_W + PAD_OUT*3   # 左右と内側スペース分
WINDOW_H = CANVAS_H*2 + PAD_OUT*3 + 20      # 上下と内側スペース + ステータス高さ見込み

# ===== 配色 =====
BG         = "gray"
COL_ANGLE  = "#90ee90"  # ライトグリーン
COL_VEL    = "#87ceeb"  # スカイブルー

# ===== 共有状態 =====
running    = True
paused     = False   # ★ 追加：ポーズ中かどうか
samples_q  = queue.Queue()
alarm_event = threading.Event()   # ★ 追加：警告音のON/OFFを示すイベント
# buf: (t, angle, angvel, flag, g_body, g_ang, g_w, p_gain, d_gain, i_gain)
buf        = collections.deque()
cwrc_lock  = threading.Lock()

# ★追加：サウンド再生キュー（別スレッドで処理）
sound_q    = queue.Queue(maxsize=16)

def sound_worker():
    # winsound が無い環境では何もしない
    if not winsound:
        return
    while running:
        if alarm_event.is_set():
            try:
                winsound.Beep(int(ALARM_FREQ), int(BEEP_MS))  # ブロッキングだがこのスレッドだけ
            except Exception:
                time.sleep(0.05)
            # すぐ次のループへ入るので「ほぼ連続」になる
        else:
            time.sleep(0.02)   # 待機

def reader_thread(cwrc: Cwrc):
    global running, paused
    next_t = time.perf_counter()
    t0 = time.perf_counter()
    while running:
        # ★ 追加：ポーズ中は軽く待ってスキップ（取得もputもしない）
        if paused:
            time.sleep(0.02)
            # 次の周期基準も更新しておくと復帰時のズレが小さい
            next_t = time.perf_counter() + SAMPLE_PERIOD_S
            continue
        
        now = time.perf_counter()
        if now < next_t:
            time.sleep(max(0.0, next_t - now))
        next_t += SAMPLE_PERIOD_S

        with cwrc_lock:
            ok  = cwrc._dll.CWRC_ReadMemMap(ADDR_FLAG, 1) == 1
            ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGVEL_MSB, 8) == 1
            ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_ANGLE_MSB, 8) == 1
            ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_BODY, 8) == 1
            ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_B_ANG, 8) == 1
            ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_GAIN_B_W, 8) == 1
            ok &= cwrc._dll.CWRC_ReadMemMap(ADDR_VSC3_MAXSPD, 8) == 1   # ★ 追加
            if not ok or cwrc._dll.CWRC_ReadExecute() != 1:
                continue
            try:
                flag   = cwrc.get_ubyte(ADDR_FLAG)
                angle  = cwrc.get_double(ADDR_ANGLE_MSB)
                angvel = cwrc.get_double(ADDR_ANGVEL_MSB)
                g_body = cwrc.get_double(ADDR_GAIN_BODY)
                g_ang  = cwrc.get_double(ADDR_GAIN_B_ANG)
                g_w    = cwrc.get_double(ADDR_GAIN_B_W)
                vsc3   = cwrc.get_double(ADDR_VSC3_MAXSPD)             # ★ 追加
            except Exception:
                continue

        # 派生ゲイン
        p_gain = g_body * g_ang
        d_gain = g_body * g_w
        i_gain = g_body

        # ★ 修正：正しい時刻を送る（t0ではなく経過時間 t）
        t = time.perf_counter() - t0

        # ★ 修正：キュー満杯で落ちないようにする
        try:
            samples_q.put_nowait((t, angle, angvel, flag, g_body, g_ang, g_w, p_gain, d_gain, i_gain, vsc3))
        except queue.Full:
            pass

def launch_gui(cwrc: Cwrc):
    global running

    root = tk.Tk()
    root.title("Angle/Angular Velocity (last 3s) + GAIN_BODY family (editable)  |  Enter: toggle motor, Q: quit")
    root.configure(bg=BG)

    # ★ 追加：固定サイズ（普遍）にする
    root.geometry(f"{WINDOW_W}x{WINDOW_H}")  # 初期サイズだけ
    root.resizable(True, True)               # リサイズ可

    # ===== ステータス =====
    status_var = tk.StringVar(value="Motor: ?  |  rate: -- Hz  |  samples(3s): 0")
    tk.Label(root, textvariable=status_var, font=("Segoe UI", 10), bg=BG).pack(anchor="w")

    # ★追加：サウンド有効フラグとラベル
    sound_enabled = tk.BooleanVar(value=True if winsound else False)
    sound_lbl = tk.Label(root,
                        text=("Sound: ON" if sound_enabled.get() else "Sound: OFF" if winsound else "Sound: N/A"),
                        font=("Segoe UI", 9), bg=BG)
    sound_lbl.pack(anchor="w", padx=PAD_OUT//2, pady=(0, PAD_IN))

    # ★ 追加：2カラムのメインコンテナ（左=グラフ、右=操作）
    main = tk.Frame(root, bg=BG)
    main.pack(fill="both", expand=False, padx=PAD_OUT, pady=(0, PAD_OUT))

    # 2カラムレイアウトのリサイズ設定：左（グラフ）を伸ばし、右（操作）は固定気味
    main.grid_columnconfigure(0, weight=1)  # 左カラム：可変
    main.grid_columnconfigure(1, weight=0)  # 右カラム：固定
    main.grid_rowconfigure(0, weight=1)     # 行方向も左ペインを伸ばす

    # ===== プロット（左カラム：2段）=====
    plot_frame = tk.Frame(main, bg=BG, width=CANVAS_W)
    plot_frame.grid(row=0, column=0, rowspan=3, sticky="nsew", padx=(0, PAD_OUT))

    canvas_ang = tk.Canvas(
        plot_frame,
        width=CANVAS_W,
        height=CANVAS_H,
        bg=BG,                           # ★ 背景を常にグレーに
        highlightthickness=1,
        highlightbackground="#aaa"
    )
    canvas_ang.pack(fill="both", expand=True, padx=0, pady=(0, PAD_IN))

    canvas_vel = tk.Canvas(
        plot_frame,
        width=CANVAS_W,
        height=CANVAS_H,
        bg=BG,                           # ★ 背景を常にグレーに
        highlightthickness=1,
        highlightbackground="#aaa"
    )
    canvas_vel.pack(fill="both", expand=True)
        
    # ===== 右カラム =====
    right_col = tk.Frame(main, bg=BG, width=RIGHT_W)
    right_col.grid(row=0, column=1, sticky="nw")

    # --- スライダ群（操作可） ---
    gains_frame = tk.Frame(right_col, bg=BG, width=RIGHT_W)
    gains_frame.pack(fill="x", expand=False, pady=(0, PAD_IN))

    # --- 派生ゲイン（表示のみ） ---
    view_frame = tk.Frame(right_col, bg=BG, width=RIGHT_W)
    view_frame.pack(fill="x", expand=False, pady=(0, PAD_IN))

    # --- PID 直接入力 ---
    pid_frame = tk.Frame(right_col, bg=BG, width=RIGHT_W)
    pid_frame.pack(fill="x", expand=False)

    # 実機値表示（読み取り表示用）
    g_body_var = tk.DoubleVar(value=0.0)
    g_ang_var  = tk.DoubleVar(value=0.0)
    g_w_var    = tk.DoubleVar(value=0.0)
    vsc3_var   = tk.DoubleVar(value=0.0)          # ★ 追加
    p_var      = tk.DoubleVar(value=0.0)
    d_var      = tk.DoubleVar(value=0.0)
    i_var      = tk.DoubleVar(value=0.0)

    # スライダレンジ（文字列Var）— 初期 ±50000
    ranges = {
        "g_body": {"min": tk.StringVar(value="0"), "max": tk.StringVar(value="2")},
        "g_ang":  {"min": tk.StringVar(value="-40000"), "max": tk.StringVar(value="30000")},
        "g_w":    {"min": tk.StringVar(value="-6000"), "max": tk.StringVar(value="-4000")},
        "vsc3":   {"min": tk.StringVar(value="0"), "max": tk.StringVar(value="20")},
    }
    # ★ 追加：直接入力用のエントリ（文字列Var）
    value_entries = {
        "g_body": tk.StringVar(value="0"),
        "g_ang":  tk.StringVar(value="0"),
        "g_w":    tk.StringVar(value="0"),
        "vsc3":   tk.StringVar(value="0"),  # ← 以前の KeyError 対策も兼ねて追加
    }
    sliders = {}  # name -> Scale

    def write_double(addr: int, value: float):
        with cwrc_lock:
            cwrc.set_double(addr, float(value))
            cwrc.write_execute()

    # ★ 追加：PID 直接入力欄
    tk.Label(pid_frame, text="(Direct) PID gains → BODY/ANGLE/ANG_SPD", bg=BG).pack(anchor="w")

    pid_entries = {
        "p": tk.StringVar(value="0"),
        "i": tk.StringVar(value="0"),
        "d": tk.StringVar(value="0"),
    }

    def apply_pid_values():
        """P,I,D を直接入力 → GAIN_BODY/ANGLE/ANG_SPD に変換して即反映"""
        # 取得
        try:
            P = float(pid_entries["p"].get())
            I = float(pid_entries["i"].get())
            D = float(pid_entries["d"].get())
        except ValueError:
            status_var.set("PID入力が数値ではありません。")
            return

        # I=0 は不可（割り算のため）
        if abs(I) < 1e-12:
            status_var.set("I(=GAIN_BODY) が 0 だと P/I, D/I を計算できません。I を 0 以外にしてください。")
            return

        # 逆写像
        new_body = I
        new_ang  = P / I
        new_w    = D / I

        # レンジでクランプ
        def clamp(name, v):
            mn = float(ranges[name]["min"].get())
            mx = float(ranges[name]["max"].get())
            if mn > mx:
                mn, mx = mx, mn
                ranges[name]["min"].set(str(mn))
                ranges[name]["max"].set(str(mx))
            return min(max(v, mn), mx)

        body_c = clamp("g_body", new_body)
        ang_c  = clamp("g_ang",  new_ang)
        w_c    = clamp("g_w",    new_w)

        # スライダを“ユーザー操作の一部”として同期
        sliders["g_body"].set(body_c)
        sliders["g_ang"].set(ang_c)
        sliders["g_w"].set(w_c)

        # 実機へ反映
        g_body_var.set(body_c); write_double(ADDR_GAIN_BODY, body_c)
        g_ang_var.set(ang_c);   write_double(ADDR_GAIN_B_ANG, ang_c)
        g_w_var.set(w_c);       write_double(ADDR_GAIN_B_W,   w_c)

        status_var.set(f"PID→GAINS 適用: BODY={body_c:.6g}, ANGLE={ang_c:.6g}, ANG_SPD={w_c:.6g}")

    def sync_pid_from_current():
        """最新の実機状態（bufの末尾）から P/I/D をPID入力欄にコピーする"""
        if not buf:
            status_var.set("同期できるデータがありません。")
            return
        # buf 要素: (t, angle, angvel, flag, g_body, g_ang, g_w, p_gain, d_gain, i_gain, vsc3)
        try:
            _t, _a, _w, _flag, _gb, _ga, _gw, p_gain, d_gain, i_gain, _v = buf[-1]
        except Exception:
            status_var.set("同期に失敗しました。")
            return

        pid_entries["p"].set(str(p_gain))
        pid_entries["i"].set(str(i_gain))
        pid_entries["d"].set(str(d_gain))
        status_var.set("現状のPIDを入力欄にコピーしました。")

    # ★ PID 入力 UI（1行目：P I D + Apply）
    row = tk.Frame(pid_frame, bg=BG); row.pack(fill="x", expand=False, pady=2)
    tk.Label(row, text="P", width=2, anchor="w", bg=BG).pack(side="left")
    tk.Entry(row, width=12, textvariable=pid_entries["p"]).pack(side="left", padx=(2, 8))
    tk.Label(row, text="I", width=2, anchor="w", bg=BG).pack(side="left")
    tk.Entry(row, width=12, textvariable=pid_entries["i"]).pack(side="left", padx=(2, 8))
    tk.Label(row, text="D", width=2, anchor="w", bg=BG).pack(side="left")
    tk.Entry(row, width=12, textvariable=pid_entries["d"]).pack(side="left", padx=(2, 8))

    btn_apply_pid = tk.Button(row, text="Apply PID → Gains", command=apply_pid_values)
    btn_apply_pid.pack(side="left", padx=(6, 0))

    # Enter キーで即適用（どのエントリにフォーカスでも動く）
    for key in ("p","i","d"):
        def _bind_factory(k):
            return lambda _e: apply_pid_values()
        row.children[list(row.children.keys())[2*list(pid_entries.keys()).index(key)+1]].bind("<Return>", _bind_factory(key))

    def on_slider(name: str, s: str):
        """スライダ＝入力専用。動かした瞬間に実機へ書き込み。"""
        v = float(s)
        if name == "g_body": g_body_var.set(v); write_double(ADDR_GAIN_BODY, v)
        elif name == "g_ang": g_ang_var.set(v); write_double(ADDR_GAIN_B_ANG, v)
        elif name == "g_w":   g_w_var.set(v);   write_double(ADDR_GAIN_B_W, v)
        elif name == "vsc3":  vsc3_var.set(v);  write_double(ADDR_VSC3_MAXSPD, v)

    def apply_range(name: str):
        """min/max Entry → スライダレンジ更新。値が外なら丸める（丸めたら書込）"""
        try:
            mn = float(ranges[name]["min"].get())
            mx = float(ranges[name]["max"].get())
        except ValueError:
            return
        if mn > mx:
            mn, mx = mx, mn
            ranges[name]["min"].set(str(mn))
            ranges[name]["max"].set(str(mx))
        scl = sliders[name]
        cur = scl.get()
        scl.configure(from_=mn, to=mx)
        clamped = min(max(cur, mn), mx)
        if clamped != cur:
            scl.set(clamped)
            # レンジ外にあった場合のみ丸め値を即書き込み
            if name == "g_body": g_body_var.set(clamped); write_double(ADDR_GAIN_BODY, clamped)
            elif name == "g_ang": g_ang_var.set(clamped); write_double(ADDR_GAIN_B_ANG, clamped)
            elif name == "g_w":   g_w_var.set(clamped);   write_double(ADDR_GAIN_B_W, clamped)
            elif name == "vsc3":  vsc3_var.set(clamped);  write_double(ADDR_VSC3_MAXSPD, clamped)

    def apply_value(name: str):
        """Entryの数値を読み取り、レンジでクランプして即書き込み。スライダ位置も“ユーザー操作の一部”として反映。"""
        try:
            v = float(value_entries[name].get())
        except ValueError:
            return  # 数値でなければ無視（必要なら色変化などで通知可）

        scl = sliders[name]
        mn = float(ranges[name]["min"].get())
        mx = float(ranges[name]["max"].get())
        if mn > mx:
            mn, mx = mx, mn
            ranges[name]["min"].set(str(mn))
            ranges[name]["max"].set(str(mx))

        clamped = min(max(v, mn), mx)

        # スライダは“入力UI”として動かす（自動追従ではなく、この操作の一部）
        scl.set(clamped)

        if name == "g_body":
            g_body_var.set(clamped); write_double(ADDR_GAIN_BODY, clamped)
        elif name == "g_ang":
            g_ang_var.set(clamped);  write_double(ADDR_GAIN_B_ANG, clamped)
        elif name == "g_w":
            g_w_var.set(clamped);    write_double(ADDR_GAIN_B_W, clamped)

    def make_editable_row(parent, label_text: str, name: str, value_var: tk.DoubleVar, addr: int):
        # 上段：ラベル / スライダ / 直接入力 / Set / 現在値
        top = tk.Frame(parent, bg=BG); top.pack(fill="x", expand=False, pady=PAD_IN)

        tk.Label(top, text=label_text, width=18, anchor="w", bg=BG).pack(side="left", padx=(0, 6))

        # 右ペイン幅に応じてスライダ長を控えめに（min/maxを下段に出すので余裕は大きく要らない）
        SLIDER_LEN = max(220, RIGHT_W - 340)
        scl = tk.Scale(top, from_=-50000.0, to=50000.0, resolution=0.001,
                    orient="horizontal", length=SLIDER_LEN, bg=BG, highlightthickness=0,
                    troughcolor="#c0c0c0",
                    command=lambda s: on_slider(name, s))
        scl.pack(side="left", fill="x", expand=False)
        sliders[name] = scl

        ent = tk.Entry(top, width=10, textvariable=value_entries[name])
        ent.pack(side="left", padx=(8, 4))
        tk.Button(top, text="Set", command=lambda n=name: apply_value(n)).pack(side="left", padx=(0, 8))
        ent.bind("<Return>", lambda _e, n=name: apply_value(n))

        tk.Label(top, textvariable=value_var, width=12, anchor="e", bg=BG).pack(side="left", padx=(6, 6))

        # 下段：min / max / Apply（必ず表示される）
        bottom = tk.Frame(parent, bg=BG); bottom.pack(fill="x", expand=False, pady=(0, PAD_IN//2))
        tk.Label(bottom, text="min", bg=BG).pack(side="left")
        ent_min = tk.Entry(bottom, width=10, textvariable=ranges[name]["min"]); ent_min.pack(side="left", padx=(4, 10))
        tk.Label(bottom, text="max", bg=BG).pack(side="left")
        ent_max = tk.Entry(bottom, width=10, textvariable=ranges[name]["max"]); ent_max.pack(side="left", padx=(4, 10))
        tk.Button(bottom, text="Apply", command=lambda: apply_range(name)).pack(side="left", padx=(4, 0))
        ent_min.bind("<Return>", lambda _e: apply_range(name))
        ent_max.bind("<Return>", lambda _e: apply_range(name))

        return scl

    # 操作可能な 3 パラメータ（GAIN_BODY 系）
    make_editable_row(gains_frame, "GAIN_BODY",           "g_body", g_body_var, ADDR_GAIN_BODY)
    make_editable_row(gains_frame, "GAIN_ANGLE",          "g_ang",  g_ang_var,  ADDR_GAIN_B_ANG)   # ← 表示名のみ
    make_editable_row(gains_frame, "GAIN_ANGULAR_SPD",    "g_w",    g_w_var,    ADDR_GAIN_B_W)
    make_editable_row(gains_frame, "VSC3_MOVE_MAX_SPEED",    "vsc3",   vsc3_var,   ADDR_VSC3_MAXSPD)

    def make_view_row(parent, label, var):
        row = tk.Frame(parent, bg=BG); row.pack(fill="x", expand=False, pady=2)
        tk.Label(row, text=label, width=20, anchor="w", bg=BG).pack(side="left", padx=(0, 6))
        tk.Label(row, textvariable=var, width=16, anchor="w", bg=BG).pack(side="left")

    make_view_row(view_frame, "P gain = BODY × ANGLE",       p_var)
    make_view_row(view_frame, "D gain = BODY × ANG_SPD",     d_var)
    make_view_row(view_frame, "I gain = BODY",               i_var)

    # ==== 軸・座標変換 ====
    def draw_grid(canvas, y0, y1, ylabel, W, H):
        canvas.delete("grid")
        canvas.create_rectangle(0, 0, W, H, outline="#bbb", tags="grid")
        if y0 < 0 < y1:
            mid_y = map_y(0.0, y0, y1, H)
            canvas.create_line(0, mid_y, W, mid_y, fill="#cccccc", tags="grid")
        canvas.delete("ylabel")
        canvas.create_text(6, 12, anchor="w", text=ylabel, fill="#444", font=("Segoe UI", 9), tags="ylabel")

    def map_x(t, tmin, tmax, W):
        if tmax <= tmin: return 0
        return int((t - tmin) / (tmax - tmin) * W)

    def map_y(y, ymin, ymax, H):
        rng = (ymax - ymin) or 1e-9
        return int((1.0 - (y - ymin) / rng) * H)

    # ==== キー操作 ====
    def on_key(event):
        global paused
        key = event.keysym.lower()
        if key in ("return", "kp_enter"):
            try:
                with cwrc_lock:
                    cur = cwrc.get_ubyte(ADDR_FLAG)
                    new = 0 if cur else 1
                    cwrc.set_ubyte(ADDR_FLAG, new)
                    cwrc.write_execute()

                    # ★ OFF→ON になったときだけ初期化
                    if new == 1 and cur == 0:
                        cwrc.set_short(4, 0)   # 4番地を0で埋める
                        cwrc.set_short(6, 0)   # 6番地を0で埋める
                        cwrc.write_execute()

                status_var.set(f"Motor: {'ON' if new else 'OFF'}  |  rate: updating...  |  samples(3s): ...")
            except Exception as e:
                status_var.set(f"Toggle failed: {e}")
        elif key == "q":
            stop_and_close()
        elif key == "space":             # ★ 追加：スペースでポーズ切替
                paused = not paused
                status = "PAUSED" if paused else "RUNNING"
                status_var.set(f"{status}  |  " + status_var.get().split("  |  ", 1)[-1])
        elif key == "s":
            if winsound:
                val = not sound_enabled.get()
                sound_enabled.set(val)
                sound_lbl.config(text=("Sound: ON" if val else "Sound: OFF"))
                if not val:
                    alarm_event.clear()   # ★ 追加：即停止
            else:
                sound_lbl.config(text="Sound: N/A")
    root.bind("<Key>", on_key)

    def stop_and_close():
        nonlocal root
        global running
        running = False
        try: root.after_cancel(ticker_id)
        except Exception: pass
        root.quit(); root.destroy()
    root.protocol("WM_DELETE_WINDOW", stop_and_close)

    # ===== メイン更新ループ =====
    last_draw   = time.perf_counter()
    last_count  = 0
    last_rate_t = time.perf_counter()

    def autoscale(vals, fallback_halfspan, symmetric=True, pad=0.1):
        if not vals:
            L = fallback_halfspan; return (-L, L)
        vmin, vmax = min(vals), max(vals)
        span = vmax - vmin
        if span < 1e-6:
            L = max(fallback_halfspan, abs(vmax) * 1.2 + 1e-3)
            return (-L, L) if symmetric else (vmax - L, vmax + L)
        if symmetric:
            M = max(abs(vmin), abs(vmax)); ymin, ymax = -M, +M
        else:
            ymin, ymax = vmin, vmax
        padv = (ymax - ymin) * pad
        return (ymin - padv, ymax + padv)

    # ★ 警告音（しきい値超過中は鳴り続ける）
    BEEP_MS             = 90          # 1回のビープ長（短めで実質連続）
    ALARM_THRESHOLD_RAD = 0.15        # 規定角 [rad]（例：~8.6°）※好みで調整
    ALARM_FREQ          = 1800        # 警告用の固定周波数 [Hz]

    last_beep_t = 0.0                 # 前回鳴らした時刻（nonlocal 宣言をお忘れなく）

    def tick():
        nonlocal last_draw, last_count, last_rate_t, ticker_id, last_beep_t
        global paused
        # ★ ポーズ中は何もしない（ステータスだけ更新し軽く再スケジュール）
        if paused:
            # 0.5s毎の簡易ステータス更新（samplesの数やflagは据え置き）
            ticker_id = root.after(int(1000 / PLOT_HZ), tick)
            return

        # 受信→buf、3秒窓トリム
        newest_t = None
        while True:
            try:
                item = samples_q.get_nowait()
            except queue.Empty:
                break
            else:
                buf.append(item); newest_t = item[0]
        if newest_t is None and buf:
            newest_t = buf[-1][0]
        if newest_t is not None:
            tmin_keep = newest_t - WINDOW_SEC
            while buf and buf[0][0] < tmin_keep:
                buf.popleft()

        # ステータス（0.5s）
        now = time.perf_counter()
        # 描画（20ms）
        if now - last_draw >= (1.0 / PLOT_HZ):
            last_draw = now
            canvas_ang.delete("wave"); canvas_vel.delete("wave")
            if len(buf) >= 2:
                # ★ ここで現在サイズを取得（初期直後は 1 が返ることがあるのでフォールバック）
                W_a = max(1, canvas_ang.winfo_width()); H_a = max(1, canvas_ang.winfo_height())
                W_w = max(1, canvas_vel.winfo_width()); H_w = max(1, canvas_vel.winfo_height())

                tmin = buf[0][0]; tmax = buf[-1][0]
                if tmax <= tmin: tmax = tmin + 1e-6
                data = list(buf)

                ang_vals    = [a for (_, a, _, *_) in data]
                angvel_vals = [w for (_, _, w, *_) in data]
                ymin_a, ymax_a = autoscale(ang_vals,    fallback_halfspan=pi,  symmetric=True, pad=0.1)
                ymin_w, ymax_w = autoscale(angvel_vals, fallback_halfspan=1.0, symmetric=True, pad=0.1)

                draw_grid(canvas_ang, ymin_a, ymax_a, "Angle [rad] (last 3 s)", W_a, H_a)
                draw_grid(canvas_vel, ymin_w, ymax_w, "Angular velocity [rad/s] (last 3 s)", W_w, H_w)

                MAX_POINTS = 1200
                step = max(1, len(data) // MAX_POINTS)

                coords = []
                for (tt, a, *_rest) in data[::step]:
                    x = map_x(tt, tmin, tmax, W_a); yy = map_y(a, ymin_a, ymax_a, H_a)
                    coords.extend((x, yy))
                if len(coords) >= 4:
                    canvas_ang.create_line(*coords, width=2, fill=COL_ANGLE, tags="wave")

                coords = []
                for (tt, _a, w, *_rest) in data[::step]:
                    x = map_x(tt, tmin, tmax, W_w); yy = map_y(w, ymin_w, ymax_w, H_w)
                    coords.extend((x, yy))
                if len(coords) >= 4:
                    canvas_vel.create_line(*coords, width=2, fill=COL_VEL, tags="wave")


        # 最新の実機値→ラベル（スライダは一切動かさない）
        if buf:
            _, _, _, _, g_body, g_ang, g_w, p_gain, d_gain, i_gain, vsc3 = buf[-1]
            g_body_var.set(g_body); g_ang_var.set(g_ang); g_w_var.set(g_w)
            p_var.set(p_gain); d_var.set(d_gain); i_var.set(i_gain)

        # 描画（20ms）
        if now - last_draw >= (1.0 / PLOT_HZ):
            last_draw = now
            canvas_ang.delete("wave"); canvas_vel.delete("wave")
            if len(buf) >= 2:
                tmin = buf[0][0]; tmax = buf[-1][0]
                if tmax <= tmin: tmax = tmin + 1e-6
                data = list(buf)
                ang_vals    = [a for (_, a, _, *_) in data]
                angvel_vals = [w for (_, _, w, *_) in data]
                ymin_a, ymax_a = autoscale(ang_vals,    fallback_halfspan=pi,  symmetric=True, pad=0.1)
                ymin_w, ymax_w = autoscale(angvel_vals, fallback_halfspan=1.0, symmetric=True, pad=0.1)
                draw_grid(canvas_ang, ymin_a, ymax_a, "Angle [rad] (last 3 s)")
                draw_grid(canvas_vel, ymin_w, ymax_w, "Angular velocity [rad/s] (last 3 s)")
                MAX_POINTS = 1200
                step = max(1, len(data) // MAX_POINTS)
                coords = []
                for (tt, a, *_rest) in data[::step]:
                    x = map_x(tt, tmin, tmax, CANVAS_W); yy = map_y(a, ymin_a, ymax_a, CANVAS_H)
                    coords.extend((x, yy))
                if len(coords) >= 4:
                    canvas_ang.create_line(*coords, width=2, fill=COL_ANGLE, tags="wave")
                coords = []
                for (tt, _a, w, *_rest) in data[::step]:
                    x = map_x(tt, tmin, tmax, CANVAS_W); yy = map_y(w, ymin_w, ymax_w, CANVAS_H)
                    coords.extend((x, yy))
                if len(coords) >= 4:
                    canvas_vel.create_line(*coords, width=2, fill=COL_VEL, tags="wave")

        ticker_id = root.after(int(1000 / PLOT_HZ), tick)
        
        # ★ 警告音のON/OFFを制御：規定角以上の間は鳴らし続ける
        if winsound and sound_enabled.get() and not paused and buf:
            angle_abs = abs(buf[-1][1])  # 最新角度の絶対値 [rad]
            if angle_abs >= ALARM_THRESHOLD_RAD:
                alarm_event.set()
            else:
                alarm_event.clear()
        else:
            alarm_event.clear()

    ticker_id = root.after(int(1000 / PLOT_HZ), tick)
    root.mainloop()

def main():
    global running
    cwrc = Cwrc()
    try:
        cwrc.connect(PID)
        print("Connected. （ウィンドウをクリックしてフォーカス → Enter=ON/OFF, Q=終了）")
        threading.Thread(target=reader_thread, args=(cwrc,), daemon=True).start()
        # ★追加：サウンドワーカー
        threading.Thread(target=sound_worker, daemon=True).start()
        launch_gui(cwrc)
    except KeyboardInterrupt:
        pass
    except CwrcError as e:
        print("CWRC error:", e)
    finally:
        running = False
        cwrc.disconnect()
        print("Disconnected.")

if __name__ == "__main__":
    main()
