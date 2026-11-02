/* SPDX-License-Identifier: MIT */
#include "fx30-hdmi-service.h"
#include <string.h>

int fx30_hdmi_register_reply(struct fx30_hdmi_service *state,
                             const unsigned char *request, unsigned int size,
                             unsigned char *reply) {
    /* FX30 appFw+2def6c8..2def750 and its MSGID_REG_INH_OBSERVER log.
     * shortcut: only the observed FX30 sink is supported; extend after auditing
     * another producer. No cable, ready, or inhibit-change event is invented. */
    static const unsigned char expected[12] = {
        0x00, 0x25, 0x27, 0x01, 12, 0, 1, 0, 0x16, 0x01, 0x2a, 0x80
    };
    static const unsigned char completion[12] = {
        0x00, 0x25, 0x27, 0x81, 12, 0, 1, 0, 0, 0, 0, 0
    };
    if (!state || !request || !reply || size != sizeof expected ||
        memcmp(request, expected, sizeof expected)) return -1024;
    state->inh_observer = FX30_HDMI_INH_NOTIFY_QUEUE;
    memcpy(reply, completion, sizeof completion);
    return 0;
}

#ifdef FX30_HDMI_SERVICE_SELFTEST
#include <assert.h>
#include <stdio.h>

int main(void) {
    struct fx30_hdmi_service state = {0};
    const unsigned char request[12] = {
        0x00, 0x25, 0x27, 0x01, 12, 0, 1, 0, 0x16, 0x01, 0x2a, 0x80
    };
    const unsigned char expected_reply[12] = {
        0x00, 0x25, 0x27, 0x81, 12, 0, 1, 0, 0, 0, 0, 0
    };
    unsigned char reply[12], bad[13], untouched[12];
    memset(untouched, 0xa5, sizeof untouched);
    for (unsigned int i = 0; i < sizeof request; ++i) {
        memcpy(bad, request, sizeof request);
        bad[i] ^= 1;
        memcpy(reply, untouched, sizeof reply);
        assert(fx30_hdmi_register_reply(&state, bad, 12, reply) == -1024);
        assert(!state.inh_observer && !memcmp(reply, untouched, sizeof reply));
    }
    memcpy(bad, request, sizeof request);
    bad[12] = 0;
    assert(fx30_hdmi_register_reply(&state, bad, 11, reply) == -1024);
    assert(fx30_hdmi_register_reply(&state, bad, 13, reply) == -1024);
    assert(fx30_hdmi_register_reply(NULL, request, 12, reply) == -1024);
    assert(fx30_hdmi_register_reply(&state, NULL, 12, reply) == -1024);
    assert(fx30_hdmi_register_reply(&state, request, 12, NULL) == -1024);
    assert(!state.inh_observer);
    assert(!fx30_hdmi_register_reply(&state, request, 12, reply));
    assert(state.inh_observer == 0x802a0116u);
    assert(!memcmp(reply, expected_reply, sizeof reply));
    assert(!fx30_hdmi_register_reply(&state, request, 12, reply));
    assert(state.inh_observer == 0x802a0116u);
    bad[2] = 0x28;
    assert(fx30_hdmi_register_reply(&state, bad, 12, reply) == -1024);
    assert(state.inh_observer == 0x802a0116u);
    assert(!memcmp(reply, expected_reply, sizeof reply));
    puts("FX30_HDMI_SERVICE_SELFTEST_PASS");
    return 0;
}
#endif
