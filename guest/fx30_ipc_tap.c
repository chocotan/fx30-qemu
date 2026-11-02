/*
 * FX30 guest IPC tap: interposes the osal_uipc user library to make the
 * firmware's message traffic visible. Observation only (no behaviour change).
 * Log goes to fd 2 (the serial console).
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <unistd.h>
#include <string.h>

__asm__(".symver dlsym,dlsym@GLIBC_2.17");

typedef int (*snd_t)(unsigned int, void *);
typedef int (*rcv_t)(unsigned int, void **, long);
typedef int (*reg_t)(unsigned int, void **, void *, unsigned long);

static snd_t real_snd, real_sync, real_direct, real_internal;
static rcv_t real_rcv, real_u_rcv;
static reg_t real_reg, real_u_reg, real_sync_reg;
static int resolved;
static unsigned long sends;

static void *resolve(const char *name) { return dlsym(RTLD_NEXT, name); }

static void setup(void)
{
    if (resolved) return;
    resolved = 1;
    real_snd = (snd_t)resolve("osal_snd_msg");
    real_sync = (snd_t)resolve("osal_snd_sync_msg");
    real_direct = (snd_t)resolve("osal_snd_sync_direct");
    real_internal = (snd_t)resolve("__osal_snd_sync_msg");
    real_rcv = (rcv_t)resolve("osal_rcv_msg_tmo");
    real_u_rcv = (rcv_t)resolve("u_osal_rcv_msg_tmo");
    real_reg = (reg_t)resolve("osal_reg_msg_queue_cb");
    real_u_reg = (reg_t)resolve("u_osal_reg_msg_queue_cb");
    real_sync_reg = (reg_t)resolve("u_osal_reg_sync_msg_queue_cb");
}

static char *put_hex(char *p, unsigned long value)
{
    static const char digits[] = "0123456789abcdef";
    char tmp[16];
    int n = 0;
    if (!value) { *p++ = '0'; return p; }
    while (value) { tmp[n++] = digits[value & 15]; value >>= 4; }
    while (n) *p++ = tmp[--n];
    return p;
}

static char *put_bytes(char *p, const unsigned char *data, int count)
{
    int i;
    for (i = 0; i < count; i++) {
        *p++ = "0123456789abcdef"[data[i] >> 4];
        *p++ = "0123456789abcdef"[data[i] & 15];
    }
    return p;
}

/* Print in one write(2) so concurrent threads cannot interleave a line. */
static void emit(const char *tag, unsigned int id, void *message, int dump)
{
    char buffer[128];
    char *p = buffer;
    *p++ = tag[0]; *p++ = ' ';
    p = put_hex(p, id);
    if (message) {
        *p++ = ' ';
        p = put_hex(p, (unsigned long)(uintptr_t)message);
        if (dump) {
            *p++ = ' ';
            p = put_bytes(p, (const unsigned char *)message, 16);
        }
    }
    *p++ = '\n';
    (void)!write(2, buffer, (size_t)(p - buffer));
}

static int first_send(unsigned int id)
{
    static unsigned int seen[64];
    static int count;
    int i;
    for (i = 0; i < count; i++) if (seen[i] == id) return 0;
    if (count < 64) seen[count++] = id;
    return 1;
}

int osal_reg_msg_queue_cb(unsigned int id, void **handle, void *callback, unsigned long argument)
{
    setup(); emit("R", id, 0, 0);
    return real_reg ? real_reg(id, handle, callback, argument) : -38;
}

int u_osal_reg_msg_queue_cb(unsigned int id, void **handle, void *callback, unsigned long argument)
{
    setup(); emit("R", id, 0, 0);
    return real_u_reg ? real_u_reg(id, handle, callback, argument) : -38;
}

int u_osal_reg_sync_msg_queue_cb(unsigned int id, void **handle, void *callback, unsigned long argument)
{
    setup(); emit("r", id, 0, 0);
    return real_sync_reg ? real_sync_reg(id, handle, callback, argument) : -38;
}

int osal_snd_msg(unsigned int id, void *message)
{
    setup();
    if (sends++ < 300 || first_send(id)) emit("S", id, message, 1);
    return real_snd ? real_snd(id, message) : -38;
}

int osal_snd_sync_msg(unsigned int id, void *message)
{
    setup();
    emit("Y", id, message, first_send(id));
    return real_sync ? real_sync(id, message) : -38;
}

int __osal_snd_sync_msg(unsigned int id, void *message)
{
    setup();
    emit("y", id, message, 1);
    return real_internal ? real_internal(id, message) : -38;
}

int osal_snd_sync_direct(unsigned int id, void *message)
{
    setup();
    emit("D", id, message, 1);
    return real_direct ? real_direct(id, message) : -38;
}

int osal_rcv_msg_tmo(unsigned int id, void **message, long timeout)
{
    setup(); emit("V", id, 0, 0);
    return real_rcv ? real_rcv(id, message, timeout) : -38;
}

/*
 * The camera reports fatal errors through Sony's monitor library. Its queue object is
 * never constructed in this board (no debug UART), so the reporting path itself faults.
 * These shims make the monitor path observable instead of fatal.
 */
int mon_queue_remain(void *self) __asm__("_ZN8MonQueue14GetQueueRemainEv");
int mon_queue_empty(void *self) __asm__("_ZN8MonQueue7IsEmptyEv");
int mon_queue_full(void *self) __asm__("_ZN8MonQueue6IsFullEv");
int mon_putchar(int c) __asm__("_ZN6MonDrv7PutcharEi");
int mon_puts(const char *s) __asm__("_ZN6MonDrv8PutsNoCREPKc");

int mon_queue_remain(void *self)
{
    (void)self; emit("Q", 0, 0, 0); return 0;
}

int mon_queue_empty(void *self)
{
    (void)self; return 1;
}

int mon_queue_full(void *self)
{
    (void)self; return 0;
}

int mon_putchar(int c)
{
    unsigned char ch = (unsigned char)c;
    (void)!write(2, &ch, 1);
    return 0;
}

int mon_puts(const char *s)
{
    if (s) (void)!write(2, s, strlen(s));
    return 0;
}

int u_osal_rcv_msg_tmo(unsigned int id, void **message, long timeout)
{
    setup(); emit("v", id, 0, 0);
    return real_u_rcv ? real_u_rcv(id, message, timeout) : -38;
}
