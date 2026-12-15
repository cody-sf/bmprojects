#ifndef BM_DEVICE_LOG_H
#define BM_DEVICE_LOG_H

#include <Arduino.h>

// Verbose tracing for per-command and per-status-chunk activity.
//
// Serial writes are blocking once the TX buffer fills: a full status burst is
// ~1.5 KB of text, which is >100 ms of stalled main loop at 115200 baud. That
// stall shows up as dropped BLE polls and stuttering LED frames, so this
// tracing is compiled out unless it is explicitly asked for.
//
// Enable with -DBM_VERBOSE_LOGS=1 in platformio.ini build_flags when debugging.
#ifndef BM_VERBOSE_LOGS
#define BM_VERBOSE_LOGS 0
#endif

#if BM_VERBOSE_LOGS
#define BM_LOGV(...) Serial.printf(__VA_ARGS__)
#define BM_LOGV_PRINT(...) Serial.print(__VA_ARGS__)
#define BM_LOGV_PRINTLN(...) Serial.println(__VA_ARGS__)
#else
#define BM_LOGV(...) do {} while (0)
#define BM_LOGV_PRINT(...) do {} while (0)
#define BM_LOGV_PRINTLN(...) do {} while (0)
#endif

// One line every 10 s with the average and worst render + LED output time per
// frame - the number to watch when changing strip counts or RMT settings.
// -DBM_FRAME_STATS=0 to silence it.
#ifndef BM_FRAME_STATS
#define BM_FRAME_STATS 1
#endif

#endif // BM_DEVICE_LOG_H
