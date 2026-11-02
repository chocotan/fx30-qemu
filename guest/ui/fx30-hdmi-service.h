/* SPDX-License-Identifier: MIT */
#ifndef FX30_HDMI_SERVICE_H
#define FX30_HDMI_SERVICE_H

#define FX30_HDMI_COMMAND_QUEUE 0x909a015au
#define FX30_HDMI_INH_NOTIFY_QUEUE 0x802a0116u
#define FX30_HDMI_INH_NOTIFY_SOURCE 0x91ca0816u

struct fx30_hdmi_service {
    unsigned int inh_observer;
};

/* MSGID_REG_INH_OBSERVER only. Caller serializes access and provides 12 writable
 * reply bytes. Returns 0 after installing the observer, -1024 for unsupported
 * input without changing state/output. Repeated registration is idempotent.
 * Send the completion to the REQUEST'S OSAL source, with reply source set to
 * FX30_HDMI_COMMAND_QUEUE. This helper neither sends nor frees either buffer. */
int fx30_hdmi_register_reply(struct fx30_hdmi_service *, const unsigned char *,
                             unsigned int, unsigned char *);

#endif
