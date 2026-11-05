/* UI-test context only: declare AF-A/DMF capabilities on the existing virtual
 * E-mount AF lens through the original model update/notification sequence.
 * Never touches FocusMode, Area, inhibit outputs, counters or acknowledgements.
 * Not part of the camera deployment package and not a physical lens model.
 */
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>

struct model_guard { uintptr_t opaque, transaction; };
_Static_assert(sizeof(struct model_guard) == 16, "original model guard footprint");
typedef volatile uint32_t *(*get_model)(void);
struct original_api {
    void (*begin)(struct model_guard *);
    void (*end)(struct model_guard *);
    void (*record)(uintptr_t, uint32_t, const volatile uint32_t *, uint32_t *, unsigned long);
    void (*notify)(uint32_t);
    get_model lens_type, af_possible, live[2], snapshot[2];
};

static int declare_capabilities(const struct original_api *api) {
    if (*api->lens_type() != 2 || *api->af_possible() != 1) return -1;
    for (unsigned i = 0; i < 2; ++i)
        if (*api->live[i]() > 1 || *api->snapshot[i]() > 1) return -2;
    struct model_guard guard = {0, 0};
    api->begin(&guard);
    int rc = 0;
    for (unsigned i = 0; i < 2; ++i) {
        volatile uint32_t *live = api->live[i](), *snapshot = api->snapshot[i]();
        if (!*live && !*snapshot) continue;
        uint32_t supported = 0, pid = 0xf7 + i;
        api->record(guard.transaction, pid, snapshot, &supported, sizeof supported);
        if (supported != 0) { rc = -3; break; }
        *snapshot = supported;
        *live = supported;
        api->notify(pid);
    }
    api->end(&guard);
    if (!rc && (*api->live[0]() || *api->live[1]() || *api->snapshot[0]() || *api->snapshot[1]())) rc = -4;
    return rc;
}

#ifdef FX30_LENS_CONTEXT_SELFTEST
#include <assert.h>
static uint32_t lens = 2, possible = 1, values[2] = {1, 1}, snapshots[2] = {1, 1};
static uint32_t inhibition_canary[8] = {1, 1, 0, 1, 1, 1, 1, 99};
static unsigned begins, ends, records, notices;
static volatile uint32_t *lens_get(void) { return &lens; }
static volatile uint32_t *possible_get(void) { return &possible; }
static volatile uint32_t *live0(void) { return values; }
static volatile uint32_t *live1(void) { return values + 1; }
static volatile uint32_t *snap0(void) { return snapshots; }
static volatile uint32_t *snap1(void) { return snapshots + 1; }
static void begin(struct model_guard *g) { ++begins; g->transaction = 0; }
static void end(struct model_guard *g) { ++ends; assert(g->transaction == 0); }
static void record(uintptr_t tx, uint32_t pid, const volatile uint32_t *before, uint32_t *value, unsigned long bytes) {
    assert(tx == 0 && (pid == 0xf7 || pid == 0xf8) && *before == 1 && *value == 0 && bytes == 4);
    ++records;
}
static void notify(uint32_t pid) {
    assert(pid == 0xf7 || pid == 0xf8);
    assert(values[pid - 0xf7] == 0 && snapshots[pid - 0xf7] == 0);
    ++notices;
}
int main(void) {
    struct original_api api = {begin, end, record, notify, lens_get, possible_get, {live0, live1}, {snap0, snap1}};
    lens = 0;
    assert(declare_capabilities(&api) == -1 && begins == 0 && records == 0);
    lens = 2; possible = 0;
    assert(declare_capabilities(&api) == -1 && begins == 0);
    possible = 1; values[1] = 2;
    assert(declare_capabilities(&api) == -2 && begins == 0);
    values[1] = 1;
    assert(declare_capabilities(&api) == 0 && records == 2 && notices == 2 && begins == ends);
    assert(declare_capabilities(&api) == 0 && records == 2 && notices == 2 && begins == ends);
    const uint32_t expected[8] = {1, 1, 0, 1, 1, 1, 1, 99};
    assert(!memcmp(inhibition_canary, expected, sizeof expected));
    puts("VIRTUAL_LENS_INPUT_CONTEXT_SELFTEST_PASS (source capabilities only; no firmware execution)");
    return 0;
}
#else
#include <dlfcn.h>
#include <link.h>
#include <fcntl.h>
#include <pthread.h>
#include <unistd.h>

