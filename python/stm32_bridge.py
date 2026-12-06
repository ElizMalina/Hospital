import serial
import numpy as np
from collections import deque
import time
from scipy.signal import butter, filtfilt, find_peaks

PORT = 'COM3'
BAUD = 115200
FS = 25
WINDOW_SEC = 8
WINDOW_SIZE = FS * WINDOW_SEC

FINGER_THRESHOLD = 5000

HR_FILTER_LOW = 0.7
HR_FILTER_HIGH = 3.5
HR_MIN_INTERVAL = 0.45
HR_MAX_INTERVAL = 1.4

SPO2_A = 135.0
SPO2_B = 17.0
SPO2_MIN = 70
SPO2_MAX = 100

AC_MODE = 'rms'
SMOOTH_ALPHA = 0.4

ir_buf = deque(maxlen=WINDOW_SIZE)
red_buf = deque(maxlen=WINDOW_SIZE)

_b, _a = butter(4, [HR_FILTER_LOW, HR_FILTER_HIGH], btype='band', fs=FS)

hr_smooth = None
spo2_smooth = None

def calc_hr(ir):
    arr = np.array(ir, dtype=float)
    if len(arr) < 20:
        return None
    arr = arr - np.mean(arr)
    try:
        filtered = filtfilt(_b, _a, arr)
    except ValueError:
        return None
    signal_range = np.max(filtered) - np.min(filtered)
    if signal_range < 100:
        return None
    prominence = max(50, 0.4 * signal_range)
    min_dist = int(HR_MIN_INTERVAL * FS)
    peaks, _ = find_peaks(
        filtered,
        distance=min_dist,
        prominence=prominence,
        height=np.mean(filtered) + 0.5 * np.std(filtered)
    )
    if len(peaks) < 3:
        return None
    intervals = np.diff(peaks) / FS
    intervals = intervals[(intervals >= HR_MIN_INTERVAL) & (intervals <= HR_MAX_INTERVAL)]
    if len(intervals) < 2:
        return None
    median_interval = np.median(intervals)
    bpm = 60.0 / median_interval
    if 40 <= bpm <= 150:
        return int(round(bpm))
    return None

def calc_ac(signal):
    if AC_MODE == 'rms':
        return float(np.std(signal))
    else:
        return float(np.max(signal) - np.min(signal))

def calc_spo2(ir, red):
    ir = np.array(ir, dtype=float)
    red = np.array(red, dtype=float)
    ir_dc = np.mean(ir)
    red_dc = np.mean(red)
    if ir_dc == 0 or red_dc == 0:
        return None
    ir_ac = calc_ac(ir)
    red_ac = calc_ac(red)
    if ir_ac == 0 or red_ac == 0:
        return None
    R = (red_ac / red_dc) / (ir_ac / ir_dc)
    spo2 = SPO2_A - SPO2_B * R
    if SPO2_MIN <= spo2 <= SPO2_MAX:
        return int(round(spo2))
    return None

def smooth(new_val, old_val):
    if new_val is None:
        return old_val
    if old_val is None:
        return new_val
    return SMOOTH_ALPHA * new_val + (1 - SMOOTH_ALPHA) * old_val

def main():
    global hr_smooth, spo2_smooth

    ser = serial.Serial(PORT, BAUD, timeout=1)
    last = time.time()

    while True:
        line = ser.readline().decode('utf-8', errors='ignore').strip()
        if not line or 'IR=' not in line:
            continue
        try:
            parts = line.split()
            ir_val = int(parts[0].split('=')[1])
            red_val = int(parts[1].split('=')[1])
        except (IndexError, ValueError):
            continue

        ir_buf.append(ir_val)
        red_buf.append(red_val)

        if time.time() - last >= 1.0 and len(ir_buf) == WINDOW_SIZE:
            last = time.time()

            if np.mean(ir_buf) < FINGER_THRESHOLD:
                print("-- --")
                hr_smooth = None
                spo2_smooth = None
                continue

            hr = calc_hr(ir_buf)
            spo2 = calc_spo2(ir_buf, red_buf)

            hr_smooth = smooth(hr, hr_smooth)
            spo2_smooth = smooth(spo2, spo2_smooth)

            hr_str = str(int(round(hr_smooth))) if hr_smooth is not None else "--"
            spo2_str = str(int(round(spo2_smooth))) if spo2_smooth is not None else "--"
            print(f"{hr_str} {spo2_str}")

if __name__ == '__main__':
    main()