#ifndef RPM_MEASUREMENT_H
#define RPM_MEASUREMENT_H

#include <stdbool.h>
#include <stdint.h>

/* Counted TIM2 edges per shaft revolution. Zero means the sensor is uncalibrated. */
#ifndef RPM_PULSES_PER_REV
#define RPM_PULSES_PER_REV 0
#endif
#if RPM_PULSES_PER_REV < 0 || RPM_PULSES_PER_REV > 65535
#error "RPM_PULSES_PER_REV must be in the range 0..65535"
#endif

/* Even 65535 edges in 1 ms at PPR=1 gives less than UINT32_MAX RPM. */
#define RPM_UNAVAILABLE UINT32_MAX

typedef struct {
    uint32_t previous_ms;
    uint16_t previous_count;
    bool initialized;
} RpmMeasurement;

typedef struct {
    uint32_t rpm;
    uint16_t pulses;
} RpmSample;

/* Call with a zero-initialized measurement. Both differences use modular
 * arithmetic: fewer than 65536 edges and less than 2^32 ms per interval. */
static inline bool rpm_sample(RpmMeasurement *state, uint16_t count,
                              uint32_t now_ms, uint16_t ppr, RpmSample *sample)
{
    sample->rpm = RPM_UNAVAILABLE;
    sample->pulses = 0;
    if (!state->initialized) {
        state->previous_count = count;
        state->previous_ms = now_ms;
        state->initialized = true;
        return false;
    }

    uint32_t elapsed_ms = now_ms - state->previous_ms;
    if (elapsed_ms == 0) {
        return false; /* Keep these edges for the next timed sample. */
    }

    sample->pulses = (uint16_t)(count - state->previous_count);
    state->previous_count = count;
    state->previous_ms = now_ms;
    if (ppr != 0) {
        uint64_t denominator = (uint64_t)ppr * elapsed_ms;
        sample->rpm = (uint32_t)(((uint64_t)sample->pulses * 60000u) / denominator);
    }
    return true; /* A valid pulse window can drive PWM even with unknown PPR. */
}

#endif
