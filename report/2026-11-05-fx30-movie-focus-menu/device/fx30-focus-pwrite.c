/* Fixed FX30 6.01 burst-v7 + Movie FocusMode v3 transaction; no libc. */
typedef long i64;
typedef unsigned long u64;

enum {
    SC_OPENAT = 56, SC_CLOSE = 57, SC_PREAD = 67, SC_PWRITE = 68,
    SC_FSTAT = 80, SC_FSYNC = 82, SC_WRITE = 64,
    OPEN_FLAGS = 2 | 0400000 | 02000000, /* O_RDWR | O_NOFOLLOW | O_CLOEXEC */
    AT_CURRENT = -100, INTERRUPTED = -4,
};

#ifdef FX30_FOCUS_TEST
#ifndef APP_PATH
#error "the test build requires a temporary APP_PATH"
#endif
#include "pwrite-test-bridge.h"
#else
#ifdef APP_PATH
#error "production target cannot be overridden"
#endif
#define APP_PATH "/usr/lib/appFw.so"
#include <asm/stat.h>
_Static_assert(sizeof(struct stat) == 128, "AArch64 Linux stat size");
_Static_assert(__builtin_offsetof(struct stat, st_mode) == 16, "stat mode ABI");
_Static_assert(__builtin_offsetof(struct stat, st_size) == 48, "stat size ABI");

static i64 sc(i64 no, i64 a, i64 b, i64 c, i64 d) {
    register i64 x0 __asm__("x0") = a;
    register i64 x1 __asm__("x1") = b;
    register i64 x2 __asm__("x2") = c;
    register i64 x3 __asm__("x3") = d;
    register i64 x8 __asm__("x8") = no;
    __asm__ volatile("svc 0" : "+r"(x0)
                     : "r"(x1), "r"(x2), "r"(x3), "r"(x8)
                     : "memory", "cc");
    return x0;
}
#endif

struct patch_byte { i64 offset; unsigned char before, after; };
#include "fx30-focus-bytes.h"
#define BYTE_COUNT (sizeof(patches) / sizeof(patches[0]))
#define BURST_COUNT (sizeof(burst_offsets) / sizeof(burst_offsets[0]))
_Static_assert(BYTE_COUNT == 6 && BURST_COUNT == 7, "fixed patch scope");

static char *number(char *out, i64 value) {
    char digits[24];
    unsigned int n = 0;
    u64 magnitude = value < 0 ? (u64)(-(value + 1)) + 1 : (u64)value;
    if (value < 0) *out++ = '-';
    do { digits[n++] = '0' + magnitude % 10; magnitude /= 10; } while (magnitude);
    while (n) *out++ = digits[--n];
    return out;
}

static char *text(char *out, const char *source) {
    while (*source) *out++ = *source++;
    return out;
}

static void report(const char *phase, i64 offset, i64 rc) {
    char line[128], *end = text(line, "PWRITE_PHASE=");
    end = text(end, phase);
    end = text(end, " OFFSET=");
    end = number(end, offset);
    end = text(end, " RC=");
    end = number(end, rc);
    *end++ = '\n';
    i64 done = 0, length = end - line;
    while (done < length) {
        i64 n = sc(SC_WRITE, 1, (i64)(line + done), length - done, 0);
        if (n == INTERRUPTED) continue;
        if (n <= 0) break;
        done += n;
    }
}

static i64 one(i64 operation, i64 fd, unsigned char *byte, i64 offset) {
    i64 rc;
    do rc = sc(operation, fd, (i64)byte, 1, offset); while (rc == INTERRUPTED);
    return rc;
}

static int same(const char *left, const char *right) {
    while (*left && *left == *right) { left++; right++; }
    return *left == *right;
}

