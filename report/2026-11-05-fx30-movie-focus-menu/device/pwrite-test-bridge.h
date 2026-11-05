/* Host-only syscall bridge. Production builds never include this header. */
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static const char *test_mode;
static unsigned int interrupted;
static int write_count, read_count;
static i64 pre_offsets[13];
static unsigned char pre_values[13];

static int option(const char *name) {
    const char *value = getenv(name);
    return value ? atoi(value) : 0;
}

static void event(const char *name, i64 offset, i64 value, int failure) {
    char path[4096];
    assert(snprintf(path, sizeof(path), "%s/events.jsonl", getenv("FAKE_CAMERA")) < (int)sizeof(path));
    FILE *stream = fopen(path, "a");
    assert(stream);
    fprintf(stream, "{\"event\":\"%s\",\"offset\":%ld,\"value\":%ld,\"failure\":%s,\"mode\":\"%s\"}\n",
            name, offset, value, failure ? "true" : "false", test_mode);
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
    int rollback = strncmp(test_mode, "--rollback-", 11) == 0;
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
        if (option("FAIL_OPEN")) return -EIO;
        rc = openat((int)a, (const char *)b, (int)c, (mode_t)d);
        event("open", -1, c, rc < 0);
        break;
    }
    case SC_FSTAT:
        if (interrupt_once(2, no)) return INTERRUPTED;
        if (option("FAIL_STAT")) return -EIO;
        rc = fstat((int)a, (struct stat *)b);
        break;
    case SC_PREAD:
        assert(c == 1);
        if (interrupt_once(4, no)) return INTERRUPTED;
        read_count++;
        event("read", d, read_count, 0);
        if (!rollback && read_count == option("FAIL_READ")) return -EIO;
        if (!rollback && read_count == option("SHORT_READ")) return 0;
        rc = pread((int)a, (void *)b, (size_t)c, (off_t)d);
        if (rc == 1 && read_count <= 13) {
            pre_offsets[read_count - 1] = d;
            pre_values[read_count - 1] = *(unsigned char *)b;
        }
        break;
    case SC_PWRITE: {
        assert(c == 1);
        if (interrupt_once(8, no)) return INTERRUPTED;
        write_count++;
        unsigned char byte = *(const unsigned char *)b;
        int failure = write_count == option(rollback ? "FAIL_ROLLBACK" : "FAIL_FORWARD");
        event("write", d, byte, failure);
        if (failure) return -EIO;
        if (!rollback && write_count == option("SHORT_WRITE")) return 0;
        if (!rollback && write_count == option("DROP_FORWARD")) return 1;
        rc = pwrite((int)a, (const void *)b, (size_t)c, (off_t)d);
        break;
    }
    case SC_FSYNC: {
        if (interrupt_once(16, no)) return INTERRUPTED;
        int failure = option(rollback ? "FAIL_ROLLBACK_FSYNC" : "FAIL_FSYNC");
        event("fsync", -1, 0, failure);
        if (failure) return -EIO;
        rc = fsync((int)a);
        break;
    }
    case SC_CLOSE: {
        int lost = option("DROP_AFTER_VERIFY");
        if (lost && !rollback && write_count == 6) {
            assert(lost >= 1 && lost <= 6);
            assert(pwrite((int)a, &pre_values[lost - 1], 1, pre_offsets[lost - 1]) == 1);
            assert(fsync((int)a) == 0);
            event("delayed-drop", pre_offsets[lost - 1], pre_values[lost - 1], 0);
        }
        if (option("UNKNOWN_AFTER_VERIFY") && !rollback && write_count == 6) {
            unsigned char unknown = 255;
            assert(pwrite((int)a, &unknown, 1, pre_offsets[5]) == 1);
            assert(fsync((int)a) == 0);
            event("unknown", pre_offsets[5], unknown, 0);
        }
        rc = close((int)a);
        event("close", -1, rc, rc != 0);
        if (option(rollback ? "FAIL_ROLLBACK_CLOSE" : "FAIL_CLOSE")) return -EIO;
        if (option("CLOSE_EINTR")) return INTERRUPTED;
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
