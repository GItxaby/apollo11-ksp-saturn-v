import csv
import time
import krpc

OUT_CSV = "telemetry_saturn_v.csv"
HZ = 5.0

conn = krpc.connect(
    name="SaturnVLogger",
    address="127.0.0.1",
    rpc_port=50000,
    stream_port=50001,
)
sc = conn.space_center
vessel = sc.active_vessel

body = vessel.orbit.body
flight_rf = body.reference_frame
srf_frame = vessel.surface_reference_frame

ut_s = conn.add_stream(getattr, sc, "ut")
alt_s = conn.add_stream(getattr, vessel.flight(), "mean_altitude")
spd_s = conn.add_stream(getattr, vessel.flight(flight_rf), "speed")
vr_s = conn.add_stream(getattr, vessel.flight(srf_frame), "vertical_speed")
mass_s = conn.add_stream(getattr, vessel, "mass")
apo_s = conn.add_stream(getattr, vessel.orbit, "apoapsis_altitude")
peri_s = conn.add_stream(getattr, vessel.orbit, "periapsis_altitude")
thr_s = conn.add_stream(getattr, vessel.control, "throttle")
stage_s = conn.add_stream(getattr, vessel.control, "current_stage")
pitch_s = conn.add_stream(getattr, vessel.flight(srf_frame), "pitch")

t0 = ut_s()
period = 1.0 / HZ

fieldnames = [
    "time", "phase", "altitude", "speed", "mass",
    "apo", "peri", "vr", "throttle", "pitch",
]

print(f"Пишу телеметрию в {OUT_CSV}. Остановка: Ctrl+C")

with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    try:
        while True:
            t = ut_s() - t0
            alt = float(alt_s())
            apo = float(apo_s())
            peri = float(peri_s())
            stage = int(stage_s())

            if alt < 500:
                phase = "pad_liftoff"
            elif alt < 70000:
                phase = f"ascent_s{stage}"
            elif peri < 70000:
                phase = f"coast_s{stage}"
            else:
                phase = "orbit_100km"

            writer.writerow({
                "time": round(t, 3),
                "phase": phase,
                "altitude": round(alt, 2),
                "speed": round(float(spd_s()), 2),
                "mass": round(float(mass_s()), 2),
                "apo": round(apo, 2),
                "peri": round(peri, 2),
                "vr": round(float(vr_s()), 2),
                "throttle": round(float(thr_s()), 3),
                "pitch": round(float(pitch_s()), 2),
            })
            f.flush()
            time.sleep(period)
    except KeyboardInterrupt:
        print("\nЗапись остановлена. Файл сохранён.")
