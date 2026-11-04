/* Host-test syscall bridge only; never linked into the camera ELF. */
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static unsigned int interrupted;
static int forward_count, rollback_count, read_count;

static int option(const char *name) {
    const char *value = getenv(name);
    return value ? atoi(value) : 0;
}

static void event(const char *name, i64 offset, i64 value, int failure) {
    char path[4096];
    assert(snprintf(path, sizeof(path), "%s/events.jsonl", getenv("FAKE_CAMERA")) < (int)sizeof(path));
    FILE *stream = fopen(path, "a");
    assert(stream);
    fprintf(stream, "{\"event\":\"%s\",\"offset\":%ld,\"value\":\"%02lx\",\"failure\":%s}\n",
            name, offset, (u64)value, failure ? "true" : "false");
    assert(fclose(stream) == 0);
}

static int interrupt_once(unsigned int bit, i64 operation) {
    if (!option("INJECT_EINTR") || (interrupted & bit)) return 0;
    interrupted |= bit;
    event("eintr", -1, operation, 1);
    return 1;
}

static i64 sc(i64 no, i64 a, i64 b, i64 c, i64 d) {
    i64 rc;
    switch (no) {
    case SC_OPENAT: {
        assert(a == AT_CURRENT && c == OPEN_FLAGS && d == 0);
        assert(strcmp((const char *)b, APP_PATH) == 0);
        if (interrupt_once(1, no)) return INTERRUPTED;
        char path[4096], mounts[4096];
        assert(snprintf(path, sizeof(path), "%s/mounts", getenv("FAKE_CAMERA")) < (int)sizeof(path));
        FILE *stream = fopen(path, "r");
        assert(stream && fgets(mounts, sizeof(mounts), stream));
        assert(fclose(stream) == 0 && strstr(mounts, " ext2 rw,"));
        rc = openat((int)a, (const char *)b, (int)c, (mode_t)d);
        event("open", -1, c, rc < 0);
        break;
    }
    case SC_FSTAT:
        if (interrupt_once(2, no)) return INTERRUPTED;
        rc = fstat((int)a, (struct stat *)b);
        break;
    case SC_PREAD:
        assert(c == 1);
        if (interrupt_once(4, no)) return INTERRUPTED;
        read_count++;
        event("read", d, read_count, 0);
        if (read_count == option("FAIL_READ")) return -EIO;
        if (read_count == option("SHORT_READ")) return 0;
        rc = pread((int)a, (void *)b, (size_t)c, (off_t)d);
        break;
    case SC_PWRITE: {
        assert(c == 1);
        if (interrupt_once(8, no)) return INTERRUPTED;
        unsigned char byte = *(const unsigned char *)b;
        assert(byte <= 1);
        if (byte) forward_count++; else rollback_count++;
        int failure = byte ? forward_count == option("FAIL_FORWARD") :
                            (d == 58365500 && option("FAIL_ROLLBACK"));
        event("write", d, byte, failure);
        if (failure) return -EIO;
        if (byte && forward_count == option("SHORT_WRITE")) return 0;
        if (byte && forward_count == option("DROP_FORWARD")) return 1;
        rc = pwrite((int)a, (const void *)b, (size_t)c, (off_t)d);
        break;
    }
    case SC_FSYNC:
        if (interrupt_once(16, no)) return INTERRUPTED;
        event("fsync", -1, 0, option("FAIL_FSYNC"));
        if (option("FAIL_FSYNC")) return -EIO;
        rc = fsync((int)a);
        break;
    case SC_CLOSE: {
        /* Simulate a delayed lost write after the helper's own readback. */
        int lost = option("DROP_AFTER_VERIFY");
        if (lost && forward_count == 7 && !rollback_count) {
            const off_t fixed_offsets[] = {58365500, 58592468, 70344114, 70726293,
                                          70726373, 70726453, 70726533};
            unsigned char zero = 0;
            assert(lost >= 1 && lost <= 7);
            assert(pwrite((int)a, &zero, 1, fixed_offsets[lost - 1]) == 1);
            assert(fsync((int)a) == 0);
            event("delayed-drop", fixed_offsets[lost - 1], 0, 0);
        }
        rc = close((int)a);
        event("close", -1, rc, rc != 0);
        if (option("FAIL_CLOSE")) return -EIO;
        break;
    }
    case SC_WRITE:
        assert(a == 1);
        rc = write((int)a, (const void *)b, (size_t)c);
        break;
    default:
        abort();
    }
    return rc < 0 ? -errno : rc;
}