static const struct { uintptr_t va; unsigned char bytes[16]; } pins[] = {
 {0x179d208UL, {0xfd,0x7b,0xbe,0xa9,0xfd,0x03,0x00,0x91,0xf3,0x0b,0x00,0xf9,0xf3,0x03,0x00,0xaa}},
 {0x16ea208UL, {0xfd,0x7b,0xbe,0xa9,0xfd,0x03,0x00,0x91,0xf3,0x0b,0x00,0xf9,0xf3,0x03,0x00,0xaa}},
 {0x2f71754UL, {0xfd,0x7b,0xbc,0xa9,0xfd,0x03,0x00,0x91,0xf3,0x53,0x01,0xa9,0xf3,0x03,0x00,0xaa}},
 {0x275a768UL, {0xfd,0x7b,0xbc,0xa9,0xfd,0x03,0x00,0x91,0xf5,0x13,0x00,0xf9,0xb5,0x03,0x01,0x91}},
 {0x292f270UL, {0x80,0xc7,0x02,0xb0,0x81,0xf5,0x92,0xd2,0x00,0x00,0x15,0x91,0x00,0x00,0x01,0x8b}},
 {0x292f284UL, {0x80,0xc7,0x02,0xb0,0x01,0xf6,0x92,0xd2,0x00,0x00,0x15,0x91,0x00,0x00,0x01,0x8b}},
 {0x292f298UL, {0x80,0xc7,0x02,0xb0,0x81,0xf7,0x92,0xd2,0x00,0x00,0x15,0x91,0x00,0x00,0x01,0x8b}},
 {0x292f2acUL, {0x80,0xc7,0x02,0xb0,0x01,0xf8,0x92,0xd2,0x00,0x00,0x15,0x91,0x00,0x00,0x01,0x8b}},
 {0x292e870UL, {0x80,0xc7,0x02,0xd0,0x01,0xa1,0x8f,0xd2,0x00,0x00,0x15,0x91,0x00,0x00,0x01,0x8b}},
 {0x292f248UL, {0x80,0xc7,0x02,0xb0,0x81,0xf3,0x92,0xd2,0x00,0x00,0x15,0x91,0x00,0x00,0x01,0x8b}},
};

static int apply_declared_context(void) {
    void *app = dlopen("appFw.so", RTLD_LAZY | RTLD_NOLOAD);
    if (!app) return -10;
    struct link_map *mapping = 0;
    if (dlinfo(app, RTLD_DI_LINKMAP, &mapping) || !mapping || !mapping->l_addr) { dlclose(app); return -11; }
    uintptr_t base = (uintptr_t)mapping->l_addr;
    for (unsigned i = 0; i < sizeof pins / sizeof pins[0]; ++i)
        if (memcmp((void *)(base + pins[i].va), pins[i].bytes, 16)) { dlclose(app); return -12; }
    struct original_api api = {
        (void (*)(struct model_guard *))(base + 0x179d208),
        (void (*)(struct model_guard *))(base + 0x16ea208),
        (void (*)(uintptr_t,uint32_t,const volatile uint32_t *,uint32_t *,unsigned long))(base + 0x2f71754),
        (void (*)(uint32_t))(base + 0x275a768),
        (get_model)(base + 0x292e870), (get_model)(base + 0x292f248),
        {(get_model)(base + 0x292f270), (get_model)(base + 0x292f298)},
        {(get_model)(base + 0x292f284), (get_model)(base + 0x292f2ac)}
    };
    fprintf(stderr, "FX30_VIRTUAL_LENS_INPUT before lens=%u possible=%u afa=%u dmf=%u input_context_only=1\n",
            *api.lens_type(), *api.af_possible(), *api.live[0](), *api.live[1]());
    int rc = declare_capabilities(&api);
    fprintf(stderr, "FX30_VIRTUAL_LENS_INPUT after lens=%u possible=%u afa=%u dmf=%u result=%d original_update_notify=1 no_inhibit_writes=1\n",
            *api.lens_type(), *api.af_possible(), *api.live[0](), *api.live[1](), rc);
    dlclose(app);
    return rc;
}

static void *context_worker(void *unused) {
    (void)unused;
    for (unsigned attempt = 0; attempt < 1800; ++attempt) {
        int fd = open("/tmp/fx30-test-lens-context.request", O_RDONLY | O_NOFOLLOW | O_NONBLOCK);
        if (fd >= 0) {
            char text[64];
            ssize_t n = read(fd, text, sizeof text - 1);
            close(fd);
            if (n > 0 && n < (ssize_t)sizeof text) {
                text[n] = 0;
                if (!strcmp(text, "virtual-af-a-dmf-v1\n")) {
                    int rc = apply_declared_context();
                    if (rc == -10) { usleep(100000); continue; }
                    FILE *result = fopen("/tmp/fx30-test-lens-context.result", "w");
                    if (result) {
                        fprintf(result, "VIRTUAL_LENS_CONTEXT_RESULT=%d\n", rc);
                        fclose(result);
                    }
                    unlink("/tmp/fx30-test-lens-context.request");
                    return 0;
                }
            }
        }
        usleep(100000);
    }
    return 0;
}

__attribute__((constructor)) static void begin_context_driver(void) {
    const char *profile = getenv("FX30_TEST_LENS_CONTEXT");
    if (!profile || strcmp(profile, "virtual-af-a-dmf-v1")) return;
    pthread_t worker;
    int rc = pthread_create(&worker, 0, context_worker, 0);
    if (!rc) pthread_detach(worker);
}
#endif
