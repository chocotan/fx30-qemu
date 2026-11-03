/* Opt-in FX30 native mode bridge for the disposable QEMU burst profile.
 * Capture the real model_api receiver and invoke the original change_exposure_mode.
 * No screen overlay, invented model object, or direct general/drive-state write.
 */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>

static unsigned long image_base;
static unsigned long model_receiver;
static uint32_t original_args[5];
static unsigned int capture_count;

static int env_one(const char *name) {
    const char *value = getenv(name);
    return value && value[0] == '1' && !value[1];
}

struct mode_request {
    unsigned long receiver;
    uint32_t args[5];
};

static int make_request(unsigned long receiver, const uint32_t original[5],
                        struct mode_request *request) {
    if (!receiver || original[3] > 16 || original[4] > 1) return -1;
    uint32_t dial = original[2] <= 4 ? original[2] : 3; /* preserve P/A/S/M, otherwise M */
    *request = (struct mode_request){receiver, {1, 0, dial, dial, original[4]}};
    return 0;
}

void fx30_capture_exposure_mode(unsigned long receiver, uint32_t force, uint32_t mode,
                                uint32_t dial, uint32_t remote, uint32_t priority) {
    original_args[0] = force;
    original_args[1] = mode;
    original_args[2] = dial;
    original_args[3] = remote;
    original_args[4] = priority;
    __atomic_store_n(&model_receiver, receiver, __ATOMIC_RELEASE);
    unsigned int count = __atomic_add_fetch(&capture_count, 1, __ATOMIC_RELAXED);
    if (count <= 8)
        fprintf(stderr, "FX30_EXPOSURE_MODE_CALL n=%u receiver=%#lx force=%u mode=%u dial=%u remote=%u priority=%u\n",
                count, receiver, force, mode, dial, remote, priority);
}

void fx30_capture_boot_mode(unsigned long receiver, uint32_t mode, uint32_t dial) {
    fx30_capture_exposure_mode(receiver, 1, mode, dial, 0, 0);
    fprintf(stderr, "FX30_BOOT_MODE_CALL receiver=%#lx mode=%u dial=%u\n", receiver, mode, dial);
}

int fx30_drive_mode_request_still(void) {
    unsigned long receiver = __atomic_load_n(&model_receiver, __ATOMIC_ACQUIRE);
    struct mode_request request;
    if (!image_base || make_request(receiver, original_args, &request)) {
        fprintf(stderr, "FX30_STILL_REQUEST_REJECTED receiver=%#lx captured=%u\n", receiver, capture_count);
        return -1;
    }
    typedef unsigned long (*get_pointer)(void);
    unsigned long mode_address = ((get_pointer)(image_base + 0x293c9e4UL))();
    unsigned int general = *(volatile unsigned int *)mode_address;
    if (general != 0) {
        fprintf(stderr, "FX30_STILL_REQUEST_CALL receiver=%#lx force=1 mode=STILL dial=%u remote=%u priority=%u\n",
                receiver, request.args[2], request.args[3], request.args[4]);
        typedef void (*change_mode)(unsigned long, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t);
        ((change_mode)(image_base + 0x2859e50UL))(request.receiver,
            request.args[0], request.args[1], request.args[2], request.args[3], request.args[4]);
        fprintf(stderr, "FX30_STILL_REQUEST_RETURNED completion=requires-original-getter-and-ui\n");
        general = *(volatile unsigned int *)mode_address;
    } else {
        fprintf(stderr, "FX30_STILL_REQUEST_SKIPPED general=0 reason=already-still\n");
    }
    if (general == 0 && env_one("FX30_BURST_CONFIG")) {
        typedef void (*set_drive)(unsigned int);
        ((set_drive)(image_base + 0x1e36a9cUL))(1);
        fprintf(stderr, "FX30_DRIVE_PUBLISH_RETURNED value=CONT_SHOOTING original=setter+Backup+notify completion=requires-getter\n");
    } else if (general == 0) {
        fprintf(stderr, "FX30_DRIVE_PUBLISH_SKIPPED general=0 reason=native-menu-must-submit\n");
    } else {
        fprintf(stderr, "FX30_DRIVE_PUBLISH_SKIPPED general=%u reason=not-still\n", general);
    }
    return 0;
}

