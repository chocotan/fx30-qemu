/* SPDX-License-Identifier: MIT */
#ifndef FX30_STARTUP_SERVICE_H
#define FX30_STARTUP_SERVICE_H

#define FX30_STARTUP_ADF_QUEUE 0x92840747u
#define FX30_STARTUP_ADF_REQUEST_BYTES 10u
#define FX30_STARTUP_ADF_REPLY_BYTES 12u

struct fx30_startup_service {
    unsigned char hdmi_format;
    unsigned char configured;
};

/* Caller routes FX30_STARTUP_ADF_QUEUE and supplies at least 12 reply bytes.
 * Returns 0 or -1024 (unhandled/invalid); rejection changes no state/output.
 * Use a state copy until sending to the request's OSAL source succeeds.
 * This stores a virtual configuration, not HDMI/audio readiness. */
int fx30_startup_adf_reply(struct fx30_startup_service *state,
                           const unsigned char *request, unsigned int size,
                           unsigned char *reply);

#endif
