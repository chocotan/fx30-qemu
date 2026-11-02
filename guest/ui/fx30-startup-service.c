/* SPDX-License-Identifier: MIT */
#include "fx30-startup-service.h"
#include <string.h>

int fx30_startup_adf_reply(struct fx30_startup_service *state,
                           const unsigned char *request, unsigned int size,
                           unsigned char *reply) {
    static const unsigned char header[8] = {
        0x0d, 0x20, 0x2d, 0x03, 10, 0, 1, 0x80
    };
    static const unsigned char completion[12] = {
        0x0d, 0x20, 0x2d, 0x13, 12, 0, 1, 0x80, 0, 0, 0, 0
    };
    if (!state || !request || !reply || size != FX30_STARTUP_ADF_REQUEST_BYTES ||
        memcmp(request, header, sizeof header) || request[8] > 1 || request[9])
        return -1024;
    /* CPVA 164838 -> 600c84 stores HDMI format and returns 0; 632fc6
     * builds the external 132d completion. AP entry is appFw+2dede98.
     * shortcut: virtual format storage only; audit audio consumers before
     * using this configuration as evidence of HDMI audio output. */
    state->hdmi_format = request[8];
    state->configured = 1;
    memcpy(reply, completion, sizeof completion);
    return 0;
}

#ifdef FX30_STARTUP_SERVICE_SELFTEST
#include <assert.h>
#include <stdio.h>

static void reject(struct fx30_startup_service *state,
                   const unsigned char *request, unsigned int size) {
    const struct fx30_startup_service before = *state;
    unsigned char reply[12], untouched[12];
    memset(untouched, 0xa5, sizeof untouched);
    memcpy(reply, untouched, sizeof reply);
    assert(fx30_startup_adf_reply(state, request, size, reply) == -1024);
    assert(!memcmp(state, &before, sizeof before));
    assert(!memcmp(reply, untouched, sizeof reply));
}

int main(void) {
    struct fx30_startup_service state = {0};
    const unsigned char expected[12] = {
        0x0d, 0x20, 0x2d, 0x13, 0x0c, 0, 1, 0x80, 0, 0, 0, 0
    };
    unsigned char request[10] = {0x0d, 0x20, 0x2d, 3, 10, 0, 1, 0x80, 0, 0};
    unsigned char reply[12], bad[26];
    assert(!fx30_startup_adf_reply(&state, request, sizeof request, reply));
    assert(state.configured == 1 && state.hdmi_format == 0);
    assert(!memcmp(reply, expected, sizeof expected));
    request[8] = 1;
    assert(!fx30_startup_adf_reply(&state, request, sizeof request, reply));
    assert(state.configured == 1 && state.hdmi_format == 1);
    assert(!memcmp(reply, expected, sizeof expected));
    assert(!fx30_startup_adf_reply(&state, request, sizeof request, reply));
    assert(state.hdmi_format == 1);
    for (unsigned int i = 0; i < sizeof request; ++i) {
        memcpy(bad, request, sizeof request);
        bad[i] ^= i == 8 ? 2 : 1;
        reject(&state, bad, sizeof request);
    }
    memcpy(bad, request, sizeof request);
    bad[8] = 0xff;
    reject(&state, bad, sizeof request);
    for (unsigned int n = 0; n < sizeof request; ++n) reject(&state, request, n);
    memset(bad, 0, sizeof bad);
    memcpy(bad, request, sizeof request);
    reject(&state, bad, 11);
    bad[4] = 26;
    reject(&state, bad, sizeof bad);
    reject(&state, NULL, sizeof request);
    assert(fx30_startup_adf_reply(NULL, request, sizeof request, reply) == -1024);
    assert(fx30_startup_adf_reply(&state, request, sizeof request, NULL) == -1024);
    assert(state.hdmi_format == 1 && state.configured == 1);
    request[8] = 0;
    assert(!fx30_startup_adf_reply(&state, request, sizeof request, reply));
    assert(state.hdmi_format == 0 && state.configured == 1);
    assert(!memcmp(reply, expected, sizeof expected));
    puts("FX30_STARTUP_SERVICE_SELFTEST_PASS");
    return 0;
}
#endif