#ifndef FX30_DRIVE_MODE_SELFTEST
#define SAVE_ARGS \
" sub sp, sp, #0xe0\n" \
" stp x0, x1, [sp,#0]\n stp x2, x3, [sp,#16]\n" \
" stp x4, x5, [sp,#32]\n stp x6, x7, [sp,#48]\n" \
" stp x8, x30, [sp,#64]\n stp q0, q1, [sp,#80]\n" \
" stp q2, q3, [sp,#112]\n stp q4, q5, [sp,#144]\n" \
" stp q6, q7, [sp,#176]\n mrs x16, nzcv\n str x16, [sp,#208]\n"
#define RESTORE_ARGS \
" ldr x16, [sp,#208]\n msr nzcv, x16\n" \
" ldp q6, q7, [sp,#176]\n ldp q4, q5, [sp,#144]\n" \
" ldp q2, q3, [sp,#112]\n ldp q0, q1, [sp,#80]\n" \
" ldp x8, x30, [sp,#64]\n ldp x6, x7, [sp,#48]\n" \
" ldp x4, x5, [sp,#32]\n ldp x2, x3, [sp,#16]\n" \
" ldp x0, x1, [sp,#0]\n add sp, sp, #0xe0\n"
__asm__(
".text\n.globl fx30_exposure_mode_trampoline\n.type fx30_exposure_mode_trampoline,%function\n"
"fx30_exposure_mode_trampoline:\n" SAVE_ARGS
" bl fx30_capture_exposure_mode\n" RESTORE_ARGS
" stp x29, x30, [sp,#-0xf0]!\n"
" mov x29, sp\n"
" stp x19, x20, [sp,#0x10]\n"
" add x19, x29, #0xd0\n"
" adrp x16, fx30_exposure_mode_continue\n"
" ldr x16, [x16,#:lo12:fx30_exposure_mode_continue]\n"
" br x16\n");
extern void fx30_exposure_mode_trampoline(void);
static void *fx30_exposure_mode_continue __attribute__((used));
__asm__(
".text\n.globl fx30_boot_mode_trampoline\n.type fx30_boot_mode_trampoline,%function\n"
"fx30_boot_mode_trampoline:\n" SAVE_ARGS
" bl fx30_capture_boot_mode\n" RESTORE_ARGS
" stp x29, x30, [sp,#-0x140]!\n"
" cmp w2, #0x7\n"
" mov x29, sp\n"
" stp x25, x26, [sp,#0x40]\n"
" adrp x16, fx30_boot_mode_continue\n"
" ldr x16, [x16,#:lo12:fx30_boot_mode_continue]\n"
" br x16\n");
extern void fx30_boot_mode_trampoline(void);
static void *fx30_boot_mode_continue __attribute__((used));
static int patch_entry(unsigned long base, unsigned long offset, void *trampoline, void **continuation) {
    uint32_t *code = (uint32_t *)(base + offset);
    *continuation = (void *)(base + offset + 16);
    unsigned long page = (unsigned long)code & ~4095UL;
    if (mprotect((void *)page, 4096, PROT_READ | PROT_WRITE | PROT_EXEC)) {
        fprintf(stderr, "FX30_MODE_PROBE_FAILED mprotect offset=%#lx\n", offset);
        return -1;
    }
    code[0] = 0x58000050;
    code[1] = 0xd61f0200;
    *(unsigned long *)(code + 2) = (unsigned long)trampoline;
    extern void clear_cache_range(void *, unsigned long);
    clear_cache_range(code, 16);
    return 0;
}

int fx30_drive_mode_install(unsigned long base) {
    if (!env_one("FX30_BURST_CONFIG") && !env_one("FX30_NATIVE_STILL")) return 0;
    if (image_base) return -1;
    static const uint32_t change_expected[4] = {0xa9b17bfd, 0x910003fd, 0xa90153f3, 0x910343b3};
    static const uint32_t boot_expected[4] = {0xa9ac7bfd, 0x71001c5f, 0x910003fd, 0xa9046bf9};
    const uint32_t *change = (const uint32_t *)(base + 0x2859e50UL);
    const uint32_t *boot = (const uint32_t *)(base + 0x285d924UL);
    for (unsigned int i = 0; i < 4; ++i) {
        if (change[i] != change_expected[i] || boot[i] != boot_expected[i]) {
            fprintf(stderr, "FX30_MODE_PROBE_REJECTED index=%u change=%#x/%#x boot=%#x/%#x\n",
                    i, change[i], change_expected[i], boot[i], boot_expected[i]);
            return -1;
        }
    }
    if (patch_entry(base, 0x2859e50UL, fx30_exposure_mode_trampoline, &fx30_exposure_mode_continue) ||
        patch_entry(base, 0x285d924UL, fx30_boot_mode_trampoline, &fx30_boot_mode_continue)) return -1;
    image_base = base;
    fprintf(stderr, "FX30_MODE_PROBE_ARMED appFw=%#lx originals=change_exposure_mode,boot_start_seq\n", base);
    return 0;
}
#else
int main(void) {
    struct mode_request request;
    uint32_t original[5] = {0, 1, 3, 9, 0};
    assert(make_request(0, original, &request) == -1);
    fx30_capture_exposure_mode(0x1234000, original[0], original[1], original[2], original[3], original[4]);
    assert(make_request(model_receiver, original_args, &request) == 0);
    assert(request.receiver == 0x1234000);
    assert(request.args[0] == 1 && request.args[1] == 0);
    assert(request.args[2] == 3 && request.args[3] == 3 && request.args[4] == 0);
    original_args[4] = 2;
    assert(make_request(model_receiver, original_args, &request) == -1);
    puts("FX30_DRIVE_MODE_SELFTEST_OK (request validation; no firmware execution)");
    return 0;
}
#endif