static int run(int argc, char **argv) {
    int to_after, rollback;
    const char *success;
    if (argc != 2) { report("usage", -1, -22); return 64; }
    if (same(argv[1], "--apply")) {
        to_after = 1; rollback = 0; success = "apply-verified";
    } else if (same(argv[1], "--restore")) {
        to_after = 0; rollback = 0; success = "restore-verified";
    } else if (same(argv[1], "--rollback-apply")) {
        to_after = 0; rollback = 1; success = "rollback-apply-verified";
    } else if (same(argv[1], "--rollback-restore")) {
        to_after = 1; rollback = 1; success = "rollback-restore-verified";
    } else { report("usage", -1, -22); return 64; }

    i64 fd;
    do fd = sc(SC_OPENAT, AT_CURRENT, (i64)APP_PATH, OPEN_FLAGS, 0);
    while (fd == INTERRUPTED);
    if (fd < 0) { report("open", -1, fd); return 31; }
    struct stat info;
    i64 rc;
    int result = 0;
    do rc = sc(SC_FSTAT, fd, (i64)&info, 0, 0); while (rc == INTERRUPTED);
    if (rc != 0) { report("stat", -1, rc); result = 32; goto close_file; }
    if ((info.st_mode & 0170000) != 0100000) {
        report("regular-file", -1, info.st_mode); result = 33; goto close_file;
    }
    if (info.st_size != 79032104) {
        report("size", -1, info.st_size); result = 34; goto close_file;
    }
    for (u64 i = 0; i < BYTE_COUNT; i++) {
        unsigned char byte;
        rc = one(SC_PREAD, fd, &byte, patches[i].offset);
        if (rc != 1) {
            report("pre-read", patches[i].offset, rc); result = 36; goto close_file;
        }
        unsigned char expected = to_after ? patches[i].before : patches[i].after;
        if (rollback ? (byte != patches[i].before && byte != patches[i].after) : byte != expected) {
            report("preimage", patches[i].offset, byte); result = 35; goto close_file;
        }
    }
    for (u64 i = 0; i < BURST_COUNT; i++) {
        unsigned char byte;
        rc = one(SC_PREAD, fd, &byte, burst_offsets[i]);
        if (rc != 1 || byte != 1) {
            report("burst-preimage", burst_offsets[i], rc == 1 ? byte : rc);
            result = 41; goto close_file;
        }
    }
    for (u64 i = 0; i < BYTE_COUNT; i++) {
        unsigned char byte = to_after ? patches[i].after : patches[i].before;
        rc = one(SC_PWRITE, fd, &byte, patches[i].offset);
        if (rc != 1) {
            report("write", patches[i].offset, rc);
            if (!result) result = 37;
            if (!rollback) break;
        }
    }
    do rc = sc(SC_FSYNC, fd, 0, 0, 0); while (rc == INTERRUPTED);
    if (rc != 0) { report("fsync", -1, rc); if (!result) result = 38; }
    for (u64 i = 0; i < BYTE_COUNT; i++) {
        unsigned char byte = 255;
        rc = one(SC_PREAD, fd, &byte, patches[i].offset);
        if (rc != 1 || byte != (to_after ? patches[i].after : patches[i].before)) {
            report("post-read", patches[i].offset, rc == 1 ? byte : rc);
            if (!result) result = 39;
        }
    }
    for (u64 i = 0; i < BURST_COUNT; i++) {
        unsigned char byte = 255;
        rc = one(SC_PREAD, fd, &byte, burst_offsets[i]);
        if (rc != 1 || byte != 1) {
            report("burst-post-read", burst_offsets[i], rc == 1 ? byte : rc);
            if (!result) result = 41;
        }
    }
close_file:
    /* Linux releases the fd even on EINTR; retrying can close an unrelated fd. */
    rc = sc(SC_CLOSE, fd, 0, 0, 0);
    if (rc != 0) { report("close", -1, rc); if (!result) result = 40; }
    if (!result) report(success, -1, 0);
    return result;
}

#ifdef FX30_FOCUS_TEST
int main(int argc, char **argv) {
    test_mode = argc == 2 ? argv[1] : "";
    return run(argc, argv);
}
#else
__attribute__((used)) i64 focus_start(i64 *stack) {
    return run((int)stack[0], (char **)&stack[1]);
}
__asm__(".global _start\n.type _start,%function\n_start:\n"
        "mov x0, sp\nbl focus_start\nmov x8, #94\nsvc #0\nb .\n");
#endif
