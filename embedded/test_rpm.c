#include "rpm_measurement.h"

/* Standalone C test: return the failing line; zero means success. */
#define CHECK(condition) do { if (!(condition)) return __LINE__; } while (0)

int main(void)
{
    RpmMeasurement state = {0};
    RpmSample sample;
    CHECK(!rpm_sample(&state, 65530, UINT32_MAX - 499, 2, &sample));
    CHECK(sample.rpm == RPM_UNAVAILABLE && sample.pulses == 0);

    /* Both counters wrap. 20 edges in 1 s at 2 edges/rev = 600 RPM. */
    CHECK(rpm_sample(&state, 14, 500, 2, &sample));
    CHECK(sample.pulses == 20 && sample.rpm == 600);
    CHECK(!rpm_sample(&state, 17, 500, 2, &sample));
    CHECK(sample.rpm == RPM_UNAVAILABLE);
    CHECK(rpm_sample(&state, 24, 1000, 2, &sample));
    CHECK(sample.pulses == 10 && sample.rpm == 600);
    CHECK(rpm_sample(&state, 24, 2000, 2, &sample));
    CHECK(sample.pulses == 0 && sample.rpm == 0);
    CHECK(rpm_sample(&state, 124, 3000, 0, &sample));
    CHECK(sample.pulses == 100 && sample.rpm == RPM_UNAVAILABLE);
    CHECK(rpm_sample(&state, 224, 4000, 2, &sample));
    CHECK(sample.pulses == 100 && sample.rpm == 3000);
    CHECK(rpm_sample(&state, 324, 5000, 4, &sample));
    CHECK(sample.pulses == 100 && sample.rpm == 1500);
    CHECK(rpm_sample(&state, 325, 5700, 3, &sample));
    CHECK(sample.pulses == 1 && sample.rpm == 28); /* Integer truncation. */
    CHECK(rpm_sample(&state, 324, 5701, 1, &sample));
    CHECK(sample.pulses == UINT16_MAX && sample.rpm == 3932100000u);
    CHECK(rpm_sample(&state, 323, 5700, UINT16_MAX, &sample));
    CHECK(sample.pulses == UINT16_MAX && sample.rpm == 0);
    return 0;
}
