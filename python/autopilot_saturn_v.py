import csv
import math
import time
import krpc

TARGET_ALT = 100_000.0
CSV_PATH = "screenrecord.csv"
MU = 3.5316000e12          # гравитационный параметр Кербина
R_BODY = 600_000.0          # радиус Кербина

conn = krpc.connect(name="SaturnV_Auto", address="127.0.0.1", rpc_port=50000, stream_port=50001)
sc = conn.space_center
vessel = sc.active_vessel
ap = vessel.auto_pilot
ctrl = vessel.control
orb = vessel.orbit
body = orb.body
srf_frame = vessel.surface_reference_frame

t0 = time.monotonic()
last_print = -10.0
last_stage_time = -10.0
phase = "ascent"

fieldnames = ["time", "phase", "altitude", "speed", "mass", "apo", "peri", "vr", "throttle", "pitch"]


def safe_tta(orb_obj):
    tta = orb_obj.time_to_apoapsis
    if tta is None or not math.isfinite(tta) or tta < 0 or tta > 1e6:
        return None
    return tta


def circularize_dv(r_ap, apo, peri):
    # Скорость в апогее на текущей орбите и на целевой круговой
    r_pe = max(1.0, R_BODY + peri)
    sma = 0.5 * (r_ap + r_pe)
    v_ap = math.sqrt(max(0.0, MU * (2.0 / r_ap - 1.0 / sma)))
    v_circ = math.sqrt(MU / r_ap)
    return max(0.0, v_circ - v_ap)


with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()

    print(f"Корабль: {vessel.name} | Масса: {vessel.mass:.1f} кг | Цель: {TARGET_ALT/1000:.0f} км")

    ctrl.sas = False
    ctrl.rcs = False
    ctrl.throttle = 1.0

    ap.reference_frame = srf_frame
    ap.engaged = True
    ap.target_pitch_and_heading(90.0, 90.0)

    # Первый прожиг на столе
    if vessel.thrust <= 1.0 and ctrl.current_stage > 0:
        ctrl.activate_next_stage()
        last_stage_time = 0.0
        time.sleep(0.4)

    try:
        while True:
            now = time.monotonic() - t0
            alt = vessel.flight().mean_altitude
            speed = vessel.flight(body.reference_frame).speed
            mass = vessel.mass
            apo = orb.apoapsis_altitude
            peri = orb.periapsis_altitude
            vr = vessel.flight(body.reference_frame).vertical_speed
            tta = safe_tta(orb)
            thrust = vessel.thrust
            avail = vessel.available_thrust
            stage = ctrl.current_stage

            # Умный отстрел ступеней с защитой от дребезга (не чаще раза в 1.5 с)
            if phase in ("ascent", "circularize") and stage > 0 and (now - last_stage_time) > 1.5:
                no_thrust_on_active_stage = (thrust < 5.0 and ctrl.throttle > 0.05)
                if no_thrust_on_active_stage:
                    prev_stage = stage
                    ctrl.activate_next_stage()
                    last_stage_time = now
                    time.sleep(0.35)
                    print(f"\n[t={now:5.1f}s] Ступень {prev_stage} -> {ctrl.current_stage}")
                    stage = ctrl.current_stage
                    thrust = vessel.thrust
                    avail = vessel.available_thrust

            pitch = 90.0
            throttle = 0.0

            if phase == "ascent":
                # Плавный гравитационный разворот
                if alt < 1_000:
                    pitch = 90.0
                elif alt < 50_000:
                    frac = (alt - 1_000) / 49_000.0
                    pitch = 90.0 - 76.0 * (frac ** 0.85)
                else:
                    pitch = 14.0 if apo < TARGET_ALT * 0.85 else 4.0

                ap.target_pitch_and_heading(pitch, 90.0)

                if apo < TARGET_ALT:
                    throttle = 1.0 if (TARGET_ALT - apo) > 12_000 else 0.45
                else:
                    throttle = 0.0
                    if alt >= 70_000:
                        phase = "coast"
                        print(f"\n[t={now:5.1f}s] Выход в coast (Ap={apo/1000:.1f} км, alt={alt/1000:.1f} км)")

            elif phase == "coast":
                # Держим почти горизонтальный курс к апогею
                pitch = 0.0
                ap.target_pitch_and_heading(pitch, 90.0)
                throttle = 0.0

                # Если апогей просел ниже 85 км в атмосфере — добираем
                if alt < 70_000 and apo < 85_000:
                    phase = "ascent"
                else:
                    r_ap = R_BODY + max(alt, apo)
                    dv = circularize_dv(r_ap, apo, peri)
                    accel = max(0.5, avail / max(1.0, mass))
                    burn_time = dv / accel
                    half_burn = 0.5 * burn_time + 4.0

                    if alt >= 70_000 and tta is not None and tta <= half_burn and vr > -250.0:
                        phase = "circularize"
                        print(f"\n[t={now:5.1f}s] Старт circularize (dv~{dv:.0f} м/с, t_burn~{burn_time:.1f}s, tta={tta:.1f}s)")

            elif phase == "circularize":
                # Небольшой подъём, если ракета уже начала снижаться
                pitch = 8.0 if vr < -60.0 else 0.0
                ap.target_pitch_and_heading(pitch, 90.0)

                on_target = (peri >= 95_000 and apo <= 115_000) or (peri >= 98_000 and apo <= 125_000)
                if on_target:
                    phase = "done"
                    throttle = 0.0
                    print(f"\n[t={now:5.1f}s] Орбита достигнута: Ap={apo/1000:.1f} км, Pe={peri/1000:.1f} км")
                else:
                    # Если упали ниже 55 км на сильном снижении — выходим, чтобы не бить лог впустую
                    if alt < 55_000 and vr < -250.0 and peri < 0:
                        phase = "abort"
                        throttle = 0.0
                        print(f"\n[t={now:5.1f}s] Аварийный выход: падение на alt={alt/1000:.1f} км, vr={vr:.0f} м/с")
                    else:
                        rem = max(0.0, TARGET_ALT - peri)
                        throttle = 1.0 if rem > 18_000 else max(0.10, min(0.75, rem / 18_000.0))
                        # Притормаживаем газ, если апогей уже сильно ушёл за 125 км
                        if apo > 112_000 and peri > 50_000:
                            throttle = min(throttle, 0.2)

            else:
                ctrl.throttle = 0.0
                break

            ctrl.throttle = throttle

            writer.writerow({
                "time": now,
                "phase": phase,
                "altitude": alt,
                "speed": speed,
                "mass": mass,
                "apo": apo,
                "peri": peri,
                "vr": vr,
                "throttle": throttle,
                "pitch": pitch,
            })

            if now - last_print >= 1.0:
                tta_s = f"{tta:5.1f}s" if tta is not None else "  n/a "
                print(
                    f"t={now:5.1f}s | stg={stage} | {phase:11s} | "
                    f"alt={alt/1000:5.1f}km | vr={vr:+6.1f} | "
                    f"Ap={apo/1000:6.1f} | Pe={peri/1000:6.1f} | "
                    f"tta={tta_s} | thr={throttle:.2f} | F={thrust/1e6:4.2f}MN",
                    flush=True,
                )
                last_print = now

            time.sleep(0.2)

    except KeyboardInterrupt:
        print("\nОстановлено пользователем (Ctrl+C).")
    finally:
        ctrl.throttle = 0.0
        ap.engaged = False
        print(f"Итог: фаза={phase} | Ap={orb.apoapsis_altitude/1000:.2f} км | Pe={orb.periapsis_altitude/1000:.2f} км")

