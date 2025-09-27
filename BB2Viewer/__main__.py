# BB2Viewer/__main__.py
from .cwrc import Cwrc, CwrcError
import threading, time, collections, queue, tkinter as tk
from math import pi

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
# buf: (t, angle, angvel, flag, g_body, g_ang, g_w, p_gain, d_gain, i_gain)
buf        = collections.deque()
cwrc_lock  = threading.Lock()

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

    def tick():
        nonlocal last_draw, last_count, last_rate_t, ticker_id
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

    ticker_id = root.after(int(1000 / PLOT_HZ), tick)
    root.mainloop()

def main():
    global running
    cwrc = Cwrc()
    try:
        cwrc.connect(PID)
        print("Connected. （ウィンドウをクリックしてフォーカス → Enter=ON/OFF, Q=終了）")
        threading.Thread(target=reader_thread, args=(cwrc,), daemon=True).start()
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
